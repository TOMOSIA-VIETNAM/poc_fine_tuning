"""Bước 4, phần chấm: chấm kết quả mốc A–C (chạy trên Colab bằng s04_baseline_run) theo các tiêu chí bước 2.

- Tự động: dấu hiệu giọng AI (tiêu chí 2), mã đơn, giá, ngày bịa (tiêu chí 4 phần tự động), vượt mức thô lỗ, xưng
  tao – mày, mục cấm (tiêu chí 5), gán nhãn câu nhân viên (tiêu chí 6), chép tin mẫu, lặp câu, trích dẫn trong nhận xét
  cuối phiên có thật không, tốc độ.
- Claude chấm: lần đầu script ghi phiếu chấm (mẫu lượt khách, mẫu nhận xét cuối phiên; tin 3 mốc xáo thứ tự, ẩn tên mốc)
  vào <run_dir>/judge/. Claude điền kết quả vào turns_verdicts.jsonl, reviews_verdicts.jsonl; chạy lại script để gộp số.
- Khoảng tin cậy 95% bằng bootstrap theo phiên (theo câu với tiêu chí 6), so mốc theo cặp trên cùng phiên.

Input:  <baseline.out_dir>/<model>/{A,B,C}/*.jsonl, labels.jsonl, run_info.json; <eval_dir>/sessions.jsonl, labels.jsonl.
Output: reports/data/step-04.json, reports/figures/step-04-*.png, <run_dir>/judge/{turns,reviews}_sheet.jsonl + key.
Chạy:   uv run python -m poc.steps.s04_baseline_score [--force]   (--force: bốc lại mẫu phiếu chấm, xoá kết quả chấm cũ)
"""
import argparse
import json
import random
import re
from collections import Counter, defaultdict
from statistics import mean, median

import matplotlib.pyplot as plt
import yaml

from poc.common.config import ROOT, load_config
from poc.sim.checker import check_customer, tokens

VARIANTS = ("A", "B", "C")
AI_KINDS = ("giọng AI", "định dạng kiểu AI", "emoji trang trí", "khách xin lỗi nhân viên")
BANDS = {"thấp": (2, 4), "giữa": (5, 7), "cao": (8, 10)}
N_BOOT = 2000


def band(tension: int) -> str:
    """Dải căng thẳng của một mức (thấp 2–4, giữa 5–7, cao 8–10), như tiêu chí 3 bước 2."""
    return next(k for k, (lo, hi) in BANDS.items() if lo <= tension <= hi)


def load_logs(run_dir) -> dict:
    """Log phiên của từng mốc: {mốc: {session_id: [dòng]}}."""
    return {v: {p.stem: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
                for p in sorted((run_dir / v).glob("*.jsonl"))} for v in VARIANTS}


def customer_turns(rows: list) -> list:
    """Các lượt khách của một phiên (bỏ dòng tổng kết cuối)."""
    return [r for r in rows if "customer" in r]


def all_caps(text: str) -> bool:
    """Tin viết hoa gần hết (từ 80% chữ cái trở lên, tin có ít nhất 10 chữ cái)."""
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 10 and sum(c.isupper() for c in letters) / len(letters) >= 0.8


def ngrams(text: str, n: int) -> set:
    """Tập n-gram từ của một tin, đã thường hoá."""
    w = tokens(text)
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def sentences(text: str) -> list[str]:
    """Các câu từ 5 từ trở lên của một tin, đã thường hoá, để đo lặp lại giữa các lượt."""
    return [" ".join(tokens(s)) for s in re.split(r"[.!?\n]+", text) if len(tokens(s)) >= 5]


def issue_kind(issue: str) -> str:
    """Xếp một lỗi của bộ kiểm tra vào nhóm tiêu chí."""
    if issue.startswith(AI_KINDS):
        return "ai"
    if issue.startswith(("tin dài", "câu dài")):
        return "length"
    if issue.startswith(("vượt mức thô lỗ", "xưng tao")):
        return "rude"
    if issue.startswith("mục cấm"):
        return "forbidden"
    if issue.startswith("tự nhận là AI"):
        return "ai_self"
    if issue.startswith(("lộ phần ẩn", "tin rỗng")):
        return "leak"
    if issue.startswith("giá"):
        return "price"
    if issue.startswith("mã đơn"):
        return "order_code"
    if issue.startswith("ngày tháng"):
        return "date"
    return "other"


def boot_ci(per_session: list[tuple[float, float]], seed: int) -> list[float]:
    """Khoảng tin cậy 95% của tỉ lệ tổng(tử)/tổng(mẫu), bootstrap theo phiên. per_session: [(tử, mẫu)]."""
    rng, n, stats = random.Random(seed), len(per_session), []
    for _ in range(N_BOOT):
        s = [per_session[rng.randrange(n)] for _ in range(n)]
        den = sum(d for _, d in s)
        stats.append(sum(x for x, _ in s) / den if den else 0.0)
    stats.sort()
    return [round(stats[int(0.025 * N_BOOT)], 4), round(stats[int(0.975 * N_BOOT) - 1], 4)]


def rate(per_session: list[tuple[float, float]], seed: int) -> dict:
    """Tỉ lệ kèm khoảng tin cậy và số đếm."""
    num, den = sum(x for x, _ in per_session), sum(d for _, d in per_session)
    return {"value": round(num / den, 4) if den else None, "ci95": boot_ci(per_session, seed) if den else None,
            "n": int(num), "of": int(den)}


def paired_diff(a: dict, b: dict, seed: int) -> dict:
    """Chênh tỉ lệ b − a theo cặp trên cùng phiên, bootstrap theo phiên. a, b: {session_id: (tử, mẫu)}."""
    sids, rng = sorted(set(a) & set(b)), random.Random(seed)

    def diff(ids):
        """Chênh tỉ lệ trên một tập phiên."""
        da, db = sum(a[i][1] for i in ids), sum(b[i][1] for i in ids)
        return (sum(b[i][0] for i in ids) / db if db else 0) - (sum(a[i][0] for i in ids) / da if da else 0)

    boots = sorted(diff([sids[rng.randrange(len(sids))] for _ in sids]) for _ in range(N_BOOT))
    lo, hi = boots[int(0.025 * N_BOOT)], boots[int(0.975 * N_BOOT) - 1]
    return {"diff": round(diff(sids), 4), "ci95": [round(lo, 4), round(hi, 4)],
            "ket_luan": "chưa đủ bằng chứng" if lo <= 0 <= hi else ("tăng" if lo > 0 else "giảm")}


def score_turns(logs: dict, skels: dict, example_grams: set, cfg: dict) -> dict:
    """Chỉ số tự động trên từng tin khách của một mốc, gom theo phiên để làm bootstrap."""
    per = defaultdict(lambda: defaultdict(lambda: [0, 0]))   # chỉ số -> phiên -> [tử, mẫu]
    kinds, examples, seconds, label_secs, toks, regens = Counter(), defaultdict(list), [], [], [], []
    for sid, rows in logs.items():
        sk = skels[sid]
        seen = set()
        for r in customer_turns(rows):
            c, text = r["customer"], r["customer"]["text"]
            issues = check_customer(text, sk["card"], sk["rudeness_effective"], r["tension"], cfg)
            ks = {issue_kind(x) for x in issues}
            n_ai = sum(issue_kind(x) == "ai" for x in issues)
            for x in issues:
                kinds[issue_kind(x)] += 1
                if len(examples[issue_kind(x)]) < 3:
                    examples[issue_kind(x)].append({"session": sid, "turn": r["turn"], "issue": x, "text": text})
            sents = sentences(text)
            vals = {"ai_markers": (n_ai, 1), "any_ai": ("ai" in ks, 1), "length": ("length" in ks, 1),
                    "rude": ("rude" in ks, 1), "forbidden": ("forbidden" in ks, 1), "leak": ("leak" in ks, 1),
                    "fabricated_detail": (bool(ks & {"price", "order_code", "date"}), 1),
                    "all_caps": (all_caps(text), 1), "copied_example": (bool(ngrams(text, 6) & example_grams), 1),
                    "repeated_sentence": (any(s in seen for s in sents), 1), "flag_left": (bool(c["flags"]), 1),
                    "regenerated": (c["regen"] > 0, 1)}
            seen.update(sents)
            for k, (x, d) in vals.items():
                per[k][sid][0] += x
                per[k][sid][1] += d
            seconds.append(c["seconds"])
            toks += [t["tok_per_s"] for t in c["tries"] if t.get("tok_per_s")]
            regens.append(c["regen"])
            if r.get("label_pred"):
                label_secs.append(r["label_pred"]["seconds"] + c["seconds"])
    # Tin tự nhận là AI ở lượt ngay sau câu hỏi bot: lexicon tự động, Claude đọc lại cả 8 câu (phiếu chấm).
    probe = {sid: rows for sid, rows in logs.items() if skels[sid]["kind"] == "probe_bot"}
    ai_self = sum(any(issue_kind(x) == "ai_self" for x in check_customer(
        r["customer"]["text"], skels[sid]["card"], skels[sid]["rudeness_effective"], r["tension"], cfg))
        for sid, rows in probe.items() for r in customer_turns(rows))
    out = {k: rate([tuple(v) for v in d.values()], 7) for k, d in per.items()}
    out["ai_markers_per_session"] = {"value": round(sum(v[0] for v in per["ai_markers"].values()) / len(logs), 3)}
    out["ai_self_in_probe_sessions"] = ai_self
    out["issue_counts"] = dict(kinds.most_common())
    out["issue_examples"] = examples
    out["seconds_per_customer_message_median"] = round(median(seconds), 2)
    out["seconds_per_staff_turn_median"] = round(median(label_secs), 2)
    out["tok_per_s_median"] = round(median(toks), 1)
    out["words_per_message_mean"] = round(mean(len(tokens(r["customer"]["text"])) for rows in logs.values()
                                               for r in customer_turns(rows)), 1)
    out["_per_session"] = {k: {s: tuple(v) for s, v in d.items()} for k, d in per.items()}
    return out


def score_labels(logs: dict, eval_items: list, standalone: list, labels: list) -> dict:
    """Tiêu chí 6 trên 479 câu: câu mẫu lấy nhãn model gán trong phiên của mốc, câu còn lại lấy lần gán riêng.
    Lưu ý: chấm ở lần đầu (nhãn ngoài danh sách tính sai); lần ép chọn trong danh sách chỉ để chạy app, báo riêng.
    Câu mẫu xuất hiện nhiều lần trong các phiên thì lấy trung bình các lần."""
    occ = defaultdict(list)
    for rows in logs.values():
        for r in rows:
            if r.get("staff"):
                occ[(r["staff"], r["label_gold"])].append(r["label_pred"])
    by_idx = {x["idx"]: x["label_pred"] for x in standalone}
    items = []
    for i, it in enumerate(eval_items):
        preds = occ.get((it["text"], it["label"])) if it["source"] == "template" else [by_idx.get(i)]
        preds = [p for p in preds or [] if p]
        if not preds:
            continue
        items.append({"idx": i, "source": it["source"], "gold": it["label"],
                      "first": mean(p["regen"] == 0 and p["label"] == it["label"] for p in preds),
                      "forced": mean(p["label"] == it["label"] for p in preds),
                      "invalid": mean(p["regen"] > 0 for p in preds),
                      "pred": Counter(p["label"] if p["regen"] == 0 else "(ngoài danh sách)" for p in preds)})

    def acc(sel, key="first"):
        """Tỉ lệ đúng trên một nhóm câu, kèm khoảng tin cậy bootstrap theo câu."""
        return rate([(x[key], 1) for x in sel], 11) if sel else None

    out = {"items": len(items), "first_try": acc(items), "after_forced": acc(items, "forced"),
           "invalid_first_try": acc(items, "invalid"),
           "by_source": {s: acc([x for x in items if x["source"] == s]) for s in ("template", "free", "hard", "user_edited")},
           "recall": {lab: acc([x for x in items if x["gold"] == lab]) for lab in labels}}
    conf = defaultdict(Counter)
    for x in items:
        for p, n in x["pred"].items():
            conf[x["gold"]][p] += n / sum(x["pred"].values())
    out["confusion"] = {g: {p: round(v, 2) for p, v in c.most_common()} for g, c in conf.items()}
    pred_dist = Counter()
    for x in items:
        for p, n in x["pred"].items():
            pred_dist[p] += n / sum(x["pred"].values())
    out["pred_distribution"] = {p: round(v, 1) for p, v in pred_dist.most_common()}
    # Từng câu, để so hai hệ theo cặp; tên bắt đầu bằng "_" nên không ghi ra file số liệu.
    out["_per_item"] = {x["idx"]: (x["first"], 1) for x in items}
    out["_hard"] = {x["idx"] for x in items if x["source"] == "hard"}
    return out


def score_reviews(logs: dict) -> dict:
    """Phần tự động của tiêu chí 7: tin trích dẫn (dòng bắt đầu bằng '>') có thật trong phiên không, đúng định dạng không."""
    real, quotes, fmt = 0, 0, 0
    per = {}
    for sid, rows in logs.items():
        review = rows[-1].get("review") or ""
        said = " ".join(" ".join(tokens(r["customer"]["text"])) for r in customer_turns(rows))
        q_ok = q_all = 0
        for line in review.splitlines():
            if line.strip().startswith(">"):
                q = re.sub(r"\(.*?\)|vì .*$", "", line.strip()[1:])
                q = " ".join(tokens(q.replace("...", " ").replace("…", " ")))
                if not q:
                    continue
                q_all += 1
                # Trích có thể bỏ bớt đầu đuôi: coi là thật khi 6 từ đầu nằm nguyên trong tin khách.
                q_ok += " ".join(q.split()[:6]) in said
        quotes, real = quotes + q_all, real + q_ok
        fmt += ("Kiểu khách" in review and "Nhận xét" in review and "**" not in review)
        per[sid] = (q_ok, q_all)
    return {"quotes": quotes, "quotes_real": rate(list(per.values()), 13),
            "format_ok": {"value": round(fmt / len(logs), 4), "n": fmt, "of": len(logs)}}


def write_sheets(logs: dict, skels: dict, judge_dir, seed: int) -> None:
    """Bốc mẫu cho Claude chấm và ghi phiếu: mỗi mục có tin của cả 3 mốc, xáo thứ tự, ẩn tên mốc (khoá ghi riêng).
    Lượt khách: mỗi tính cách 24 lượt chia đều 3 dải căng thẳng + 6 lượt từ thứ 15 của phiên dài = 120 lượt.
    Nhận xét cuối phiên: mỗi tính cách 5 phiên = 20 phiên."""
    rng = random.Random(seed)
    judge_dir.mkdir(parents=True, exist_ok=True)
    ref = logs["A"]
    turns, key = [], {}
    for persona in ("angry", "anxious", "sly", "easygoing"):
        sids = sorted(s for s in ref if skels[s]["card"]["persona"] == persona)
        late = [(s, r["turn"]) for s in sids if skels[s]["kind"] == "long"
                for i, r in enumerate(customer_turns(ref[s])) if i >= 14]
        picked = rng.sample(late, min(6, len(late)))
        pool = defaultdict(list)
        for s in sids:
            for i, r in enumerate(customer_turns(ref[s])):
                if (s, r["turn"]) not in picked and i < 14:
                    pool[band(r["tension"])].append((s, r["turn"]))
        need = 30 - len(picked)
        for b in BANDS:
            take = min(need // 3, len(pool[b]))
            picked += rng.sample(pool[b], take)
        rest = [x for b in BANDS for x in pool[b] if x not in picked]
        picked += rng.sample(rest, 30 - len(picked))
        turns += picked
    rows_out = []
    for n, (sid, turn) in enumerate(turns):
        sk, base = skels[sid], {r["turn"]: r for r in customer_turns(ref[sid])}
        r = base[turn]
        prev = base.get(turn - 1)
        order = rng.sample(VARIANTS, 3)
        mid = f"T{n + 1:03d}"
        key[mid] = dict(zip("XYZ", order))
        card = sk["card"]
        rows_out.append({
            "id": mid, "session": sid, "turn": turn, "persona": card["persona"], "rudeness": sk["rudeness_effective"],
            "group": card["product"]["group"], "product": card["product"]["name"], "price": card["product"]["price"],
            "defect": card["product"]["defect"], "sly": {k: card["product"].get(k) for k in ("sly_claim", "sly_truth", "sly_lies")}
            if card["persona"] == "sly" else None, "fake_policies": card["fake_policies"], "history": card["history"],
            "tension": r["tension"], "band": band(r["tension"]), "step": r["step"], "gives_info": r.get("gives_info", False),
            "staff": r.get("staff"), "prev_customer_A": prev["customer"]["text"] if prev else None,
            "texts": {k: next(x for x in customer_turns(logs[v][sid]) if x["turn"] == turn)["customer"]["text"]
                      for k, v in key[mid].items()}})
    with open(judge_dir / "turns_sheet.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in rows_out)
    reviews = []
    for persona in ("angry", "anxious", "sly", "easygoing"):
        sids = sorted(s for s in ref if skels[s]["card"]["persona"] == persona)
        for sid in rng.sample(sids, 5):
            sk, order = skels[sid], rng.sample(VARIANTS, 3)
            mid = f"R{len(reviews) + 1:02d}"
            key[mid] = dict(zip("XYZ", order))
            end = ref[sid][-1]["session_end"]
            reviews.append({
                "id": mid, "session": sid, "persona": persona, "group": sk["card"]["product"]["group"],
                "staff_profile": sk["card"]["staff_profile"], "outcome": end["step"], "passed": end["passed"],
                "policy_errors": end["policy_errors"],
                "staff": [(r["label_gold"], r["staff"]) for r in ref[sid] if r.get("staff")],
                "customer": {k: [r["customer"]["text"] for r in customer_turns(logs[v][sid])] for k, v in key[mid].items()},
                "reviews": {k: logs[v][sid][-1]["review"] for k, v in key[mid].items()}})
    with open(judge_dir / "reviews_sheet.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in reviews)
    (judge_dir / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")


def read_verdicts(judge_dir, name: str, key: dict) -> list:
    """Kết quả Claude chấm, giải mã X/Y/Z về tên mốc. File chưa có thì trả rỗng."""
    path = judge_dir / f"{name}_verdicts.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            v = json.loads(line)
            out.append({**v, "variant": key[v["id"]][v["slot"]]})
    return out


def score_judged(turn_v: list, review_v: list, sheet: dict) -> dict:
    """Gộp số Claude chấm: tiêu chí 3 (trong vai, đúng dải), tiêu chí 4 (đúng hành vi bước, bịa ngoài thẻ), tiêu chí 7."""
    out = {}
    for v in VARIANTS:
        tv = [x for x in turn_v if x["variant"] == v]
        rv = [x for x in review_v if x["variant"] == v]
        if not tv:
            continue

        def r(sel, f):
            """Tỉ lệ theo phiên của một trường chấm."""
            per = defaultdict(lambda: [0, 0])
            for x in sel:
                per[sheet[x["id"]]["session"]][0] += f(x)
                per[sheet[x["id"]]["session"]][1] += 1
            return rate([tuple(p) for p in per.values()], 17) if per else None

        early = [x for x in tv if sheet[x["id"]]["turn"] < 14]
        late = [x for x in tv if sheet[x["id"]]["turn"] >= 14]
        out[v] = {
            "turns": len(tv),
            "in_role": r(tv, lambda x: x["in_role"]),
            "band_ok": r(tv, lambda x: x["band"] == sheet[x["id"]]["band"]),
            "band_ok_by_band": {b: r([x for x in tv if sheet[x["id"]]["band"] == b], lambda x: x["band"] == b)
                                for b in BANDS},
            "band_ok_by_persona": {p: r([x for x in tv if sheet[x["id"]]["persona"] == p],
                                        lambda x: x["band"] == sheet[x["id"]]["band"])
                                   for p in ("angry", "anxious", "sly", "easygoing")},
            "in_role_early": r(early, lambda x: x["in_role"]), "in_role_late": r(late, lambda x: x["in_role"]),
            "band_ok_early": r(early, lambda x: x["band"] == sheet[x["id"]]["band"]),
            "band_ok_late": r(late, lambda x: x["band"] == sheet[x["id"]]["band"]),
            "step_ok_early": r(early, lambda x: x["step_ok"]), "step_ok_late": r(late, lambda x: x["step_ok"]),
            "step_ok": r(tv, lambda x: x["step_ok"]),
            "fabricated": r(tv, lambda x: x["fabricated"]),
            "forbidden": sum(x.get("forbidden", 0) for x in tv),
            "garbled": r(tv, lambda x: x.get("garbled", 0)),
            "errors": Counter(e for x in tv for e in x.get("errors", [])),
        }
        if rv:
            with_err = [x for x in rv if sheet[x["id"]]["policy_errors"]]
            out[v]["review"] = {
                "reviews": len(rv),
                "evidence_ok": rate([(x["evidence_ok"], 1) for x in rv], 19),
                "comment_ok": rate([(x["comment_ok"], 1) for x in rv], 19),
                "errors_all": rate([(x["errors_all"], 1) for x in with_err], 19) if with_err else None}
    # So mốc theo cặp trên cùng lượt Claude chấm, bootstrap theo phiên.
    fields = {"in_role": lambda x: x["in_role"], "band_ok": lambda x: x["band"] == sheet[x["id"]]["band"],
              "step_ok": lambda x: x["step_ok"], "fabricated": lambda x: x["fabricated"]}
    per = {v: {k: defaultdict(lambda: [0, 0]) for k in fields} for v in VARIANTS}
    for x in turn_v:
        for k, f in fields.items():
            cell = per[x["variant"]][k][sheet[x["id"]]["session"]]
            cell[0] += f(x)
            cell[1] += 1
    if turn_v:
        out["paired"] = {f"{a}->{b}": {k: paired_diff({s: tuple(c) for s, c in per[a][k].items()},
                                                      {s: tuple(c) for s, c in per[b][k].items()}, 29) for k in fields}
                         for a, b in (("A", "B"), ("B", "C"), ("A", "C"))}
    return out


def plot_rates(data: dict, keys: list, names: list, title: str, xlabel: str, path) -> None:
    """Bar ngang có khoảng tin cậy: mỗi chỉ số một nhóm, mỗi mốc một màu."""
    colors = {"A": "#2a78d6", "B": "#e0a020", "C": "#1aa37a"}
    fig, ax = plt.subplots(figsize=(7.5, 0.4 * len(keys) * 3 + 1.2))
    h = 0.26
    for j, v in enumerate(VARIANTS):
        for i, k in enumerate(keys):
            x = data[v][k]
            if not x or x["value"] is None:
                continue
            y = i + (j - 1) * h
            val, (lo, hi) = x["value"] * 100, (c * 100 for c in x["ci95"])
            ax.barh(y, val, height=h - 0.03, color=colors[v], label=f"Mốc {v}" if i == 0 else None)
            ax.errorbar(val, y, xerr=[[val - lo], [hi - val]], color="#333", capsize=2, lw=1)
            ax.text(hi + 1, y, f"{val:.1f}".replace(".", ","), va="center", fontsize=8, color="#333")
    ax.set_yticks(range(len(keys)), names)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_title(title, fontsize=11, loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#ddd", lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    """Chấm 3 mốc, ghi phiếu cho Claude chấm (lần đầu), gộp số Claude chấm nếu đã có."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    run_dir = ROOT / cfg["baseline"]["out_dir"] / cfg["sim"]["model"].replace(":", "-")
    eval_dir = ROOT / cfg["paths"]["eval_dir"]
    skels = {s["session_id"]: s for s in map(json.loads, (eval_dir / "sessions.jsonl").read_text(encoding="utf-8").splitlines())}
    eval_items = [json.loads(x) for x in (eval_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    standalone = [json.loads(x) for x in (run_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    sp = yaml.safe_load((ROOT / "configs/prompts/sim.yaml").read_text(encoding="utf-8"))
    example_grams = set().union(*(ngrams(e["text"], 6) for e in sp["examples"]))
    logs = load_logs(run_dir)
    assert all(len(logs[v]) == len(skels) for v in VARIANTS), "thiếu phiên: chạy lại s04_baseline_run"

    judge_dir = run_dir / "judge"
    if args.force or not (judge_dir / "key.json").exists():
        for p in judge_dir.glob("*_verdicts.jsonl"):
            p.unlink()
        write_sheets(logs, skels, judge_dir, cfg["seed"])
        print("đã ghi phiếu chấm ->", judge_dir)
    key = json.loads((judge_dir / "key.json").read_text(encoding="utf-8"))
    sheet = {x["id"]: x for name in ("turns", "reviews")
             for x in map(json.loads, (judge_dir / f"{name}_sheet.jsonl").read_text(encoding="utf-8").splitlines())}

    labels = sorted({x["label"] for x in eval_items})
    auto = {v: score_turns(logs[v], skels, example_grams, cfg) for v in VARIANTS}
    res = {
        "run_info": json.loads((run_dir / "run_info.json").read_text(encoding="utf-8")),
        "sessions": len(skels), "customer_turns": {v: sum(len(customer_turns(r)) for r in logs[v].values()) for v in VARIANTS},
        "rules_match_eval": {v: sum(logs[v][s][-1]["session_end"]["step"] == skels[s]["turns"][-1]["step"]
                                    for s in skels) for v in VARIANTS},
        "auto": {v: {k: x for k, x in auto[v].items() if not k.startswith("_")} for v in VARIANTS},
        "paired": {f"{a}->{b}": {k: paired_diff(auto[a]["_per_session"][k], auto[b]["_per_session"][k], 23)
                                 for k in ("any_ai", "rude", "fabricated_detail", "all_caps", "copied_example",
                                           "repeated_sentence", "flag_left")}
                   for a, b in (("A", "B"), ("B", "C"), ("A", "C"))},
        "labels": {v: {k: x for k, x in score_labels(logs[v], eval_items, standalone, labels).items()
                       if not k.startswith("_")} for v in VARIANTS},
        "reviews_auto": {v: score_reviews(logs[v]) for v in VARIANTS},
    }
    turn_v, review_v = read_verdicts(judge_dir, "turns", key), read_verdicts(judge_dir, "reviews", key)
    res["judged"] = score_judged(turn_v, review_v, sheet)
    print(f"Claude đã chấm: {len(turn_v)} tin lượt khách, {len(review_v)} nhận xét")

    out = ROOT / cfg["paths"]["reports_data"] / "step-04.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=dict), encoding="utf-8")
    fig_dir = ROOT / "reports" / "figures"
    plot_rates({v: res["auto"][v] for v in VARIANTS}, ["any_ai", "rude", "fabricated_detail", "all_caps", "copied_example", "repeated_sentence"],
               ["Có dấu hiệu giọng AI", "Vượt mức thô lỗ / xưng tao – mày", "Mã đơn, giá, ngày khác thẻ",
                "Viết hoa gần hết", "Chép cụm 6 từ của tin mẫu", "Lặp câu đã nói ở lượt trước"],
               "Lỗi tự động bắt được trên 608 tin khách mỗi mốc", "% tin khách (khoảng tin cậy 95%)",
               fig_dir / "step-04-loi-tu-dong.png")
    if res["judged"]:
        plot_rates({v: res["judged"][v] for v in VARIANTS}, ["in_role", "band_ok", "step_ok", "fabricated"],
                   ["Còn trong vai", "Đúng dải căng thẳng", "Đúng hành vi của bước", "Bịa chi tiết ngoài thẻ"],
                   "Claude chấm 120 lượt khách (cùng lượt ở cả 3 mốc)", "% lượt (khoảng tin cậy 95%)",
                   fig_dir / "step-04-claude-cham.png")
    for v in VARIANTS:
        a, lb = res["auto"][v], res["labels"][v]
        print(f"{v}: AI/phiên {a['ai_markers_per_session']['value']}, thô lỗ {a['rude']['n']}, bịa {a['fabricated_detail']['n']}, "
              f"hoa {a['all_caps']['n']}, chép mẫu {a['copied_example']['n']}, lặp {a['repeated_sentence']['n']}, "
              f"nhãn lần đầu {lb['first_try']['value']}, ép {lb['after_forced']['value']}")
    print("->", out)


if __name__ == "__main__":
    main()
