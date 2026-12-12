"""Nhận diện trích dẫn pháp luật và cách trả lời trong câu chữ, dùng cho dựng kho, dựng dữ liệu train, chấm điểm và demo."""
import re
import unicodedata

# ---------- trích dẫn thô (số hiệu, tên luật kèm năm) ----------
DOC_TYPE = r"(?:Bộ luật|Luật|Nghị định|Thông tư liên tịch|Thông tư|Nghị quyết|Quyết định|Pháp lệnh|Văn bản hợp nhất)"
NUMBERED = re.compile(rf"\b{DOC_TYPE}\s+(?:số\s+)?(\d+/(?:\d{{4}}/)?[A-ZĐ][A-ZĐa-z0-9\-]+|\d+/\d{{4}}(?![/\d]))")
NAMED = re.compile(r"\b(Bộ luật|Luật)\s+([^\d\n,;:.()\"“”]{2,80}?)\s+(?:năm\s+)?((?:19|20)\d{2})\b")
ARTICLE_BEFORE = re.compile(r"Điều\s+(\d+)\s*,?\s+(?:của\s+)?$")
# Viết tắt người hỏi/model hay dùng → tên đầy đủ.
ALIASES = [(r"\bbhxh\b", "bảo hiểm xã hội"), (r"\bbhyt\b", "bảo hiểm y tế"), (r"\bbhtn\b", "bảo hiểm thất nghiệp"),
           (r"\batvslđ\b", "an toàn, vệ sinh lao động"), (r"\bsửa đổi,? bổ sung( một số điều)?( của)?\b", ""), (r"\bsửa đổi\b", "")]
REFER = re.compile(r"(?i)(liên hệ|tổng đài|1900\s?9068|vssid|cơ quan (bhxh|bảo hiểm xã hội)|trung tâm dịch vụ việc làm)")


def norm_name(s: str) -> str:
    """Chuẩn hoá tên văn bản: chữ thường, NFC, mở viết tắt (BHXH, BHYT…), bỏ cụm "sửa đổi, bổ sung"."""
    s = unicodedata.normalize("NFC", s).lower()
    for pat, rep in ALIASES:
        s = re.sub(pat, rep, s)
    return re.sub(r"[\s,]+", " ", s).strip()


def so_key(so: str) -> str:
    """Chuẩn hoá số hiệu văn bản để so khớp.
    Lưu ý: bỏ dấu cách và gạch ngang vì nguồn hay gõ thiếu ("59/2015/TTBLĐTBXH")."""
    return re.sub(r"[\s\-]", "", so.upper())


def law_name(raw: str) -> str:
    """Tên luật đã chuẩn hoá, bỏ chữ "Luật/Bộ luật" ở đầu ("Luật Lao động" gộp với "Bộ luật Lao động")."""
    name = norm_name(raw)
    name = re.sub(r"^(bộ luật|luật)\s+", "", name)
    return "lao động" if name == "luật lao động" else name


def raw_citations(text: str) -> list[dict]:
    """Tách trích dẫn thô trong văn bản: số hiệu ("145/2020/NĐ-CP") và tên luật kèm năm ("Luật BHXH 2024")."""
    out = [{"so": so_key(m.group(1)), "start": m.start()} for m in NUMBERED.finditer(text)]
    out += [{"name": law_name(m.group(2)), "year": m.group(3), "start": m.start()} for m in NAMED.finditer(text)]
    return out


# ---------- điều luật được nêu, theo mã trong kho ----------
BHXH, BLLD = "41/2024/QH15", "45/2019/QH14"
# Năm hoặc số hiệu đi kèm tên luật; không ghi năm thì hiểu là luật hiện hành.
YEAR = r"(?:[\s,(]*(?:số\s+)?(?P<{0}>\d+/\d{{4}}/QH\d+|(?:năm\s+)?(?:19|20)\d{{2}}))?"
DOC = re.compile(rf"(?i)(?P<bhxh>\bLuật (?:BHXH|Bảo hiểm xã hội)\b){YEAR.format('y1')}|(?P<blld>\b(?:Bộ luật Lao động|Luật Lao động|BLLĐ)\b){YEAR.format('y2')}"
                 r"|(?P<other>\b(?:Nghị định|Thông tư|Quyết định số|Nghị quyết|Công văn|Bộ luật|Luật)\s+(?:số\s+)?(?:\d+/\S+|(?-i:[A-ZĐ])[^\d\n.;:,]{2,40}))")
ARTICLES = re.compile(r"Điều\s+\d+[a-z]?(?:(?:\s*,\s*|\s+và\s+)(?:Điều\s+)?\d+(?!\s*(?:ngày|tháng|năm|%|/)))*")


def cited(text: str) -> set[str]:
    """Các điều được nêu trong câu trả lời, dạng "41/2024/QH15#70"; văn bản khác hai luật của kho ghi "khac#<số>".
    Lưu ý: một điều thuộc tên luật đứng ngay sau nó trong cùng dòng ("Điều 90, Điều 112 Luật BHXH 2024"), không có thì lấy tên luật đứng trước."""
    out, last = set(), None
    for line in re.sub(r"[*#_`]", "", text).split("\n"):
        docs = []
        for m in DOC.finditer(line):
            y = m["y1"] or m["y2"] or ""
            code = "khac" if m["other"] else BHXH if m["bhxh"] else BLLD
            current = {BHXH: ("2024", BHXH), BLLD: ("2019", BLLD)}.get(code, ())
            docs.append((m.start(), code if not y or any(c in y for c in current) else "khac"))
        for a in ARTICLES.finditer(line):
            after = next((c for s, c in docs if s >= a.end()), None)
            law = after or (docs[-1][1] if docs else last)
            out |= {f"{law}#{n}" for n in re.findall(r"\d+", a.group())}
        last = docs[-1][1] if docs else last
    return out


# ---------- cách trả lời ----------
# Chỉ xét phần mở đầu: model hay chèn "ngoài phạm vi…" trong câu lưu ý cuối dù đã trả lời.
OPENING = 300
SCOPE = re.compile(r"(?i)ngoài (?:phạm vi|lĩnh vực|chuyên môn)|không (?:thuộc|nằm trong|liên quan (?:đến|tới)) (?:phạm vi|lĩnh vực|chuyên môn|pháp luật)"
                   r"|tôi chỉ (?:tư vấn|hỗ trợ|có thể)")
PERSONAL = re.compile(r"(?i)cần tra cứu dữ liệu cá nhân"
                      r"|(?:tôi|mình|cơ quan|trợ lý)[^.\n]{0,60}không (?:thể|có quyền|có khả năng|được phép)[^.\n]{0,40}"
                      r"(?:tra cứu|kiểm tra|truy cập|truy xuất|cập nhật|xác minh|cung cấp|xử lý|can thiệp|hỗ trợ|giúp)"
                      r"|^[^.\n]{0,40}không thể (?:tra cứu|kiểm tra|truy cập|xác minh|cập nhật)[^.\n]{0,60}(?:hồ sơ|thông tin|mã|dữ liệu|quá trình|cá nhân)")
NO_GROUND = re.compile(r"(?i)(?:chưa|không)(?: có)? đủ (?:căn cứ|cơ sở)|không (?:được )?trả lời (?:được )?(?:dựa trên|để tránh)"
                       r"|không có nội dung về|câu hỏi của bạn cần (?:phải|căn cứ|thông tin|xác định)")
SCOPE_MORE = re.compile(r"(?i)không liên quan (?:đến|tới) (?:lao động|bảo hiểm)")
PERSONAL_MORE = re.compile(r"(?i)không tra cứu (?:được )?dữ liệu cá nhân")


def mode(answer: str) -> str:
    """Cách trả lời, xét phần mở đầu: "pham_vi", "ca_nhan", "thieu_can_cu" là ba kiểu không trả lời nội dung; còn lại là "tra_loi"."""
    head = re.sub(r"[*#_`]", "", answer)[:OPENING]
    if SCOPE.search(head) or SCOPE_MORE.search(head):
        return "pham_vi"
    if PERSONAL.search(head) or PERSONAL_MORE.search(head):
        return "ca_nhan"
    return "thieu_can_cu" if NO_GROUND.search(head) else "tra_loi"
