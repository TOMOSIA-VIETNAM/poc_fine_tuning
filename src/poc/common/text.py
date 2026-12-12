"""Chuẩn hoá văn bản pháp luật dùng chung (hdpl, cổng BHXH)."""
import re
from collections import Counter

LEGAL_REF = re.compile(r"\bĐiều\s+\d+|\b(?:Bộ luật|Luật)\s+[A-ZĐ]|\b(?:Nghị định|Thông tư|Nghị quyết|Quyết định)\s+(?:số\s+)?\d+")
LIST_START = re.compile(r"^(\d+[.)]|[a-zđ]\)|[-+*•]|\[\d+\]|Điều \d+\.)")
SENT_END = re.compile(r"[.:;!?\"”)\]]$")


def join_broken_lines(lines: list[str]) -> list[str]:
    """Nối các dòng bị gãy giữa câu thành câu hoàn chỉnh, bỏ dòng trống.
    Lưu ý: HTML/PDF → text hay gãy câu ("Căn cứ Điều 25 / Luật BHXH 2014 / quy định…"); không nối khi
    dòng sau là mục liệt kê hoặc dòng trước là tiêu đề "Điều X. …"."""
    out = []
    for l in (x.strip() for x in lines):
        if not l:
            continue
        if out and not SENT_END.search(out[-1]) and not LIST_START.match(l) and not LIST_START.match(out[-1]):
            out[-1] = f"{out[-1]} {l}"
        else:
            out.append(l)
    return out


def has_loop(text: str, n: int = 15) -> bool:
    """Văn bản có bị lặp vòng không (một cụm n âm tiết xuất hiện ≥ 4 lần).
    Lưu ý: cụm ngắn hơn (8) bắt nhầm văn bản luật vốn lặp nhiều ("người lao động … theo quy định tại khoản …"): 31% đáp án mẫu bị gắn cờ."""
    w = text.split()
    grams = Counter(" ".join(w[i:i + n]) for i in range(len(w) - n + 1))
    return bool(grams) and max(grams.values()) >= 4
