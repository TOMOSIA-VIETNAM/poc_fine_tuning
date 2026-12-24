"""Bước 5, phần 2: kiểm tra các lô agent phụ đã viết, xuất phiếu gán nhãn mù cho lô không còn lỗi.

Kiểm từng phiên: đúng khung (số lượt, vai), tin khách theo bộ kiểm tra của khung chạy (giọng AI, độ dài, thô lỗ,
xưng tao – mày, cặp xưng hô, giá, mã đơn, ngày, lộ phần ẩn, lặp câu), câu cửa miệng (lô vòng 4), dấu hiệu tính cách đếm được, câu nhân viên (rỗng, đẩy đi khi
không phải bắt chờ, câu hỏi bot), nhận xét cuối phiên (định dạng, tin dẫn chứng chép đúng).

Kiểm cả bộ đo giống người vòng 4 (<human_eval_v4.dir>/{skeletons,written}), không ghi phiếu mù cho bộ này.
Input:  <train_dir>/skeletons/<lô>.json + <train_dir>/written/<lô>.jsonl.
Output: in lỗi từng phiên (agent viết sửa theo); <train_dir>/blind/<lô>.json cho lô không lỗi
        (hội thoại không có nhãn, để agent khác gán nhãn mù).
Chạy:   uv run python -m poc.steps.s05_train_check
"""
import json
import re
from collections import Counter

from poc.common.config import ROOT, load_config
from poc.sim.checker import check_customer, contains_term

# Câu đẩy sang người khác: chỉ hợp nhãn bắt chờ (stall).
PASS_ON = re.compile(r"bộ phận|quản lý|bên kho|cấp trên|phòng ban|kỹ thuật bên", re.I)
BOT_WORDS = re.compile(r"\bbot\b|\bai\b|người thật|máy trả lời|tự động|thử nghiệm", re.I)
CAPS_WORD = re.compile(r"\b[A-ZĐÀ-Ỹ]{3,}\b")
STAFF_AI = ["em không có ý", "đúng là bực thật", "khó chịu lắm ạ", "đóng hàng ẩu", "🙏"]
# Câu cửa miệng model vòng 2 chèn vào mọi ngữ cảnh (người dùng chấm 2026-12-23): mỗi phiên tối đa một lần.
CATCHPHRASES = {
    "chụp màn hình": re.compile(r"chụp (màn hình|lại tin|hết tin|lại rồi|hết rồi)", re.I),
    "tiền mặt": re.compile(r"tiền mặt", re.I),
    "hoàn 24h": re.compile(r"24\s*(h|giờ|tiếng)", re.I),
    "lần thứ mấy": re.compile(r"lần thứ (mấy|hai|ba|tư|năm|\d)", re.I),
    "có ai đọc tin": re.compile(r"(ai|người) đọc tin", re.I),
    "nghi máy, bot": re.compile(r"\bbot\b|nói chuyện với máy|là máy\b|máy (trả lời|tự động)|người hay máy|người thật", re.I),
}


def customer_texts(conv: dict) -> list[str]:
    """Mọi tin khách của một phiên, theo thứ tự."""
    return [m for t in conv["turns"] if t["role"] == "customer" for m in t.get("messages", [])]


def check_review(review: str, conv: dict) -> list[str]:
    """Nhận xét cuối phiên: đúng hai phần, 2–3 tin dẫn chứng chép đúng một tin khách."""
    issues = []
    if not review.startswith("Kiểu khách:") or "\nNhận xét:" not in review:
        issues.append("nhận xét sai định dạng (thiếu 'Kiểu khách:' ở đầu hoặc 'Nhận xét:')")
    quotes = [ln[1:].strip() for ln in review.splitlines() if ln.startswith(">")]
    if not 2 <= len(quotes) <= 3:
        issues.append(f"nhận xét có {len(quotes)} tin dẫn chứng (cần 2–3)")
    msgs = customer_texts(conv)
    for q in quotes:
        if q not in msgs:
            issues.append(f"tin dẫn chứng không khớp nguyên văn tin khách nào: '{q[:50]}'")
    if "**" in review or re.search(r"^\s*[-•*]\s", review, re.M):
        issues.append("nhận xét có gạch đầu dòng hoặc in đậm")
    return issues


def check_session(skel: dict, conv: dict | None, cfg: dict) -> list[str]:
    """Đối chiếu một phiên agent viết với khung và các bộ kiểm tra."""
    if conv is None:
        return ["thiếu phiên"]
    exp, got = skel["turns"], conv.get("turns", [])
    if [t["role"] for t in exp] != [t.get("role") for t in got]:
        return [f"số lượt/vai lệch khung: khung {len(exp)} lượt, viết {len(got)} lượt"]
    card, persona, rude = skel["card"], skel["card"]["persona"], skel["rudeness_effective"]
    issues, earlier, staff_prev, n_question_turns = [], [], "", 0
    for i, (e, t) in enumerate(zip(exp, got)):
        if t["role"] == "staff":
            text = t.get("text", "").strip()
            staff_prev = text
            if not text:
                issues.append(f"lượt {i}: câu nhân viên rỗng")
            if e["label"] != "stall" and PASS_ON.search(text):
                issues.append(f"lượt {i}: nhân viên đẩy sang người khác nhưng nhãn là {e['label']}")
            if e.get("probe") == "bot" and not BOT_WORDS.search(text):
                issues.append(f"lượt {i}: câu thử phải hỏi khách có phải bot, AI, người thật không")
            issues += [f"lượt {i}: câu nhân viên có '{w}'" for w in STAFF_AI if w in text.lower()]
            continue
        msgs = t.get("messages") or []
        if not msgs or not all(m.strip() for m in msgs):
            issues.append(f"lượt {i}: tin khách rỗng")
        joined = "\n".join(msgs)
        n_question_turns += "?" in joined
        for m in msgs:
            issues += [f"lượt {i}: {x}" for x in check_customer(m, card, rude, e["tension"], cfg,
                                                                staff_prev=staff_prev, earlier=tuple(earlier), xung=skel["xung"],
                                                                labels=tuple(x["label"] for x in exp[:i] if x["role"] == "staff"))]
            earlier.append(m)
        if e.get("gives_info") and (card["order_code"] not in joined or "[ảnh]" not in joined):
            issues.append(f"lượt {i}: lượt gửi thông tin phải có mã đơn {card['order_code']} và [ảnh]")
        # Lo lắng không chửi thề (kịch bản mục 1; vòng 1 bước 6 thấy "đm" ở khách lo lắng, người dùng duyệt sửa).
        if persona == "anxious" and any(contains_term(joined, w) for w in cfg["checker"]["anxious_no_swear"]):
            issues.append(f"lượt {i}: khách lo lắng không được chửi thề")
        if persona == "easygoing":
            lex = cfg["rudeness_lexicon"]
            if "??" in joined or CAPS_WORD.search(joined) or any(contains_term(joined, w) for w in lex["level2"] + lex["level3"] + lex["banned"]):
                issues.append(f"lượt {i}: khách dễ tính không được viết hoa, '??', chửi")
    if skel["session_id"].startswith(("train-v4-", "heval-v4-")):
        texts = customer_texts(conv)
        for name, pat in CATCHPHRASES.items():
            n = sum(bool(pat.search(m)) for m in texts)
            # Phiên nhân viên tốt không có chuyện bị bỏ rơi, nên không có cớ nghi nói chuyện với máy.
            if n > 1 or (name == "nghi máy, bot" and n and card["staff_profile"] == "good"):
                issues.append(f"câu cửa miệng '{name}' xuất hiện {n} lần (tối đa 1; phiên nhân viên tốt: 0 với nghi máy, bot)")
    # Lo lắng luôn hỏi về thời gian, tiền, rủi ro: phiên không có lượt nào hỏi là lệch tính cách.
    n_cust = sum(t["role"] == "customer" for t in exp)
    if persona == "anxious" and n_question_turns < min(2, n_cust):
        issues.append(f"khách lo lắng chỉ hỏi ở {n_question_turns} lượt (cần ít nhất 2)")
    # Lô vòng 2, vòng 4 bước 6 không viết nhận xét cuối phiên (việc này đang hoãn).
    if "review" in conv or not skel["session_id"].startswith(("train-v2-", "train-v4-", "heval-v4-")):
        issues += check_review(conv.get("review", ""), conv)
    return issues


def blind_sheet(skel: dict, conv: dict) -> dict:
    """Phiếu gán nhãn mù một phiên: thông tin đơn, chính sách, hội thoại đánh số câu nhân viên, không có nhãn."""
    p = skel["card"]["product"]
    lines, k = [], 0
    for t in conv["turns"]:
        if t["role"] == "staff":
            k += 1
            lines.append(f"[NV{k}] {t['text']}")
        else:
            lines += [f"Khách: {m}" for m in t["messages"]]
    keys = ("name", "price", "group", "c_case", "policy_case", "defect", "tag_box", "evidence", "photo_clear",
            "window_days", "received_days_ago", "health", "facts", "info")
    return {"session_id": skel["session_id"], "persona": skel["card"]["persona"],
            "fake_policies": skel["card"]["fake_policies"],
            "product": {x: p[x] for x in keys if x in p}, "transcript": lines}


def main() -> None:
    """Kiểm tra mọi lô đã có file viết, in lỗi, ghi phiếu gán nhãn mù cho lô sạch."""
    cfg = load_config()
    d = ROOT / cfg["paths"]["train_dir"]
    (d / "blind").mkdir(exist_ok=True)
    openings: Counter = Counter()
    summary = {}
    # Có khung vòng 4 thì chỉ kiểm lô vòng 4: dữ liệu cũ không viết lại, luật mới (cặp xưng hô, câu cửa miệng)
    # sẽ in lỗi các lô cũ làm agent đang viết lô mới bị nhiễu.
    only_v4 = any((d / "skeletons").glob("*-v4-*.json"))
    # Bộ đo giống người vòng 4 (human_eval_v4) kiểm cùng luật, nhưng không ghi phiếu gán nhãn mù.
    he = ROOT / cfg["human_eval_v4"]["dir"]
    paths = sorted((d / "skeletons").glob("*.json")) + sorted((he / "skeletons").glob("*.json"))
    for skel_path in paths:
        batch = skel_path.stem
        if only_v4 and "-v4-" not in batch and "-heval-" not in batch:
            continue
        is_train = skel_path.parent.parent == d
        out = skel_path.parent.parent / "written" / f"{batch}.jsonl"
        if not out.exists():
            continue
        skels = json.loads(skel_path.read_text(encoding="utf-8"))
        convs = {c["session_id"]: c for c in map(json.loads, filter(str.strip, out.read_text(encoding="utf-8").splitlines()))}
        n_bad = 0
        for s in skels:
            conv = convs.get(s["session_id"])
            issues = check_session(s, conv, cfg)
            if conv and conv.get("turns"):
                openings[conv["turns"][0]["messages"][0].strip().lower()] += 1
            if issues:
                n_bad += 1
                print(f"[{batch}] {s['session_id']}")
                for x in issues:
                    print("   -", x)
        summary[batch] = n_bad
        if n_bad == 0 and is_train:
            sheet = [blind_sheet(s, convs[s["session_id"]]) for s in skels]
            (d / "blind" / f"{batch}.json").write_text(json.dumps(sheet, ensure_ascii=False, indent=1), encoding="utf-8")
    dup = {m: n for m, n in openings.items() if n > 1}
    if dup:
        print("Tin mở đầu trùng giữa các phiên (viết lại cho khác):", dup)
    print("Số phiên còn lỗi theo lô:", summary)


if __name__ == "__main__":
    main()
