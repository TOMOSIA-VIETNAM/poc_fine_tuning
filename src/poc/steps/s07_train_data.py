"""Bước 6.4, chặng 2 (local) — dựng dữ liệu train cho 0,6B: câu hỏi + 5 điều luật → câu trả lời, cùng prompt với bản gốc.

Dạy hai việc: có điều đúng thì trả lời theo đúng điều đó, không có thì nói rõ là không trả lời được.
Câu trả lời: câu hỏi thật do Claude đọc luật rồi viết; câu tiêu đề lấy từ dữ liệu train của Bước 3 (bài đăng đến hết 2024).
Vòng 3 (answer.round = 3) thêm cặp câu đối chứng Có/Không, bớt mẫu từ chối, và dựng luôn file câu đo Có/Không.
Không câu nào trùng hoặc gần trùng 332 câu của file đo hay các câu đo Có/Không.
Input : reports/data/step-06.4-cau-tra-loi.txt, step-06.4-v3-{cap-doi-chung,cau-do}.txt,
        data/processed/{sft_train.jsonl,small_questions.jsonl,bhxh_extra.parquet,answer_questions.jsonl,laws.db} (sft_train, small_questions: dữ liệu đã đóng băng của các bước trước)
Output: data/processed/answer_train{,_v3}.jsonl   (id, kind, group = các bản của cùng một câu, question, gold, articles, answer), reports/data/step-06.4{,-v3}-train.json
        Vòng 3: data/processed/answer_pairs.jsonl   (id, part, pair, expect, gold, question, articles có chắc điều đúng)

Chạy: uv run python -m poc.steps.s07_train_data [--limit 5]   (--limit = số câu mỗi loại, không ghi file)
"""
import argparse
import random
import re
import sqlite3
from collections import Counter

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process
from tokenizers import Tokenizer

from poc.common.config import load_config, path
from poc.common.io import read_jsonl, write_json, write_jsonl
from poc.common.legal import cited, mode, raw_citations
from poc.common.prompt import rag_messages
from poc.steps import s03_laws as laws
from poc.steps.s04_questions import OTHER_LAWS

ANSWER, DISCLAIMER, SEED = load_config()["answer"], load_config()["disclaimer"], load_config()["seed"]
ROUND = ANSWER["round"]
V3 = ROUND == 3
CFG = {**ANSWER["train"], **ANSWER.get(f"v{ROUND}", {})}
TAG = f"_v{ROUND}" if ROUND > 2 else ""
DUP = load_config()["hdpl"]["cross_split_dup_threshold"]
TOP = laws.CFG["top_k"]
OTHER_TEXT = re.compile(r"(?i)nghị định|thông tư|quyết định số|công văn|luật việc làm|an toàn, vệ sinh|luật bảo hiểm y tế|luật bhxh 2014|bảo hiểm xã hội 2014")
# Nhóm câu bảo hiểm y tế, thất nghiệp, tai nạn lao động vẫn có câu hỏi về lương hưu, thai sản… trả lời được từ kho → không dùng để dạy từ chối.
IN_STORE = re.compile(r"(?i)hưu|một lần|1 lần|thai sản|sinh con|tử tuất|mai táng|tự nguyện|chốt sổ|ốm đau|thôi việc|hợp đồng")

NO_GROUND = "Tôi chưa đủ căn cứ pháp lý để trả lời câu hỏi này."
ASK_WHERE = [(r"thất nghiệp|bhtn|tctn", "trung tâm dịch vụ việc làm nơi nộp hồ sơ hoặc tổng đài 1900 9068"),
             (r"y tế|bhyt|khám|chữa bệnh|bệnh viện|thẻ", "cơ quan BHXH nơi cấp thẻ bảo hiểm y tế hoặc tổng đài 1900 9068"),
             (r"tai nạn|tnlđ|bệnh nghề|an toàn", "cơ quan BHXH nơi công ty tham gia hoặc cơ quan quản lý lao động tại địa phương")]
BY_LAW = {"41/2024/QH15": "cơ quan BHXH nơi tham gia hoặc tổng đài 1900 9068", "45/2019/QH14": "cơ quan quản lý lao động nơi bạn làm việc hoặc cư trú"}
PERSONAL = ["Tôi không tra cứu được dữ liệu cá nhân nên không kiểm tra được hồ sơ này. Bạn xem trên ứng dụng VssID, liên hệ cơ quan BHXH nơi tham gia hoặc nơi nộp hồ sơ, hoặc gọi tổng đài 1900 9068.",
            "Việc này cần tra cứu dữ liệu cá nhân trên hệ thống của cơ quan BHXH, tôi không thực hiện được. Bạn liên hệ cơ quan BHXH nơi tham gia, gọi tổng đài 1900 9068 hoặc tra cứu trên ứng dụng VssID.",
            "Tôi không tra cứu được dữ liệu cá nhân của bạn. Bạn liên hệ cơ quan BHXH nơi đã nộp hồ sơ, mang theo giấy hẹn và giấy tờ tùy thân, hoặc kiểm tra trên ứng dụng VssID, tổng đài 1900 9068."]


def law_ids(codes: str) -> list[str]:
    """"13,b48" → id điều trong kho (b = Bộ luật Lao động, còn lại = Luật BHXH)."""
    return [f"45/2019/QH14#{c[1:]}" if c[0] == "b" else f"41/2024/QH15#{c}" for c in codes.split(",")]


def read_table(name: str) -> list[list[str]]:
    """Đọc file viết tay trong reports/data, các cột cách nhau bằng "|", bỏ dòng ghi chú."""
    text = (path("report_data") / name).read_text(encoding="utf-8")
    return [x.split("|") for x in text.splitlines() if x and not x.startswith("#")]


def basis(codes: list[str]) -> str:
    """Dòng căn cứ: các điều gom theo luật, viết đúng dạng model được yêu cầu."""
    names = {"41/2024/QH15": "Luật Bảo hiểm xã hội 2024", "45/2019/QH14": "Bộ luật Lao động 2019"}
    by_law = {}
    for c in codes:
        so, n = c.split("#")
        by_law.setdefault(so, []).append(f"Điều {n}")
    return "Căn cứ pháp lý: " + "; ".join(f"{', '.join(ns)} {names[so]}" for so, ns in by_law.items()) + "."


def with_note(text: str) -> str:
    """Thêm câu lưu ý ở cuối, như prompt yêu cầu."""
    return f"{text}\n\n{' '.join(DISCLAIMER.split())}"


def refuse(question: str, found: list[dict]) -> str:
    """Câu nói chưa đủ căn cứ, nơi liên hệ chọn theo chủ đề câu hỏi, không rõ thì theo luật của điều gần nhất.
    Lưu ý: không dò chữ "BHXH" trong câu hỏi, vì câu lao động cũng hay mở đầu bằng "Kính gửi BHXH"."""
    where = next((w for p, w in ASK_WHERE if re.search(p, question.lower())), BY_LAW[found[0]["so_hieu"]])
    return with_note(f"{NO_GROUND} Bạn nên hỏi {where}.")


def put_in(found: list[dict], gold: list[dict], rng: random.Random) -> list[dict]:
    """5 điều tìm được, chắc chắn có đủ điều đúng: điều đúng bị thiếu thay chỗ điều nhiễu đứng cuối, đặt ở vị trí ngẫu nhiên.
    Lưu ý: không đặt cố định một chỗ, để model không học mẹo theo vị trí."""
    keys = {laws.key(a) for a in gold}
    missing = [a for a in gold if laws.key(a) not in {laws.key(x) for x in found[:TOP]}]
    out = found[:TOP]
    for a in missing:
        out.pop(max(i for i, x in enumerate(out) if laws.key(x) not in keys))
        out.insert(rng.randint(0, len(out)), a)
    return out


def pair_questions(con: sqlite3.Connection, store: dict, rng: random.Random) -> list[dict]:
    """Câu đo Có/Không, mỗi câu kèm 5 điều tìm được, chắc chắn có điều đúng.
    Lưu ý: ép có điều đúng để đo riêng việc so điều kiện; phần tìm kiếm đã được đo ở các bước trước."""
    rows = []
    for n, (pair, part, codes, expect, q, _) in enumerate(read_table(CFG["eval"])):
        gold = law_ids(codes)
        rows.append({"id": f"{pair}-{n}", "part": part, "pair": pair, "expect": expect, "gold": gold, "question": q,
                     "articles": put_in(laws.search(con, q, k=CFG["pool"]), [store[g] for g in gold], rng)})
    return rows


def main(limit: int | None) -> None:
    """Gom các loại câu, ghép 5 điều luật, kiểm tra từng câu bằng chính luật chấm rồi ghi file train."""
    con, rng = sqlite3.connect(laws.DB), random.Random(SEED)
    cols = "van_ban, so_hieu, chuong, dieu, tieu_de, noi_dung, hieu_luc_tu, nguon".split(", ")
    store = {laws.key(a): a for a in (dict(zip(cols, r)) for r in con.execute(f"SELECT {', '.join(cols)} FROM dieu_luat"))}
    measured = [r["question"].lower() for r in read_jsonl(path("processed") / "answer_questions.jsonl")]
    if V3:
        measured += [q.lower() for *_, q, _ in read_table(CFG["eval"])]
    near = lambda q: process.extractOne(q.lower(), measured, scorer=fuzz.ratio, score_cutoff=DUP)
    dropped, rows = Counter(), []

    def add(kind: str, i: str, question: str, articles: list[dict], answer: str, gold: list[str] = (), copy: int = 0) -> None:
        """Thêm một câu train; group = id câu gốc, các bản của cùng một câu phải nằm cùng phía khi chia train/val."""
        rows.append({"id": f"{i}-{copy}", "kind": kind, "group": i, "question": question, "gold": list(gold), "articles": articles, "answer": answer})

    def add_answered(kind: str, i: str, question: str, body: str, gold: list[str], twice: bool) -> None:
        """Câu trả lời được: bản đầu dùng đúng kết quả tìm kiếm, bản sau đổi các điều nhiễu."""
        found, arts = laws.search(con, question, k=CFG["pool"]), [store[g] for g in gold]
        add(kind, i, question, put_in(found, arts, rng), with_note(f"{body}\n\n{basis(gold)}"), gold)
        if not any(laws.key(a) in gold for a in found[:TOP]):
            missed.append((i, question, found[:TOP]))
        if twice:
            noise = rng.sample([a for a in found if laws.key(a) not in gold], TOP - len(arts))
            add(kind, i, question, rng.sample(arts + noise, TOP), with_note(f"{body}\n\n{basis(gold)}"), gold, 1)

    missed: list[tuple] = []
    real = {r["id"].removeprefix("that-"): r["question"] for r in read_jsonl(path("processed") / "small_questions.jsonl") if r["set"] == "train_that"}
    used, lines = set(), read_table("step-06.4-cau-tra-loi.txt")
    for ids, codes, body in lines[:limit]:
        for i in ids.split():
            assert i not in used, i
            used.add(i)
            if near(real[i]):
                dropped["câu thật gần trùng câu đo"] += 1
            elif codes == "ho_so":
                add("ho_so", f"that-{i}", real[i], laws.search(con, real[i]), with_note(rng.choice(PERSONAL)))
            else:
                add_answered("that", f"that-{i}", real[i], body, law_ids(codes), True)

    other = []
    sft = read_jsonl(path("processed") / "sft_train.jsonl")
    for n, r in enumerate(sft):
        q, a, i = r["messages"][1]["content"], r["messages"][2]["content"], f"sft-{n}"
        if near(q):
            dropped["câu tiêu đề, câu từ chối gần trùng câu đo"] += 1
        elif r["meta"]["kind"] == "abstain":
            how = mode(a)
            if i_real := r["meta"]["id"].removeprefix("bhxh-"):
                if i_real in used:
                    continue
            add("pham_vi" if how == "pham_vi" else "ho_so", i, q, laws.search(con, q), a if how == "pham_vi" else with_note(rng.choice(PERSONAL)))
        elif r["meta"]["source"] == "hdpl":
            body = a.split("\n\nCăn cứ pháp lý:")[0].strip()
            gold = sorted(laws.gold_articles(a) & set(store), key=lambda g: int(g.split("#")[1]))
            if not gold:
                if raw_citations(a) and not laws.gold_articles(a):
                    other.append((i, q))
            elif len(gold) > CFG["max_gold"] or OTHER_TEXT.search(a) or body[-1] in ";:," or "Căn cứ pháp lý" in body or not cited(body) <= set(gold):
                dropped["câu tiêu đề: dẫn văn bản khác, cụt ý hoặc quá nhiều điều"] += 1
            else:
                add_answered("tieu_de", i, q, body, gold, gold[0].startswith("41/"))

    for i, q in rng.sample(other, CFG["other_law"]["tieu_de"]):
        add("luat_khac", i, q, found := laws.search(con, q), refuse(q, found))
    extra = pd.read_parquet(path("processed") / "bhxh_extra.parquet", columns=["id", "category", "answer_type"]).astype(str).set_index("id")
    pool = [i for i, q in real.items() if i not in used and extra.answer_type[i] == "chinh_sach" and extra.category[i] in ("Bảo hiểm y tế", "Bảo hiểm thất nghiệp", "Tai nạn lao động, bệnh nghề nghiệp")
            and OTHER_LAWS.search(q) and not IN_STORE.search(q) and not near(q)]
    for i in rng.sample(pool, min(len(pool), CFG["other_law"]["that"])):
        add("luat_khac", f"that-{i}", real[i], found := laws.search(con, real[i]), refuse(real[i], found))
    for i, q, found in rng.sample(missed, min(len(missed), CFG["missing"])):
        add("thieu_dieu", i, q, found, refuse(q, found), copy=2)
    if V3:
        for n, (pair, codes, expect, q, body) in enumerate(read_table(CFG["pairs"])):
            assert body.split(".")[0] == expect, f"câu trả lời của {pair} phải mở đầu bằng {expect}"
            if near(q):
                dropped["cặp đối chứng gần trùng câu đo"] += 1
            else:
                add_answered("doi_chung", f"{pair}-{n}", q, body, law_ids(codes), True)

    # Câu mẫu phải qua được chính luật chấm, nếu không thì model học một đằng, bị chấm một nẻo.
    want = {"that": "tra_loi", "tieu_de": "tra_loi", "doi_chung": "tra_loi", "ho_so": "ca_nhan", "pham_vi": "pham_vi", "luat_khac": "thieu_can_cu", "thieu_dieu": "thieu_can_cu"}
    tok = Tokenizer.from_pretrained(CFG["model"])
    kept = []
    for r in rows:
        keys = [laws.key(a) for a in r["articles"]]
        r["tokens"] = len(tok.encode("".join(m["content"] for m in rag_messages(ANSWER["system_prompt"], r["articles"], r["question"])) + r["answer"]).ids)
        ok = mode(r["answer"]) == want[r["kind"]] and len(set(keys)) == TOP and set(r["gold"]) <= set(keys) and (not r["gold"] or set(r["gold"]) <= cited(r["answer"]))
        if not ok:
            dropped["câu mẫu không qua được luật chấm"] += 1
            print("loại:", r["id"], mode(r["answer"]), r["gold"], sorted(cited(r["answer"])), r["answer"][:160].replace("\n", " "))
        elif r["tokens"] > CFG["max_tokens"]:
            dropped["quá dài"] += 1
        else:
            kept.append(r)
    assert len({r["id"] for r in kept}) == len(kept), "trùng id"
    d = pd.DataFrame([{"kind": r["kind"], "group": r["group"], "tokens": r["tokens"], "words": len(r["answer"].split()), "q_words": len(r["question"].split())} for r in kept])
    m = {"n": len(kept), "kinds": {k: {"mau": len(g), "cau_hoi": int(g.group.nunique()), "tu_cau_hoi": float(g.q_words.median()), "tu_tra_loi": float(g.words.median())} for k, g in d.groupby("kind")},
         "cau_hoi": int(d.group.nunique()), "tra_loi_duoc": round(float(d.kind.isin(["that", "tieu_de"]).mean()), 4), "dropped": dict(dropped),
         "so_dieu_luat": len({g for r in kept for g in r["gold"]}), "tokens": {k: float(np.percentile(d.tokens, p)) for k, p in (("trung_vi", 50), ("p90", 90), ("max", 100))}, "tong_token": int(d.tokens.sum())}
    if limit is None:
        write_jsonl([{k: v for k, v in r.items() if k != "tokens"} for r in kept], path("processed") / f"answer_train{TAG}.jsonl")
        write_json(m, path("report_data") / f"step-06.4{TAG.replace('_', '-')}-train.json")
        if V3:
            write_jsonl(pair_questions(con, store, rng), path("processed") / "answer_pairs.jsonl")
    print(m)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số dòng câu thật viết tay (chạy thử, không ghi file)")
    main(ap.parse_args().limit)
