"""Bước 8 (local) — số liệu cho báo cáo tổng kết mà các bước trước chưa tính sẵn.

Ba phần, đều trên câu trả lời đã có của bản gốc, vòng 2, vòng 3 (không sinh câu trả lời mới):
  1. Đúng khuôn trả lời: đếm lỗi cách viết trên 332 câu đo.
  2. Nêu đúng Điều chỉ trên những câu mà 5 điều tìm được có đủ mọi điều đúng — tách lỗi của model khỏi lỗi tìm luật.
  3. Đọc tay 40 câu, tách câu kiểu tiêu đề (đọc hiểu) và câu hỏi thật (tình huống), cũng chỉ xét câu đã có đủ điều đúng.
Input : data/processed/answer_questions.jsonl, outputs/answer{,_ft,_v3}/predictions/*__dev.jsonl, outputs/scores/step-06.4-v3-scores.parquet,
        reports/data/step-06.4-{ft,v3}-doc-tay*.json + outputs/scores/step-06.4-{ft,v3}-key.json (nhãn đọc tay và khoá giải mã)
Output: reports/data/step-08.json, reports/figures/step-08-{dung-khuon,dieu-dung}.png

Chạy: uv run python -m poc.steps.s11_summary [--limit 20]   (--limit = số câu đầu của phần 1; chạy thử không ghi file)
"""
import argparse
import json
import re

import matplotlib
import pandas as pd

from poc.common.charts import GRID, INK, style, vn
from poc.common.config import path
from poc.common.io import read_jsonl, write_json
from poc.steps.s06_score_base import LABELS, OUTCOMES, load_questions, outcome, stacked

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BASE, V2, V3 = "nho_ngan", "nho_ft", "nho_ft_v3"
NAMES = {BASE: "0,6B gốc", V2: "Fine-tune vòng 2", V3: "Fine-tune vòng 3"}
FOLDERS = {BASE: "answer", V2: "answer_ft", V3: "answer_v3"}
NOTE = "Lưu ý: Nội dung trên"
MAX_WORDS = 150  # giới hạn ghi trong answer.system_prompt ("dưới 150 từ")
FORMAT = {"mo_dau": "Mở đầu bằng \"Căn cứ pháp lý\"", "luu_y": "Thiếu dòng lưu ý hoặc để sai chỗ", "cc2": "Ghi \"Căn cứ pháp lý\" 2 lần trở lên",
          "lap": "Lặp nguyên một dòng", "chep": "Chép lại câu hỏi", "dai": f"Quá {MAX_WORDS} từ (không tính dòng lưu ý) hoặc bị cắt"}
# Bốn lỗi này quyết định "đúng khuôn"; hai lỗi còn lại luôn đi kèm một trong bốn lỗi này nên không đổi số câu đúng khuôn.
STRICT = ("mo_dau", "luu_y", "chep", "dai")


def norm(s: str) -> str:
    """Chữ thường, bỏ dấu câu, gộp khoảng trắng — để so đoạn chép lại câu hỏi."""
    return re.sub(r"\W+", " ", s.lower()).strip()


def format_flags(question: str, answer: str, finish: str) -> dict:
    """Các lỗi khuôn của một câu trả lời.
    Lưu ý: câu từ chối ngoài lĩnh vực ("Tôi chỉ tư vấn…") theo khuôn không cần dòng lưu ý."""
    lines = [x.strip() for x in answer.split("\n") if x.strip()]
    notes = answer.count(NOTE)
    body = re.sub(NOTE + r"[^\n]*", "", answer)
    q = question.strip()
    return {"mo_dau": answer.lstrip().startswith("Căn cứ pháp lý"),
            "luu_y": (notes == 0 and not answer.lstrip().startswith("Tôi chỉ tư vấn")) or (notes > 0 and not lines[-1].startswith(NOTE)),
            "cc2": answer.count("Căn cứ pháp lý:") >= 2, "lap": len(lines) != len(set(lines)),
            # 25 ký tự: câu kiểu tiêu đề ngắn hơn thì nhắc lại tự nhiên, không tính là chép.
            "chep": len(q) >= 25 and norm(q)[:60] in norm(answer), "dai": len(body.split()) > MAX_WORDS or finish != "stop"}


def format_table(limit: int | None) -> dict:
    """Đếm số câu mắc từng lỗi khuôn và số câu đúng khuôn, theo bản."""
    qs = {r["id"]: r["question"] for r in read_jsonl(path("processed") / "answer_questions.jsonl")}
    out = {}
    for s, folder in FOLDERS.items():
        rows = [r for r in read_jsonl(path("outputs") / folder / "predictions" / f"{s}__dev.jsonl")][:limit]
        flags = pd.DataFrame([format_flags(qs[r["id"]], r["answer"], r["finish"]) for r in rows])
        out[s] = {"n": len(flags), "ok": int((~flags[list(STRICT)].any(axis=1)).sum()), **{k: int(flags[k].sum()) for k in FORMAT}}
    return out


def full_context() -> set:
    """Mã câu có căn cứ trong kho mà 5 điều tìm được chứa đủ mọi điều đúng."""
    questions, context, _ = load_questions(None)
    return {i for i, q in questions.items() if q["group"] == "trong_kho" and q["gold"] and set(q["gold"]) <= set(context[i])}


def outcomes_full(ids: set) -> dict:
    """Kết cục (nêu đúng Điều / nêu sai / nói chưa đủ căn cứ) trên các câu đã có đủ điều đúng, theo bản."""
    d = pd.read_parquet(path("outputs") / "scores" / "step-06.4-v3-scores.parquet")
    d = d[d.id.isin(ids)]
    return {s: {"n": len(g), **g.apply(outcome, axis=1).value_counts().to_dict()} for s, g in d.groupby("system")}


def reading_full(ids: set) -> dict:
    """Nhãn đọc tay 40 câu theo bản × loại câu, tính trên tất cả và trên câu đã có đủ điều đúng.
    Lưu ý: nhãn bản gốc lấy từ lần đọc gốc–vòng 3; vòng 2 lấy từ lần đọc gốc–vòng 2, giống cách Bước 6.4 vòng 3 ghép."""
    rows = []
    for tag, keep in (("v3", (BASE, V3)), ("ft", (V2,))):
        labels = json.loads((path("report_data") / f"step-06.4-{tag}-doc-tay{'-40' if tag == 'v3' else ''}.json").read_text())["labels"]
        key = json.loads((path("outputs") / "scores" / f"step-06.4-{tag}-key.json").read_text())
        rows += [{"id": i, "system": key[i][c], "label": v} for i, ls in labels.items() for c, v in ls.items() if key[i][c] in keep]
    kind = {str(r["id"]): r["kind"] for r in read_jsonl(path("outputs") / "scores" / "step-06.4-v3-doc-tay-40.jsonl")}
    d = pd.DataFrame(rows).assign(kind=lambda x: x.id.map(kind), full=lambda x: x.id.isin({str(i) for i in ids}))
    count = lambda g: {"n": int(g.id.nunique()), **g.label.value_counts().to_dict()}
    return {k: {"all": {s: count(x) for s, x in g.groupby("system")}, "full": {s: count(x) for s, x in g[g.full].groupby("system")}}
            for k, g in d.groupby("kind")}


def plot_format(t: dict) -> None:
    """Thanh ngang nhóm: số câu mắc từng lỗi khuôn, bản gốc và vòng 3."""
    keys = list(FORMAT)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for j, (s, color) in enumerate(((BASE, "#f47230"), (V3, "#257de0"))):
        y = [i + (j - 0.5) * 0.38 for i in range(len(keys))]
        vals = [t[s][k] for k in keys]
        ax.barh(y, vals, height=0.36, color=color, edgecolor="white", lw=1.5, label=NAMES[s])
        for yy, v in zip(y, vals):
            ax.text(v + 3, yy, vn(v), va="center", fontsize=8.5, color=INK)
    ax.set_yticks(range(len(keys)), [FORMAT[k] for k in keys], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(0, t[BASE]["n"])
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    style(ax, f"Lỗi cách viết trên {vn(t[BASE]['n'])} câu đo", xlabel="Số câu trả lời mắc lỗi")
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(path("figures") / "step-08-dung-khuon.png", dpi=150)
    plt.close(fig)


def main(limit: int | None) -> None:
    """Tính ba phần, vẽ hai biểu đồ, ghi số liệu."""
    m = {"format": format_table(limit), "format_labels": FORMAT, "max_words": MAX_WORDS}
    if limit is None:
        ids = full_context()
        m |= {"full_context_n": len(ids), "outcomes_full": outcomes_full(ids), "reading": reading_full(ids)}
        n = len(ids)
        stacked({NAMES[s]: {k: v * 100 / n for k, v in m["outcomes_full"][s].items() if k != "n"} for s in NAMES},
                {k: v for k, v in OUTCOMES.items() if k != "tu_choi_dung"}, f"{n} câu mà 5 điều tìm được có đủ điều đúng", "% câu hỏi", "step-08-dieu-dung.png", True)
        plot_format(m["format"])
        m["labels"] = LABELS
        write_json(m, path("report_data") / "step-08.json")
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu đầu của phần đúng khuôn (chạy thử, không ghi file)")
    main(ap.parse_args().limit)
