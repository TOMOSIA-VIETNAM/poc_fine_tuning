"""Bước 5, phần 3: so nhãn mù, dựng dữ liệu SFT cho 3 việc, chia train/val, đếm token, ghi số liệu.

Một phiên cho 2 mẫu:
- mẫu "turn" (việc 1 + 2): system prompt của khung chạy (không tin mẫu, không dòng nhắc vai), nhân viên là user,
  khách là assistant; mỗi lượt khách có phần ẩn "nhãn · căng thẳng · bước" do luật tính. Chuỗi dựng bằng
  prompt.render nên y hệt lúc chạy, kể cả việc giữ phần ẩn của các lượt cũ.
- mẫu "review" (việc 3): prompt nhận xét của khung chạy (engine.review_prompt) → nhận xét agent viết.
Phiên còn câu nhân viên lệch nhãn mù (chưa sửa, chưa được chấp nhận) không xuất.

Vòng 4 bước 6 (người dùng chốt 2026-12-23): chỉ lấy lô có train_v4.sft_batch_tag trong tên.

Input:  <train_dir>/{skeletons,written,labels}/<lô>.*, <train_dir>/label_accept.json (câu lệch đã xem, giữ nhãn khung),
        <eval_dir>/*, <human_eval_v4.dir>/written/*.jsonl (chỉ để kiểm tra không trùng bộ đo).
Output: <sft_dir>/{train,val}.jsonl; <train_dir>/label_mismatch.jsonl (câu lệch cần xem);
        reports/data/step-06-v4-sft.json, reports/figures/step-06-v4-token.png (số liệu bước 5 và vòng 2 giữ ở
        step-05.json, step-06-v2-du-lieu.json).
Chạy:   uv run python -m poc.steps.s05_build_sft [--limit N]   (--limit: số lô đầu tiên, để chạy thử)
"""
import argparse
import json
import random
import re
from collections import Counter, defaultdict
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402

from poc.common.config import ROOT, load_config  # noqa: E402
from poc.sim.checker import check_customer, contains_term, tokens  # noqa: E402
from poc.sim.engine import load_prompts, review_prompt  # noqa: E402
from poc.sim.prompt import build_system, hidden_text, render  # noqa: E402

OPEN_TAIL = "<|im_start|>assistant\n<think>\n"
PHONE = re.compile(r"(?<!\d)0\d{9}(?!\d)|\+84\d{9}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.\w+")


def load_batches(d, tag: str, limit: int | None) -> list[tuple[str, list, dict, dict | None]]:
    """Các lô đã viết có tag trong tên: (tên lô, khung, {session_id: hội thoại}, {session_id: nhãn mù} hoặc None)."""
    out = []
    for skel_path in [x for x in sorted((d / "skeletons").glob("*.json")) if tag in x.stem][:limit]:
        w = d / "written" / f"{skel_path.stem}.jsonl"
        if not w.exists():
            continue
        lab = d / "labels" / f"{skel_path.stem}.jsonl"
        read = lambda p: {x["session_id"]: x for x in map(json.loads, filter(str.strip, p.read_text(encoding="utf-8").splitlines()))}  # noqa: E731
        out.append((skel_path.stem, json.loads(skel_path.read_text(encoding="utf-8")), read(w),
                    read(lab) if lab.exists() else None))
    return out


def turn_sample(skel: dict, conv: dict, cfg: dict, sp: dict) -> dict:
    """Mẫu việc 1 + 2 của một phiên: chuỗi đầy đủ theo chat template và dạng messages."""
    sc = cfg["scenario"]
    system = build_system(skel["card"], skel["xung"], skel["rudeness_effective"], sp, sc, examples=False)
    turns, messages, before, label = [], [{"role": "system", "content": system},
                                          {"role": "user", "content": sp["opening_user"]}], None, None
    for e, t in zip(skel["turns"], conv["turns"]):
        if t["role"] == "staff":
            label = e["label"]
            turns.append({"role": "staff", "text": t["text"].strip()})
            messages.append({"role": "user", "content": t["text"].strip()})
            continue
        hidden = hidden_text(sp, label, before if before is not None else e["tension"], e["tension"], e["step"],
                             bool(e.get("gives_info")))
        raw = "\n".join(m.strip() for m in t["messages"])
        turns.append({"role": "customer", "hidden": hidden, "raw": raw})
        messages.append({"role": "assistant", "content": f"<think>\n{hidden}\n</think>\n\n{raw}"})
        before = e["tension"]
    text = render(system, turns, sp, "")
    assert text.endswith(OPEN_TAIL)
    return {"text": text[: -len(OPEN_TAIL)], "messages": messages}


def review_sample(skel: dict, conv: dict, sp: dict) -> dict:
    """Mẫu việc 3: prompt nhận xét y như khung chạy, đáp án là nhận xét agent viết."""
    turns = [{"role": t["role"], "text": t["text"] if t["role"] == "staff" else "\n".join(t["messages"])}
             for t in conv["turns"]]
    staff = [t["text"] for t in turns if t["role"] == "staff"]
    labels = [e["label"] for e in skel["turns"] if e["role"] == "staff"]
    res = {"step": skel["end"], "agreed": skel["end"] == "B5ok", "policy_ok": not skel["policy_error_turns"],
           "policy_errors": [{"turn": k, "label": labels[k - 1], "staff": staff[k - 1]} for k in skel["policy_error_turns"]]}
    prompt = review_prompt(skel["card"]["persona"], turns, res, sp)
    return {"text": prompt + conv["review"].strip() + "<|im_end|>\n",
            "messages": [{"role": "user", "content": prompt.split("<|im_start|>user\n", 1)[1].split("<|im_end|>")[0]},
                         {"role": "assistant", "content": "<think>\n\n</think>\n\n" + conv["review"].strip()}]}


def compare_labels(batches: list, accepted: dict) -> tuple[dict, list, set]:
    """So nhãn khung với nhãn mù: độ khớp theo nhãn, danh sách câu lệch chưa xử lý, các phiên còn lệch."""
    per, per_writer = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    confusion, mismatches, bad = Counter(), [], set()
    for batch, skels, convs, blind in batches:
        if blind is None:
            continue
        for s in skels:
            frame = [e["label"] for e in s["turns"] if e["role"] == "staff"]
            got = blind[s["session_id"]]["labels"]
            staff = [t["text"] for t in convs[s["session_id"]]["turns"] if t["role"] == "staff"]
            writer = convs[s["session_id"]]["meta"].get("writer", "claude-opus")
            for k, (f, g) in enumerate(zip(frame, got), 1):
                per[f][1] += 1
                per_writer[writer][1] += 1
                if f == g:
                    per[f][0] += 1
                    per_writer[writer][0] += 1
                    continue
                confusion[(f, g)] += 1
                if k not in accepted.get(s["session_id"], []):
                    bad.add(s["session_id"])
                    mismatches.append({"batch": batch, "session_id": s["session_id"], "k": k, "frame": f, "blind": g,
                                       "text": staff[k - 1], "unsure": blind[s["session_id"]].get("unsure", {}).get(str(k))})
            if len(got) != len(frame):
                bad.add(s["session_id"])
    agree = {lab: {"n": n, "of": of, "value": round(n / of, 3)} for lab, (n, of) in sorted(per.items())}
    return {"by_label": agree, "by_writer": {w: {"n": n, "of": of} for w, (n, of) in sorted(per_writer.items())},
            "total": {"n": sum(v[0] for v in per.values()), "of": sum(v[1] for v in per.values())},
            "confusion_top": [{"frame": f, "blind": g, "n": n} for (f, g), n in confusion.most_common(12)]}, mismatches, bad


def overlap_with_eval(cfg: dict, sp: dict, cust: set, staff: set) -> dict:
    """Số tin khách, câu nhân viên trùng nguyên văn với bộ đo, bộ đo giống người vòng 4 hoặc tin mẫu trong prompt."""
    ev = ROOT / cfg["paths"]["eval_dir"]
    human = {m.strip().lower() for x in map(json.loads, (ev / "human_turns.jsonl").read_text(encoding="utf-8").splitlines())
             for m in x["human_messages"]}
    human |= {ln.strip().lower() for e in sp["examples"] for ln in e["text"].splitlines()}
    eval_staff = {x["text"].strip().lower() for x in map(json.loads, (ev / "labels.jsonl").read_text(encoding="utf-8").splitlines())}
    h_cust, h_staff = set(), set()
    for f in sorted((ROOT / cfg["human_eval_v4"]["dir"] / "written").glob("*.jsonl")):
        for conv in map(json.loads, filter(str.strip, f.read_text(encoding="utf-8").splitlines())):
            for t in conv["turns"]:
                if t["role"] == "staff":
                    h_staff.add(t["text"].strip().lower())
                else:
                    h_cust |= {m.strip().lower() for m in t["messages"]}
    # Tin ngắn kiểu "ok", "dạ" trùng là bình thường; chỉ tính tin từ 5 từ để bắt chép lại.
    long_ = lambda s: {x for x in s if len(x.split()) >= 5}  # noqa: E731
    return {"customer_same_as_eval_or_examples": len(cust & human), "staff_same_as_eval": len(staff & eval_staff),
            "customer_same_as_human_eval_v4": len(long_(cust & h_cust)), "staff_same_as_human_eval_v4": len(long_(staff & h_staff))}


def pct(values: list[int], q: float) -> int:
    """Phân vị q (0–1) của một dãy số nguyên."""
    v = sorted(values)
    return v[min(len(v) - 1, int(q * len(v)))]


def plot_tokens(lengths: dict, path) -> None:
    """Histogram số token mỗi mẫu, tách mẫu hội thoại và mẫu nhận xét, có vạch p95 của mẫu hội thoại."""
    ink, ink2, grid, base = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
    fig, ax = plt.subplots(figsize=(7.5, 3.8), dpi=150)
    top = max(max(v) for v in lengths.values())
    bins = range(0, top + 500, 250)
    colors = {"turn": "#257de0", "review": "#e0a325"}
    names = {"turn": "Mẫu hội thoại (gán nhãn + tin khách)", "review": "Mẫu nhận xét cuối phiên"}
    for k, v in lengths.items():
        ax.hist(v, bins=bins, color=colors[k], edgecolor="white", linewidth=1, alpha=0.9, label=names[k])
    p95 = pct(lengths["turn"], 0.95)
    ax.axvline(p95, color=ink, linewidth=1, linestyle="--")
    ax.text(p95, ax.get_ylim()[1] * 0.95, f" p95 mẫu hội thoại: {p95:,}".replace(",", "."), color=ink, fontsize=8, va="top")
    ax.set_xlabel("Số token mỗi mẫu (tokenizer Qwen3.5)", color=ink2, fontsize=9)
    ax.set_ylabel("Số mẫu", color=ink2, fontsize=9)
    ax.set_title("Độ dài mẫu train theo token", loc="left", color=ink, fontsize=10)
    ax.yaxis.grid(True, color=grid, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(base)
    ax.tick_params(colors=ink2, labelsize=8, length=0)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    """So nhãn mù, dựng mẫu SFT, chia tập, ghi số liệu và biểu đồ."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    tr, d = cfg["train"], ROOT / cfg["paths"]["train_dir"]
    batches = load_batches(d, cfg["train_v4"]["sft_batch_tag"], args.limit)
    acc_path = d / "label_accept.json"
    accepted = json.loads(acc_path.read_text(encoding="utf-8")) if acc_path.exists() else {}
    agree, mismatches, bad = compare_labels(batches, accepted)
    (d / "label_mismatch.jsonl").write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in mismatches),
                                            encoding="utf-8")

    tok = Tokenizer.from_pretrained(tr["tokenizer"])
    tok = tok.compile() if hasattr(tok, "compile") else tok
    samples, cust_msgs, staff_msgs, checker_flags, pii = [], [], [], Counter(), 0
    stats = defaultdict(Counter)
    # So hai model viết (Opus, Sonnet thay khi Opus bị bộ lọc chặn) theo từng tính cách: độ dài tin, mật độ chửi thề, câu nhân viên.
    by_writer = defaultdict(lambda: defaultdict(list))
    swear = cfg["rudeness_lexicon"]["level2"] + cfg["rudeness_lexicon"]["level3"]
    for batch, skels, convs, blind in batches:
        for s in skels:
            conv = convs.get(s["session_id"])
            if conv is None or blind is None or s["session_id"] in bad:
                stats["excluded"]["chưa có nhãn mù" if blind is None else "lệch nhãn" if conv else "thiếu phiên"] += 1
                continue
            meta = {"session_id": s["session_id"], "persona": s["card"]["persona"], "kind": s["kind"],
                    "group": s["card"]["product"]["group"], "profile": s["card"]["staff_profile"], "end": s["end"],
                    "source": conv["meta"]["source"], "writer": conv["meta"].get("writer", "claude-opus"), "batch": batch}
            # Lô vòng 2 bước 6 không có nhận xét cuối phiên.
            tasks = [("turn", turn_sample(s, conv, cfg, sp))] + ([("review", review_sample(s, conv, sp))] if conv.get("review") else [])
            for task, smp in tasks:
                smp["meta"] = {**meta, "task": task, "n_tokens": len(tok.encode(smp["text"], add_special_tokens=False).ids)}
                samples.append(smp)
            by_writer[(meta["writer"], meta["persona"])]["sessions"].append(s["session_id"])
            earlier, staff_prev = [], ""
            for e, t in zip(s["turns"], conv["turns"]):
                if t["role"] == "staff":
                    staff_prev = t["text"]
                    staff_msgs.append(t["text"].strip())
                    by_writer[(meta["writer"], meta["persona"])]["staff_words"].append(len(tokens(t["text"])))
                    stats["labels"][e["label"]] += 1
                    continue
                stats["tension"][e["tension"]] += 1
                stats["step"][e["step"]] += 1
                stats["messages_per_turn"][len(t["messages"])] += 1
                for m in t["messages"]:
                    by_writer[(meta["writer"], meta["persona"])]["words"].append(len(tokens(m)))
                    by_writer[(meta["writer"], meta["persona"])]["swear"].append(s["rudeness_effective"] >= 2 and
                                                              any(contains_term(m, w) for w in swear))
                    for f in check_customer(m, s["card"], s["rudeness_effective"], e["tension"], cfg,
                                            staff_prev=staff_prev, earlier=tuple(earlier)):
                        checker_flags[f.split(":")[0].split(" [")[0]] += 1
                    earlier.append(m)
                    cust_msgs.append(m.strip())
            texts = [*earlier, conv.get("review", ""), *(t["text"] for t in conv["turns"] if t["role"] == "staff")]
            pii += sum(bool(PHONE.search(x) or EMAIL.search(x)) for x in texts)

    # Chia theo phiên, giữ tỉ lệ từng tính cách trong val.
    rng = random.Random(tr["seed"])
    sessions = defaultdict(list)
    for smp in samples:
        if smp["meta"]["task"] == "turn":
            sessions[smp["meta"]["persona"]].append(smp["meta"]["session_id"])
    val_ids = set()
    for persona, ids in sorted(sessions.items()):
        ids = sorted(ids)
        rng.shuffle(ids)
        val_ids |= set(ids[: round(len(ids) * tr["val_share"])])
    out_dir = ROOT / cfg["paths"]["sft_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val"):
        rows = [x for x in samples if (x["meta"]["session_id"] in val_ids) == (split == "val")]
        (out_dir / f"{split}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
        stats["split"][split] = len(rows)

    turn_s = [x for x in samples if x["meta"]["task"] == "turn"]
    lengths = {k: [x["meta"]["n_tokens"] for x in samples if x["meta"]["task"] == k] for k in ("turn", "review")}
    words = [len(tokens(m)) for m in cust_msgs]
    res = {
        "batches_written": len(batches), "batches_labeled": sum(b[3] is not None for b in batches),
        "sessions_exported": len(turn_s), "val_sessions": len(val_ids),
        "excluded": dict(stats["excluded"]),
        "sessions_by": {k: dict(Counter(x["meta"][k] for x in turn_s))
                        for k in ("persona", "kind", "group", "profile", "end", "writer")},
        "by_writer": {f"{w}/{p}": {"words_per_message": round(mean(v["words"]), 1),
                          "swear_share_rude2plus": round(sum(v["swear"]) / max(1, len(v["swear"])), 3),
                          "staff_words_mean": round(mean(v["staff_words"]), 1), "sessions": len(v["sessions"])}
                      for (w, p), v in sorted(by_writer.items())},
        "source": dict(Counter(x["meta"]["source"] for x in turn_s)),
        "customer_turns": sum(stats["tension"].values()), "customer_messages": len(cust_msgs),
        "messages_per_turn": dict(sorted(stats["messages_per_turn"].items())),
        "words_per_message": {"mean": round(mean(words), 1) if words else 0, "p95": pct(words, 0.95) if words else 0},
        "staff_lines": len(staff_msgs), "staff_words_mean": round(mean(len(tokens(x)) for x in staff_msgs), 1) if staff_msgs else 0,
        "tension": dict(sorted(stats["tension"].items())), "step": dict(stats["step"]),
        "staff_labels": dict(stats["labels"].most_common()),
        "label_agreement": agree, "label_mismatch_open": len(mismatches),
        "label_accepted": sum(len(v) for v in accepted.values()),
        "checker_flags": dict(checker_flags), "pii_hits": pii,
        "duplicates": {"customer_messages_repeated": len(cust_msgs) - len(set(m.lower() for m in cust_msgs)),
                       "staff_lines_repeated": len(staff_msgs) - len(set(m.lower() for m in staff_msgs))},
        "overlap_eval": overlap_with_eval(cfg, sp, {m.lower() for m in cust_msgs}, {m.lower() for m in staff_msgs}),
        "tokens": {k: {"p50": pct(v, 0.5), "p95": pct(v, 0.95), "max": max(v), "total": sum(v)} for k, v in lengths.items() if v},
    }
    tag = "step-06-v4-sft"
    if turn_s:
        plot_tokens({k: v for k, v in lengths.items() if v}, ROOT / "reports/figures/step-06-v4-token.png")
    path = ROOT / cfg["paths"]["reports_data"] / f"{tag}.json"
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("sessions_exported", "excluded", "label_mismatch_open", "checker_flags",
                                          "tokens", "overlap_eval", "pii_hits")}, ensure_ascii=False))
    print("->", path, "|", out_dir)


if __name__ == "__main__":
    main()
