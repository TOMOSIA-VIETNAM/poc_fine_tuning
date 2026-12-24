"""Bản thử tự sinh, phần 3: dựng trang HTML để chấm phiếu đọc mù trên trình duyệt.

Input:  <pilot_dir>/phieu-doc-mu.csv (phiếu đã xáo, ẩn tính cách; có thể đã điền một phần).
Output: <pilot_dir>/phieu-doc-mu.html (mở bằng trình duyệt, không cần mạng).
        Người đọc bấm "Xuất kết quả" để tải về phieu-doc-mu-<tên>.csv, cùng cột với phiếu gốc.
Chạy:   uv run python -m poc.steps.s05_blind_page
"""
import csv
import json
from pathlib import Path

from poc.common.config import ROOT, load_config

TEMPLATE = Path(__file__).with_name("s05_blind_page.html")


def read_sheet(path: Path) -> list[dict]:
    """Đọc phiếu CSV thành danh sách hội thoại, giữ phần người đọc đã điền.
    Lưu ý: điểm ở dòng nhân viên bị bỏ qua (chỉ chấm tin khách); phiếu không chứa đáp án tính cách."""
    convs: dict[str, dict] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    for r in rows[1:]:
        if len(r) < 4 or not r[0]:
            continue
        code, luot, role, text = r[0], r[1], r[2], r[3]
        score = r[4].strip() if len(r) > 4 else ""
        note = r[5].strip() if len(r) > 5 else ""
        c = convs.setdefault(code, {"code": code, "rows": [], "guess": "", "guessNote": ""})
        if role == "Đoán tính cách":
            c["guess"], c["guessNote"] = score, note
        else:
            c["rows"].append({"luot": luot, "role": "customer" if role == "Khách" else "staff", "text": text,
                              "score": score if role == "Khách" and score in ("1", "2", "3") else "",
                              "note": note if role == "Khách" else ""})
    return list(convs.values())


def main() -> None:
    """Đọc phiếu, nhúng vào mẫu HTML, ghi trang chấm."""
    cfg = load_config()
    d = ROOT / cfg["paths"]["pilot_dir"]
    convs = read_sheet(d / "phieu-doc-mu.csv")
    # Chặn "</script>" trong tin nhắn làm vỡ thẻ script.
    payload = json.dumps(convs, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/[]", payload)
    out = d / "phieu-doc-mu.html"
    out.write_text(html, encoding="utf-8")
    n_msg = sum(r["role"] == "customer" for c in convs for r in c["rows"])
    n_scored = sum(bool(r["score"]) for c in convs for r in c["rows"])
    print(f"{len(convs)} hội thoại, {n_msg} tin khách ({n_scored} đã chấm sẵn từ CSV) -> {out}")


if __name__ == "__main__":
    main()
