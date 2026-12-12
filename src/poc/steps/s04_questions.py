"""Bước 6.2 + 6.4 (local) — chọn câu hỏi đo cho luồng 0,6B và tìm sẵn 5 điều luật cho từng câu.

1. Chia tập thử (eval_dev) thành bốn nhóm: trong_kho (điều đúng nằm trong hai luật của kho), ngoai_kho (hỏi đúng lĩnh vực nhưng căn cứ
   ở văn bản khác), tra_ho_so, ngoai_pham_vi; lấy mẫu theo rag.sample → rag_questions.jsonl (212 câu).
2. Thêm 70 câu hỏi thật đã có nhãn điều đúng (that_them) và 50 câu that_chon (chỉ để chọn prompt cho bản gốc), rồi tìm 5 điều luật
   bằng đúng câu người dân gõ, không viết lại → answer_questions.jsonl. Mọi bản 0,6B nhận cùng 5 điều này.
Input : data/processed/{eval_dev.jsonl,small_questions_v2.jsonl,laws.db}, reports/data/step-06.1-nhan-cau-that.json, data/interim/hdpl_units.parquet
Output: data/processed/rag_questions.jsonl     (id, group, kind, question, gold = các điều đúng, chỉ nhóm trong_kho có)
        data/processed/answer_questions.jsonl  (như trên + articles = 5 điều luật đầy đủ; group "chon" = câu chọn prompt)

Chạy: uv run python -m poc.steps.s04_questions [--limit 5]   (--limit = số câu mỗi nhóm, chỉ in, không ghi file)
"""
import argparse
import random
import re
import sqlite3
from collections import Counter, defaultdict

import pandas as pd

from poc.common.config import load_config, path
from poc.common.io import read_jsonl, write_jsonl
from poc.common.legal import raw_citations
from poc.steps import s03_laws as laws

CFG, SEED = load_config()["rag"], load_config()["seed"]
# Câu hỏi thật có căn cứ ở luật BHYT, việc làm, an toàn lao động: chưa có trong kho.
OTHER_LAWS = re.compile(r"(?i)y tế|bhyt|khám|chữa bệnh|bệnh viện|thất nghiệp|bhtn|tai nạn|tnlđ|bệnh nghề")
ADDED = {"that_them": "trong_kho", "that_chon": "chon"}


def rag_questions(con: sqlite3.Connection) -> list[dict]:
    """Chia tập thử thành bốn nhóm, lấy mẫu theo config."""
    sets = laws.eval_sets(set(laws.article_ids(con).values()))
    gold = {r["id"]: sorted(r["gold"]) for s in ("tieu_de", "cau_that") for r in sets[s]}
    ref = pd.read_parquet(path("interim") / "hdpl_units.parquet", columns=["unit_id", "answer"]).set_index("unit_id").answer
    groups = {"trong_kho": [], "ngoai_kho": [], "tra_ho_so": [], "ngoai_pham_vi": []}
    for r in read_jsonl(path("processed") / "eval_dev.jsonl"):
        i, kind, q = r["meta"]["id"], r["meta"]["kind"], r["messages"][1]["content"]
        row = {"id": i, "kind": kind, "question": q, "gold": gold.get(i, [])}
        if i in gold:
            groups["trong_kho"].append(row)
        elif kind in groups:
            groups[kind].append(row)
        # Câu tiêu đề có trích văn bản nhưng không thuộc hai luật; câu thật nhận ra qua từ khoá. Còn lại không rõ căn cứ → bỏ.
        elif raw_citations(ref[i]) if kind == "tieu_de" else OTHER_LAWS.search(q):
            groups["ngoai_kho"].append(row)
    rng = random.Random(SEED)
    for g, n in CFG["sample"].items():
        groups[g] = rng.sample(groups[g], n)
    return [{"group": g, **r} for g, rs in groups.items() for r in rs]


def main(limit: int | None) -> None:
    """Chọn câu đo, thêm câu hỏi thật có nhãn, tìm luật, in tỉ lệ câu có điều đúng trong 5 điều rồi ghi hai file."""
    con = sqlite3.connect(laws.DB)
    picked = rag_questions(con)
    print(Counter((r["group"], r["kind"]) for r in picked), len(picked))
    rows = picked + [{"group": ADDED[r["set"]], "id": r["id"], "kind": "chinh_sach", "question": r["question"], "gold": r["gold"]}
                     for r in read_jsonl(path("processed") / "small_questions_v2.jsonl") if r["set"] in ADDED]
    assert len({r["id"] for r in rows}) == len(rows), "trùng id"
    groups = defaultdict(list)
    for r in rows:
        groups[r["group"]].append(r)
    rows = [{**r, "articles": laws.search(con, r["question"])} for rs in groups.values() for r in rs[:limit]]
    for g in groups:
        for kind in sorted({r["kind"] for r in groups[g]}):
            part = [r for r in rows if r["group"] == g and r["kind"] == kind]
            found = sum(any(laws.key(a) in r["gold"] for a in r["articles"]) for r in part)
            print(g, kind, len(part), f"có điều đúng: {found}" if groups[g][0]["gold"] else "")
    if not limit:
        write_jsonl(picked, path("processed") / "rag_questions.jsonl")
        write_jsonl(rows, path("processed") / "answer_questions.jsonl")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi nhóm (chạy thử, không ghi file)")
    main(ap.parse_args().limit)
