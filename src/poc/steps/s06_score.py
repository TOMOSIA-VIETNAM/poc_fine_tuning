"""Bước 6, phần chấm: so các bản fine-tune với mốc C (bước 4) trên cùng bộ đo, theo cách chấm của bước 4.

- Tự động (hàm của s04_baseline_score): dấu hiệu giọng AI, vượt mức thô lỗ, mã đơn/giá/ngày khác thẻ, viết hoa, lặp câu,
  gán nhãn câu nhân viên, trích dẫn trong nhận xét cuối phiên; thêm quét mã đơn của dữ liệu train lọt ra đầu ra.
- Claude chấm: cùng 120 lượt khách bước 4 đã bốc. Mỗi lượt có tin của mốc C và các bản fine-tune, xáo thứ tự, ẩn tên;
  mốc C chấm lại cùng lượt để so trong cùng một lần chấm. Lần đầu script ghi phiếu vào <out_dir>/judge/; Claude điền
  turns_verdicts.jsonl (định dạng như bước 4); chạy lại script để gộp số.
- Loss train/val theo step của từng bản.
- Gán nhãn: có thư mục labels_fix (s06_label_run, gán lại sau khi sửa tiền tố "nhãn:") thì chấm thêm bản đó
  vào "labels_fix", so các hệ theo cặp trên từng câu ("labels_fix_paired"); số "labels" cũ giữ lại làm bằng chứng lỗi.
  Bản chạy sau khi đã sửa tiền tố (vòng 2) không có labels_fix: "labels_fix" lấy luôn số "labels" của bản đó.
- Nhiều vòng: finetune.score.tag nối vào tên file số liệu, hình và thư mục phiếu để không ghi đè vòng trước;
  finetune.score.judge_systems là các hệ chấm chung phiếu. Tên hệ: instruct, base (vòng 1), base-v2 (vòng 2), instruct-v2 (vòng 3), base-v4 (vòng 4).

Input:  <finetune.out_dir>/<run_id>/{metrics.json, eval/FT/*.jsonl, eval/labels.jsonl}; <baseline.out_dir>/<model>/C,
        labels.jsonl, judge/turns_sheet.jsonl; <eval_dir>/sessions.jsonl, labels.jsonl; <sft_dir>/train.jsonl.
Output: reports/data/step-06<tag>.json, reports/figures/step-06<tag>-*.png,
        <finetune.out_dir>/judge<tag>/{turns_sheet.jsonl, key.json}.
Chạy:   uv run python -m poc.steps.s06_score [--force]   (--force: xáo lại phiếu chấm, xoá kết quả chấm cũ)
"""
import argparse
import json
import random
import re
from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import yaml

from poc.common.config import ROOT, load_config
from poc.sim.checker import VN_MARKS
from poc.steps.s04_baseline_score import (BANDS, customer_turns, ngrams, paired_diff, rate, score_labels,
                                          score_reviews, score_turns)

ORDER_CODE = re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{10,}\b|\bDH\d{6,}\b")
SLOTS = "XYZW"
# Mỗi hệ một màu cố định ở mọi hình, để đọc các vòng cạnh nhau không nhầm.
COLORS = {"C": "#9aa0a6", "instruct": "#2a78d6", "base": "#e0a020", "base-v2": "#1a9e77", "instruct-v2": "#7b4fc9", "base-v4": "#c2185b"}


def public(d: dict) -> dict:
    """Bỏ các khoá bắt đầu bằng "_" (dữ liệu trung gian) trước khi ghi ra file số liệu."""
    return {k: v for k, v in d.items() if not k.startswith("_")}


def load_system(path) -> dict:
    """Log phiên của một hệ: {session_id: [dòng]}."""
    return {p.stem: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
            for p in sorted(path.glob("*.jsonl"))}


def fixed_labels(logs: dict, fix_dir) -> tuple[dict, list] | None:
    """Log với nhãn thay bằng lần gán lại sau khi sửa tiền tố "nhãn:", cùng các câu ngoài phiên; None nếu chưa có.
    Lưu ý: chỉ thay label_pred, tin khách giữ nguyên vì luật dùng nhãn đúng nên tin khách không phụ thuộc nhãn đoán."""
    sp, lp = fix_dir / "sessions.jsonl", fix_dir / "labels.jsonl"
    if not (sp.exists() and lp.exists()):
        return None
    fix = {(r["session_id"], r["turn"]): r["label_pred"] for r in map(json.loads, sp.read_text(encoding="utf-8").splitlines())}
    if len({k[0] for k in fix}) < len(logs):
        return None
    patched = {sid: [{**r, "label_pred": fix[(sid, r["turn"])]} if r.get("staff") else r for r in rows]
               for sid, rows in logs.items()}
    return patched, [json.loads(x) for x in lp.read_text(encoding="utf-8").splitlines()]


def train_codes(path) -> set:
    """Mã đơn xuất hiện trong dữ liệu train (thẻ khách và tin khách), để quét đầu ra có nhả lại không."""
    return set(ORDER_CODE.findall(path.read_text(encoding="utf-8")))


def train_no_diacritics(path) -> dict:
    """Số tin khách gõ không dấu trong mẫu hội thoại train (phần sau </think>, dài hơn 15 ký tự)."""
    n = total = 0
    for row in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
        if row["meta"]["task"] != "turn":
            continue
        for m in row["messages"]:
            if m["role"] == "assistant":
                t = m["content"].split("</think>")[-1].strip()
                total += 1
                n += len(t) > 15 and not VN_MARKS.search(t)
    return {"khong_dau": n, "of": total}


def train_label_counts(path) -> dict:
    """Số lượt khách trong mẫu hội thoại train theo nhãn câu nhân viên ở phần ẩn, để đối chiếu nhãn nào gán kém."""
    c = Counter()
    for row in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
        if row["meta"]["task"] == "turn":
            c.update(m.group(1) for x in row["messages"] if x["role"] == "assistant"
                     and (m := re.search(r"nhãn: ([a-z_]+)", x["content"])))
    return dict(c.most_common())


def leaked_codes(logs: dict, skels: dict, codes: set) -> list:
    """Tin khách chứa mã đơn của dữ liệu train mà không phải mã trên thẻ của phiên đang đo."""
    out = []
    for sid, rows in logs.items():
        own = skels[sid]["card"]["order_code"]
        for r in customer_turns(rows):
            hit = [c for c in ORDER_CODE.findall(r["customer"]["text"]) if c in codes and c != own]
            if hit:
                out.append({"session": sid, "turn": r["turn"], "codes": hit})
    return out


def write_sheet(systems: dict, skels: dict, base_sheet: list, judge_dir, seed: int) -> None:
    """Phiếu chấm: cùng 120 lượt bước 4, mỗi lượt có tin của mọi hệ (xáo, ẩn tên) và tin liền trước của từng hệ."""
    rng = random.Random(seed)
    judge_dir.mkdir(parents=True, exist_ok=True)
    names = list(systems)
    rows, key = [], {}
    for x in base_sheet:
        sid, turn = x["session"], x["turn"]
        order = rng.sample(names, len(names))
        key[x["id"]] = dict(zip(SLOTS, order))
        texts, prev = {}, {}
        for slot, name in key[x["id"]].items():
            by_turn = {r["turn"]: r for r in customer_turns(systems[name][sid])}
            texts[slot] = by_turn[turn]["customer"]["text"]
            prev[slot] = by_turn[turn - 1]["customer"]["text"] if turn - 1 in by_turn else None
        rows.append({k: v for k, v in x.items() if k not in ("texts", "prev_customer_A")} | {"texts": texts, "prev": prev})
    with open(judge_dir / "turns_sheet.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (judge_dir / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")


def score_judged(verdicts: list, sheet: dict, names: list, pairs: list) -> dict:
    """Gộp số Claude chấm theo hệ: trong vai, đúng dải căng thẳng, đúng hành vi bước, bịa ngoài thẻ; so theo cặp."""
    fields = {"in_role": lambda x: x["in_role"], "band_ok": lambda x: x["band"] == sheet[x["id"]]["band"],
              "step_ok": lambda x: x["step_ok"], "fabricated": lambda x: x["fabricated"],
              "garbled": lambda x: x.get("garbled", 0)}
    per = {n: {k: defaultdict(lambda: [0, 0]) for k in fields} for n in names}
    late = {n: {k: defaultdict(lambda: [0, 0]) for k in ("in_role", "band_ok")} for n in names}
    errors = {n: Counter() for n in names}
    for x in verdicts:
        sid = sheet[x["id"]]["session"]
        for k, f in fields.items():
            per[x["system"]][k][sid][0] += f(x)
            per[x["system"]][k][sid][1] += 1
            if k in late[x["system"]] and sheet[x["id"]]["turn"] >= 14:
                late[x["system"]][k][sid][0] += f(x)
                late[x["system"]][k][sid][1] += 1
        errors[x["system"]].update(x.get("errors", []))
    out = {}
    for n in names:
        if not per[n]["in_role"]:
            continue
        out[n] = {k: rate([tuple(v) for v in d.values()], 17) for k, d in per[n].items()}
        out[n] |= {f"{k}_late": rate([tuple(v) for v in d.values()], 17) for k, d in late[n].items()}
        out[n]["band_ok_by_band"] = {}
        for b in BANDS:
            sel = defaultdict(lambda: [0, 0])
            for x in verdicts:
                if x["system"] == n and sheet[x["id"]]["band"] == b:
                    sel[sheet[x["id"]]["session"]][0] += x["band"] == b
                    sel[sheet[x["id"]]["session"]][1] += 1
            out[n]["band_ok_by_band"][b] = rate([tuple(v) for v in sel.values()], 17)
        out[n]["errors"] = dict(errors[n].most_common())
        # Tin gõ không dấu (kiểu cô chú lớn tuổi trong dữ liệu train) hỏng chữ nhiều hơn hẳn: tách riêng để thấy.
        split = {"khong_dau": [0, 0], "co_dau": [0, 0]}
        for x in verdicts:
            if x["system"] == n:
                t = sheet[x["id"]]["texts"][x["slot"]]
                c = split["khong_dau" if len(t) > 15 and not VN_MARKS.search(t) else "co_dau"]
                c[0] += x.get("garbled", 0)
                c[1] += 1
        out[n]["garbled_by_diacritics"] = {k: {"garbled": a, "of": b} for k, (a, b) in split.items()}
    if out:
        out["paired"] = {f"{a}->{b}": {k: paired_diff({s: tuple(c) for s, c in per[a][k].items()},
                                                      {s: tuple(c) for s, c in per[b][k].items()}, 29) for k in fields}
                         for a, b in pairs}
    return out


def system_name(run_id: str) -> str:
    """Tên ngắn của một lần chạy: qwen35-4b-base-all → base, qwen35-4b-base-v2 → base-v2."""
    kind, suffix = re.search(r"-(instruct|base)-([a-z0-9]+)$", run_id).groups()
    return kind if suffix == "all" else f"{kind}-{suffix}"


def system_pairs(names: list) -> list:
    """Các cặp so: mốc C với từng bản fine-tune, instruct với base, vòng 1 với vòng 2; chỉ giữ cặp có đủ hai hệ."""
    cand = [("C", n) for n in names if n != "C"] + [("instruct", "base"), ("base", "base-v2"), ("instruct", "base-v2"),
                                                    ("base-v2", "instruct-v2"), ("instruct", "instruct-v2"),
                                                    ("base-v2", "base-v4")]
    return [(a, b) for a, b in cand if a in names and b in names]


def plot_loss(runs: dict, path) -> None:
    """Loss train (mảnh) và val (đậm, có điểm) theo step của từng bản; đánh dấu checkpoint được giữ."""
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for i, (name, m) in enumerate(runs.items()):
        col = COLORS[name]
        tr, va = m["loss"]["train"], m["loss"]["val"]
        ax.plot([x["step"] for x in tr], [x["loss"] for x in tr], color=col, lw=0.8, alpha=0.45)
        ax.plot([x["step"] for x in va], [x["loss"] for x in va], color=col, lw=2, marker="o", ms=4,
                label=f"{name}: val")
        best = int(m["best_checkpoint"].split("-")[1])
        bv = next(x["loss"] for x in va if x["step"] == best)
        ax.annotate(f"giữ step {best}\nval {bv:.3f}".replace(".", ","), (best, bv), textcoords="offset points",
                    xytext=(-60, 18 if i == 0 else -34), fontsize=8, color="#333",
                    arrowprops={"arrowstyle": "-", "color": "#999", "lw": 0.6})
    ax.set_xlabel("Step (mỗi step 8 mẫu)")
    ax.set_ylabel("Loss (cross-entropy trên phần khách)")
    ax.set_title("Loss train (đường mảnh) và val (đường đậm) theo step", fontsize=11, loc="left")
    # Mỗi bản một vạch hết epoch 1: các vòng có số mẫu train khác nhau.
    for name, m in runs.items():
        epoch = m["steps_per_epoch"]
        ax.axvline(epoch, color=COLORS[name], lw=0.8, ls="--", alpha=0.6)
        ax.text(epoch + 0.5, ax.get_ylim()[1] * 0.97, f"hết epoch 1\n{name}", fontsize=8, color="#777", va="top")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_compare(data: dict, keys: list, labels: list, names: list, title: str, xlabel: str, path) -> None:
    """Bar ngang có khoảng tin cậy: mỗi chỉ số một nhóm, mỗi hệ một màu."""
    colors = COLORS
    fig, ax = plt.subplots(figsize=(7.5, 0.4 * len(keys) * len(names) + 1.3))
    h = 0.8 / len(names)
    for j, n in enumerate(names):
        for i, k in enumerate(keys):
            x = data[n].get(k)
            if not x or x["value"] is None:
                continue
            y = i + (j - (len(names) - 1) / 2) * h
            val, (lo, hi) = x["value"] * 100, (c * 100 for c in x["ci95"])
            ax.barh(y, val, height=h - 0.03, color=colors[n], label=n if i == 0 else None)
            ax.errorbar(val, y, xerr=[[val - lo], [hi - val]], color="#333", capsize=2, lw=1)
            ax.text(hi + 1, y, f"{val:.1f}".replace(".", ","), va="center", fontsize=8, color="#333")
    ax.set_yticks(range(len(keys)), labels)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_title(title, fontsize=11, loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#ddd", lw=0.6)
    ax.set_axisbelow(True)
    # Chú thích đặt trong lề dưới của cả hình để không đè nhãn trục khi hình thấp.
    fig.legend(*ax.get_legend_handles_labels(), frameon=False, fontsize=8, loc="lower center", ncol=len(names))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    """Chấm tự động mốc C và các bản fine-tune, ghi phiếu cho Claude chấm (lần đầu), gộp số Claude chấm nếu đã có."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    ft_dir = ROOT / cfg["finetune"]["out_dir"]
    base_dir = ROOT / cfg["baseline"]["out_dir"] / cfg["sim"]["model"].replace(":", "-")
    eval_dir = ROOT / cfg["paths"]["eval_dir"]
    skels = {s["session_id"]: s for s in map(json.loads, (eval_dir / "sessions.jsonl").read_text(encoding="utf-8").splitlines())}
    eval_items = [json.loads(x) for x in (eval_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    sp = yaml.safe_load((ROOT / "configs/prompts/sim.yaml").read_text(encoding="utf-8"))
    example_grams = set().union(*(ngrams(e["text"], 6) for e in sp["examples"]))

    sc = cfg["finetune"]["score"]
    tag = sc["tag"]
    # Hệ được so: mốc C bước 4 và mọi bản fine-tune đã đo xong.
    runs = {d.name: d for d in sorted(ft_dir.iterdir()) if (d / "eval" / "FT").is_dir() and not d.name.endswith("-thu")}
    short = {rid: system_name(rid) for rid in runs}
    systems = {"C": load_system(base_dir / "C")} | {short[r]: load_system(d / "eval" / "FT") for r, d in runs.items()}
    standalone = {"C": base_dir / "labels.jsonl"} | {short[r]: d / "eval" / "labels.jsonl" for r, d in runs.items()}
    names = list(systems)
    assert all(len(systems[n]) == len(skels) for n in names), "thiếu phiên: chạy lại s06_eval_run"
    fix_dirs = {"C": base_dir / "labels_fix"} | {short[r]: d / "eval" / "labels_fix" for r, d in runs.items()}

    labels = sorted({x["label"] for x in eval_items})
    codes = train_codes(ROOT / cfg["paths"]["sft_dir"] / "train.jsonl")
    auto = {n: score_turns(systems[n], skels, example_grams, cfg) for n in names}
    metrics = {short[r]: json.loads((d / "metrics.json").read_text(encoding="utf-8")) for r, d in runs.items()}
    res = {
        "runs": {short[r]: {"run_id": r, **{k: v for k, v in metrics[short[r]].items() if k != "loss"},
                            "eval_run_info": json.loads((d / "eval" / "run_info.json").read_text(encoding="utf-8"))}
                 for r, d in runs.items()},
        "loss": {n: m["loss"] for n, m in metrics.items()},
        "customer_turns": {n: sum(len(customer_turns(r)) for r in systems[n].values()) for n in names},
        "rules_match_eval": {n: sum(systems[n][s][-1]["session_end"]["step"] == skels[s]["turns"][-1]["step"]
                                    for s in skels) for n in names},
        "auto": {n: {k: x for k, x in auto[n].items() if not k.startswith("_")} for n in names},
        "paired": {f"{a}->{b}": {k: paired_diff(auto[a]["_per_session"][k], auto[b]["_per_session"][k], 23)
                                 for k in ("any_ai", "rude", "fabricated_detail", "all_caps", "repeated_sentence",
                                           "flag_left", "regenerated")}
                   for a, b in system_pairs(names)},
        "labels": {n: public(score_labels(systems[n], eval_items, [json.loads(x) for x in standalone[n].read_text(
            encoding="utf-8").splitlines()], labels)) for n in names},
        "reviews_auto": {n: score_reviews(systems[n]) for n in names},
        "train_code_leaks": {n: leaked_codes(systems[n], skels, codes) for n in names},
        "train_codes_scanned": len(codes),
        "train_no_diacritics": train_no_diacritics(ROOT / cfg["paths"]["sft_dir"] / "train.jsonl"),
        "train_label_counts": train_label_counts(ROOT / cfg["paths"]["sft_dir"] / "train.jsonl"),
    }
    # Gán lại sau khi sửa tiền tố nhãn (s06_label_run); số "labels" ở trên giữ làm bằng chứng lỗi cũ.
    lfix = {n: score_labels(fx[0], eval_items, fx[1], labels) for n in names
            if (fx := fixed_labels(systems[n], fix_dirs[n]))}
    # Bản chạy sau khi đã sửa tiền tố (không có labels_fix): số gán nhãn ban đầu đã là số đúng.
    lfix |= {n: score_labels(systems[n], eval_items, [json.loads(x) for x in standalone[n].read_text(
        encoding="utf-8").splitlines()], labels) for n in names if n not in lfix and not fix_dirs[n].exists()}
    res["labels_fix"] = {n: public(x) for n, x in lfix.items()}
    pairs = [(a, b) for a, b in system_pairs(names) if a in lfix and b in lfix]
    res["labels_fix_paired"] = {
        f"{a}->{b}": {"all": paired_diff(lfix[a]["_per_item"], lfix[b]["_per_item"], 29),
                      "hard": paired_diff({i: v for i, v in lfix[a]["_per_item"].items() if i in lfix[a]["_hard"]},
                                          {i: v for i, v in lfix[b]["_per_item"].items() if i in lfix[b]["_hard"]}, 29)}
        for a, b in pairs}

    judge_dir = ft_dir / f"judge{tag}"
    jnames = sc["judge_systems"]
    if args.force or not (judge_dir / "key.json").exists():
        for p in judge_dir.glob("*_verdicts.jsonl"):
            p.unlink()
        base_sheet = [json.loads(x) for x in (base_dir / "judge" / "turns_sheet.jsonl").read_text(encoding="utf-8").splitlines()]
        write_sheet({n: systems[n] for n in jnames}, skels, base_sheet, judge_dir, cfg["seed"])
        print("đã ghi phiếu chấm ->", judge_dir)
    key = json.loads((judge_dir / "key.json").read_text(encoding="utf-8"))
    sheet = {x["id"]: x for x in map(json.loads, (judge_dir / "turns_sheet.jsonl").read_text(encoding="utf-8").splitlines())}
    vpath = judge_dir / "turns_verdicts.jsonl"
    verdicts = [{**v, "system": key[v["id"]][v["slot"]]} for v in map(json.loads, vpath.read_text(encoding="utf-8").splitlines())
                if v] if vpath.exists() else []
    res["judged"] = score_judged(verdicts, sheet, jnames, system_pairs(jnames))
    print(f"Claude đã chấm: {len(verdicts)} tin")

    out = ROOT / cfg["paths"]["reports_data"] / f"step-06{tag}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=dict), encoding="utf-8")
    fig_dir = ROOT / "reports" / "figures"
    # Vẽ loss các bản fine-tune trong phiếu chấm, để thấy bản mới cạnh bản đang so.
    plot_loss({n: metrics[n] for n in jnames if n in metrics}, fig_dir / f"step-06{tag}-loss.png")
    if res["judged"]:
        plot_compare(res["judged"], ["in_role", "band_ok", "step_ok", "fabricated", "garbled"],
                     ["Còn trong vai", "Đúng dải căng thẳng", "Đúng hành vi của bước", "Bịa chi tiết ngoài thẻ",
                      "Chữ hỏng, câu vô nghĩa"],
                     jnames, "Claude chấm 120 lượt khách (cùng lượt ở mọi hệ)", "% lượt (khoảng tin cậy 95%)",
                     fig_dir / f"step-06{tag}-claude-cham.png")
    for n in names:
        a, lb = res["auto"][n], res["labels_fix"].get(n, res["labels"][n])
        print(f"{n}: {res['customer_turns'][n]} tin, {a['words_per_message_mean']} từ/tin, AI/phiên "
              f"{a['ai_markers_per_session']['value']}, thô lỗ {a['rude']['n']}, bịa {a['fabricated_detail']['n']}, "
              f"hoa {a['all_caps']['n']}, lặp {a['repeated_sentence']['n']}, sinh lại {a['regenerated']['n']}, "
              f"cờ còn {a['flag_left']['n']} | nhãn lần đầu {lb['first_try']['value']} ngoài ds "
              f"{lb['invalid_first_try']['value']} | lộ mã train {len(res['train_code_leaks'][n])}")
    print("->", out)


if __name__ == "__main__":
    main()
