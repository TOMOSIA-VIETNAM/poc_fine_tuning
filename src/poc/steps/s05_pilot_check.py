"""Bản thử tự sinh, phần 2: kiểm tra hội thoại agent phụ viết, đo văn phong, xuất phiếu đọc mù.

Input:  <pilot_dir>/skeleton_<persona>.json (khung) + <pilot_dir>/<persona>.jsonl (agent viết).
Output: in lỗi từng hội thoại; reports/data/step-05-pilot.json (số liệu);
        <pilot_dir>/phieu-doc-mu.csv (phiếu đọc mù, đã xáo, ẩn tính cách).
Chạy:   uv run python -m poc.steps.s05_pilot_check [--force]   (--force: tạo lại phiếu, xoá phần đã điền)
"""
import csv
import json
import random
import re
import sys
import unicodedata
from statistics import mean

from poc.common.config import ROOT, load_config
from poc.sim.checker import check_message, contains_term, price_values, tokens


def has_diacritics(text: str) -> bool:
    """Tin có chữ tiếng Việt có dấu không (đ cũng tính)."""
    return any(unicodedata.decomposition(ch) or ch in "đĐ" for ch in text if ch.isalpha())


def check_conversation(skel: dict, conv: dict | None, cfg: dict) -> list[str]:
    """Đối chiếu hội thoại agent viết với khung: đủ lượt, đúng vai, đúng giá, không lỗi văn phong."""
    if conv is None:
        return ["thiếu hội thoại"]
    exp, got = skel["turns"], conv.get("turns", [])
    if [t["role"] for t in exp] != [t.get("role") for t in got]:
        return [f"số lượt/vai lệch khung: khung {len(exp)} lượt, viết {len(got)} lượt"]
    issues = []
    price = skel["card"]["product"]["price"]
    persona = skel["card"]["persona"]
    for i, t in enumerate(got):
        if t["role"] == "staff":
            if not t.get("text", "").strip():
                issues.append(f"lượt {i}: câu nhân viên rỗng")
            continue
        msgs = t.get("messages") or []
        if not msgs or not all(m.strip() for m in msgs):
            issues.append(f"lượt {i}: tin khách rỗng")
        for m in msgs:
            issues += [f"lượt {i}: {x}" for x in check_message(m, persona, skel["rudeness_effective"], cfg)]
            # Giá khác giá trên thẻ = bịa chi tiết đơn (bỏ qua số nhỏ như "2 tuần", "3 ngày").
            wrong = [v for v in price_values(m) if v >= 10_000 and abs(v - price) > price * 0.05]
            if wrong:
                issues.append(f"lượt {i}: giá {wrong} khác thẻ ({price})")
    return issues


def style_stats(msgs: list[str], cfg: dict) -> dict:
    """Đặc trưng văn phong của một tập tin khách: độ dài, viết tắt, không dấu, viết hoa, '???'."""
    if not msgs:
        return {}
    toks = cfg["chat_style_tokens"]
    return {
        "so_tin": len(msgs),
        "tu_trung_binh": round(mean(len(tokens(m)) for m in msgs), 1),
        "ti_le_co_viet_tat_van_noi": round(mean(any(contains_term(m, t) for t in toks) for m in msgs), 2),
        "ti_le_khong_dau": round(mean(not has_diacritics(m) for m in msgs), 2),
        "ti_le_viet_hoa": round(mean(bool(re.search(r"\b[A-ZĐÀ-Ỹ]{3,}\b", m)) for m in msgs), 2),
        "ti_le_hoi_cham_lien": round(mean("??" in m for m in msgs), 2),
    }


def write_blind_sheet(pairs: list, path, seed: int) -> None:
    """Phiếu đọc mù: xáo hội thoại, ẩn tính cách; người đọc chấm từng tin khách và đoán tính cách."""
    rng = random.Random(seed)
    order = list(range(len(pairs)))
    rng.shuffle(order)
    key = {}
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ma_phieu", "luot", "vai", "tin_nhan",
                    "cham (1=chắc người, 2=không chắc, 3=chắc AI)", "ghi_chu"])
        for n, idx in enumerate(order, 1):
            skel, conv = pairs[idx]
            code = f"H{n:02d}"
            key[code] = skel["conversation_id"]
            for i, t in enumerate(conv["turns"]):
                if t["role"] == "staff":
                    w.writerow([code, i, "Nhân viên", t["text"], "", ""])
                else:
                    for m in t["messages"]:
                        w.writerow([code, i, "Khách", m, "", ""])
            w.writerow([code, "", "Đoán tính cách", "nổi nóng / lo lắng / lươn lẹo / dễ tính", "", ""])
            w.writerow([])
    path.with_name("phieu-doc-mu-dap-an.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    """Kiểm tra mọi tính cách đã có file, in lỗi, ghi số liệu và phiếu đọc mù."""
    cfg = load_config()
    d = ROOT / cfg["paths"]["pilot_dir"]
    report, all_pairs, total_issues = {"theo_tinh_cach": {}}, [], 0
    for persona in cfg["scenario"]["personas"]:
        skels = json.loads((d / f"skeleton_{persona}.json").read_text(encoding="utf-8"))
        out = d / f"{persona}.jsonl"
        convs = {}
        if out.exists():
            for line in out.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    c = json.loads(line)
                    convs[c["conversation_id"]] = c
        msgs, n_issue_convs = [], 0
        for s in skels:
            conv = convs.get(s["conversation_id"])
            issues = check_conversation(s, conv, cfg)
            if issues:
                n_issue_convs += 1
                total_issues += len(issues)
                print(f"[{s['conversation_id']}]")
                for x in issues:
                    print("   -", x)
            if conv and not (issues and issues[0].startswith(("thiếu", "số lượt"))):
                all_pairs.append((s, conv))
                msgs += [m for t in conv["turns"] if t["role"] == "customer" for m in t["messages"]]
        report["theo_tinh_cach"][persona] = {"hoi_thoai": len(convs), "hoi_thoai_co_loi": n_issue_convs,
                                             **style_stats(msgs, cfg)}
    report["tong_loi"] = total_issues
    out_json = ROOT / cfg["paths"]["reports_data"] / "step-05-pilot.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    sheet = d / "phieu-doc-mu.csv"
    # Phiếu có thể đã được người đọc điền: không ghi đè nếu không có --force.
    if all_pairs and (not sheet.exists() or "--force" in sys.argv):
        write_blind_sheet(all_pairs, sheet, cfg["seed"])
    elif all_pairs:
        print(f"Giữ nguyên {sheet.name} (đã có, có thể đã điền). Dùng --force để tạo lại.")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
