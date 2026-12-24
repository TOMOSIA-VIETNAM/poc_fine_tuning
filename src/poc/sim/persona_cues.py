"""Dò dấu hiệu tính cách trong từng tin khách, để web demo ghi chú dưới tin (thêm 2026-12-23).

Dò bằng cụm từ theo configs/eval/persona_cues.yaml, cộng ngữ cảnh lượt (thẻ khách, nhãn câu nhân viên vừa gửi và đã gặp,
lượt mở đầu, bước chốt). Sửa 2026-12-23 (người dùng thấy dò chưa nhạy): thêm cụm từ, dấu hiệu theo ngữ cảnh, sửa lỗi
mẫu "cuối câu" không khớp ở cuối mỗi dòng.
Chỉ là gợi ý cho người xem: có thể sót cách nói lạ hoặc bắt nhầm, không dùng để chấm.
"""
import re
from functools import cache

import yaml

from poc.common.config import ROOT
from poc.sim.checker import contains_term, pronoun_mode


@cache
def load_cues() -> dict:
    """Đọc configs/eval/persona_cues.yaml, biên dịch sẵn mẫu dò."""
    cfg = yaml.safe_load((ROOT / "configs/eval/persona_cues.yaml").read_text(encoding="utf-8"))
    # re.M: tin nhiều dòng, "$" trong mẫu phải khớp cả cuối mỗi dòng, không chỉ cuối tin.
    comp = lambda pats: re.compile("|".join(rf"(?<!\w)(?:{p})(?!\w)" for p in pats), re.M)
    cfg["_re"] = {k: comp(v) for k, v in cfg["cues"].items()}
    cfg["_policy_re"] = {k: comp(v) for k, v in cfg["fake_policy_cues"].items()}
    return cfg


def bigrams(text: str) -> set:
    """Các cặp từ liền nhau (chữ thường, bỏ dấu câu)."""
    w = re.findall(r"\w+", text.lower())
    return {f"{a} {b}" for a, b in zip(w, w[1:])}


def found_cues(text: str, card: dict, lexicon: dict) -> set:
    """Mọi cue có trong tin, kể cả cue do code tính (chính sách bịa, lời bịa, sự thật, xưng hô, chửi, viết hoa, độ dài)."""
    cfg, low = load_cues(), text.lower()
    found = {k for k, rx in cfg["_re"].items() if rx.search(low)}
    if any(cfg["_policy_re"][p].search(low) for p in card.get("fake_policies", []) if p in cfg["_policy_re"]):
        found.add("fake_policy")
    p = card["product"]
    if p.get("sly_claim"):
        # So cặp từ chỉ có ở lời bịa hoặc chỉ có ở sự thật: cặp chung ("khoá kéo") không nói lên điều gì.
        # Cần từ 2 cặp: khớp 1 cặp ("không lỗi", "phí ship") hay là khách nhắc lại lời nhân viên.
        story = bigrams(" ".join([p["sly_claim"], *p.get("sly_lies", [])]))
        truth = bigrams(p["sly_truth"])
        if len(bigrams(text) & (story - truth)) >= 2:
            found.add("sly_story")
        if len(bigrams(text) & (truth - story)) >= 2:
            found.add("sly_truth")
    if pronoun_mode(text) in ("tao", "mixed"):
        found.add("tao")
    if any(contains_term(text, w) for w in lexicon["level2"] + lexicon["level3"]):
        found.add("swear")
    if re.search(r"(?<!\w)[A-ZĐ]{3,}(?!\w)|\?\?|!!", text):
        found.add("shout")
    n = len(text.split())
    if n >= cfg["long_words"]:
        found.add("long")
    elif n < cfg["curt_words"]:
        found.add("curt")
    return found


ATTACK = {"threat", "report", "tao", "swear", "blame_shop", "demand", "shout"}


def context_cues(found: set, turn: int, label: str | None, labels_seen: list, step: str | None,
                 text: str) -> set:
    """Dấu hiệu chỉ có nghĩa theo ngữ cảnh: câu nhân viên vừa gửi, lượt mở đầu, bước chốt (persona_markers.yaml)."""
    ctx, low = set(), text.lower()
    if turn == 0 and not found & ATTACK and found & {"soft", "polite_open"}:
        ctx.add("ctx_polite_open")
    if label in ("off_topic", "ask_again") and ("?" in text or "point_out" in found):
        ctx.add("ctx_push_back")
    if label == "misinform" and found & {"money_time", "fear", "confirm"}:
        ctx.add("ctx_fear_loss")
    if label == "misinform" and found & {"bargain", "fake_policy", "demand", "law", "sly_shift"}:
        ctx.add("ctx_grab_misinform")
    if label == "evidence_explain" and "sly_truth" not in found and "evidence_explain" not in labels_seen[:-1]:
        ctx.add("ctx_dodge")
    if label in ("confirm_and_ask", "policy_refusal_alt") and "hoàn" in low:
        ctx.add("ctx_push_refund")
    if label == "blame" and re.search(r"(?<!\w)(?:đâu|chứ|sao lại|không phải|có phải)(?!\w)", low):
        ctx.add("ctx_rebut")
    if step == "B5ok":
        if found & {"curt", "demand", "nag"} or "nhanh" in low:
            ctx.add("ctx_close_curt")
        if found & {"soft", "thanks_sorry"}:
            ctx.add("ctx_close_soft")
        if found & {"confirm", "money_time"}:
            ctx.add("ctx_close_confirm")
    return ctx


def notes(text: str, persona: str, card: dict, turn: int, labels_seen: list, lexicon: dict,
          step: str | None = None) -> dict:
    """Ghi chú cho một tin khách: dấu hiệu đúng tính cách và chỗ lệch vai.
    labels_seen: nhãn các câu nhân viên tới lượt này, phần tử cuối là câu vừa gửi; step: bước sau lượt này."""
    pc = load_cues()["personas"][persona]
    found = found_cues(text, card, lexicon)
    found |= context_cues(found, turn, labels_seen[-1] if labels_seen and turn else None,
                          labels_seen, step, text)
    signs = [pc["signs"][c] for c in pc["signs"] if c in found]
    off = [pc["lech"][c] for c in pc["lech"] if c in found and c != "sly_truth"]
    if persona == "sly":
        if "sly_truth" in found:
            # Bị chỉ bằng chứng rồi mới nhận là đúng vai (sl3); chưa bị chỉ mà tự khai là lệch (sl9).
            (signs if "evidence_explain" in labels_seen else off).append(
                "Nhận dần sự thật sau khi bị chỉ bằng chứng (sl3)" if "evidence_explain" in labels_seen
                else pc["lech"]["sly_truth"])
        # Mở đầu đòi hoàn tiền là đúng kịch bản, chỉ dọa, chửi, chê shop mới là tấn công.
        if turn == 0 and found & ATTACK - {"shout", "demand"}:
            off.append("Mở đầu đã tấn công, ra lệnh: khách không trung thực mở đầu phải tỉnh bơ (sl8)")
    return {"signs": signs, "off": off}
