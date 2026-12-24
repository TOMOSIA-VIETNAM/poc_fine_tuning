"""Bước 1, nguồn đóng vai: dựng trang HTML để người dùng tự đóng vai khách, gõ tin vào khung có sẵn.

Khung giống bản thử agent phụ (s05_pilot_skeleton): thẻ khách + chuỗi nhãn câu nhân viên + mức căng thẳng
sau mỗi lượt, tính bằng luật kịch bản. Câu nhân viên điền từ mẫu Claude viết (configs/prompts/roleplay.yaml);
chuỗi nhãn bốc có chặn chỗ vô lý (label_ok), người dùng sửa được câu nhân viên trên trang.
Hội thoại người gõ là nguồn ít, chỉ dùng cho bộ đo và làm mốc so với tin agent viết, không dùng để train.

Input:  configs/poc.yaml, configs/prompts/roleplay.yaml.
Input thêm (nếu có): <roleplay_dir>/drafts.json, câu mẫu Claude viết cho từng lượt khách
        ({conversation_id: [[tin, ...] mỗi lượt khách]}); người dùng sửa thay vì gõ từ đầu.
Output: <roleplay_dir>/skeleton_roleplay.json (khung, có câu nhân viên) + <roleplay_dir>/dong-vai.html.
        Người dùng bấm "Xuất" trên trang để tải roleplay.jsonl. meta.source = "roleplay" nếu tự gõ hết,
        "synthetic_rewritten" nếu có dùng câu mẫu; meta.message_origin ghi từng tin giữ mẫu / sửa / tự gõ.
Chạy:   uv run python -m poc.steps.s01_roleplay_page [--force]
"""
import argparse
import json
import random
import string
from pathlib import Path

import yaml

from poc.common.config import ROOT, load_config
from poc.steps.s05_pilot_skeleton import build_skeleton, make_card

TEMPLATE = Path(__file__).with_name("s01_roleplay_page.html")
# 2 hội thoại mỗi tính cách, mỗi cái một kiểu nhân viên để có cả diễn biến thuận và ngược tính cách.
# Cột 3 (thêm 2026-12-17): nhãn khung bắt buộc có, để 8 hội thoại đủ cả câu chỉ ra bằng chứng lẫn câu tư vấn sai.
PLAN = [("angry", "good", "evidence_explain"), ("angry", "poor", "misinform"),
        ("anxious", "mixed", "misinform"), ("anxious", "poor", None),
        ("sly", "good", "evidence_explain"), ("sly", "mixed", "misinform"),
        ("easygoing", "mixed", "evidence_explain"), ("easygoing", "poor", "misinform")]
MAX_TRIES = 200
MAX_STAFF_TURNS = 8  # giữ mỗi hội thoại khoảng 10–15 phút gõ


def fake_order_code(rng: random.Random) -> str:
    """Mã đơn giả, đổi kiểu giữa các hội thoại để người đọc không nhận ra một khuôn."""
    digits, upper = string.digits, string.ascii_uppercase
    kind = rng.choice(["shopee", "dh", "num"])
    if kind == "shopee":
        return "24" + "".join(rng.choices(digits, k=4)) + "".join(rng.choices(upper + digits, k=8))
    if kind == "dh":
        return "DH" + "".join(rng.choices(digits, k=8))
    return "".join(rng.choices(digits, k=12))


def staff_text(label: str, group: str, product: dict, lines: dict, used: set, rng: random.Random,
               profile: str | None = None) -> str:
    """Chọn câu nhân viên theo nhãn và nhóm, tránh lặp câu trong cùng hội thoại. {x} để trang tự điền.
    Lưu ý: hàng đã sửa ngoài (c_case repaired) có câu riêng nếu nhãn có mục C_repaired (chính sách khác hàng đã dùng);
    lỗi không thấy rõ qua ảnh (photo_clear: false) có câu riêng nếu nhãn có mục <nhóm>_check;
    câu đưa phương án thứ hai trở đi trong phiên là câu làm hoàn (mục <nhóm>_refund), câu đầu chỉ mời đổi;
    nhãn có mục trùng tên kiểu nhân viên (profile, vd. good) thì kiểu đó dùng câu riêng."""
    # Ưu tiên đổi (người dùng chốt 2026-12-18): nhân viên đã mời đổi mà còn phải đưa phương án nữa nghĩa là khách vẫn đòi hoàn.
    refund = label == "concrete_solution" and any(t in used for bank in lines[label].values() for t in bank)
    suffix = "_refund" if refund else ""
    # Lỗi không thấy rõ nguyên nhân qua ảnh thì nhóm có câu riêng "<nhóm>_check" (mời gửi về kiểm tra, 2026-12-18).
    # Hàng ảnh hưởng sức khoẻ có câu riêng "health" (người dùng chốt 2026-12-18), đứng trước mọi mục khác.
    special = ["health"] if product.get("health") else []
    special += ["C_repaired"] if product.get("c_case") == "repaired" else []
    special += [] if product.get("photo_clear", True) else [f"{group}_check{suffix}"]
    keys = special + ([profile] if profile else []) + [f"{group}{suffix}", group, "all"]
    bank = next(lines[label][k] for k in keys if k in lines[label])
    fresh = [t for t in bank if t not in used] or bank
    t = rng.choice(fresh)
    used.add(t)
    name = product["name"][0].lower() + product["name"][1:]
    price = f"{product['price']:,}".replace(",", ".") + "đ"
    # evidence chỉ có ở sản phẩm nhóm B, C; khung chỉ bốc evidence_explain khi thẻ có (evidence_fits).
    return (t.replace("{product}", name).replace("{price}", price).replace("{evidence}", product.get("evidence", ""))
            .replace("{remedy}", product.get("defect_remedy", "")).replace("{facts}", product.get("facts", "")))


def build_items(cfg: dict, rp: dict) -> list[dict]:
    """Bốc thẻ, chạy luật ra khung, điền câu nhân viên; xáo thứ tự để các tính cách xen kẽ."""
    sc = cfg["scenario"]
    rng = random.Random(f"{cfg['seed']}-roleplay")
    used = {p: {"product": set(), "style": set()} for p in sc["personas"]}
    items = []
    for persona, profile, must in PLAN:
        # Bốc lại thẻ + khung tới khi có nhãn bắt buộc; sổ "đã dùng" chỉ ghi lần bốc được giữ.
        for _ in range(MAX_TRIES):
            trial_used = {k: set(v) for k, v in used[persona].items()}
            card = make_card(persona, 0, sc, rng, trial_used)
            card["staff_profile"] = profile
            card["order_code"] = fake_order_code(rng)
            skel = build_skeleton(card, sc, rng, max_staff_turns=MAX_STAFF_TURNS, strict=True)
            # Cùng một sản phẩm tối đa 2 lần trên trang, để không gõ đi gõ lại một chuyện.
            if (must is None or any(t.get("label") == must for t in skel["turns"])) \
                    and sum(it["card"]["product"]["id"] == card["product"]["id"] for it in items) < 2:
                break
        else:
            raise RuntimeError(f"không dựng được khung {persona}/{profile} có {must}")
        used[persona] = trial_used
        said: set = set()
        for t in skel["turns"]:
            if t["role"] == "staff":
                t["text"] = staff_text(t["label"], card["product"]["group"], card["product"],
                                       rp["staff_lines"], said, rng)
        items.append({"card": card, **skel})
    rng.shuffle(items)
    for i, it in enumerate(items, 1):
        it["conversation_id"] = f"roleplay-{i:02d}"
    return items


def main() -> None:
    """Dựng khung đóng vai và trang HTML."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    rp = yaml.safe_load((ROOT / "configs/prompts/roleplay.yaml").read_text(encoding="utf-8"))
    out_dir = ROOT / cfg["paths"]["roleplay_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    skel_path = out_dir / "skeleton_roleplay.json"
    if skel_path.exists() and not args.force:
        items = json.loads(skel_path.read_text(encoding="utf-8"))
        print(f"dùng lại {skel_path.name} (đã có)")
    else:
        items = build_items(cfg, rp)
        skel_path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    guide = {k: rp[k] for k in ("personas", "steps", "step_names", "tension_bands", "speech_styles",
                                "rudeness", "histories", "banned", "label_reactions", "push_rounds")}
    drafts_path = out_dir / "drafts.json"
    drafts = json.loads(drafts_path.read_text(encoding="utf-8")) if drafts_path.exists() else {}
    payload = json.dumps({"items": items, "guide": guide, "drafts": drafts},
                         ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/{}", payload)
    (out_dir / "dong-vai.html").write_text(html, encoding="utf-8")
    for it in items:
        c = it["card"]
        print(f"{it['conversation_id']}: {c['persona']:9s} nhóm {c['product']['group']} {c['product']['name']:20s} "
              f"{c['speech_style']:11s} thô lỗ {it['rudeness_effective']} NV {c['staff_profile']:5s} "
              f"{sum(t['role'] == 'customer' for t in it['turns'])} lượt khách, kết thúc {it['end']}")
    print("->", out_dir / "dong-vai.html")


if __name__ == "__main__":
    main()
