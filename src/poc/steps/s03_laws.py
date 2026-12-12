"""Bước 6.1 (local) — dựng kho điều luật trong một file SQLite và đo phần tìm kiếm, chưa nối vào model.

Tìm kiếm = từ khoá (FTS5) ghép với nghĩa (vector câu, chạy CPU). Cách tìm được chọn trên câu hỏi của tập train; tập thử chỉ dùng để đo.
Input : trang văn bản công khai của vanban.org (≤ 1 trang / 2 giây, có cache), configs/poc.yaml (laws)
        data/processed/{sft_train,eval_dev}.jsonl, data/interim/hdpl_units.parquet, reports/data/step-06.1-nhan-cau-that.json (nhãn câu hỏi thật)
Output: data/processed/search_questions.jsonl   (các câu hỏi dùng để đo)
        data/processed/laws.db   (bảng dieu_luat: mỗi dòng một Điều, cột vec là vector các khoản; dieu_luat_fts: chỉ mục từ khoá của bảng đó)
        reports/data/step-06.1.json, reports/figures/step-06.1-tim-kiem.png

Chạy: uv run python -m poc.steps.s03_laws [--limit 20]   (--limit = số câu mỗi tập khi đo)
"""
import argparse
import html
import json
import random
import re
import sqlite3
import time
import unicodedata
from collections import Counter
from functools import lru_cache

import matplotlib
import numpy as np
import onnxruntime as ort
import pandas as pd
import requests
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from poc.common.charts import INK, INK2, style, vn
from poc.common.config import load_config, path
from poc.common.io import read_jsonl, write_json, write_jsonl
from poc.common.legal import ARTICLE_BEFORE, raw_citations

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CFG = load_config()["laws"]
SEED = load_config()["seed"]
DB = path("processed") / "laws.db"

# ---------- giá trị giả cho câu hỏi đã ẩn danh ----------
FAKE_NAMES = ["Nguyễn Văn An", "Trần Thị Bình", "Lê Hoàng Cường", "Phạm Thị Dung", "Hoàng Minh Đức", "Vũ Thị Hà",
              "Đặng Quốc Huy", "Bùi Thị Lan", "Đỗ Văn Long", "Ngô Thị Mai", "Dương Thanh Nam", "Lý Thị Oanh"]
TOKENS = {"TÊN", "MÃ_BHXH", "CCCD", "CMND", "SĐT", "EMAIL", "MÃ_THẺ_BHYT", "SỐ_HỒ_SƠ", "NGÀY_SINH", "STK", "MÃ_KHÁC", "SỐ_QUYẾT_ĐỊNH", "SỐ_NHÀ"}


def fake_value(token: str, rng: random.Random) -> str:
    """Giá trị giả trông tự nhiên cho một token ẩn danh ("MÃ_BHXH" → 10 chữ số…)."""
    digits = lambda n: "".join(rng.choice("0123456789") for _ in range(n))
    return {
        "TÊN": rng.choice(FAKE_NAMES), "MÃ_BHXH": rng.choice(["79", "01", "48", "31"]) + digits(8), "CCCD": "0" + digits(11),
        "CMND": digits(9), "SĐT": "09" + digits(8), "EMAIL": "nguoidung@example.com", "MÃ_THẺ_BHYT": rng.choice(["GD", "DN", "HS"]) + "4" + digits(12),
        "SỐ_HỒ_SƠ": f"{digits(5)}/2024/{digits(5)}", "NGÀY_SINH": f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(1960, 2003)}",
        "STK": digits(12), "MÃ_KHÁC": digits(11), "SỐ_QUYẾT_ĐỊNH": f"{digits(4)}/QĐ-BHXH", "SỐ_NHÀ": f"{rng.randint(1, 300)}/{rng.randint(1, 20)}",
    }[token]


def pseudonymize(text: str, rng: random.Random) -> str:
    """Thay các token ẩn danh "[MÃ_BHXH]"… trong câu hỏi bằng giá trị giả."""
    # Token lạ này là tín hiệu "câu tra hồ sơ" mà người hỏi thật không bao giờ gõ
    # → thay bằng giá trị giả trông tự nhiên để model nhận đầu vào giống người thật.
    return re.sub(r"\[([A-ZĐÃÀ-Ỹ_]+)\]", lambda m: fake_value(m.group(1), rng) if m.group(1) in TOKENS else m.group(0), text)


# ---------- vector câu ----------
@lru_cache
def encoder() -> tuple[Tokenizer, ort.InferenceSession]:
    """Nạp tokenizer và model vector câu (ONNX, CPU), một lần mỗi tiến trình."""
    get = lambda name: hf_hub_download(CFG["embed_model"], f"onnx/{name}")
    tok = Tokenizer.from_file(get("tokenizer.json"))
    tok.enable_truncation(512)
    tok.enable_padding(pad_id=1, pad_token="<pad>")
    return tok, ort.InferenceSession(get("model.onnx"), providers=["CPUExecutionProvider"])


def embed(texts: list[str]) -> np.ndarray:
    """Các đoạn chữ → vector độ dài 1 (float32).
    Lưu ý: họ e5 cần tiền tố "query: " cho câu hỏi và "passage: " cho tài liệu."""
    tok, sess = encoder()
    out = []
    for b in range(0, len(texts), 16):
        enc = tok.encode_batch(texts[b:b + 16])
        ids, mask = np.array([e.ids for e in enc]), np.array([e.attention_mask for e in enc])
        h = sess.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
        v = (h * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
    return np.concatenate(out).astype(np.float32)


def passages(r: dict) -> list[str]:
    """Các đoạn đem đi mã hoá của một điều: riêng tiêu đề, rồi từng khoản kèm tiêu đề.
    Lưu ý: tách theo khoản vì điều dài vượt 512 token, và câu hỏi thường chỉ ứng với một khoản."""
    head = f"passage: {r['van_ban']}. {r['chuong'].capitalize()}. {r['tieu_de']}."
    return [head] + [f"{head} {p}" for p in re.split(r"\n(?=\d+[a-z]?\. )", r["noi_dung"])]


# ---------- dựng kho ----------
# Đọc lần lượt theo thứ tự trên trang: tiêu đề chương/mục, rồi các điều nằm trong đó.
BLOCK = re.compile(r'class="vbd2-chuong-so">(?P<so>.*?)</span>\s*<span class="vbd2-chuong-ten">(?P<ten>.*?)</span>'
                   r'|<section class="vbd2-dieu[^>]*id="dieu-(?P<dieu>\d+)"[^>]*>(?P<body>.*?)</section>', re.S)
TITLE = re.compile(r'<h[345][^>]*class="vbd2-dieu-title.*?</h[345]>', re.S)
# Phần vanban.org tự thêm vào giữa điều luật: nút bấm, nhãn "14 bản án áp dụng", nhãn "Sửa đổi bởi …" → không phải nguyên văn.
SITE_EXTRA = re.compile(r'<button.*?</button>|<a class="vbd2-(?:chg|ctx-chip)".*?</a>', re.S)


def fetch(page: str) -> str:
    """Lấy HTML một trang văn bản: đọc cache nếu đã tải, không thì tải rồi lưu vào data/raw/laws/."""
    f = path("raw") / "laws" / f"{page}.html"
    if not f.exists():
        time.sleep(CFG["delay_seconds"])
        r = requests.get(CFG["base_url"] + page, timeout=60)
        r.raise_for_status()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(r.text, encoding="utf-8")
    return f.read_text(encoding="utf-8")


def to_text(s: str) -> str:
    """HTML của một đoạn luật → chữ, mỗi khoản/điểm một dòng.
    Lưu ý: bỏ số chú thích "[5]" của văn bản hợp nhất."""
    s = re.sub(r"\s+", " ", SITE_EXTRA.sub("", s))
    s = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</p>|</div>|<br\s*/?>", "\n", s)))
    s = re.sub(r"\s*\[\d+\]", "", unicodedata.normalize("NFC", s))
    return "\n".join(l for l in (re.sub(r"\s+", " ", x).strip() for x in s.split("\n")) if l)


def parse_articles(doc: dict) -> list[dict]:
    """Tách một văn bản thành các Điều, áp các sửa đổi ghi tay trong config.
    Lưu ý: dừng ngay nếu thiếu điều hoặc câu cần sửa không còn trên trang, để không âm thầm dùng nội dung sai."""
    chuong, muc, rows = "", "", []
    for m in BLOCK.finditer(fetch(doc["page"])):
        if m["so"]:
            name = f"{to_text(m['so'])}. {to_text(m['ten'])}"
            chuong, muc = (chuong, name) if name.startswith("Mục") else (name, "")
            continue
        title = TITLE.search(m["body"])
        rows.append({"van_ban": doc["van_ban"], "so_hieu": doc["so_hieu"], "chuong": " > ".join(x for x in (chuong, muc) if x),
                     "dieu": int(m["dieu"]), "tieu_de": re.sub(r"^Điều \d+\.\s*", "", to_text(title[0])),
                     "noi_dung": to_text(m["body"][title.end():]), "hieu_luc_tu": str(doc["hieu_luc_tu"]), "hieu_luc_den": None,
                     "nguon": f"{CFG['base_url']}{doc['page']}#dieu-{m['dieu']}"})
    assert [r["dieu"] for r in rows] == list(range(1, doc["n_articles"] + 1)), f"{doc['van_ban']}: thiếu hoặc lệch thứ tự điều"
    for p in doc.get("patches", []):
        r = rows[p["dieu"] - 1]
        assert p["old"] in r["noi_dung"], f"Điều {p['dieu']}: không thấy câu cần sửa, kiểm tra lại trang nguồn"
        r["noi_dung"] = r["noi_dung"].replace(p["old"], p["new"])
    return [r for r in rows if r["dieu"] not in doc.get("skip", [])]


def build_db() -> list[dict]:
    """Dựng lại toàn bộ laws.db từ các văn bản trong config; trả về các điều đã ghi."""
    rows = [r for d in CFG["docs"] for r in parse_articles(d)]
    for r in rows:
        r["vec"] = embed(passages(r)).tobytes()
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE dieu_luat (id INTEGER PRIMARY KEY, van_ban TEXT, so_hieu TEXT, chuong TEXT, dieu INTEGER, tieu_de TEXT, "
                "noi_dung TEXT, hieu_luc_tu TEXT, hieu_luc_den TEXT, nguon TEXT, vec BLOB)")
    cols = list(rows[0])
    con.executemany(f"INSERT INTO dieu_luat ({','.join(cols)}) VALUES ({','.join(':' + c for c in cols)})", rows)
    # Giữ dấu tiếng Việt khi lập chỉ mục: bỏ dấu thì "hưu", "hữu", "hứu" thành một từ.
    con.execute("CREATE VIRTUAL TABLE dieu_luat_fts USING fts5(tieu_de, chuong, noi_dung, content='dieu_luat', content_rowid='id', "
                "tokenize='unicode61 remove_diacritics 0')")
    con.execute("INSERT INTO dieu_luat_fts(dieu_luat_fts) VALUES ('rebuild')")
    con.commit()
    con.close()
    return rows


# ---------- tìm kiếm ----------
# Viết tắt và cách nói của người hỏi → từ trong luật. Nhóm đầu thay thẳng, nhóm sau thêm từ của luật vào cuối câu hỏi.
ABBREV = [(r"\bbhxh\b", "bảo hiểm xã hội"), (r"\bbhyt\b", "bảo hiểm y tế"), (r"\bbhtn\b", "bảo hiểm thất nghiệp"), (r"\bnlđ\b|\bnld\b", "người lao động"),
          (r"\bnsdlđ\b|\bnsdld\b|\bchủ sử dụng lao động\b", "người sử dụng lao động"), (r"\bhđlđ\b|\bhdld\b", "hợp đồng lao động"), (r"\b(?:1|01) ?lần\b", "một lần")]
EVERYDAY = [(r"\brút\b.{0,30}\bbảo hiểm|rút một lần|(?:nhận|lấy|lãnh|lĩnh)\b.{0,25}\bmột lần", "hưởng bảo hiểm xã hội một lần"),
            (r"nghỉ đẻ|sinh em bé|sinh bé|nghỉ sinh|sinh con|mang thai|có bầu", "thai sản"), (r"nghỉ phép|phép năm", "nghỉ hằng năm"),
            (r"tăng ca|làm ngoài giờ|\bot\b", "làm thêm giờ"), (r"đuổi việc|cho thôi việc|sa thải", "sa thải chấm dứt hợp đồng lao động"),
            (r"nghỉ việc|thôi việc|nghỉ ngang", "chấm dứt hợp đồng lao động"), (r"\bcông ty\b|\bcty\b|doanh nghiệp", "người sử dụng lao động"),
            (r"về hưu|nghỉ hưu|hưu trí|đủ tuổi", "lương hưu tuổi nghỉ hưu"), (r"\bmất\b.{0,15}(?:tháng|ngày|năm)|qua đời|\bchết\b|ma chay", "tử tuất mai táng"),
            (r"giấy tờ|thủ tục", "hồ sơ đề nghị"), (r"thưởng tết|lương tháng 13", "thưởng")]
# Từ chào hỏi, từ đệm: hiếm trong luật nên nếu để lại, BM25 coi là từ rất quan trọng.
STOP = set("em e anh chị ạ à ơi xin chào kính gửi gởi cảm ơn cám cho hỏi tôi mình tư vấn giúp giải đáp mong nhờ muốn biết là thì và của có không ko k được đc dc bị ở "
           "như nào thế gì sao bao nhiêu hay các những một với về từ đến này đó khi nếu vậy để trong theo mà cũng đã đang sẽ rồi ra vào nên do vì tại trên dưới nhưng "
           "hiện nay cần phải làm năm tháng ngày lắm chưa quý cơ quan ai đâu luật sư".split())


def fts_query(question: str) -> str:
    """Câu hỏi → truy vấn FTS5: các âm tiết và các cặp âm tiết liền nhau, nối bằng OR.
    Lưu ý: cần cặp âm tiết vì từ tiếng Việt thường gồm hai âm tiết ("thử việc" khác "việc")."""
    q = unicodedata.normalize("NFC", question).lower()
    for pat, rep in ABBREV:
        q = re.sub(pat, rep, q)
    q += "." + ".".join(rep for pat, rep in EVERYDAY if re.search(pat, q))
    terms = []
    for seg in re.split(r"[^\w\s]+", q):
        w = [x for x in seg.split() if not re.search(r"\d", x)]
        terms += [f'"{x}"' for x in w if x not in STOP]
        terms += [f'"{a} {b}"' for a, b in zip(w, w[1:]) if a not in STOP and b not in STOP]
    return " OR ".join(dict.fromkeys(terms))


def by_keyword(con: sqlite3.Connection, question: str) -> list[int]:
    """Id 50 điều khớp từ khoá nhất (BM25, tiêu đề điều nặng gấp 5 lần nội dung)."""
    q = fts_query(question)
    return [i for i, in con.execute("SELECT rowid FROM dieu_luat_fts WHERE dieu_luat_fts MATCH ? ORDER BY bm25(dieu_luat_fts, 5, 1, 1) LIMIT 50", (q,))] if q else []


@lru_cache
def load_vectors(con: sqlite3.Connection) -> tuple[np.ndarray, np.ndarray]:
    """Mọi vector trong kho và id điều của từng vector."""
    rows = [(i, np.frombuffer(v, np.float32).reshape(-1, 384)) for i, v in con.execute("SELECT id, vec FROM dieu_luat ORDER BY id")]
    return np.concatenate([v for _, v in rows]), np.repeat([i for i, _ in rows], [len(v) for _, v in rows])


def by_meaning(con: sqlite3.Connection, question: str) -> list[int]:
    """Id 50 điều gần nghĩa nhất; điểm của một điều là điểm của khoản giống câu hỏi nhất."""
    vecs, owner = load_vectors(con)
    order = owner[np.argsort(-(vecs @ embed([f"query: {question}"])[0]))]
    return list(dict.fromkeys(order.tolist()))[:50]


def merge(*rankings: list[int]) -> list[int]:
    """Ghép nhiều bảng xếp hạng thành một (reciprocal rank fusion): điều đứng cao ở cả hai cách tìm được đẩy lên đầu."""
    s = Counter()
    for r in rankings:
        for i, x in enumerate(r):
            s[x] += 1 / (10 + i + 1)
    return [x for x, _ in s.most_common()]


def search(con: sqlite3.Connection, question: str, k: int = CFG["top_k"]) -> list[dict]:
    """k điều luật phù hợp nhất với câu hỏi (ghép kết quả tìm theo nghĩa và theo từ khoá), điều phù hợp nhất đứng đầu."""
    ranks = [by_meaning(con, question), by_keyword(con, question)]
    cols = "van_ban, so_hieu, chuong, dieu, tieu_de, noi_dung, hieu_luc_tu, nguon"
    return [dict(zip(cols.split(", "), con.execute(f"SELECT {cols} FROM dieu_luat WHERE id = ?", (i,)).fetchone()))
            for i in merge(*ranks)[:k]]


# ---------- đo phần tìm kiếm ----------
KS = [1, 3, 5, 10]
SETS = {"train": ("Câu train (dùng để chọn cách tìm)", "#a0a0a0"), "tieu_de": ("Tập thử: câu kiểu tiêu đề", "#257de0"), "cau_that": ("Tập thử: câu hỏi thật", "#f47230")}
LAW_KEYS = {"bảo hiểm xã hội|2024": "41/2024/QH15", "41/2024/QH15": "41/2024/QH15", "lao động|2019": "45/2019/QH14", "45/2019/QH14": "45/2019/QH14"}


def key(r: dict) -> str:
    """Mã của một điều để so với đáp án, vd. "41/2024/QH15#70"."""
    return f"{r['so_hieu']}#{r['dieu']}"


def gold_articles(answer: str) -> set[str]:
    """Các điều thuộc hai luật trong kho được đáp án trích dẫn."""
    out = set()
    for c in raw_citations(answer):
        law = LAW_KEYS.get(c.get("so") or f"{c['name']}|{c['year']}")
        a = ARTICLE_BEFORE.search(answer[max(0, c["start"] - 25):c["start"]])
        if law and a:
            out.add(f"{law}#{a[1]}")
    return out


def article_ids(con: sqlite3.Connection) -> dict[int, str]:
    """Id trong kho → mã điều."""
    return {i: f"{s}#{d}" for i, s, d in con.execute("SELECT id, so_hieu, dieu FROM dieu_luat")}


def eval_sets(have: set[str]) -> dict[str, list[dict]]:
    """Các tập câu hỏi {id, q, gold}: train và that_chon để chọn cách tìm, tieu_de và cau_that (thuộc tập thử) để đo.
    Lưu ý: chỉ giữ câu có ít nhất một điều đúng nằm trong kho, nên đây là chất lượng tìm kiếm, không phải độ phủ của kho."""
    ref = pd.read_parquet(path("interim") / "hdpl_units.parquet", columns=["unit_id", "answer"]).set_index("unit_id").answer
    dev = {r["meta"]["id"]: r for r in read_jsonl(path("processed") / "eval_dev.jsonl")}
    labels = json.loads((path("report_data") / "step-06.1-nhan-cau-that.json").read_text(encoding="utf-8"))
    extra = pd.read_parquet(path("processed") / "bhxh_extra.parquet", columns=["id", "question"]).astype(str).set_index("id").question
    rng = random.Random(SEED)
    sets = {"train": [(f"train-{i}", r["messages"][1]["content"], gold_articles(r["messages"][2]["content"]))
                      for i, r in enumerate(read_jsonl(path("processed") / "sft_train.jsonl")) if r["meta"]["kind"] == "answer"],
            "tieu_de": [(i, r["messages"][1]["content"], gold_articles(ref[i])) for i, r in dev.items() if r["meta"]["kind"] == "tieu_de"],
            "cau_that": [(i, dev[i]["messages"][1]["content"], set(g)) for i, g in labels["labels"].items()],
            "that_chon": [(i, pseudonymize(extra[i], rng), set(g)) for i, g in labels["labels_chon"].items()]}
    return {s: [{"id": i, "q": q, "gold": g & have} for i, q, g in rows if g & have] for s, rows in sets.items()}


def evaluate(con: sqlite3.Connection, sets: dict[str, list[dict]], limit: int | None) -> dict:
    """Đo tỉ lệ câu có điều đúng trong k kết quả đầu trên từng tập, kèm danh sách câu trượt của tập thử.
    Đo thêm riêng từ khoá và riêng nghĩa để biết ghép hai cách có đáng không."""
    ids = article_ids(con)
    hit_one = lambda found, gold: any(ids[i] in gold for i in found[:CFG["top_k"]])
    rng = np.random.default_rng(SEED)
    out = {}
    for name, rows in sets.items():
        rows, ranks, misses, words, t0 = rows[:limit], [], [], [], time.time()
        for q, gold in ((r["q"], r["gold"]) for r in rows):
            found = search(con, q, max(KS))
            rank = next((i + 1 for i, r in enumerate(found) if key(r) in gold), None)
            ranks.append(rank or 999)
            words.append(sum(len(r["noi_dung"].split()) for r in found[:CFG["top_k"]]))
            if name != "train" and ranks[-1] > CFG["top_k"]:
                misses.append({"cau_hoi": q[:300], "dieu_dung": sorted(gold), "hang": rank, "tim_thay": [f"{key(r)} {r['tieu_de']}" for r in found[:CFG["top_k"]]]})
        ms = (time.time() - t0) / len(rows) * 1000
        alone = {m: round(float(np.mean([hit_one(f(con, r["q"]), r["gold"]) for r in rows])), 4) for m, f in (("tu_khoa", by_keyword), ("nghia", by_meaning))}
        r = np.array(ranks)
        boot = [(rng.choice(r, len(r)) <= CFG["top_k"]).mean() for _ in range(1000)]
        out[name] = {"n": len(r), "hit": {k: round(float((r <= k).mean()), 4) for k in KS}, "hit_top_k_rieng": alone, "ci_top_k": [round(float(x), 4) for x in np.percentile(boot, [2.5, 97.5])],
                     "ms_moi_cau": round(ms, 1), "so_tu_top_k": {"trung_vi": float(np.median(words)), "p90": float(np.percentile(words, 90)), "max": max(words)},
                     "cau_truot": misses}
    return out


def plot(res: dict) -> None:
    """Cột nhóm: tỉ lệ câu có điều đúng trong 1, 3, 5, 10 kết quả đầu, ba tập câu hỏi."""
    fig, ax = plt.subplots(figsize=(9, 4.8))
    w = 0.26
    for j, (s, (label, color)) in enumerate(SETS.items()):
        for i, k in enumerate(KS):
            v = res[s]["hit"][k] * 100
            ax.bar(i + (j - 1) * w, v, width=w * 0.92, color=color, label=f"{label}, {res[s]['n']} câu" if i == 0 else None)
            ax.text(i + (j - 1) * w, v + 1.2, vn(v), ha="center", fontsize=8, color=INK)
    target = CFG["hit_target"] * 100
    ax.axhline(target, color=INK2, lw=1, ls="--", zorder=0, label=f"Ngưỡng {vn(target)}%, xét ở {CFG['top_k']} kết quả đầu")
    ax.set_xticks(range(len(KS)), [f"{k} kết quả đầu" for k in KS])
    ax.set_ylim(0, 108)
    style(ax, "Điều luật đúng có nằm trong kết quả tìm kiếm không?", ylabel="Tỉ lệ câu tìm thấy điều đúng (%)")
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    fig.tight_layout()
    fig.savefig(path("figures") / "step-06.1-tim-kiem.png", dpi=150)
    plt.close(fig)


def main(limit: int | None) -> None:
    """Dựng kho, đo phần tìm kiếm, ghi số liệu và biểu đồ."""
    rows = build_db()
    words = [len(r["noi_dung"].split()) for r in rows]
    con = sqlite3.connect(DB)
    sets = eval_sets(set(article_ids(con).values()))
    write_jsonl(({"id": r["id"], "set": s, "question": r["q"]} for s, rs in sets.items() for r in rs), path("processed") / "search_questions.jsonl")
    res = evaluate(con, sets, limit)
    write_json({"kho": {"so_dieu": len(rows), "theo_van_ban": Counter(r["van_ban"] for r in rows), "dung_luong_mb": round(DB.stat().st_size / 1e6, 2),
                        "so_tu_moi_dieu": {"trung_vi": float(np.median(words)), "p90": float(np.percentile(words, 90)), "max": max(words)}},
                "tim_kiem": res}, path("report_data") / "step-06.1.json")
    plot(res)
    for s, r in res.items():
        print(f"{s}: {r['n']} câu, hit {r['hit']}, CI@{CFG['top_k']} {r['ci_top_k']}, riêng {r['hit_top_k_rieng']}, {r['ms_moi_cau']} ms/câu, số từ {r['so_tu_top_k']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi tập khi đo (chạy thử)")
    main(ap.parse_args().limit)
