"""Luật kịch bản hoàn hàng (phần 2): mức căng thẳng và chuyển bước theo nhãn câu nhân viên.

Đặc tả: docs/kich-ban-hoan-hang.md (bản 2). Số liệu: configs/poc.yaml mục `scenario`.
Hàm thuần, không gọi model, không ngẫu nhiên. Dùng cho khung chạy (bước 3) và để kiểm tra
hội thoại tự sinh có đi đúng luật không.
"""
from dataclasses import dataclass, field, replace

TERMINAL = {"B5ok", "B5fail"}
# policy_refusal_alt: từ chối kèm phương án khác (nhóm A) / kèm điều khoản + phương án (nhóm B, C)
# evidence_explain: chỉ ra bằng chứng trên ảnh/thẻ khách + điều khoản, không buộc tội (thêm 2026-12-17)
# misinform: tư vấn sai chính sách theo hướng thiệt cho khách, vd. hạn 7 ngày, nhóm A bắt khách trả ship (thêm 2026-12-17)
# confirm_and_ask: xác nhận thông tin khách đã gửi, hỏi khách muốn xử lý thế nào (thêm 2026-12-18, người dùng duyệt)
LABELS = {
    "apology_specific", "apology_generic", "concrete_solution", "over_promise",
    "ask_needed_info", "ask_again", "stall", "blame", "off_topic",
    "policy_refusal", "policy_refusal_alt", "evidence_explain", "misinform", "confirm_and_ask",
}
# Câu nói về chính sách: đưa phiên từ mở đầu / đưa thông tin sang mặc cả.
POLICY_TALK = {"policy_refusal", "policy_refusal_alt", "evidence_explain", "misinform"}
# Câu đưa phiên sang mặc cả: nói chính sách, hoặc hỏi khách muốn đổi hay trả.
TO_BARGAIN = POLICY_TALK | {"confirm_and_ask"}


@dataclass(frozen=True)
class State:
    """Trạng thái một phiên."""
    persona: str
    group: str
    rudeness_level: int
    tension: int
    step: str = "B1"
    turn: int = 0
    info_given: bool = False
    high_streak: int = 0
    no_progress_streak: int = 0
    label_counts: dict = field(default_factory=dict)
    policy_errors: tuple = ()


def initial_state(persona: str, group: str, history: str, rudeness_chosen: int, sc: dict) -> State:
    """Tạo trạng thái đầu phiên: điểm gốc tính cách + điểm lịch sử, mức thô lỗ không vượt trần tính cách.
    Lưu ý: điểm bắt đầu không dưới sàn của lịch sử (nhắn lần 3 thì tính cách nào cũng đã căng)."""
    p = sc["personas"][persona]
    tension = max(p["base"] + sc["history_bonus"][history], sc["history_floor"][history])
    tension = min(tension, sc["tension_max"])
    return State(persona=persona, group=group, tension=tension,
                 rudeness_level=min(rudeness_chosen, p["rudeness_cap"]))


def label_delta(state: State, label: str, sc: dict) -> int:
    """Mức cộng trừ của một nhãn với tính cách và nhóm hiện tại.
    Lưu ý: nhãn có hai giá trị [lần đầu, từ lần 2] đọc số lần từ state.label_counts (trước khi đếm lượt này)."""
    if label.startswith("policy_refusal"):
        alt = label == "policy_refusal_alt"
        if state.group == "A":
            pr = sc["policy_refusal"]["group_a"]
            return pr["with_alternative"] if alt else pr["plain"]
        pr = sc["policy_refusal"]["group_bc"]
        return pr["with_reason_and_alternative"] if alt else pr["plain"]
    value = sc["deltas"][label][state.persona]
    if isinstance(value, list):
        return value[0] if state.label_counts.get(label, 0) == 0 else value[1]
    return value


def apply_tension(tension: int, delta: int, sc: dict) -> int:
    """Cộng mức căng thẳng, giữ trong khoảng cho phép.
    Lưu ý: giảm tối đa max_drop_per_turn mỗi lượt để khách không dịu ngay sau một câu dễ nghe."""
    delta = max(delta, -sc["max_drop_per_turn"])
    return max(sc["tension_min"], min(sc["tension_max"], tension + delta))


def is_resolution(state: State, label: str) -> bool:
    """Câu nhân viên có phải một phương án khách có thể chấp nhận để chốt không."""
    if label in ("concrete_solution", "over_promise"):
        return True
    # Nhóm B, C: từ chối đúng điều khoản kèm phương án thay thế là cách chốt đúng chính sách.
    return label == "policy_refusal_alt" and state.group in ("B", "C")


def mark_info_given(state: State) -> State:
    """Ghi nhận khách đã đưa đủ mã đơn và ảnh; ở B2 thì sang B3."""
    step = "B3" if state.step == "B2" else state.step
    return replace(state, info_given=True, step=step)


def apply_staff_turn(state: State, label: str, sc: dict) -> State:
    """Cập nhật trạng thái sau một câu nhân viên: căng thẳng, lỗi chính sách, chuyển bước."""
    if label not in LABELS:
        raise ValueError(f"nhãn lạ: {label}")
    if state.step in TERMINAL:
        return state

    persona = sc["personas"][state.persona]
    delta = label_delta(state, label, sc)
    # Khách phải hỏi tới lần 3 mà vẫn chưa được trả lời thì bực thêm, kể cả với câu xin lỗi văn mẫu.
    np_cfg = sc["no_progress"]
    # Hỏi "muốn xử lý sao" lần 2 trở đi là kéo dài, tính như không tiến triển.
    stalling = label in np_cfg["labels"] or (label in np_cfg["repeat_labels"] and state.label_counts.get(label, 0) > 0)
    no_progress = state.no_progress_streak + 1 if stalling else 0
    if no_progress >= np_cfg["from_streak"]:
        delta += np_cfg["extra"]
    tension = apply_tension(state.tension, delta, sc)
    counts = {**state.label_counts, label: state.label_counts.get(label, 0) + 1}
    errors = state.policy_errors
    if label in ("over_promise", "misinform") or (label.startswith("policy_refusal") and state.group == "A"):
        errors = errors + (state.turn + 1,)
    high_streak = state.high_streak + 1 if tension >= persona["leave_at"] else 0
    turn = state.turn + 1
    resolution = is_resolution(state, label)

    step = state.step
    # Khách thật cố giữ vài lượt (năn nỉ, nêu lý do, hù dọa) rồi mới bỏ: số lượt theo tính cách.
    if turn > sc["max_turns"] or high_streak >= persona["leave_streak"]:
        step = "B5fail"
    elif resolution and tension <= persona.get("close_at", {}).get(state.group, sc["close_at"][state.group]):
        step = "B5ok"
    elif tension >= persona["escalate_at"]:
        step = "B4"
    elif step == "B4":
        if resolution:
            step = "B3"
    elif step == "B1":
        if resolution or label in TO_BARGAIN:
            step = "B3"
        elif label in ("ask_needed_info", "apology_specific", "apology_generic"):
            step = "B2"
    elif step == "B2" and (resolution or label in TO_BARGAIN):
        step = "B3"

    return replace(state, tension=tension, label_counts=counts, policy_errors=errors,
                   high_streak=high_streak, no_progress_streak=no_progress, turn=turn, step=step)
