"""Bản thử tự sinh, phần 4: tổng hợp phiếu đọc mù.

Input:  <pilot_dir>/phieu-doc-mu*.csv (mỗi file một người đọc: phiếu gốc đã điền hoặc file xuất từ trang chấm)
        + <pilot_dir>/phieu-doc-mu-dap-an.json (mã phiếu -> hội thoại, có tính cách).
Output: reports/data/step-05-pilot-doc-mu.json: điểm 1/2/3 theo tính cách, độ chính xác đoán tính cách,
        bảng nhầm lẫn, toàn bộ ghi chú của người đọc.
Chạy:   uv run python -m poc.steps.s05_blind_score
"""
import csv
import json
from collections import Counter

from poc.common.config import ROOT, load_config

PERSONA_VI = {"angry": "nổi nóng", "anxious": "lo lắng", "sly": "lươn lẹo", "easygoing": "dễ tính"}


def score_reader(path, key: dict) -> dict:
    """Tổng hợp một phiếu: phân bố điểm tin khách theo tính cách, đoán tính cách, ghi chú.
    Lưu ý: bỏ qua điểm ở dòng nhân viên (phiếu CSV gốc có người điền cả cột)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in list(csv.reader(f))[1:] if len(r) >= 5 and r[0]]
    scores = {p: Counter() for p in PERSONA_VI.values()}
    guesses, notes = {}, []
    for code, _luot, role, text, score, *rest in rows:
        truth = PERSONA_VI[key[code].split("-")[1]]
        note = rest[0].strip() if rest else ""
        if role == "Khách":
            scores[truth][score.strip() or "trống"] += 1
        elif role == "Đoán tính cách":
            guesses[code] = {"doan": score.strip(), "that": truth}
        if note and role != "Nhân viên":
            notes.append({"ma_phieu": code, "tinh_cach": truth, "vai": role,
                          "tin_nhan": text if role == "Khách" else "", "cham": score.strip(), "ghi_chu": note})
    total = sum(scores.values(), Counter())
    n_msg = sum(total.values())
    correct = sum(g["doan"] == g["that"] for g in guesses.values())
    return {
        "so_tin_khach": n_msg,
        "diem_tong": dict(total),
        "ti_le_chac_ai": round(total["3"] / n_msg, 3) if n_msg else None,
        "ti_le_khong_chac": round(total["2"] / n_msg, 3) if n_msg else None,
        "diem_theo_tinh_cach": {p: dict(c) for p, c in scores.items()},
        "doan_dung": correct,
        "so_hoi_thoai": len(guesses),
        "doan_dung_theo_tinh_cach": {p: sum(g["doan"] == g["that"] for g in guesses.values() if g["that"] == p)
                                     for p in PERSONA_VI.values()},
        "nham_lan": [{"that": t, "doan": d, "so": n} for (t, d), n in
                     sorted(Counter((g["that"], g["doan"]) for g in guesses.values()).items())],
        "doan_tung_phieu": guesses,
        "ghi_chu": notes,
    }


def main() -> None:
    """Đọc mọi phiếu đã điền, ghi số liệu tổng hợp."""
    cfg = load_config()
    d = ROOT / cfg["paths"]["pilot_dir"]
    key = json.loads((d / "phieu-doc-mu-dap-an.json").read_text(encoding="utf-8"))
    out = {"dap_an": key, "nguoi_doc": {}}
    for path in sorted(d.glob("phieu-doc-mu*.csv")):
        r = score_reader(path, key)
        out["nguoi_doc"][path.stem] = r
        print(f"{path.name}: {r['so_tin_khach']} tin, chắc AI {r['ti_le_chac_ai']}, "
              f"không chắc {r['ti_le_khong_chac']}, đoán đúng tính cách {r['doan_dung']}/{r['so_hoi_thoai']}")
    p = ROOT / cfg["paths"]["reports_data"] / "step-05-pilot-doc-mu.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", p)


if __name__ == "__main__":
    main()
