"""Bước 2 — thu thập tập test thực tế từ cổng hỏi đáp BHXH Việt Nam (baohiemxahoi.gov.vn/hoidap).

Lấy mẫu đều mỗi lĩnh vực các câu "Đã trả lời" trong khoảng thời gian cấu hình, ẩn danh câu hỏi + câu trả lời,
phân loại kiểu câu trả lời (chinh_sach / tra_ho_so / chuyen_noi_khac) bằng luật đơn giản.

Input : trang công khai của cổng BHXH (≤ 1 request/giây)
Output: data/raw/bhxh/{list,detail}/*.html   (bản thô có thông tin cá nhân — không đưa đi đâu, đồng thời là cache để chạy tiếp)
        data/processed/bhxh_test.parquet        (đã ẩn danh)
        reports/data/step-02.json, reports/figures/step-02-*.png

Chạy: uv run python -m poc.steps.s02_collect_bhxh [--limit 5]   (--limit = số câu mỗi lĩnh vực)
"""
import argparse
import html
import random
import re
import threading
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import matplotlib
import pandas as pd
import requests

from poc.common.charts import INK, INK2, style, vn
from poc.common.config import load_config, path
from poc.common.io import write_step_metrics
from poc.common.text import LEGAL_REF, join_broken_lines

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CFG = load_config()["bhxh"]
SEED = load_config()["seed"]
RAW = path("raw") / "bhxh"
SERIES = {"chinh_sach": "#257de0", "tra_ho_so": "#f47230", "chuyen_noi_khac": "#00b894"}
TYPE_LABEL = {"chinh_sach": "Giải thích chính sách", "tra_ho_so": "Tra hồ sơ cá nhân", "chuyen_noi_khac": "Chuyển nơi khác"}

# ---------- tải trang ----------
STATS = Counter()
_last_request = [0.0]
_rate_lock = threading.Lock()
# Server trả mỗi trang mất ~4 giây; tải tuần tự chỉ được 0,25 trang/giây. Cho 3 luồng chạy song song
# nhưng mọi luồng chung một khoá giãn cách → tốc độ gửi vẫn ≤ 1 request/giây như quy định.
WORKERS = 3


def fetch(url: str, cache_name: str) -> str:
    """Lấy HTML một trang: đọc cache nếu đã tải, không thì tải (retry 4 lần, backoff) rồi lưu cache.
    Lưu ý: mọi luồng chung một khoá giãn cách ≥ delay_seconds; hết lượt thử thì trả "" (không raise)."""
    f = RAW / cache_name
    if f.exists():
        STATS["cached"] += 1
        return f.read_text(encoding="utf-8")
    for attempt in range(4):
        with _rate_lock:
            wait = CFG["delay_seconds"] - (time.time() - _last_request[0])
            if wait > 0:
                time.sleep(wait)
            _last_request[0] = time.time()
        try:
            r = requests.get(url, headers={"User-Agent": CFG["user_agent"]}, timeout=60)
            r.raise_for_status()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(r.text, encoding="utf-8")
            STATS["fetched"] += 1
            return r.text
        except requests.RequestException:
            STATS["errors"] += 1
            time.sleep(2 ** (attempt + 1))
    return ""


def text_lines(s: str) -> list[str]:
    """HTML → danh sách dòng chữ (bỏ script/style, chuẩn hoá Unicode NFC, bỏ dòng trống)."""
    s = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "\n", s))
    return [l.strip() for l in unicodedata.normalize("NFC", s).split("\n") if l.strip()]


def parse_list(s: str) -> tuple[int, list[dict]]:
    """Đọc trang danh sách → (số trang cuối, [{id, status}] các câu hỏi trên trang).
    Lưu ý: trang danh sách không có câu trả lời — phải tải trang chi tiết."""
    last = re.findall(r"Page=(\d+)\">Cuối", s)
    items, seen = [], set()
    for blk in s.split('class="col-xs-12 none-padding item-vanban"')[1:]:
        m = re.search(r"\?ItemID=(\d+)\"", blk)
        status = re.search(r"Trạng thái:\s*</[^>]+>\s*(?:<[^>]+>\s*)*([^<]+)", blk)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            items.append({"id": m.group(1), "status": html.unescape(status.group(1)).strip() if status else ""})
    return (int(last[0]) if last else 1), items


def parse_detail(s: str) -> dict:
    """Đọc trang chi tiết → người gửi, lĩnh vực, trạng thái, ngày gửi/trả lời, các dòng câu hỏi và câu trả lời.
    Lưu ý: cắt bỏ từ "DANH MỤC HỎI ĐÁP" trở xuống — phần đó không thuộc câu hỏi đang đọc."""
    L = text_lines(s)
    L = L[:L.index("DANH MỤC HỎI ĐÁP")] if "DANH MỤC HỎI ĐÁP" in L else L

    def after(key):
        """Giá trị sau nhãn `key`: cùng dòng, hoặc dòng kế tiếp nếu nhãn đứng riêng."""
        for k, l in enumerate(L):
            if l.startswith(key):
                return l[len(key):].strip() or (L[k + 1] if k + 1 < len(L) else "")
        return ""

    def between(start, end):
        """Các dòng nằm giữa dòng `start` và dòng `end` (tới hết trang nếu không có `end`)."""
        if start not in L:
            return []
        i = L.index(start) + 1
        j = L.index(end) if end in L[i:] else len(L)
        return L[i:j]

    return {"sender": after("Người gửi:"), "field": after("Lĩnh vực:"), "status": after("Trạng thái:"),
            "asked": after("Ngày gửi:"), "answered": after("Ngày trả lời:"),
            "question": between("Nội dung câu hỏi:", "Trả lời câu hỏi"), "answer": between("Câu trả lời:", None)}


def collect_category(cate: int, k: int) -> list[dict]:
    """Lấy k câu đã trả lời của một lĩnh vực, kèm nội dung trang chi tiết.
    Lưu ý: chọn ngẫu nhiên trang danh sách (đã lọc thời gian), mỗi trang ≤ per_page câu để mẫu không dồn vào vài trang."""
    q = f"{CFG['base_url']}?CateID={cate}&FromDate={CFG['from_date']}&ToDate={CFG['to_date']}"
    last, _ = parse_list(fetch(f"{q}&Page=1", f"list/{cate}-1.html"))
    rng = random.Random(SEED + cate)
    pages = rng.sample(range(1, last + 1), min(last, CFG["max_list_pages"]))
    picked = []
    with ThreadPoolExecutor(WORKERS) as pool:
        for i in range(0, len(pages), WORKERS):
            batch = pages[i:i + WORKERS]
            for s in pool.map(lambda p: fetch(f"{q}&Page={p}", f"list/{cate}-{p}.html"), batch):
                answered = [x["id"] for x in parse_list(s)[1] if x["status"] == "Đã trả lời"]
                picked += rng.sample(answered, min(CFG["per_page"], len(answered)))
            STATS["list_pages"] += len(batch)
            if len(picked) >= k:
                break
        ids = picked[:k]
        pages_html = pool.map(lambda i: fetch(f"{CFG['base_url']}?ItemID={i}", f"detail/{i}.html"), ids)
        rows = [{"id": i, "category_id": cate, **parse_detail(h)} for i, h in zip(ids, pages_html)]
    STATS["detail_pages"] += len(rows)
    return rows


# ---------- ẩn danh ----------
UP = "A-ZÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
LOW = "a-zàáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
NAME = rf"[{UP}][{UP}{LOW}]*(?:\s+[{UP}][{UP}{LOW}]*){{0,4}}"
NAME_INTRO = re.compile(
    rf"(?i:\b(?:tôi|em|e|mình|cháu)\s+tên(?:\s+là)?|\btên\s+(?:tôi|em|mình)(?:\s+là)?|\b(?:tôi|em|mình)\s+là|\bhọ(?:\s+và)?\s+tên|\btên\s*:|\bcho\s+kết\s+quả)\s*:?\s*({NAME})")  # "cho kết quả <tên>": câu trả lời tra hồ sơ của BHXH
# Sau "tên là"/"tên:" người dân hay gõ thường, lẫn hoa thường ("tôi tên là thanh vân", "tên là thị Mỹ loan") → nhận mọi kiểu chữ, tối đa 4 từ, dừng ở dấu câu/số.
NAME_LOWER = re.compile(rf"(?i:\btên(?:\s+(?:tôi|em|mình))?\s+là|\btên\s*:)\s*([{UP}{LOW}]+(?:\s+[{UP}{LOW}]+){{1,3}})(?=\s*[,.;:()\d]|\s*$)")
NAME_TEN = re.compile(rf"(?i:\btên(?:\s+(?:tôi|em|mình))?(?:\s+là)?\s*:?)\s*({NAME})")  # sau chữ "tên" thì 1 từ cũng là tên ("em tên là Hồng")
HONORIFIC = re.compile(rf"(?i:\b(?:ông|bà|anh|chị|cô|chú|bác|cháu))\s+({NAME})")
# Từ viết hoa đứng sau "ông/bà/anh/chị" nhưng không phải tên: địa danh ("Bà Rịa", "Hai Bà Trưng"), đại từ ("Anh Chị cho em hỏi"), cơ quan.
NOT_NAME = {"Chị", "Anh", "Em", "Ông", "Bà", "Cô", "Chú", "Bác", "Cháu", "Tôi", "Mình", "Bạn", "Cho", "Xin", "Kính", "Rịa", "Chiểu",
            "Đen", "Trưng", "Triệu", "Bảo", "Nhà", "Bộ", "Sở", "Phòng", "Công", "Tổng", "Trung", "Ủy", "UBND", "BHXH", "BHYT", "BHTN",
            "Mã", "Số", "Sổ", "Người", "Nội", "Nhờ", "Theo", "Tại", "Hiện", "Nay", "Khi", "Do", "Vì", "Nếu", "Trường"}
# Từ hay bị dính vào cuối tên ("Phạm Hoàng Dũng Xin cho hỏi", "HỒ MINH SẮC Mã số…") → cắt tên tại đây.
TRAIL_STOP = {"xin", "mã", "số", "sô", "sổ", "cccd", "cmnd", "dob", "sinh", "ns", "bhxh", "bhyt", "ms", "sđt", "đt", "email", "địa", "hiện", "tôi", "em", "ngày"}
# Ô "Người gửi" là chữ tự do: có người ghi "Quá trình tham gia", "TƯ VẤN GIÚP", "Ẩn danh". Tên nhiều chữ bị thay ở mọi chỗ
# (không phân biệt hoa thường) nên phải loại các cụm chứa từ thường gặp, nếu không sẽ xoá nhầm "quá trình tham gia" trong câu trả lời.
COMMON_WORDS = {"quá", "trình", "tham", "gia", "tư", "vấn", "giúp", "ẩn", "danh", "hỏi", "hiểm", "cho", "về", "của", "và",
                "là", "có", "không", "đóng", "hưởng", "chế", "độ", "thẻ", "sổ", "sơ", "người", "lao", "động"}  # không gồm "Hồ", "Bảo", "Được": là họ/tên
# Số điện thoại công khai của BHXH — giữ lại vì là thông tin chỉ đường mà model cần học.
PUBLIC_NUMBERS = {"19009068", "02437899999"}
NUM_L, NUM_R = r"(?<!\d)(?<!\d[.,])", r"(?!\d)(?![.,]\d)"  # biên của một dãy số: cho phép dấu chấm câu, không cắt vào số tiền "1.500.000"
PII_RULES = [  # thứ tự quan trọng: mẫu dài/cụ thể trước để không bị luật số chung "ăn" mất
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("MÃ_THẺ_BHYT", re.compile(r"\b[A-Za-z]{2}\s?\d{13}\b")),
    # Số hồ sơ dạng "77083/2024/07903", "08092.G/2021/03604" — khác số văn bản luật ("58/2014/QH13") ở phần đuôi toàn chữ số.
    ("SỐ_HỒ_SƠ", re.compile(r"\b\d{3,6}(?:\.[A-Za-z]{1,3})?/\d{4}/\d{3,6}\b|(?i:(?:số|mã)\s+hồ\s+sơ|hồ\s+sơ\s+số|số\s+biên\s+nhận)(?:\s+(?:của\s+\w+|là))*\s*:?\s*[\w./-]*\d[\w./-]*")),
    # Quyết định cá nhân ("7920TN1L016/QĐ-BHXH", "161321/QĐ-SLĐTBXH") ≠ văn bản quy phạm ("166/QĐ-BHXH", ≤ 4 chữ số).
    ("SỐ_QUYẾT_ĐỊNH", re.compile(r"\b(?:\d+[A-Za-z]\w*|\d{5,})/QĐ-[A-ZĐ-]+")),
    ("STK", re.compile(r"(?i:tài\s+khoản)(?:\s+số)?\s*:?\s*\d[\d\s./-]{6,}\d")),
    ("NGÀY_SINH", re.compile(r"(?i:sinh(?:\s+ngày)?|ngày\s+sinh|dob|ns)\s*:?\s*\d{1,2}[/.-]\d{1,2}[/.-]\d{4}")),
    # Số nhà nhiều cấp ("1056/2/25/27"): ≥ 3 dấu "/" nên không lẫn với ngày tháng.
    ("SỐ_NHÀ", re.compile(r"\b\d{1,4}[A-Za-z]?(?:/\d{1,4}[A-Za-z]?){3,}|(?i:số\s+nhà)\s*:?\s*\d[\w/-]*")),
    # Mã số người dân gõ có dấu cách ("87219 89884") — chỉ nhận khi đứng sau "mã/số/sổ …" để không bắt nhầm số liệu khác.
    ("MÃ_BHXH", re.compile(r"(?i:\b(?:mã|số|sổ|ms)(?:\s+(?:số|sổ|bhxh|bhyt|bảo|hiểm|xã|hội|của|tôi|em|mình|là))*\s*:?\s*)\d{2,6}(?:[\s.]\d{2,7}){1,3}(?![\d.,]\d|\d)")),
    # Số giấy tờ gõ tách nhóm ("CCCD 091 092 014496", "thẻ BHYT DN 4 48 481 602 1377") — nhận theo chữ dẫn trước.
    ("CCCD", re.compile(r"(?i:\b(?:cccd|cmnd|căn\s+cước(?:\s+công\s+dân)?|chứng\s+minh(?:\s+nhân\s+dân|\s+thư)?|định\s+danh)(?:\s+(?:số|của|tôi|em|mình|là))*\s*:?\s*)\d{2,6}(?:[\s.]\d{2,7}){1,4}(?!\d)")),
    ("MÃ_THẺ_BHYT", re.compile(r"(?i:\b(?:bhyt|bảo\s+hiểm\s+y\s+tế)(?:\s+(?:số|của|tôi|em|mình|là))*\s*:?\s*)[A-Za-z]{2}(?:\s?\d){13}(?!\d)")),
    ("SĐT", re.compile(NUM_L + r"(?:(?:\+84|0)[35789](?:[\s.]?\d){8}|02\d(?:[\s.]?\d){8})" + NUM_R)),
    ("CCCD", re.compile(NUM_L + r"\d{12}" + NUM_R)),
    ("MÃ_BHXH", re.compile(NUM_L + r"\d{10}" + NUM_R)),
    ("CMND", re.compile(NUM_L + r"\d{9}" + NUM_R)),
    ("MÃ_KHÁC", re.compile(NUM_L + r"(?:\d{11}|\d{13,})" + NUM_R)),  # mã quyết toán, mã giao dịch… gắn với một người
]
# Phần chữ dẫn trước giá trị được giữ lại để câu vẫn đọc được: "mã hồ sơ: [SỐ_HỒ_SƠ]".
KEEP_PREFIX = re.compile(r"^\D*?(?=(?:\b[A-Z]{2}\s?)?\d)")  # dừng trước mã chữ đầu thẻ BHYT ("DN 4…")
CONTEXT_LABELS = {"SỐ_HỒ_SƠ", "STK", "NGÀY_SINH", "SỐ_NHÀ", "MÃ_BHXH", "CCCD", "MÃ_THẺ_BHYT"}


def clean_name(n: str) -> str:
    tokens = []
    for tok in n.split("(")[0].replace(".", " ").split():
        if tok.casefold() in TRAIL_STOP or any(c.isdigit() for c in tok):
            break
        tokens.append(tok)
    if not tokens or tokens[0] in NOT_NAME or (len(tokens) > 1 and any(t.casefold() in COMMON_WORDS for t in tokens)):
        return ""
    return " ".join(tokens)


def find_names(texts: list[str], sender: str) -> set[str]:
    """Gom tên người cần ẩn: tên người gửi + tên tìm thấy trong văn bản ("tôi tên là…", "ông/bà …")."""
    found = [sender]
    for t in texts:
        found += [m.group(1) for m in NAME_INTRO.finditer(t) if len(m.group(1).split()) >= 2]
        found += [m.group(1) for rx in (NAME_TEN, NAME_LOWER, HONORIFIC) for m in rx.finditer(t)]
    return {c for n in found if len(c := clean_name(n)) >= 2}


def anonymize(text: str, names: set[str], counts: Counter) -> str:
    """Thay tên và thông tin cá nhân bằng token [LOẠI]; cộng số lần thay vào `counts` (sửa tại chỗ).
    Lưu ý: giữ nguyên số tổng đài BHXH công khai (PUBLIC_NUMBERS)."""
    # Tên dài trước để "Hồ Ngọc Thảnh" không bị thay dở thành "[TÊN] Thảnh".
    for n in sorted(names, key=len, reverse=True):
        if " " in n:
            text, c = re.subn(rf"(?<![{UP}{LOW}]){re.escape(n)}(?![{UP}{LOW}])", "[TÊN]", text, flags=re.I)
        else:
            # Tên một chữ ("Hồng", "Chi", "Hà") trùng với từ thường ("chi trả", "Hà Nội") → chỉ thay khi đứng sau "ông/bà/tên là…".
            text, c = re.subn(rf"(?i:(\b(?:ông|bà|anh|chị|cô|chú|bác|cháu|em|tên(?:\s+là)?\s*:?))\s+){re.escape(n)}(?![{UP}{LOW}])",
                              r"\1 [TÊN]", text)
        counts["TÊN"] += c
    for label, rx in PII_RULES:
        def repl(m, label=label):
            """Token thay cho một chỗ khớp; với CONTEXT_LABELS giữ lại chữ dẫn trước giá trị."""
            raw = m.group(0)
            if re.sub(r"\D", "", raw) in PUBLIC_NUMBERS:
                return raw
            if label == "SĐT":
                # Mã BHXH có thể bắt đầu bằng 0 (mã tỉnh 01–09) → xem chữ đứng trước để gán đúng loại.
                before = text[max(0, m.start() - 30):m.start()].lower()
                if re.search(r"mã|sổ|bhxh|bảo hiểm", before) and not re.search(r"điện thoại|sđt|đt|zalo|liên lạc", before):
                    label = "MÃ_BHXH"
            counts[label] += 1
            prefix = KEEP_PREFIX.match(raw).group(0) if label in CONTEXT_LABELS and re.match(r"\D", raw) else ""
            return f"{prefix}[{label}]"
        text = rx.sub(repl, text)
    return text


# Sau khi ẩn danh vẫn còn dãy số dài / email / "tên là X" → nghi sót, in ra để xem bằng mắt.
LEFTOVER = re.compile(rf"{NUM_L}\d{{9,}}{NUM_R}|\b\d{{2,6}}(?:\s\d{{2,7}}){{1,3}}\b|@\w|(?i:tên\s+là)\s*:?\s*[{UP}]")

# ---------- phân loại kiểu câu trả lời ----------
OUT_OF_SCOPE = re.compile(r"(?i:không\s+thuộc\s+(?:thẩm\s+quyền|phạm\s+vi|chức\s+năng))")
PERSONAL = re.compile(r"\[(?:MÃ_BHXH|SỐ_HỒ_SƠ|MÃ_THẺ_BHYT|STK|NGÀY_SINH|CCCD)\]|(?i:qua\s+(?:tra\s+cứu|rà\s+soát|kiểm\s+tra)|(?:kiểm\s+tra|tra\s+cứu|rà\s+soát)\s+(?:trên\s+)?(?:dữ\s+liệu|hệ\s+thống)|theo\s+dữ\s+liệu|(?:trên|theo|qua|rà\s+soát)\s+(?:hệ\s+thống\s+)?cơ\s+sở\s+dữ\s+liệu|đã\s+liên\s+hệ\s+(?:với\s+)?(?:bạn|ông|bà|anh|chị)|hệ\s+thống\s+(?:phần\s+mềm|quản\s+lý|thông\s+tin\s+giám\s+định))")
# BHXH từ chối trả lời vì người hỏi không đưa mã số/thông tin cá nhân → bản chất vẫn là câu cần tra hồ sơ.
NEED_INFO = re.compile(r"(?i:(?:không|chưa)\s+(?:có\s+)?(?:đủ\s+)?(?:cơ\s+sở|căn\s+cứ)\s+(?:để\s+)?(?:tra\s+cứu|trả\s+lời|kiểm\s+tra)|không\s+thể\s+tra\s+cứu|(?:chưa|không)\s+cung\s+cấp\s+(?:đầy\s+đủ\s+)?(?:mã\s+số|thông\s+tin))")
CONTACT = re.compile(r"(?i:liên\s+hệ|tổng\s+đài|1900\s?9068)")
OLD_LAW = re.compile(r"(?i:luật\s+(?:bhxh|bảo\s+hiểm\s+xã\s+hội)(?:\s+số)?\s+(?:năm\s+)?(?:58/)?2014|58/2014/QH13)")


def classify(answer: str) -> tuple[str, str]:
    """Phân loại kiểu câu trả lời → (kiểu, luật khớp).
    Lưu ý: thứ tự luật quan trọng; không khớp luật nào → chinh_sach + "fallback" để người dùng xem lại."""
    words = len(answer.split())
    if OUT_OF_SCOPE.search(answer):
        return "chuyen_noi_khac", "out_of_scope"
    if NEED_INFO.search(answer):
        return "tra_ho_so", "need_personal_info"
    if PERSONAL.search(answer):
        return "tra_ho_so", "personal_data"
    has_ref = bool(LEGAL_REF.search(answer))
    # Câu ngắn, không trích luật, chỉ đưa địa chỉ liên hệ → chuyển nơi khác; câu chính sách dài thường cũng kết bằng "liên hệ…" nên cần điều kiện độ dài.
    if CONTACT.search(answer) and not has_ref and words < 80:
        return "chuyen_noi_khac", "short_contact"
    return ("chinh_sach", "legal_ref") if has_ref else ("chinh_sach", "fallback")


def to_date(s: str):
    """Ngày dd/mm/yyyy đầu tiên trong chuỗi → datetime; None nếu không có."""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s or "")
    return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def build_rows(raw: list[dict], pii: Counter) -> tuple[list[dict], dict]:
    """Lọc câu đã trả lời đúng khoảng thời gian, ẩn danh, phân loại → (dòng dữ liệu, phễu lọc). Dùng chung với s02_1_collect_extra."""
    lo, hi = to_date(CFG["from_date"]), to_date(CFG["to_date"])
    funnel = {"tải về": len(raw)}
    raw = [r for r in raw if r["status"] == "Đã trả lời" and r["answer"] and r["question"]]
    funnel["có câu trả lời"] = len(raw)
    raw = [r for r in raw if (d := to_date(r["asked"])) and lo <= d <= hi]
    funnel["đúng khoảng thời gian"] = len(raw)

    rows = []
    for r in raw:
        q, a = "\n".join(join_broken_lines(r["question"])), "\n".join(join_broken_lines(r["answer"]))
        names = find_names([q, a], r["sender"])
        q, a = anonymize(q, names, pii), anonymize(a, names, pii)
        kind, rule = classify(a)
        asked, answered = to_date(r["asked"]), to_date(r["answered"])
        rows.append({
            "id": r["id"], "url": f"{CFG['base_url']}?ItemID={r['id']}", "category_id": r["category_id"],
            "category": CFG["categories"][r["category_id"]], "asked_date": asked, "answered_date": answered,
            "question": q, "answer": a, "answer_type": kind, "type_rule": rule, "needs_review": rule == "fallback",
            "question_words": len(q.split()), "answer_words": len(a.split()),
            "days_to_answer": (answered - asked).days if answered else None,
            "has_legal_ref": bool(LEGAL_REF.search(a)), "cites_old_law": bool(OLD_LAW.search(a)),
        })
    return rows, funnel


def main(limit: int | None) -> None:
    """Chạy bước 2: thu thập → lọc → ẩn danh → phân loại → ghi parquet, số liệu, biểu đồ.
    Lưu ý: chạy với --limit vẫn ghi đè bhxh_test.parquet và số liệu/biểu đồ bước 2."""
    t0 = time.time()
    k = limit or CFG["per_category"]
    raw = []
    for cate in CFG["categories"]:
        raw += collect_category(int(cate), k)
        print(f"lĩnh vực {cate}: {len(raw)} câu · tải {STATS['fetched']} · cache {STATS['cached']} · lỗi {STATS['errors']}")

    pii = Counter()
    rows, funnel = build_rows(raw, pii)
    df = pd.DataFrame(rows)
    out = path("processed") / "bhxh_test.parquet"
    df.to_parquet(out, index=False)

    leftovers = [{"id": r.id, "match": m.group(0)} for r in df.itertuples() for t in (r.question, r.answer)
                 for m in LEFTOVER.finditer(t)
                 if (d := re.sub(r"\D", "", m.group(0))) not in PUBLIC_NUMBERS and (len(d) >= 9 or not d)]
    hdpl_q = pd.read_parquet(path("processed") / "hdpl_balanced_train.parquet")["question"].str.split().str.len()
    m = build_metrics(df, funnel, pii, leftovers, hdpl_q, time.time() - t0)
    write_step_metrics(2, m)
    plot_all(df, m, hdpl_q)
    print(f"→ {out} ({len(df)} câu) · {m['answer_types']} · thông tin cá nhân đã thay: {dict(pii)} · nghi sót: {len(leftovers)}")


def build_metrics(df, funnel, pii, leftovers, hdpl_q, seconds) -> dict:
    """Số liệu cho báo cáo: tải trang, số dòng qua từng bước lọc, kiểu câu trả lời, thông tin cá nhân đã thay, độ dài, thời gian trả lời."""
    by_cat = df.groupby(["category", "answer_type"]).size().unstack(fill_value=0)
    pol = df[df.answer_type == "chinh_sach"]
    return {
        "crawl": {"list_pages": STATS["list_pages"], "detail_pages": STATS["detail_pages"], "fetched": STATS["fetched"],
                  "cached": STATS["cached"], "errors": STATS["errors"], "minutes": round(seconds / 60, 1)},
        "funnel": funnel,
        "answer_types": df.answer_type.value_counts().to_dict(),
        "type_rules": df.type_rule.value_counts().to_dict(),
        "by_category": {c: by_cat.loc[c].to_dict() for c in by_cat.index},
        "asked_year": df.asked_date.dt.year.value_counts().sort_index().to_dict(),
        "pii_replacements": dict(pii),
        "rows_with_pii": int((df.question + df.answer).str.contains(r"\[(?:TÊN|EMAIL|SĐT|MÃ_BHXH|CCCD|CMND|MÃ_THẺ_BHYT|SỐ_HỒ_SƠ|STK|NGÀY_SINH)\]").sum()),
        "leftover_suspects": leftovers,
        "question_words_median": {"bhxh": float(df.question_words.median()), "hdpl_train": float(hdpl_q.median())},
        "answer_words_median": {t: float(g.answer_words.median()) for t, g in df.groupby("answer_type")},
        "days_to_answer": {"median": float(df.days_to_answer.median()), "p90": float(df.days_to_answer.quantile(0.9))},
        "chinh_sach": {"n": len(pol), "has_legal_ref": round(pol.has_legal_ref.mean() * 100, 1),
                       "cites_old_law": round(pol.cites_old_law.mean() * 100, 1)},
    }


def plot_all(df: pd.DataFrame, m: dict, hdpl_q: pd.Series) -> None:
    """Vẽ 3 biểu đồ step-02-*.png: số câu theo lĩnh vực × kiểu, độ dài câu hỏi BHXH vs hdpl, thông tin cá nhân đã thay."""
    fig_dir = path("figures")

    # 1) số câu theo lĩnh vực × kiểu câu trả lời (đơn vị: số câu)
    cats = list(CFG["categories"].values())[::-1]
    tab = df.groupby(["category", "answer_type"]).size().unstack(fill_value=0).reindex(cats, fill_value=0)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    left = pd.Series(0, index=cats)
    for kind, color in SERIES.items():
        v = tab.get(kind, pd.Series(0, index=cats))
        ax.barh(cats, v, left=left, color=color, height=0.6, label=TYPE_LABEL[kind], edgecolor="white", linewidth=1)
        for i, (x0, w) in enumerate(zip(left, v)):
            if w >= 3:
                ax.text(x0 + w / 2, i, str(w), ha="center", va="center", fontsize=8, color=INK)
        left += v
    for i, tot in enumerate(left):
        ax.text(tot + 0.5, i, f" {tot}", va="center", fontsize=8, color=INK2)
    style(ax, "Tập test BHXH: số câu theo lĩnh vực và kiểu câu trả lời", xlabel="Số câu hỏi")
    ax.legend(frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, -0.28), ncol=3)
    fig.tight_layout()
    fig.savefig(fig_dir / "step-02-categories.png", dpi=150)
    plt.close(fig)

    # 2) độ dài câu hỏi BHXH vs hdpl (đơn vị: % số câu hỏi của từng tập — hai tập khác cỡ nên không so số đếm)
    fig, ax = plt.subplots(figsize=(8, 4))
    bins = list(range(0, 260, 10))
    for s, color, label in [(hdpl_q, "#9c9c9c", "hdpl train"), (df.question_words, "#257de0", "Cổng BHXH")]:
        w = [100 / len(s)] * len(s)
        ax.hist(s.clip(upper=bins[-1] - 1), bins=bins, weights=w, color=color, alpha=0.75, label=f"{label} (trung vị {vn(s.median())} từ)")
    style(ax, "Độ dài câu hỏi: người dân hỏi trên cổng BHXH dài hơn câu hỏi hdpl", xlabel="Số từ trong câu hỏi (≥ 250 gộp vào cột cuối)",
          ylabel="% số câu hỏi của tập")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_dir / "step-02-question-length.png", dpi=150)
    plt.close(fig)

    # 3) số thông tin cá nhân đã thay theo loại (đơn vị: số lần thay)
    p = sorted(m["pii_replacements"].items(), key=lambda kv: kv[1])
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.barh([k for k, _ in p], [v for _, v in p], color="#257de0", height=0.6)
    for i, (_, v) in enumerate(p):
        ax.text(v, i, f" {vn(v)}", va="center", fontsize=8, color=INK)
    style(ax, "Thông tin cá nhân đã ẩn danh (câu hỏi + câu trả lời)", xlabel="Số lần thay bằng token")
    fig.tight_layout()
    fig.savefig(fig_dir / "step-02-pii.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi lĩnh vực (chạy thử)")
    main(ap.parse_args().limit)
