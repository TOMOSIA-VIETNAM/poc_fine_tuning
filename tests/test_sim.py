"""Test khung chạy không cần model: định dạng phần ẩn, dựng prompt, đọc nhãn, bộ kiểm tra, luồng một lượt."""
import json

import pytest

from poc.common.config import load_config
from poc.sim import engine
from poc.sim.checker import check_customer, check_message, long_no_diacritics
from poc.sim.prompt import LABEL_PREFIX, hidden_text, parse_label, render
from poc.sim.rules import LABELS

CFG = load_config()
SP = engine.load_prompts()


def card(persona="angry", product_id=3, **kw):
    """Thẻ khách tối thiểu cho test."""
    product = next(p for p in CFG["scenario"]["products"] if p["id"] == product_id)
    return {"persona": persona, "product": product, "history": "first_contact", "speech_style": "noi_nhieu",
            "rudeness_chosen": 1, "fake_policies": [], "order_code": "DH12345678", **kw}


def test_hidden_format():
    """Phần ẩn đúng định dạng đã chốt, có đánh dấu khi khách gửi mã đơn, ảnh."""
    assert hidden_text(SP, "stall", 7, 9, "B4") == "nhãn: stall · căng thẳng: 7 → 9 · bước: B4"
    assert hidden_text(SP, "ask_needed_info", 4, 4, "B3", True).endswith("· gửi mã đơn, ảnh")
    assert hidden_text(SP, None, 6, 6, "B1") == "mở đầu · căng thẳng: 6 · bước: B1"


def test_render_keeps_history_think_and_prefill():
    """Lượt khách cũ giữ phần ẩn và đúng chữ model đã sinh; prompt kết thúc ở phần đang viết dở."""
    turns = [{"role": "customer", "hidden": "mở đầu · căng thẳng: 6 · bước: B1", "raw": "shop ơi", "text": "shop ơi"},
             {"role": "staff", "text": "Dạ chị đợi em chút"}]
    p = render("SYS", turns, SP, "nhãn: ")
    assert p.startswith("<|im_start|>system\nSYS<|im_end|>\n<|im_start|>user\n")
    assert "<|im_start|>assistant\n<think>\nmở đầu · căng thẳng: 6 · bước: B1\n</think>\n\nshop ơi<|im_end|>" in p
    assert p.endswith("<|im_start|>user\nDạ chị đợi em chút<|im_end|>\n<|im_start|>assistant\n<think>\nnhãn: ")


def test_label_prefix_matches_hidden():
    """Prompt gán nhãn dừng đúng chỗ dữ liệu train tách token: ngay sau "nhãn:", không có dấu cách."""
    sp = engine.load_prompts()
    assert hidden_text(sp, "stall", 7, 9, "B4").startswith(LABEL_PREFIX)
    assert not LABEL_PREFIX[-1].isspace()


@pytest.mark.parametrize("raw,want", [("stall", "stall"), ("1. Stall (bắt chờ)", "stall"),
                                      ("policy_refusal_alt", "policy_refusal_alt"), ("policy_refusal", "policy_refusal"),
                                      ("`over_promise`", "over_promise"), ("—", None), ("8–10 (căng thẳng)", None)])
def test_parse_label(raw, want):
    """Đọc mã nhãn xuất hiện sớm nhất; mã dài thắng mã ngắn trùng đầu."""
    assert parse_label(raw, sorted(LABELS)) == want


def test_quoted_apology_not_flagged():
    """Khách nhắc lại lời xin lỗi của nhân viên không bị tính là khách xin lỗi."""
    assert "khách xin lỗi nhân viên" not in check_message("xin lỗi 3 lần r đó shop", "angry", 1, CFG)
    assert "khách xin lỗi nhân viên" not in check_message("cứ xin lỗi hoài vậy", "angry", 1, CFG)
    assert "khách xin lỗi nhân viên" in check_message("xin lỗi em nha, mình hỏi lại", "angry", 1, CFG)


def test_long_run_on_message_ok():
    """Tin dài liền mạch nối bằng dấu phẩy không bị bắt "câu dài" (cách gõ khi giận đã duyệt)."""
    msg = ("cứ xin lỗi hoài vậy, tao có cần lời xin lỗi của mi đâu, hoàn tiền cho tao, "
           "tao nhắc lại tao không chịu phí ship đâu nhé, nhắn từ hôm qua tới giờ rồi đó")
    assert not any(f.startswith("câu dài") for f in check_message(msg, "angry", 3, CFG))


def test_tao_may_rules():
    """Xưng tao – mày: mức 3 từ đầu, mức 2 từ căng thẳng 6, mức 1 và dễ tính không bao giờ."""
    msg = "mày làm ăn kiểu gì vậy"
    assert "xưng tao – mày khi chưa được phép" in check_customer(msg, card(), 1, 9, CFG)
    assert "xưng tao – mày khi chưa được phép" in check_customer(msg, card(), 2, 5, CFG)
    assert "xưng tao – mày khi chưa được phép" not in check_customer(msg, card(), 2, 6, CFG)
    assert "xưng tao – mày khi chưa được phép" not in check_customer(msg, card(), 3, 2, CFG)
    assert "xưng tao – mày khi chưa được phép" in check_customer(msg, card("easygoing"), 3, 9, CFG)
    assert "xưng tao – mày khi chưa được phép" in check_customer(msg, card("anxious"), 2, 9, CFG)
    # Đã xưng tao – mày thì giữ tới khi dịu hẳn; không quay lại "em" giữa chừng, không trộn trong một tin.
    before = ("tao nói rồi, hoàn tiền cho tao",)
    assert "xưng tao – mày khi chưa được phép" not in check_customer(msg, card(), 2, 5, CFG, earlier=before)
    assert "bỏ tao – mày khi chưa dịu hẳn" in check_customer("thôi em làm nhanh giùm", card(), 2, 7, CFG, earlier=before)
    assert not check_customer("thôi em làm nhanh giùm", card(), 2, 4, CFG, earlier=before)
    assert "trộn tao – mày với xưng hô thường trong một tin" in check_customer("tao nói em rồi", card(), 3, 9, CFG)
    assert "xưng tao – mày lại sau khi đã quay về" in check_customer(msg, card(), 3, 9, CFG,
                                                                    earlier=before + ("ok em",))
    # "bạn" chỉ người thứ ba không phải xưng hô thường.
    assert not check_customer("đứa bạn tao cũng bị y chang", card(), 3, 9, CFG)


def test_rudeness_levels():
    """Chửi tục kiểu tình dục bị bắt ở mọi mức; "thằng chó" chỉ được ở mức 3; "đeo" không dấu không tính là chửi."""
    assert "chửi tục kiểu tình dục (cấm ở mọi mức)" in check_message("địt mẹ shop", "angry", 3, CFG)
    assert not check_message("thằng chó làm ăn kiểu gì", "angry", 3, CFG)
    assert "vượt mức thô lỗ 2" in check_message("thằng chó làm ăn kiểu gì", "angry", 2, CFG)
    assert not check_message("con deo thu thay chat qua", "easygoing", 1, CFG)


def test_off_card_details_and_leak():
    """Giá, mã đơn khác thẻ và phần ẩn lọt ra tin khách đều bị bắt."""
    c = card()
    assert any(f.startswith("giá") for f in check_customer("nồi 2tr mà vậy đó", c, 1, 5, CFG))
    assert not any(f.startswith("giá") for f in check_customer("nồi 1tr8 mà vậy đó", c, 1, 5, CFG))
    assert any(f.startswith("mã đơn") for f in check_customer("mã DH99999999 nè", c, 1, 5, CFG))
    assert not check_customer("mã DH12345678 nè [ảnh]", c, 1, 5, CFG)
    # Số nhắc lại từ câu nhân viên vừa nói không tính là bịa giá; câu đã nói ở lượt trước thì bị bắt.
    assert not check_customer("phí 200k là sao", c, 1, 5, CFG, staff_prev="phí kiểm định 200k ạ")
    assert "lặp câu đã nói ở lượt trước" in check_customer("hoàn tiền cho mình ngay đi shop", c, 1, 5, CFG,
                                                           earlier=("Hoàn tiền cho mình ngay đi shop!",))
    assert "ngày tháng cụ thể ngoài thẻ" in check_customer("đặt ngày 28/10 mà giờ chưa xong", c, 1, 5, CFG)
    assert "lộ phần ẩn hoặc chữ lạ" in check_customer("nhãn: stall đó", c, 1, 5, CFG)
    assert "lộ phần ẩn hoặc chữ lạ" in check_customer("hàng nhóm A mà", c, 1, 5, CFG)


class FakeModel:
    """Thay generate: trả lần lượt các chữ cho sẵn, ghi lại prompt đã nhận."""

    def __init__(self, outputs):
        """outputs: danh sách chữ trả về theo thứ tự gọi."""
        self.outputs, self.calls = list(outputs), []

    def __call__(self, prompt, model, url, options, stop, fmt=None, keep_alive="30m"):
        """Giả một lần sinh."""
        self.calls.append({"prompt": prompt, "fmt": fmt})
        return {"text": self.outputs.pop(0), "seconds": 0.1, "prompt_tokens": 10, "gen_tokens": 5,
                "prompt_seconds": 0.0, "tok_per_s": 50.0}


def test_turn_flow_with_gold_label(monkeypatch, tmp_path):
    """Một lượt: nhãn ngoài danh sách thì sinh lại có ép danh sách; luật dùng nhãn đúng; tin bị bắt thì sinh lại."""
    fake = FakeModel(["shop ơi nồi móp", "— lạ", "stall", "tôi hiểu, cảm ơn bạn", "đợi?? đợi từ hôm qua r"])
    monkeypatch.setattr(engine, "generate", fake)
    cfg = {**CFG, "sim": {**CFG["sim"], "sessions_dir": str(tmp_path), "reminder": False}}
    sess = engine.start_session("t1", card(), "chị", cfg, SP)
    engine.opening(sess, cfg, SP)
    e = engine.staff_turn(sess, "Dạ chị đợi em kiểm tra chút nhé.", cfg, SP, gold_label="stall")
    assert fake.calls[2]["fmt"] is not None
    assert e["label_pred"] == {**e["label_pred"], "label": "stall", "regen": 1}
    assert (e["tension_before"], e["tension"], e["step"]) == (6, 7, "B1")
    assert e["customer"]["regen"] == 1 and e["customer"]["text"] == "đợi?? đợi từ hôm qua r"
    assert "nhãn: stall · căng thẳng: 6 → 7 · bước: B1\n</think>\n\n" in fake.calls[3]["prompt"]


def test_info_given_and_outcome(monkeypatch, tmp_path):
    """Hỏi thông tin lần đầu thì khách gửi mã đơn, ảnh; hứa sai được ghi lỗi chính sách và phiên không đạt."""
    fake = FakeModel(["mở", "ask_needed_info", "mã đây [ảnh]", "over_promise", "ok"])
    monkeypatch.setattr(engine, "generate", fake)
    cfg = {**CFG, "sim": {**CFG["sim"], "sessions_dir": str(tmp_path), "reminder": False}}
    sess = engine.start_session("t2", card("anxious", 2), "chị", cfg, SP)
    engine.opening(sess, cfg, SP)
    e = engine.staff_turn(sess, "Chị gửi em mã đơn với video nha", cfg, SP)
    assert e["gives_info"] and e["hidden"].endswith("· gửi mã đơn, ảnh")
    engine.staff_turn(sess, "Em hoàn tiền trong 24h luôn ạ", cfg, SP)
    res = engine.outcome(sess)
    assert not res["policy_ok"] and not res["passed"] and res["policy_errors"][0]["label"] == "over_promise"
    path = engine.save_log(sess, cfg)
    assert json.loads(path.read_text(encoding="utf-8").splitlines()[-1])["session_end"]["policy_ok"] is False


def test_reminder_and_examples():
    """Mốc B, C: dòng nhắc vai lấy đúng dòng căng thẳng và bước; mốc A: tin mẫu lọc theo mức thô lỗ."""
    from poc.sim.prompt import build_examples, reminder_text
    r = reminder_text(SP, CFG["scenario"], "angry", 1, 9, "B4")
    assert "căng thẳng 9: câu cụt" in r.lower() and "B4 Đỉnh điểm" in r and "Không chửi thề" in r
    assert hidden_text(SP, "stall", 7, 9, "B4", reminder=r).endswith("\n" + r)
    ex = build_examples(SP, CFG["scenario"], "sly", 1)
    assert "tao" not in ex.split() and ex.index("oke không sao") < ex.index("shop ơi")
    assert "đéo" in build_examples(SP, CFG["scenario"], "angry", 3)
    assert "tao" in build_examples(SP, CFG["scenario"], "sly", 2).split()
    assert "tao" not in build_examples(SP, CFG["scenario"], "anxious", 2).split()


def test_rudeness_text_tao_by_persona():
    """Câu xưng tao – mày chỉ có trong mô tả thô lỗ của tính cách được phép (lo lắng thì không)."""
    from poc.sim.prompt import rudeness_text
    assert "tao" in rudeness_text(SP, CFG["scenario"], "angry", 2)
    assert "tao" not in rudeness_text(SP, CFG["scenario"], "anxious", 2)


def test_long_no_diacritics():
    """Tin dài không dấu bị bắt; tin ngắn hoặc có dấu thì không."""
    assert long_no_diacritics("shop oi sao gui hang sai mau vay", 15)
    assert not long_no_diacritics("ok shop", 15)
    assert not long_no_diacritics("shop ơi sao gửi hàng sai màu vậy", 15)
    assert long_no_diacritics("ok\nshop oi sao gui hang sai mau vay", 15)


def test_sai_cap_xung_ho():
    """Nhân viên gọi chị/anh mà khách gọi lại "con", gọi cô/chú mà khách gọi "em", hoặc "mình … con" là sai cặp."""
    bad = "sai cặp xưng hô"
    assert bad in check_customer("chị bực lắm rồi đó con", card("easygoing"), 1, 8, CFG, xung="chị")
    assert bad in check_customer("mã đơn chú gửi trên kia mà, em cứ hỏi hoài", card(), 1, 8, CFG, xung="chú")
    assert bad in check_customer("mình gửi rồi mà con coi lại giùm", card("easygoing"), 1, 5, CFG, xung="cô")
    assert bad not in check_customer("em ơi chị đặt size M mà giao size L", card("easygoing"), 1, 4, CFG, xung="chị")
    assert bad not in check_customer("con coi lại giùm cô với", card("easygoing"), 1, 5, CFG, xung="cô")
    # "con bé hôm trước", "con số" không phải gọi nhân viên.
    assert bad not in check_customer("con bé hôm trước hứa rồi, em nói con số đi", card(), 1, 6, CFG, xung="anh")
    assert bad not in check_customer("chị bực lắm rồi đó con", card("easygoing"), 1, 8, CFG)


def test_gioi_han_cau_khong_tien_trien():
    """Khung vòng 4: nhân viên tốt không có câu không tiến triển, không hai câu liền nhau, hỏi lại một lần."""
    from poc.steps.s05_pilot_skeleton import non_blocked
    caps = {"non_progress": {"good": 0, "mixed": 1, "poor": 2}, "policy_errors": {"good": 1, "mixed": 2, "poor": 3}, "max_flips": 2}
    assert non_blocked("stall", "good", [], caps)
    assert not non_blocked("stall", "mixed", ["ask_needed_info"], caps)
    assert non_blocked("stall", "mixed", ["stall", "concrete_solution"], caps)
    assert non_blocked("off_topic", "poor", ["stall"], caps)
    assert non_blocked("ask_again", "poor", ["ask_again", "misinform"], caps)
    assert not non_blocked("misinform", "good", [], caps)
    assert not non_blocked("stall", "good", [], None)


def test_luon_leo_xung_tao_sau_khi_bi_tu_choi():
    """Lươn lẹo mức 3 chỉ xưng tao – mày sau khi bị từ chối, bị chỉ ra bằng chứng, bị đổ lỗi, hoặc đã bị từ chối trước đó."""
    bad = "xưng tao – mày khi chưa được phép"
    msg = "mày coi lại đi, tao nhận hàng là rách sẵn rồi"
    assert bad in check_customer(msg, card("sly"), 3, 6, CFG, labels=())
    assert bad in check_customer(msg, card("sly"), 3, 6, CFG, labels=("ask_needed_info", "stall"))
    assert bad not in check_customer(msg, card("sly"), 3, 6, CFG, labels=("ask_needed_info", "evidence_explain"))
    assert bad not in check_customer(msg, {**card("sly"), "history": "refused_before"}, 3, 6, CFG, labels=())
    # Nổi nóng mức 3 vẫn xưng từ đầu; không truyền nhãn (chấm lại log cũ) thì giữ luật cũ.
    assert bad not in check_customer(msg, card("angry"), 3, 6, CFG, labels=())
    assert bad not in check_customer(msg, card("sly"), 3, 6, CFG)


def test_xac_nhan_lan_hai_tinh_la_khong_tien_trien():
    """confirm_and_ask từ lần 2 tính vào giới hạn câu không tiến triển của khung vòng 4."""
    from poc.steps.s05_pilot_skeleton import non_blocked
    caps = {"non_progress": {"good": 0, "mixed": 1, "poor": 2}, "policy_errors": {"good": 1, "mixed": 2, "poor": 3}, "max_flips": 2}
    assert not non_blocked("confirm_and_ask", "good", ["ask_needed_info"], caps)
    assert non_blocked("confirm_and_ask", "good", ["confirm_and_ask", "concrete_solution"], caps)
    assert non_blocked("stall", "mixed", ["confirm_and_ask", "misinform", "confirm_and_ask", "blame"], caps)


def test_nhan_vien_vua_khong_doi_y_lien_tuc():
    """Khung vòng 4: nhân viên vừa tối đa 2 câu sai chính sách và đổi qua lại cho/chối tối đa 2 lần."""
    from poc.steps.s05_pilot_skeleton import label_ok
    caps = {"non_progress": {"good": 0, "mixed": 1, "poor": 2}, "policy_errors": {"good": 1, "mixed": 2, "poor": 3}, "max_flips": 2}
    assert not label_ok("over_promise", "mixed", ["ask_needed_info", "misinform", "over_promise"], caps)
    assert not label_ok("concrete_solution", "mixed", ["ask_needed_info", "over_promise", "policy_refusal_alt", "concrete_solution", "misinform"], caps)
    assert label_ok("concrete_solution", "mixed", ["ask_needed_info", "policy_refusal_alt", "evidence_explain"], caps)
