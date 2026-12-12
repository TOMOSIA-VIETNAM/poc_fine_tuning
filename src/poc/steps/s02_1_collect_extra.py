"""Bước 2.1 (vòng 3) — lấy thêm câu hỏi thật từ cổng BHXH để train và để thử (dev), không trùng 590 câu của bước 2.

Vì sao: sft_v1 và sft_v2 từ chối nhầm câu hỏi thật. Cần câu hỏi thật ở cả hai phía: câu tra hồ sơ (→ chỉ đường) và câu chính sách (→ trả lời).
Dùng lại phần tải, ẩn danh, phân loại của s02_collect_bhxh (≤ 1 request/giây, cache để chạy tiếp).

Input : trang công khai của cổng BHXH, data/processed/bhxh_test.parquet (để loại trùng)
Output: data/raw/bhxh/{list,detail}/*.html, data/processed/bhxh_extra.parquet (đã ẩn danh), reports/data/step-02.1.json

Chạy: uv run python -m poc.steps.s02_1_collect_extra [--limit 5]   (--limit = số câu mỗi lĩnh vực)
"""
import argparse
import random
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from poc.common.config import path
from poc.common.io import write_json
from poc.steps.s02_collect_bhxh import CFG, LOW, SEED, STATS, UP, WORKERS, build_rows, fetch, parse_detail, parse_list


# Bước 2 chỉ bắt tên có chữ dẫn ("tên là", "ông/bà") → sót tên viết trơ ("Trần Văn A 27 04 2019 số định danh …"). Bắt thêm theo họ người Việt.
SURNAMES = ("Nguyễn Trần Lê Phạm Hoàng Huỳnh Phan Vũ Võ Đặng Bùi Đỗ Hồ Ngô Dương Lý Đinh Đoàn Lâm Trịnh Mai Đào Cao Tạ Hà Trương Lương Tô Thái Chu Châu Tăng La "
            "Quách Triệu Kiều Phùng Vương Từ Lưu Nghiêm Doãn Khổng Thạch Tống Văn Bạch Phí Diệp Ninh Mạc Khúc Thân Cù Lục Nông Hứa Khưu Âu Sơn Trầm Lư Đàm Mã Hàn Kim").split()
_WORD = rf"[{UP}][{UP}{LOW}]*"
NAME_BY_SURNAME = re.compile(rf"(?<![{UP}{LOW}])(?:{'|'.join(SURNAMES + [s.upper() for s in SURNAMES])})(?:[ ]+{_WORD}){{1,4}}(?![{UP}{LOW}])")
# Cụm viết hoa bắt đầu bằng chữ trùng họ nhưng không phải tên người: địa danh, "HỒ SƠ", "LƯƠNG HƯU"… Tên đường/bệnh viện bị thay bằng tên giả thì vô hại.
NOT_PERSON = re.compile(r"(?i)^(?:hồ (?:chí minh|sơ)|hà (?:nội|nam|tĩnh|giang|đông|tiên)|thái (?:bình|nguyên|thụy)|cao (?:bằng|lãnh|đẳng|phong)|lâm (?:đồng|thao)|châu (?:đức|đốc|thành|âu)|"
                        r"ninh (?:bình|thuận|kiều|hòa|căn)|lý (?:do|nhân)|từ (?:liêm|sơn|dũ|ngày|tháng|năm|t)\b|mai (?:châu|sơn)|văn (?:phòng|bản|giang|lâm|yên|lang)|"
                        r"lương (?:cơ|tối|hưu|sơn|tài|nên|tháng)|thạch (?:thất|hà|thành|trung)|dương (?:kinh|minh châu)|la (?:gi|êê)|lưu ý|đoàn (?:thanh|viên|phí)|đào tạo|"
                        r"nông (?:cống|nghiệp|thôn|dân)|sơn (?:la|tây|động|dương|trà)|mã (?:số|hồ|thẻ|bảo|bh|đơn|định|hộ|kcb|ms)|kim (?:sơn|bôi|thành|động)|hàn quốc|đàm|lục (?:ngạn|nam|yên)|hoàng (?:mai|đan|sa))")

# Tên gõ không dấu ("Nguyen thi huyen") và cụm viết hoa đứng ngay trước "sinh ngày", "mã số", "CCCD".
NAME_PLAIN = re.compile(r"(?i)\b(?:nguyen|tran|le|pham|hoang|huynh|phan|vu|vo|dang|bui|do|ho|ngo|duong|ly|dinh|truong|mai|dao|cao)\s+(?:thi|van|thanh|ngoc|minh|duc|huu|quoc|hoang|xuan|kim|thuy)\s+[a-z]+(?:\s+[a-z]+)?\b")
NAME_BEFORE_ID = re.compile(rf"(?<![{UP}{LOW}.])[{UP}][{UP}{LOW}]+(?:[ ]+[{UP}][{UP}{LOW}]+){{1,3}}(?=[\s,:-]*(?:sinh\s+(?:ngày|năm)|ngày\s+sinh|\[NGÀY_SINH\]))")


def scrub_names(text: str) -> str:
    """Thay tên người viết trơ bằng [TÊN], và ngày sinh viết liền sau tên bằng [NGÀY_SINH]."""
    def keep(m) -> str:
        """Token [TÊN] cho phần tên; giữ lại địa danh và các chữ dính sau tên ("… HƯỜNG CCCD")."""
        tail = re.search(r"(?i)\s+(?:cccd|cmnd|bhxh|bhyt|mã|số|sinh|ngày|năm|email)\b.*$", m.group(0))
        name = m.group(0)[:tail.start()] if tail else m.group(0)
        is_name = len(name.split()) >= 2 and not NOT_PERSON.match(name) and not re.search(r"(?i)bảo hiểm|bhxh", name)
        return "[TÊN]" + (tail.group(0) if tail else "") if is_name else m.group(0)

    for rx in (NAME_BY_SURNAME, NAME_PLAIN, NAME_BEFORE_ID):
        text = rx.sub(keep, text)
    return re.sub(r"(\[TÊN\][\s,;:(-]*)\d{1,2}[ ./-]\d{1,2}[ ./-](?:19|20)\d{2}", r"\1[NGÀY_SINH]", text)


def collect_extra(cate: int, k: int, used: set[str]) -> list[dict]:
    """Lấy k câu đã trả lời của một lĩnh vực, bỏ các câu đã có trong tập test.
    Lưu ý: duyệt trang danh sách theo đúng thứ tự ngẫu nhiên của bước 2 → tận dụng trang đã tải; lấy hết câu trên trang để ít request."""
    q = f"{CFG['base_url']}?CateID={cate}&FromDate={CFG['from_date']}&ToDate={CFG['to_date']}"
    last, _ = parse_list(fetch(f"{q}&Page=1", f"list/{cate}-1.html"))
    pages = random.Random(SEED + cate).sample(range(1, last + 1), min(last, CFG["max_list_pages"]))
    ids = []
    with ThreadPoolExecutor(WORKERS) as pool:
        for i in range(0, len(pages), WORKERS):
            for s in pool.map(lambda p: fetch(f"{q}&Page={p}", f"list/{cate}-{p}.html"), pages[i:i + WORKERS]):
                ids += [x["id"] for x in parse_list(s)[1] if x["status"] == "Đã trả lời" and x["id"] not in used and x["id"] not in ids]
            if len(ids) >= k:
                break
        ids = ids[:k]
        html = list(pool.map(lambda i: fetch(f"{CFG['base_url']}?ItemID={i}", f"detail/{i}.html"), ids))
    used.update(ids)   # một câu có thể nằm ở hai lĩnh vực
    return [{"id": i, "category_id": cate, **parse_detail(h)} for i, h in zip(ids, html) if h]


def main(limit: int | None) -> None:
    """Tải → lọc → ẩn danh → phân loại → ghi bhxh_extra.parquet và số liệu."""
    used = set(pd.read_parquet(path("processed") / "bhxh_test.parquet").id.astype(str))
    n_test, raw, pii = len(used), [], Counter()
    for cate in CFG["categories"]:
        raw += collect_extra(int(cate), limit or CFG["extra_per_category"], used)
        print(f"lĩnh vực {cate}: {len(raw)} câu · tải {STATS['fetched']} · cache {STATS['cached']} · lỗi {STATS['errors']}", flush=True)
    rows, funnel = build_rows(raw, pii)
    for r in rows:
        q, a = scrub_names(r["question"]), scrub_names(r["answer"])
        pii["TÊN (theo họ)"] += (q + a).count("[TÊN]") - (r["question"] + r["answer"]).count("[TÊN]")
        r["question"], r["answer"] = q, a
    df = pd.DataFrame(rows)
    df.to_parquet(path("processed") / "bhxh_extra.parquet", index=False)
    write_json({"funnel": funnel, "excluded_test_ids": n_test, "answer_types": df.answer_type.value_counts().to_dict(),
                "by_category": df.groupby(["category", "answer_type"]).size().unstack(fill_value=0).T.to_dict(),
                "asked_year": df.asked_date.dt.year.value_counts().sort_index().to_dict(), "pii_replacements": dict(pii),
                "question_words_median": float(df.question_words.median()), "fetched": STATS["fetched"], "errors": STATS["errors"]},
               path("report_data") / "step-02.1.json")
    print(len(df), df.answer_type.value_counts().to_dict())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi lĩnh vực (chạy thử)")
    main(ap.parse_args().limit)
