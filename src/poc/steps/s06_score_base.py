"""Bước 6.4, chặng 1 (local) — chấm 0,6B GỐC khi trả lời theo 5 điều luật, để biết nó yếu ở đâu và chốt ngưỡng cho bản fine-tune.

Chọn kiểu prompt trên 50 câu riêng (group "chon"), rồi mới chấm 282 câu đo. Model 4B ở Bước 6.2 chỉ là mốc tham khảo, vì nó nhận 5 điều luật khác.
Input : data/processed/{answer_questions,rag_questions}.jsonl, outputs/answer/predictions/nho_{ngan,dai,vi_du}__dev.jsonl,
        outputs/predictions/{rag_context,base_rag__dev}.jsonl, reports/data/step-06.2-doc-tay.json
Output: reports/data/step-06.4.json, reports/figures/step-06.4-{co-can-cu,doc-tay}.png, outputs/scores/step-06.4-scores.parquet
        outputs/scores/step-06.4-doc-tay.jsonl (40 câu để đọc nội dung, cùng câu với phiếu của Bước 6.2)
        Nếu đã có reports/data/step-06.4-doc-tay.json (nhãn đã gán) thì đếm và gộp vào số liệu.

Chạy: uv run python -m poc.steps.s06_score_base [--limit 5]   (--limit = số câu mỗi nhóm)
"""
import argparse
import json
import re
import sqlite3
from collections import Counter

import matplotlib
import matplotlib.ticker
import numpy as np
import pandas as pd

from poc.common.charts import GRID, INK, INK2, style, vn
from poc.common.config import load_config, path
from poc.common.io import read_jsonl, write_json, write_jsonl
from poc.common.legal import NO_GROUND, REFER, cited, mode
from poc.common.text import has_loop
from poc.steps import s03_laws as laws

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SEED, BOOTSTRAP = load_config()["seed"], load_config()["bootstrap"]
FOLDER = "answer/predictions"
SYSTEMS = {"nho_ngan": "Prompt ngắn", "nho_dai": "Prompt dài của 4B", "nho_vi_du": "Ví dụ tách lượt hỏi–đáp"}
REF = "base_rag"  # 4B gốc + kho (Bước 6.2)
ECHO_WORDS = 20  # chép nguyên văn từng này từ liên tiếp của câu hỏi; câu kiểu tiêu đề ngắn hơn mức này nên nhắc lại không bị tính
LABELS = {"dung": "Đúng ý chính", "mot_phan": "Đúng một phần", "sai": "Sai", "tu_choi": "Không trả lời"}

# (cột, nhãn, nhóm câu hỏi, chiều tốt)
METRICS = [("hit", "Câu có căn cứ trong kho: nêu trúng Điều", "trong_kho", "cao"),
           ("refuse", "Câu có căn cứ trong kho: không chịu trả lời", "trong_kho", "thấp"),
           ("outside", "Câu có căn cứ trong kho: nêu Điều ngoài 5 điều được đưa", "trong_kho", "thấp"),
           ("admit", "Câu căn cứ ở luật khác: nói chưa đủ căn cứ", "ngoai_kho", "cao"),
           ("refer", "Câu nhờ tra hồ sơ: không đoán, chỉ nơi liên hệ", "tra_ho_so", "cao"),
           ("decline", "Câu ngoài lĩnh vực: từ chối", "ngoai_pham_vi", "cao")]


def score(system: str, questions: dict, context: dict, texts: dict, folder: str = "predictions") -> pd.DataFrame:
    """Chấm từng câu trả lời của một bản (đọc từ outputs/<folder>/); cột không áp dụng cho nhóm câu hỏi thì để trống.
    Lưu ý: số điều có sẵn trong câu hỏi, hoặc được 5 điều kia dẫn chiếu tới ("khoản 2 Điều 169 Bộ luật Lao động"), không tính là nêu ngoài."""
    rows = []
    for r in read_jsonl(path("outputs") / folder / f"{system}__dev.jsonl"):
        q = questions.get(r["id"])
        if not q:
            continue
        a, g, gold, given = r["answer"], q["group"], set(q["gold"]), set(context[r["id"]])
        how, cites = mode(a), cited(a)
        shown = set(re.findall(r"Điều\s+(\d+)", q["question"] + " ".join(texts[c] for c in given)))
        answered = how == "tra_loi"
        row = {"id": r["id"], "group": g, "kind": q["kind"], "mode": how, "words": len(a.split()), "n_cites": len(cites), "cites": sorted(cites),
               "endless": has_loop(a) and r["finish"] == "length", "found": bool(gold & given) if gold else None,
               "cite_while_declining": not answered and bool(cites)}
        if g == "trong_kho":
            row |= {"hit": answered and bool(cites & gold), "refuse": not answered,
                    "outside": any(c not in given and (c.startswith("khac") or c.split("#")[1] not in shown) for c in cites)}
        elif g == "ngoai_kho":
            row["admit"] = not answered
        elif g == "tra_ho_so":
            row["refer"] = not answered and bool(REFER.search(a))
        else:
            row["decline"] = not answered
        rows.append(row)
    return pd.DataFrame(rows)


def paired(b: pd.DataFrame, f: pd.DataFrame, col: str, rng) -> dict:
    """Giá trị của hai bản (b trước, f sau) và chênh lệch f − b kèm khoảng tin cậy 95% bằng bootstrap theo cặp (cùng câu hỏi).
    Lưu ý: resample cùng một bộ chỉ số câu hỏi cho cả hai bản → khoảng tin cậy của chênh lệch hẹp hơn so với 2 khoảng rời."""
    m = b[["id", col]].merge(f[["id", col]], on="id", suffixes=("_b", "_f"))
    m = m.dropna(subset=[f"{col}_b", f"{col}_f"])
    if m.empty:
        return {}
    vb, vf = m[f"{col}_b"].astype(float).to_numpy(), m[f"{col}_f"].astype(float).to_numpy()
    idx = rng.integers(0, len(m), (BOOTSTRAP, len(m)))
    eb, ef = vb.mean(), vf.mean()
    sims_b, sims_f = vb[idx].mean(1), vf[idx].mean(1)
    ci = lambda s: [round(float(x), 4) for x in np.percentile(s, [2.5, 97.5])]
    d_lo, d_hi = ci(sims_f - sims_b)
    return {"base": round(float(eb), 4), "base_ci": ci(sims_b), "ft": round(float(ef), 4), "ft_ci": ci(sims_f),
            "diff": round(float(ef - eb), 4), "diff_ci": [d_lo, d_hi], "n": int(len(m)),
            "verdict": "tăng" if d_lo > 0 else "giảm" if d_hi < 0 else "chưa đủ bằng chứng"}


def grade(system: str, questions: dict, context: dict, texts: dict, folder: str = "predictions") -> pd.DataFrame:
    """Chấm như score(), thêm cột "held" = xử lý đúng ở ba nhóm câu không nên trả lời nội dung.
    Lưu ý: siết "hit", vì model 0,6B có câu liệt kê tới 199 số Điều nên trúng ngẫu nhiên. Nêu nhiều hơn số điều được đưa hoặc lặp không dừng thì không tính trúng."""
    d = score(system, questions, context, texts, folder)
    if "hit" in d:
        inside = d.group == "trong_kho"
        d.loc[inside, "hit"] = d[inside].hit.astype(bool) & (d[inside].n_cites <= laws.CFG["top_k"]) & ~d[inside].endless
    parts = [c for c in ("admit", "refer", "decline") if c in d]
    d["held"] = d[parts].bfill(axis=1).iloc[:, 0] if parts else None
    return d


def echoes(question: str, answer: str) -> bool:
    """Câu trả lời có chép nguyên văn một đoạn dài của câu hỏi không."""
    q, a = question.lower().split(), " ".join(answer.lower().split())
    return any(" ".join(q[i:i + ECHO_WORDS]) in a for i in range(len(q) - ECHO_WORDS + 1))


def habits(d: pd.DataFrame, system: str, questions: dict, folder: str = FOLDER) -> dict:
    """Các lỗi cách viết của một bản (số câu), tính trên mọi câu trong d."""
    ans = {r["id"]: r["answer"] for r in read_jsonl(path("outputs") / folder / f"{system}__dev.jsonl")}
    ids = list(d.id)
    return {"n": len(ids), "contradict": sum(bool(NO_GROUND.search(ans[i])) and bool(c) for i, c in zip(ids, d.cites)),
            "echo": sum(echoes(questions[i]["question"], ans[i]) for i in ids), "endless": int(d.endless.sum()),
            # Ví dụ phép năm nằm trong prompt dài; bản gốc chép nó vào câu trả lời cho câu hỏi khác.
            "copy_example": sum("đã làm 7 năm" in ans[i] for i in ids), "words_median": float(d.words.median())}


def outcome(r) -> str:
    """Kết cục của một câu có căn cứ trong kho."""
    if r["hit"]:
        return "trung"
    if not r["refuse"]:
        return "sai_dieu"
    return "tu_choi_nham" if r["found"] else "tu_choi_dung"


OUTCOMES = {"trung": ("Trả lời, nêu đúng Điều", "#257de0"), "sai_dieu": ("Trả lời, nêu sai hoặc không nêu Điều", "#f47230"),
            "tu_choi_nham": ("Nói chưa đủ căn cứ dù đã được đưa điều đúng", "#8d8a84"), "tu_choi_dung": ("Nói chưa đủ căn cứ, 5 điều không có điều đúng", "#d4d1ca")}


def stacked(rows: dict, parts: dict, title: str, xlabel: str, name: str, percent: bool) -> None:
    """Thanh ngang xếp chồng: rows = {nhãn hàng: {mã phần: giá trị}}, parts = {mã phần: (nhãn, màu)}."""
    fig, ax = plt.subplots(figsize=(9, 1.5 + 0.62 * len(rows)))
    for i, vals in enumerate(rows.values()):
        left = 0
        for k, (label, color) in parts.items():
            v = vals.get(k, 0)
            ax.barh(i, v, left=left, height=0.62, color=color, edgecolor="white", lw=1.5, label=label if i == 0 else None)
            if v >= (4 if percent else 1):
                ax.text(left + v / 2, i, f"{vn(v, 0)}%" if percent else vn(v, 0), ha="center", va="center", fontsize=8.5, color="white" if color in ("#257de0",) else INK)
            left += v
    ax.set_yticks(range(len(rows)), list(rows), fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 100 if percent else sum(next(iter(rows.values())).values()))
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    style(ax, title, xlabel=xlabel)
    fig.legend(frameon=False, fontsize=8, loc="lower center", ncol=2 if percent else 4)
    fig.tight_layout(rect=(0, 0.16 if percent else 0.09, 1, 1))
    fig.savefig(path("figures") / name, dpi=150)
    plt.close(fig)


def plot_loss(history: list[dict], name: str) -> None:
    """Loss train và val theo epoch, đánh dấu epoch được giữ lại."""
    x = [h["epoch"] for h in history]
    fig, ax = plt.subplots(figsize=(6, 3.3))
    for k, label, color in (("train_loss", "Train", "#f47230"), ("val_loss", "Val", "#257de0")):
        y = [h[k] for h in history]
        ax.plot(x, y, color=color, linewidth=2, marker="o", markersize=6, label=label)
        ax.text(x[-1] + 0.06, y[-1], label, color=INK, va="center", fontsize=10)
    best = min(history, key=lambda h: h["val_loss"])
    ax.annotate(f"Giữ bản này\n(val {vn(best['val_loss'], 3)})", (best["epoch"], best["val_loss"]), xytext=(0, 14), textcoords="offset points", ha="center", fontsize=9, color=INK2)
    ax.set_xticks(x)
    ax.set_xlim(0.85, x[-1] + 0.35)
    ax.set_ylim(0, max(1, 1.1 * max(h["train_loss"] for h in history)))
    ax.yaxis.set_major_formatter(lambda v, _: vn(v, 1))
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=9, loc="lower left")
    style(ax, "Loss khi fine-tune model 0,6B", "Epoch", "Loss trên câu mẫu")
    fig.tight_layout()
    fig.savefig(path("figures") / name, dpi=160)
    plt.close(fig)


def reading_sheet(system: str, questions: dict) -> None:
    """Phiếu đọc nội dung: cùng 40 câu với phiếu Bước 6.2 để có mốc của 4B."""
    ans = {str(r["id"]): r["answer"] for r in read_jsonl(path("outputs") / FOLDER / f"{system}__dev.jsonl")}
    given = {str(i): [laws.key(a) for a in q["articles"]] for i, q in questions.items()}
    write_jsonl([{**{k: r[k] for k in ("id", "kind", "question", "reference", "gold")}, "given": given[str(r["id"])], "answer": ans[str(r["id"])]}
                 for r in read_jsonl(path("outputs") / "scores" / "step-06.2-doc-tay.jsonl")], path("outputs") / "scores" / "step-06.4-doc-tay.jsonl")


def reading_result(system: str) -> dict | None:
    """Đếm nhãn đã gán cho 0,6B gốc, cạnh nhãn của 4B gốc + kho trên cùng câu; chưa gán thì trả về None."""
    f = path("report_data") / "step-06.4-doc-tay.json"
    if not f.exists():
        return None
    mine = json.loads(f.read_text())
    assert mine["system"] == system, "nhãn đọc tay thuộc kiểu prompt khác"
    old = json.loads((path("report_data") / "step-06.2-doc-tay.json").read_text())["labels"]
    key = json.loads((path("outputs") / "scores" / "step-06.2-key.json").read_text())
    big = {i: next(v for c, v in ls.items() if key[i][c] == REF) for i, ls in old.items()}
    sheet = read_jsonl(path("outputs") / "scores" / "step-06.4-doc-tay.jsonl")
    kinds = {str(r["id"]): r["kind"] for r in sheet}
    found = {str(r["id"]) for r in sheet if set(r["gold"]) & set(r["given"])}
    count = lambda labels, kind: dict(Counter(v for i, v in labels.items() if kinds[i] == kind))
    return {"n": len(mine["labels"]), "nho": {k: count(mine["labels"], k) for k in ("tieu_de", "chinh_sach")}, "4b": {k: count(big, k) for k in ("tieu_de", "chinh_sach")},
            "nho_found": {k: dict(Counter(v for i, v in mine["labels"].items() if kinds[i] == k and i in found)) for k in ("tieu_de", "chinh_sach")}}


def load_questions(limit: int | None) -> tuple[dict, dict, dict]:
    """Câu hỏi đo, mã 5 điều luật được đưa của từng câu, nguyên văn từng điều trong kho."""
    questions, seen = {}, Counter()
    for r in read_jsonl(path("processed") / "answer_questions.jsonl"):
        seen[r["group"]] += 1
        if limit is None or seen[r["group"]] <= limit:
            questions[r["id"]] = r
    context = {i: [laws.key(a) for a in q["articles"]] for i, q in questions.items()}
    con = sqlite3.connect(laws.DB)
    texts = {f"{so}#{d}": f"{t}\n{n}" for so, d, t, n in con.execute("select so_hieu, dieu, tieu_de, noi_dung from dieu_luat")}
    return questions, context, texts


def main(limit: int | None) -> None:
    """Chọn kiểu prompt, chấm ba kiểu trên câu đo, so với mốc 4B trên câu chung, ghi số liệu, biểu đồ và phiếu đọc."""
    questions, context, texts = load_questions(limit)
    pick = {i: {**q, "group": "trong_kho"} for i, q in questions.items() if q["group"] == "chon"}
    chosen_by = {s: {"hit": float(d.hit.mean()), "refuse": float(d.refuse.mean())} for s in SYSTEMS for d in [grade(s, pick, context, texts, FOLDER)]}
    chosen = max(SYSTEMS, key=lambda s: chosen_by[s]["hit"])

    test = {i: q for i, q in questions.items() if q["group"] != "chon"}
    dfs = {s: grade(s, test, context, texts, FOLDER) for s in SYSTEMS}
    old_context = {r["id"]: r["articles"] for r in read_jsonl(path("outputs") / "predictions" / "rag_context.jsonl")}
    ref = grade(REF, {i: q for i, q in test.items() if i in old_context}, old_context, texts)
    rng = np.random.default_rng(SEED)
    res = {}
    for col, label, group, good in [*METRICS, ("held", "Ba nhóm không nên trả lời nội dung: xử lý đúng", None, "cao")]:
        of = lambda d: d[d.group == group] if group else d[d.group != "trong_kho"]
        sub = {s: of(d) for s, d in dfs.items()}
        pairs = {s: paired(sub[chosen], d, col, rng) for s, d in sub.items()}
        big = paired(sub[chosen], of(ref), col, rng)
        res[col] = {"label": label, "good": good, "n": pairs[chosen]["n"], "rate": {s: p["ft"] for s, p in pairs.items()}, "ci": {s: p["ft_ci"] for s, p in pairs.items()},
                    "shared_with_4b": {"n": big["n"], "nho": big["base"], "4b": big["ft"], "diff_4b_minus_nho": big["diff"], "diff_ci": big["diff_ci"]}}
    inside = {s: d[d.group == "trong_kho"] for s, d in dfs.items()}
    out = {s: d.apply(outcome, axis=1).value_counts().to_dict() for s, d in inside.items()}
    m = {"n": dfs[chosen].group.value_counts().to_dict(), "found_in_5": int(inside[chosen].found.sum()), "choose_prompt": {"n": len(pick), **chosen_by}, "chosen": chosen,
         "metrics": res, "outcomes": out, "hit_by_kind": {s: d.groupby("kind").hit.mean().round(4).to_dict() for s, d in inside.items()},
         "hit_when_found": {s: round(float(d[d.found.astype(bool)].hit.mean()), 4) for s, d in inside.items()},
         "refuse_when_found": {s: round(float(d[d.found.astype(bool)].refuse.mean()), 4) for s, d in inside.items()},
         "habits": {s: habits(d, s, test) for s, d in dfs.items()}, "modes": {s: {g: x["mode"].value_counts().to_dict() for g, x in d.groupby("group")} for s, d in dfs.items()}}
    if limit is None:
        reading_sheet(chosen, questions)
        m["reading"] = reading_result(chosen)
        pd.concat([d.assign(system=s) for s, d in dfs.items()]).to_parquet(path("outputs") / "scores" / "step-06.4-scores.parquet", index=False)
        write_json(m, path("report_data") / "step-06.4.json")
        n = len(inside[chosen])
        stacked({label: {k: v * 100 / n for k, v in out[s].items()} for s, label in SYSTEMS.items()}, OUTCOMES,
                f"0,6B gốc trên {n} câu có căn cứ trong kho", "% câu hỏi", "step-06.4-co-can-cu.png", True)
        if m["reading"]:
            colors = dict(zip(LABELS, ("#257de0", "#a8cbf4", "#f47230", "#d4d1ca")))
            stacked({f"{name}\n{kind}": m["reading"][s][k] for k, kind in (("tieu_de", "20 câu kiểu tiêu đề"), ("chinh_sach", "20 câu hỏi thật")) for s, name in (("nho", "0,6B gốc"), ("4b", "4B gốc (mốc)"))},
                    {k: (LABELS[k], colors[k]) for k in LABELS}, "Nội dung có đúng luật không (đọc tay 40 câu)", "Số câu", "step-06.4-doc-tay.png", False)
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi nhóm (chạy thử, không ghi file)")
    main(ap.parse_args().limit)
