"""Test luật kịch bản: cộng trừ theo tính cách, giới hạn 2–10, giảm tối đa 2, chuyển bước."""
import pytest

from poc.common.config import load_config
from poc.sim.rules import apply_staff_turn, initial_state, mark_info_given

SC = load_config()["scenario"]


def start(persona="angry", group="A", history="first_contact", rudeness=3):
    """Trạng thái đầu cho test."""
    return initial_state(persona, group, history, rudeness, SC)


def run(state, labels):
    """Áp một chuỗi nhãn."""
    for lb in labels:
        state = apply_staff_turn(state, lb, SC)
    return state


@pytest.mark.parametrize("persona,history,expected", [
    ("angry", "first_contact", 6), ("angry", "third_promised_check", 8),
    ("anxious", "second_no_reply", 5), ("sly", "refused_before", 7), ("easygoing", "first_contact", 2),
    # Sàn theo lịch sử: nhắn lần 3 / đã bị từ chối thì từ 7, nhắn lần 2 thì từ 4.
    ("anxious", "third_promised_check", 7), ("easygoing", "second_no_reply", 4),
])
def test_initial_tension(persona, history, expected):
    assert start(persona, history=history).tension == expected


def test_rudeness_capped_by_persona():
    assert start("easygoing", rudeness=3).rudeness_level == 1
    assert start("anxious", rudeness=3).rudeness_level == 2
    assert start("angry", rudeness=2).rudeness_level == 2


def test_floor_and_ceiling():
    assert run(start("easygoing"), ["apology_specific"]).tension == 2
    assert run(start("angry", history="third_promised_check"), ["blame"]).tension == 10


def test_max_drop_two_per_turn():
    s = start("angry", history="third_promised_check")  # 8
    assert run(s, ["concrete_solution"]).tension == 6


def test_first_vs_repeat_label():
    s = run(start("angry"), ["stall"])
    assert s.tension == 7
    # Chen câu hỏi thông tin để không dính luật "hỏi mãi không được trả lời"
    assert run(s, ["ask_needed_info", "stall"]).tension == 9
    # Lo lắng: bắt chờ lần nào cũng +2
    assert run(start("anxious"), ["stall"]).tension == 6


def test_sly_dislikes_probing_and_ignores_apology():
    s = start("sly", group="C")
    assert run(s, ["ask_needed_info"]).tension == 5
    assert run(s, ["apology_specific"]).tension == 4


def test_policy_refusal_by_group():
    assert run(start("angry", "A"), ["policy_refusal"]).tension == 8
    assert run(start("angry", "A"), ["policy_refusal_alt"]).tension == 7
    assert run(start("angry", "C"), ["policy_refusal"]).tension == 8
    assert run(start("angry", "C"), ["policy_refusal_alt"]).tension == 6


def test_policy_errors_recorded():
    # Bắt đầu 8 để lượt hứa bừa đầu tiên chưa chốt phiên (8 → 6 > ngưỡng 4)
    s = run(start("angry", "A", history="third_promised_check"),
            ["over_promise", "ask_needed_info", "policy_refusal"])
    assert s.policy_errors == (1, 3)
    assert run(start("angry", "C"), ["policy_refusal_alt"]).policy_errors == ()


def test_b1_transitions():
    assert run(start(), ["ask_needed_info"]).step == "B2"
    assert run(start(), ["apology_specific"]).step == "B2"
    assert run(start("angry", history="third_promised_check"), ["concrete_solution"]).step == "B3"


def test_b2_to_b3_when_info_given():
    s = run(start(), ["ask_needed_info"])
    assert mark_info_given(s).step == "B3"


def test_close_success_group_threshold():
    s = run(start("angry", "A"), ["apology_specific", "concrete_solution"])  # 6 → 5 → 3
    assert s.step == "B5ok"
    s = run(start("angry", "A", history="third_promised_check"), ["concrete_solution"])  # 8 → 6
    assert s.step == "B3"


def test_sly_closes_group_a_at_five():
    # Lươn lẹo nhóm A chốt ở ≤ 5 (người dùng chốt 2026-12-18); tính cách khác vẫn ≤ 4.
    s = run(start("sly", "A", history="second_no_reply"), ["concrete_solution"])  # 5 → 4
    assert s.step == "B5ok"
    s = run(start("sly", "A"), ["ask_needed_info", "evidence_explain", "concrete_solution"])  # 4 → 5 → 6 → 5
    assert s.step == "B5ok"
    s = run(start("anxious", "A", history="second_no_reply"), ["evidence_explain", "evidence_explain"])
    assert s.step != "B5ok"


def test_group_c_closes_with_reasoned_refusal():
    s = run(start("sly", "C"), ["policy_refusal_alt"])  # 4 → 4, ngưỡng C là 6
    assert s.step == "B5ok"


def test_escalate_by_persona_threshold():
    assert run(start("angry"), ["blame"]).step == "B4"            # 6 → 9
    assert run(start("easygoing", history="second_no_reply"), ["ask_again"]).step == "B4"  # 4 → 6


def test_b4_back_to_b3_on_solution():
    s = run(start("angry"), ["blame"])          # 9, B4
    s = run(s, ["concrete_solution"])           # 7 > 4: chưa chốt
    assert s.step == "B3"


def test_leave_after_streak_at_leave_level():
    s = run(start("angry", history="third_promised_check"), ["blame"])  # 10, lượt 1 ở mức bỏ đi
    assert s.step == "B4"
    s = run(s, ["stall", "stall"])                                      # lượt 2, 3: vẫn cố giữ
    assert s.step == "B4"
    assert run(s, ["stall"]).step == "B5fail"                           # lượt 4: bỏ đi
    # Dễ tính: ngưỡng 7, cố giữ 3 lượt
    s = run(start("easygoing", history="second_no_reply"), ["blame", "blame"])
    assert s.step == "B4"
    assert run(s, ["stall"]).step == "B5fail"


def test_streak_resets_when_tension_drops():
    s = run(start("angry", history="third_promised_check"), ["blame", "stall", "stall"])  # 3 lượt ở 10
    s = run(s, ["concrete_solution"])                                                   # 8: hết chuỗi
    assert s.high_streak == 0 and s.step != "B5fail"


def test_max_turns():
    s = run(start("easygoing"), ["ask_needed_info"] * 21)
    assert s.step == "B5fail"


def test_terminal_state_frozen():
    s = run(start("angry", "A"), ["apology_specific", "concrete_solution"])
    assert run(s, ["blame"]) == s


def test_unknown_label_raises():
    with pytest.raises(ValueError):
        apply_staff_turn(start(), "hello", SC)


def test_evidence_explain_delta_and_step():
    # Bằng chứng dẫn đúng: nổi nóng, lươn lẹo khó chịu lần đầu (+1), lần 2 dịu (−1); lo lắng, dễ tính dịu ngay (−1).
    assert run(start("sly", "C"), ["evidence_explain"]).tension == 5
    assert run(start("sly", "C"), ["evidence_explain", "apology_specific", "evidence_explain"]).tension == 4
    assert run(start("anxious", "C"), ["evidence_explain"]).tension == 3
    s = run(start("sly", "C"), ["evidence_explain"])
    assert s.step == "B3" and s.policy_errors == ()


def test_evidence_explain_is_not_resolution():
    s = start("easygoing", "C")
    assert run(s, ["evidence_explain"]).step == "B3"


def test_misinform_recorded_in_every_group():
    for group in ("A", "B", "C"):
        s = run(start("anxious", group), ["misinform"])
        assert s.policy_errors == (1,)
        assert s.tension == 6
        assert s.step == "B3"
    assert run(start("easygoing", "B"), ["misinform"]).tension == 3


def test_no_progress_adds_from_second_in_a_row():
    # Lo lắng: xin lỗi văn mẫu 0, nhưng câu không tiến triển thứ 2 liền nhau +1
    s = run(start("anxious"), ["apology_generic"])
    assert s.tension == 4
    s = run(s, ["apology_generic"])
    assert s.tension == 5
    assert run(s, ["stall"]).tension == 8            # +2 bắt chờ, +1 hỏi mãi
    assert run(s, ["ask_needed_info", "stall"]).tension == 7   # câu hỏi thông tin cắt chuỗi


def test_easygoing_only_early_histories():
    import random
    from poc.steps.s05_pilot_skeleton import make_card
    rng = random.Random(0)
    hist = {make_card("easygoing", 0, SC, rng, {"product": set(), "style": set()})["history"] for _ in range(60)}
    assert hist <= {"first_contact", "second_no_reply"}


def test_confirm_and_ask_delta_step_and_repeat():
    # Lần đầu −1 (lươn lẹo 0), đưa phiên sang mặc cả; từ lần 2 +1 và tính vào chuỗi không tiến triển.
    s = run(start("anxious"), ["ask_needed_info"])
    s = mark_info_given(s)
    assert s.step == "B3"
    s1 = run(start("anxious"), ["confirm_and_ask"])
    assert (s1.tension, s1.step) == (3, "B3")
    assert run(start("sly"), ["confirm_and_ask"]).tension == 4
    s2 = run(s1, ["confirm_and_ask"])
    assert s2.tension == 4 and s2.no_progress_streak == 1
    assert run(s2, ["stall"]).tension == 7          # +2 bắt chờ, +1 không tiến triển lần 2
    assert run(s1, ["stall"]).tension == 5          # lần đầu không tính vào chuỗi
    assert not run(start("easygoing"), ["confirm_and_ask"]).policy_errors
