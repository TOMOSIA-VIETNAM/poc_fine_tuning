"""Bước 1, nguồn đóng vai: đếm số liệu từ file người dùng xuất ở trang đóng vai.

Đếm tin giữ nguyên câu mẫu / sửa / tự gõ / câu mẫu bị xoá, độ dài tin theo nguồn gốc,
lượt khách xưng "tao/mày" kèm mức căng thẳng và mức thô lỗ của lượt đó, số câu nhân viên bị sửa, ghi chú.

Input:  <roleplay_dir>/<file> (người dùng xuất, mặc định roleplay.jsonl) + khung đã dùng khi đóng vai
        (mặc định skeleton_khung-2026-12-16.json).
Output: reports/data/step-01-<tên file>.json
Chạy:   uv run python -m poc.steps.s01_roleplay_stats [--file roleplay-2.jsonl --skeleton skeleton_roleplay.json]
"""
import argparse
import json
import re
from collections import Counter
from statistics import mean

from poc.common.config import ROOT, load_config

TAO_MAY = re.compile(r"\b(tao|mày|mi|tụi mày|tụi bây)\b", re.IGNORECASE)


def origin_name(o: str) -> str:
    """Rút gọn nhãn nguồn gốc tin: kept / edited / typed."""
    return {"draft_kept": "kept", "draft_edited": "edited", "typed": "typed"}[o]


def main() -> None:
    """Đọc file xuất, đối chiếu khung để lấy mức căng thẳng từng lượt, ghi số liệu."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="roleplay.jsonl")
    ap.add_argument("--skeleton", default="skeleton_khung-2026-12-16.json")
    args = ap.parse_args()
    cfg = load_config()
    rdir = ROOT / cfg["paths"]["roleplay_dir"]
    rows = [json.loads(l) for l in (rdir / args.file).read_text(encoding="utf-8").splitlines() if l.strip()]
    skel = {it["conversation_id"]: it for it in json.loads((rdir / args.skeleton).read_text(encoding="utf-8"))}

    total, words = Counter(), {"kept": [], "edited": [], "typed": []}
    convs, tao_may = [], []
    n_draft = 0
    for r in rows:
        m, cid = r["meta"], r["conversation_id"]
        sk = skel[cid]
        # Lưu ý: khung phải đúng bản người dùng đã đóng vai, kiểm bằng mã đơn trên thẻ.
        assert sk["card"]["order_code"] == m["card"]["order_code"], f"{cid}: khung không khớp file xuất"
        cust_skel = [t for t in sk["turns"] if t["role"] == "customer"]
        counts = Counter()
        cust = [t for t in r["turns"] if t["role"] == "customer"]
        for k, (turn, origins) in enumerate(zip(cust, m["message_origin"])):
            for msg, o in zip(turn["messages"], origins):
                o = origin_name(o)
                counts[o] += 1
                words[o].append(len(msg.split()))
                if TAO_MAY.search(msg):
                    tao_may.append({"conversation_id": cid, "persona": m["persona"], "turn": k,
                                    "tension": cust_skel[k]["tension"], "rudeness": m["rudeness_effective"]})
        drafts = sum(len(t) for t in m.get("drafts") or [])
        n_draft += drafts
        deleted = drafts - counts["kept"] - counts["edited"]
        total += counts
        convs.append({"conversation_id": cid, "persona": m["persona"], "speech_style": m["card"]["speech_style"],
                      "rudeness": m["rudeness_effective"], "end": m["end"], **counts, "draft_deleted": deleted,
                      "staff_edited": sum(bool(t.get("edited")) for t in r["turns"] if t["role"] == "staff"),
                      "note": m.get("note", ""), "customer_xung_selected": m.get("customer_xung")})

    msgs = sum(total.values())
    first_tao = {}
    for t in tao_may:
        first_tao.setdefault(t["conversation_id"], t)
    out = {
        "conversations": len(rows),
        "customer_messages": msgs,
        "origin": dict(total),
        "origin_pct": {k: round(100 * v / msgs, 1) for k, v in total.items()},
        "drafts_offered": n_draft,
        "drafts_deleted": n_draft - total["kept"] - total["edited"],
        "words_mean": {k: round(mean(v), 1) for k, v in words.items() if v},
        "tao_may_messages": len(tao_may),
        "tao_may_first_turn": list(first_tao.values()),
        "staff_edited": sum(c["staff_edited"] for c in convs),
        "notes_filled": sum(bool(c["note"]) for c in convs),
        "per_conversation": convs,
    }
    path = ROOT / f"reports/data/step-01-{args.file.removesuffix('.jsonl')}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} hội thoại, {msgs} tin khách: {dict(total)}; câu mẫu bị xoá {out['drafts_deleted']}")
    print(f"tao/mày: {len(tao_may)} tin, lượt đầu tiên: {[(t['conversation_id'], t['tension']) for t in first_tao.values()]}")
    print("->", path)


if __name__ == "__main__":
    main()
