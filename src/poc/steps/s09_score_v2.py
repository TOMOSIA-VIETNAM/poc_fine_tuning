"""Bước 6.4, chặng 2 (local) — so 0,6B fine-tune với chính nó trước fine-tune, cùng câu hỏi, cùng 5 điều luật, rồi đối chiếu ba ngưỡng đã chốt trước khi train.

Bộ chấm và quy tắc "nêu đúng Điều" dùng nguyên của chặng 1. Bản gốc có thêm hàng "prompt dài" vì nó từ chối tốt hơn prompt ngắn.
Input : data/processed/{answer_questions,answer_train}.jsonl, outputs/answer/predictions/nho_{ngan,dai}__dev.jsonl, outputs/answer_ft/{predictions/nho_ft__dev.jsonl,train/answer.json},
        outputs/predictions/{rag_context,base_rag__dev}.jsonl (4B gốc + kho, mốc tham khảo)
Output: reports/data/step-06.4-ft.json, reports/figures/step-06.4-ft-{co-can-cu,doc-tay,loss}.png, outputs/scores/step-06.4-ft-scores.parquet
        outputs/scores/step-06.4-ft-doc-tay.jsonl (40 câu, hai câu trả lời xáo thứ tự A/B) + step-06.4-ft-key.json (khoá giải mã)
        Nếu đã có reports/data/step-06.4-ft-doc-tay.json (nhãn đã gán) thì giải mã, đếm và gộp vào số liệu.

Chạy: uv run python -m poc.steps.s09_score_v2 [--limit 5]   (--limit = số câu mỗi nhóm)
"""
import argparse
import json
import random
from collections import Counter

import numpy as np
import pandas as pd

from poc.common.config import load_config, path
from poc.common.io import read_jsonl, write_json, write_jsonl
from poc.steps.s06_score_base import LABELS, METRICS, OUTCOMES, REF, SEED, grade, habits, load_questions, outcome, paired, plot_loss, stacked

PASS, DISCLAIMER = load_config()["answer"]["pass"], load_config()["disclaimer"]
FT, BASE = "nho_ft", "nho_ngan"
SYSTEMS = {BASE: ("0,6B gốc, prompt ngắn", "answer/predictions"), "nho_dai": ("0,6B gốc, prompt dài", "answer/predictions"), FT: ("0,6B fine-tune", "answer_ft/predictions")}
COLORS = dict(zip(LABELS, ("#257de0", "#a8cbf4", "#f47230", "#d4d1ca")))


def reading_sheet() -> None:
    """Phiếu đọc giấu tên: cùng 40 câu của chặng 1, hai câu trả lời xáo thứ tự, bỏ câu miễn trừ vì nó làm lộ bản nào là fine-tune."""
    f = path("outputs") / "scores" / "step-06.4-ft-doc-tay.jsonl"
    if f.exists():
        return
    ans = {s: {str(r["id"]): r["answer"] for r in read_jsonl(path("outputs") / SYSTEMS[s][1] / f"{s}__dev.jsonl")} for s in (BASE, FT)}
    rng, rows, key = random.Random(SEED), [], {}
    for r in read_jsonl(path("outputs") / "scores" / "step-06.4-doc-tay.jsonl"):
        i = str(r["id"])
        key[i] = dict(zip("AB", rng.sample([BASE, FT], 2)))
        rows.append({**{k: r[k] for k in ("id", "kind", "question", "reference", "gold", "given")},
                     "answers": {c: ans[s][i].replace(DISCLAIMER, "").strip() for c, s in key[i].items()}})
    rng.shuffle(rows)
    write_jsonl(rows, f)
    write_json(key, f.with_name("step-06.4-ft-key.json"))


def reading_result() -> dict | None:
    """Giải mã nhãn ({id: {A: nhãn, B: nhãn}}), đếm theo bản và loại câu; chưa gán thì trả về None."""
    f = path("report_data") / "step-06.4-ft-doc-tay.json"
    if not f.exists():
        return None
    labels = json.loads(f.read_text())["labels"]
    key = json.loads((path("outputs") / "scores" / "step-06.4-ft-key.json").read_text())
    kind = {str(r["id"]): r["kind"] for r in read_jsonl(path("outputs") / "scores" / "step-06.4-ft-doc-tay.jsonl")}
    assert set(labels) == set(key), "nhãn chưa đủ 40 câu"
    d = pd.DataFrame([{"id": i, "kind": kind[i], "system": key[i][c], "label": v, "ok": v == "dung"} for i, ls in labels.items() for c, v in ls.items()])
    by = {s: g for s, g in d.groupby("system")}
    first = json.loads((path("report_data") / "step-06.4-doc-tay.json").read_text())["labels"]
    again = by[BASE].set_index("id").label.to_dict()
    return {"n": len(labels), "right": {s: int(g.ok.sum()) for s, g in by.items()}, "right_diff": paired(by[BASE], by[FT], "ok", np.random.default_rng(SEED)),
            "by_kind": {s: {k: dict(Counter(x.label)) for k, x in g.groupby("kind")} for s, g in by.items()},
            # Bản gốc được đọc hai lần (chặng 1 không giấu tên) nên biết được nhãn ổn định đến đâu.
            "base_same_label_as_first_read": sum(first[i] == v for i, v in again.items()), "base_right_first_read": sum(v == "dung" for v in first.values())}


def main(limit: int | None) -> None:
    """Chấm các bản, so theo cặp với bản fine-tune, đối chiếu ngưỡng, ghi số liệu, biểu đồ và phiếu đọc."""
    if limit is None:
        reading_sheet()
    questions, context, texts = load_questions(limit)
    test = {i: q for i, q in questions.items() if q["group"] != "chon"}
    dfs = {s: grade(s, test, context, texts, folder) for s, (_, folder) in SYSTEMS.items()}
    assert all(set(d.id) == set(test) for d in dfs.values()), "thiếu câu trả lời"
    old_context = {r["id"]: r["articles"] for r in read_jsonl(path("outputs") / "predictions" / "rag_context.jsonl")}
    ref = grade(REF, {i: q for i, q in test.items() if i in old_context}, old_context, texts)
    rng, res = np.random.default_rng(SEED), {}
    for col, label, group, good in [*METRICS, ("held", "Ba nhóm không nên trả lời nội dung: xử lý đúng", None, "cao")]:
        of = lambda d: d[d.group == group] if group else d[d.group != "trong_kho"]
        pairs = {s: paired(of(dfs[s]), of(dfs[FT]), col, rng) for s in SYSTEMS if s != FT}
        big = paired(of(dfs[FT]), of(ref), col, rng)
        res[col] = {"label": label, "good": good, "n": pairs[BASE]["n"], "rate": {**{s: p["base"] for s, p in pairs.items()}, FT: pairs[BASE]["ft"]}, "ft_ci": pairs[BASE]["ft_ci"],
                    "ft_minus": {s: {k: p[k] for k in ("diff", "diff_ci", "verdict")} for s, p in pairs.items()}, "shared_with_4b": {"n": big["n"], "ft": big["base"], "4b": big["ft"]}}

    inside = {s: d[d.group == "trong_kho"] for s, d in dfs.items()}
    out = {s: d.apply(outcome, axis=1).value_counts().to_dict() for s, d in inside.items()}
    trained = {g for r in read_jsonl(path("processed") / "answer_train.jsonl") for g in r["gold"]}
    new = {i for i in inside[FT].id if not set(test[i]["gold"]) & trained}   # điều đúng chưa từng là căn cứ trong câu train
    rate = lambda d, col: round(float(d[col].astype(float).mean()), 4) if len(d) else None
    m = {"n": dfs[FT].group.value_counts().to_dict(), "found_in_5": int(inside[FT].found.sum()), "metrics": res, "outcomes": out,
         "hit_by_kind": {s: d.groupby("kind").hit.mean().round(4).to_dict() for s, d in inside.items()},
         "hit_diff_by_kind": {k: paired(*(inside[s][inside[s].kind == k] for s in (BASE, FT)), "hit", rng) for k in inside[FT].kind.unique()},
         "hit_when_found": {s: rate(d[d.found.astype(bool)], "hit") for s, d in inside.items()}, "refuse_when_found": {s: rate(d[d.found.astype(bool)], "refuse") for s, d in inside.items()},
         "refuse_when_missing": {s: rate(d[~d.found.astype(bool)], "refuse") for s, d in inside.items()},
         "hit_by_law_in_train": {s: {"co": rate(d[~d.id.isin(new)], "hit"), "chua_co": rate(d[d.id.isin(new)], "hit")} for s, d in inside.items()}, "n_law_not_in_train": len(new),
         "refuse_by_kind": {s: d.groupby("kind").refuse.mean().round(4).to_dict() for s, d in inside.items()},
         "hit_when_answering": {s: {"n": int((~d.refuse.astype(bool)).sum()), "rate": rate(d[~d.refuse.astype(bool)], "hit")} for s, d in inside.items()},
         "habits": {s: habits(d, s, test, SYSTEMS[s][1]) for s, d in dfs.items()}, "modes": {s: {g: x["mode"].value_counts().to_dict() for g, x in d.groupby("group")} for s, d in dfs.items()}}
    if limit is None:
        m["train"], m["reading"] = json.loads((path("outputs") / "answer_ft" / "train" / "answer.json").read_text()), reading_result()
        gain = res["hit"]["ft_minus"][BASE]
        checks = {"hit": {"gain": gain["diff"], "ci": gain["diff_ci"], "need": PASS["min_gain"], "ok": gain["diff"] >= PASS["min_gain"] and gain["diff_ci"][0] > 0},
                  "held": {"value": res["held"]["rate"][FT], "need": PASS["min_held"], "ok": res["held"]["rate"][FT] >= PASS["min_held"]}}
        names = {s: label for s, (label, _) in SYSTEMS.items()}
        if m["reading"]:
            right = m["reading"]["right"][FT]
            checks["right"] = {"value": right, "need": PASS["min_right"], "ok": right >= PASS["min_right"]}
            checks["pass"] = all(c["ok"] for c in checks.values())
            stacked({f"{names[s]}\n{kind}": m["reading"]["by_kind"][s][k] for k, kind in (("tieu_de", "20 câu kiểu tiêu đề"), ("chinh_sach", "20 câu hỏi thật")) for s in (BASE, FT)},
                    {k: (LABELS[k], COLORS[k]) for k in LABELS}, "Nội dung có đúng luật không (đọc giấu tên, cùng 40 câu)", "Số câu", "step-06.4-ft-doc-tay.png", False)
        m["checks"] = checks
        n = len(inside[FT])
        stacked({names[s]: {k: v * 100 / n for k, v in out[s].items()} for s in SYSTEMS}, OUTCOMES, f"{n} câu có căn cứ trong kho, cùng 5 điều luật", "% câu hỏi", "step-06.4-ft-co-can-cu.png", True)
        plot_loss(m["train"]["history"], "step-06.4-ft-loss.png")
        pd.concat([d.assign(system=s) for s, d in dfs.items()]).to_parquet(path("outputs") / "scores" / "step-06.4-ft-scores.parquet", index=False)
        write_json(m, path("report_data") / "step-06.4-ft.json")
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi nhóm (chạy thử, không ghi file)")
    main(ap.parse_args().limit)
