"""Dò dấu hiệu tính cách cho web demo (src/poc/sim/persona_cues.py)."""
from poc.common.config import load_config
from poc.sim.persona_cues import notes

CFG = load_config()
LEX = CFG["rudeness_lexicon"]
BAG = next(p for p in CFG["scenario"]["products"] if p.get("sly_claim", "").startswith("Khoá kéo"))


def card(persona, fake=()):
    """Thẻ khách tối thiểu cho dò dấu hiệu."""
    return {"persona": persona, "product": BAG, "fake_policies": list(fake)}


def test_anxious_pleading_is_not_order():
    """Xin số điện thoại để gọi là năn nỉ của khách lo lắng, không phải ra lệnh; báo sàn 'cho chắc' là dấu hiệu."""
    n = notes("con cho cô xin số điện thoại shop đi, cô sợ mất tiền lắm\nthôi cô báo sàn cho chắc", "anxious",
              card("anxious"), 3, [], LEX)
    assert not n["off"]
    assert any("ax6" in s for s in n["signs"]) and any("sợ" in s for s in n["signs"])


def test_sly_fake_policy_and_truth_before_evidence():
    """Lươn lẹo viện chính sách bịa trên thẻ là dấu hiệu; tự khai sự thật khi chưa bị chỉ bằng chứng là lệch vai."""
    c = card("sly", ["refund_24h"])
    assert any("chính sách bịa" in s for s in notes("sàn quy định hoàn trong 24h mà em", "sly", c, 2, [], LEX)["signs"])
    t = "thật ra túi nhỏ, không ưng thôi"
    assert notes(t, "sly", c, 2, ["ask_needed_info"], LEX)["off"]
    assert not notes(t, "sly", c, 4, ["evidence_explain"], LEX)["off"]


def test_easygoing_threat_is_off_role():
    """Khách dễ tính dọa bóc phốt là lệch vai."""
    n = notes("nhờ em xem giúp chị, không thì chị bóc phốt đó", "easygoing", card("easygoing"), 2, [], LEX)
    assert n["off"] and n["signs"]


def test_order_at_end_of_line_in_multiline_message():
    """Câu ra lệnh ở cuối một dòng giữa tin nhiều dòng vẫn bắt được (trước đây chỉ khớp cuối cả tin)."""
    n = notes("quần mặc không vừa, làm luôn đi\nđừng bắt khách chờ", "angry", card("angry"), 1, ["stall"], LEX)
    assert any("an0" in s for s in n["signs"])


def test_context_signs():
    """Dấu hiệu theo ngữ cảnh: lươn lẹo né khi bị chỉ bằng chứng, dễ tính mở đầu lịch sự, dễ tính phản bác khi bị đổ lỗi."""
    sly = notes("video lúc đó nó trơn mà, giờ mới kẹt thôi", "sly", card("sly"), 4, ["ask_needed_info", "evidence_explain"], LEX)
    assert any("sl3" in s for s in sly["signs"]) and not sly["off"]
    ez = notes("chào em, chị mua cái túi mà khoá kẹt, đổi được không em?", "easygoing", card("easygoing"), 0, [], LEX)
    assert any("ez1" in s for s in ez["signs"])
    ez = notes("chị dùng bình thường mà em, đâu phải chị làm hỏng", "easygoing", card("easygoing"), 3, ["blame"], LEX)
    assert any("ez5" in s for s in ez["signs"])
