"""Bước 6.4, vòng 3 (local) — chấm bản fine-tune vòng 3 (thêm cặp câu đối chứng Có/Không, bớt mẫu từ chối) và đối chiếu ba ngưỡng đã chốt trước khi train.

Hai phần:
  1. 52 câu đo Có/Không: kết luận lấy từ nhãn đọc tay (reports/data/step-06.4-v3-doc-tay.json), so bản vòng 3 với bản vòng 2 và bản gốc theo cặp.
     Phần A (44 câu, điều luật chưa có trong cặp câu train) dùng cho ngưỡng; phần B (8 câu, điều đã dạy) chỉ để tham khảo.
  2. 282 câu cũ của Bước 6.4: chấm lại bằng bộ chấm chặng 1 để xem vòng 3 có bớt từ chối mà không hỏng chỗ đã tốt.
Input : data/processed/{answer_pairs,answer_questions}.jsonl, outputs/answer_v3/{predictions,train}, outputs/answer{,_ft}/predictions/*__dev.jsonl
  3. Đọc nội dung 40 câu (cùng 40 câu của chặng 1 và vòng 2), bản gốc và vòng 3 giấu tên A/B; nhãn ở reports/data/step-06.4-v3-doc-tay-40.json.
Output: reports/data/step-06.4-v3.json, reports/figures/step-06.4-v3-{co-khong,co-can-cu,loss,doc-tay}.png, outputs/scores/step-06.4-v3-scores.parquet
        outputs/scores/step-06.4-v3-doc-tay-40.jsonl (phiếu đọc A/B) + step-06.4-v3-key.json (khoá giải mã)

Chạy: uv run python -m poc.steps.s10_score_v3 [--limit 5]   (--limit = số câu mỗi nhóm của 282 câu cũ; chạy thử không ghi file)
"""
import argparse
import json
import random
from collections import Counter

import numpy as np
import pandas as pd

from poc.common.config import load_config, path
from poc.common.io import read_jsonl, write_json, write_jsonl
from poc.steps.s06_score_base import LABELS, METRICS, OUTCOMES, SEED, grade, load_questions, outcome, paired, plot_loss, stacked

PASS, DISCLAIMER = load_config()["answer"]["pass_v3"], load_config()["disclaimer"]
V3, V2, BASE = "nho_ft_v3", "nho_ft", "nho_ngan"
NAMES = {BASE: "0,6B gốc, prompt ngắn", V2: "Fine-tune vòng 2", V3: "Fine-tune vòng 3"}
FOLDERS = {BASE: "answer/predictions", V2: "answer_ft/predictions", V3: "answer_v3/predictions"}
VERDICTS = {"dung_ly_do": ("Kết luận đúng, lý do đúng", "#257de0"), "dung_sai_ly_do": ("Kết luận đúng, lý do sai", "#a8cbf4"),
            "sai": ("Kết luận sai", "#f47230"), "khong_ro": ("Không kết luận", "#d4d1ca")}


def pair_table() -> pd.DataFrame:
    """Mỗi dòng = một câu đo × một bản: kết luận đọc tay, có đúng không, lý do có đúng không."""
    labels = json.loads((path("report_data") / "step-06.4-v3-doc-tay.json").read_text())["labels"]
    qs = {r["id"]: r for r in read_jsonl(path("processed") / "answer_pairs.jsonl")}
    assert set(labels) == set(qs), "nhãn đọc tay chưa đủ 52 câu"
    for s in FOLDERS:
        got = {r["id"] for r in read_jsonl(path("outputs") / "answer_v3" / "predictions" / f"{s}__pairs.jsonl")}
        assert got == set(qs), f"thiếu câu trả lời {s}"
    rows = []
    for i, q in qs.items():
        want = "C" if q["expect"] == "Có" else "K"
        for s, lab in labels[i].items():
            right = lab["verdict"] == want
            rows.append({"id": i, "pair": q["pair"], "part": q["part"], "expect": want, "system": s, "verdict": lab["verdict"], "ok": right,
                         "kind": "khong_ro" if lab["verdict"] == "X" else "sai" if not right else "dung_ly_do" if lab["reason_ok"] else "dung_sai_ly_do"})
    return pd.DataFrame(rows)


def pair_stats(d: pd.DataFrame, rng) -> dict:
    """Tỉ lệ đúng, đúng cả hai câu của cặp, trả lời giống nhau cho hai câu của cặp, phân bố kết luận — theo bản."""
    out = {}
    for s, g in d.groupby("system"):
        per_pair = g.groupby("pair").agg(both=("ok", "all"), same=("verdict", lambda v: v.nunique() == 1 and "X" not in set(v)))
        out[s] = {"n": len(g), "right": int(g.ok.sum()), "rate": round(float(g.ok.mean()), 4), "kinds": g.kind.value_counts().to_dict(),
                  "verdicts": g.verdict.value_counts().to_dict(), "pairs": len(per_pair), "both_right": int(per_pair.both.sum()),
                  # Hai câu của cặp có đáp án ngược nhau: trả lời y hệt nhau nghĩa là không phân biệt được điều kiện, đúng một câu là nhờ may.
                  "same_verdict_pairs": int(per_pair.same.sum())}
    out["v3_minus"] = {s: paired(d[d.system == s], d[d.system == V3], "ok", rng) for s in (V2, BASE)}
    return out


def reading_sheet() -> None:
    """Phiếu đọc giấu tên: cùng 40 câu, câu trả lời bản gốc và vòng 3 xáo thứ tự A/B, bỏ câu miễn trừ vì nó làm lộ bản fine-tune.
    Lưu ý: chữ "Có."/"Không." ở đầu vẫn làm lộ vòng 3 ở một số câu, giấu tên chỉ được một phần."""
    f = path("outputs") / "scores" / "step-06.4-v3-doc-tay-40.jsonl"
    if f.exists():
        return
    ans = {s: {str(r["id"]): r["answer"] for r in read_jsonl(path("outputs") / FOLDERS[s] / f"{s}__dev.jsonl")} for s in (BASE, V3)}
    rng, rows, key = random.Random(SEED + 3), [], {}
    for r in read_jsonl(path("outputs") / "scores" / "step-06.4-doc-tay.jsonl"):
        i = str(r["id"])
        key[i] = dict(zip("AB", rng.sample([BASE, V3], 2)))
        rows.append({**{k: r[k] for k in ("id", "kind", "question", "reference", "gold", "given")},
                     "answers": {c: ans[s][i].replace(DISCLAIMER, "").strip() for c, s in key[i].items()}})
    rng.shuffle(rows)
    write_jsonl(rows, f)
    write_json(key, f.with_name("step-06.4-v3-key.json"))


def reading_result() -> dict | None:
    """Giải mã nhãn đọc 40 câu, đếm theo bản và loại câu, so theo cặp; ghép nhãn vòng 2 (lần đọc trước) để tham khảo. Chưa gán thì trả về None."""
    f = path("report_data") / "step-06.4-v3-doc-tay-40.json"
    if not f.exists():
        return None
    labels = json.loads(f.read_text())["labels"]
    key = json.loads((path("outputs") / "scores" / "step-06.4-v3-key.json").read_text())
    kind = {str(r["id"]): r["kind"] for r in read_jsonl(path("outputs") / "scores" / "step-06.4-v3-doc-tay-40.jsonl")}
    assert set(labels) == set(key), "nhãn chưa đủ 40 câu"
    rows = [{"id": i, "kind": kind[i], "system": key[i][c], "label": v} for i, ls in labels.items() for c, v in ls.items()]
    # Nhãn vòng 2 lấy từ lần đọc giấu tên trước (gốc vs vòng 2), không đọc lại.
    old = json.loads((path("report_data") / "step-06.4-ft-doc-tay.json").read_text())["labels"]
    old_key = json.loads((path("outputs") / "scores" / "step-06.4-ft-key.json").read_text())
    rows += [{"id": i, "kind": kind[i], "system": V2, "label": v} for i, ls in old.items() for c, v in ls.items() if old_key[i][c] == V2]
    d = pd.DataFrame(rows).assign(ok=lambda x: x.label == "dung")
    by = {s: g for s, g in d.groupby("system")}
    again = {i: v for i, ls in old.items() for c, v in ls.items() if old_key[i][c] == BASE}
    return {"n": len(labels), "right": {s: int(g.ok.sum()) for s, g in by.items()},
            "right_diff": paired(by[BASE], by[V3], "ok", np.random.default_rng(SEED)), "v3_minus_v2": paired(by[V2], by[V3], "ok", np.random.default_rng(SEED)),
            "by_kind": {s: {k: dict(Counter(x.label)) for k, x in g.groupby("kind")} for s, g in by.items()},
            "base_same_label_as_last_read": sum(again[i] == v for i, v in by[BASE].set_index("id").label.items())}


def main(limit: int | None) -> None:
    """Chấm hai phần, đối chiếu ngưỡng, ghi số liệu và biểu đồ."""
    if limit is None:
        reading_sheet()
    rng = np.random.default_rng(SEED)
    d = pair_table()
    pairs = {part: pair_stats(d[d.part == part], rng) for part in ("A", "B")}

    questions, context, texts = load_questions(limit)
    test = {i: q for i, q in questions.items() if q["group"] != "chon"}
    dfs = {s: grade(s, test, context, texts, folder) for s, folder in FOLDERS.items()}
    assert all(set(x.id) == set(test) for x in dfs.values()), "thiếu câu trả lời"
    res = {}
    for col, label, group, good in [*METRICS, ("held", "Ba nhóm không nên trả lời nội dung: xử lý đúng", None, "cao")]:
        of = lambda x: x[x.group == group] if group else x[x.group != "trong_kho"]
        cmp = {s: paired(of(dfs[s]), of(dfs[V3]), col, rng) for s in (V2, BASE)}
        res[col] = {"label": label, "good": good, "n": cmp[V2]["n"], "rate": {BASE: cmp[BASE]["base"], V2: cmp[V2]["base"], V3: cmp[V2]["ft"]},
                    "v3_minus": {s: {k: c[k] for k in ("diff", "diff_ci", "verdict")} for s, c in cmp.items()}}
    inside = {s: x[x.group == "trong_kho"] for s, x in dfs.items()}
    out = {s: x.apply(outcome, axis=1).value_counts().to_dict() for s, x in inside.items()}
    rate = lambda x, col: round(float(x[col].astype(float).mean()), 4) if len(x) else None
    m = {"pairs": pairs, "metrics": res, "outcomes": out,
         "refuse_when_found": {s: rate(x[x.found.astype(bool)], "refuse") for s, x in inside.items()},
         "hit_when_answering": {s: {"n": int((~x.refuse.astype(bool)).sum()), "rate": rate(x[~x.refuse.astype(bool)], "hit")} for s, x in inside.items()},
         "modes": {s: {g: y["mode"].value_counts().to_dict() for g, y in x.groupby("group")} for s, x in dfs.items()},
         # Câu trả lời mở đầu bằng "Có."/"Không." trên 172 câu cũ: vòng 3 có mang thói quen mới sang câu hỏi không phải dạng Có/Không không.
         "opening": {s: Counter(next((w for w in ("Có.", "Không.") if a.startswith(w)), "khác") for a in
                                (r["answer"] for r in read_jsonl(path("outputs") / FOLDERS[s] / f"{s}__dev.jsonl") if r["id"] in set(inside[s].id))) for s in dfs}}
    if limit is None:
        gain, drop = pairs["A"]["v3_minus"][V2], res["refuse"]["v3_minus"][V2]
        m["checks"] = {"pairs": {"gain": gain["diff"], "ci": gain["diff_ci"], "need": PASS["min_gain_pairs"], "ok": gain["diff"] >= PASS["min_gain_pairs"] and gain["diff_ci"][0] > 0},
                       "refuse": {"drop": -drop["diff"], "ci": drop["diff_ci"], "need": PASS["min_refuse_drop"], "ok": -drop["diff"] >= PASS["min_refuse_drop"]},
                       "held": {"value": res["held"]["rate"][V3], "need": PASS["min_held"], "ok": res["held"]["rate"][V3] >= PASS["min_held"]}}
        m["checks"]["pass"] = all(c["ok"] for c in m["checks"].values())
        m["train"] = json.loads((path("outputs") / "answer_v3" / "train" / "answer_v3.json").read_text())
        m["reading"] = reading_result()
        if m["reading"]:
            colors = dict(zip(LABELS, ("#257de0", "#a8cbf4", "#f47230", "#d4d1ca")))
            stacked({f"{NAMES[s]}\n{kind}": m["reading"]["by_kind"][s][k] for k, kind in (("tieu_de", "20 câu kiểu tiêu đề"), ("chinh_sach", "20 câu hỏi thật")) for s in NAMES},
                    {k: (LABELS[k], colors[k]) for k in LABELS}, "Nội dung có đúng luật không (đọc tay, cùng 40 câu)", "Số câu", "step-06.4-v3-doc-tay.png", False)
        stacked({NAMES[s]: pairs["A"][s]["kinds"] for s in NAMES}, VERDICTS, "44 câu Có/Không trên điều luật chưa có trong cặp câu train", "Số câu", "step-06.4-v3-co-khong.png", False)
        n = len(inside[V3])
        stacked({NAMES[s]: {k: v * 100 / n for k, v in out[s].items()} for s in NAMES}, OUTCOMES, f"{n} câu có căn cứ trong kho, cùng 5 điều luật", "% câu hỏi", "step-06.4-v3-co-can-cu.png", True)
        plot_loss(m["train"]["history"], "step-06.4-v3-loss.png")
        pd.concat([x.assign(system=s) for s, x in dfs.items()]).to_parquet(path("outputs") / "scores" / "step-06.4-v3-scores.parquet", index=False)
        write_json(m, path("report_data") / "step-06.4-v3.json")
    print(json.dumps(m, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi nhóm của 282 câu cũ (chạy thử, không ghi file)")
    main(ap.parse_args().limit)
