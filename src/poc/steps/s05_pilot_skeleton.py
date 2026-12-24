"""Bản thử tự sinh, phần 1: dựng khung hội thoại cho agent phụ viết lời.

Mỗi khung gồm thẻ khách và chuỗi lượt đã tính sẵn theo luật kịch bản: nhãn câu nhân viên,
mức căng thẳng và bước sau mỗi lượt. Diễn biến do luật quyết định nên agent chỉ lo phần chữ,
không tự bịa diễn biến trơn tru kiểu truyện.

Input: configs/poc.yaml (scenario, pilot). Output: <pilot_dir>/skeleton_<persona>.json.
Chạy: uv run python -m poc.steps.s05_pilot_skeleton [--force]
"""
import argparse
import json
import random

from poc.common.config import ROOT, load_config
from poc.sim.rules import TERMINAL, apply_staff_turn, initial_state, mark_info_given

# Chất lượng xử lý của nhân viên trong khung: trọng số chọn nhãn khi chưa có thông tin / đã có.
# evidence_explain, misinform thêm 2026-12-17: nhân viên tốt chỉ ra bằng chứng, nhân viên kém tư vấn sai chính sách.
# Bắt chờ giảm 2026-12-17 (người dùng thấy nhân viên đẩy sang bộ phận khác nhiều quá).
# confirm_and_ask thêm 2026-12-18: xác nhận thông tin đã nhận, hỏi khách muốn đổi hay trả (nhân viên tốt hay dùng).
# Nhân viên tốt không gửi tin chỉ có lời xin lỗi (người dùng chốt 2026-12-19): xin lỗi đi kèm câu hỏi thông tin
# (câu mẫu ask_needed_info mục good) hoặc phương án. Tin chỉ xin lỗi chuyển sang nhân viên vừa, để model vẫn học nhãn.
# Trọng số chọn để mô phỏng 400 khung: ~2/3 khung nhân viên tốt có bằng chứng (khi có), ~40% khung vừa và ~60% khung kém có tư vấn sai.
STAFF_PROFILES = {
    "good":  {"before": {"ask_needed_info": 1},
              "after":  {"solution": 7, "evidence_explain": 6, "confirm_and_ask": 4, "ask_needed_info": 1}},
    "mixed": {"before": {"apology_generic": 2, "apology_specific": 2, "stall": 2, "ask_needed_info": 4, "off_topic": 1},
              "after":  {"solution": 4, "stall": 1, "ask_again": 2, "apology_generic": 1, "apology_specific": 1,
                         "refusal": 1,
                         "misinform": 2, "evidence_explain": 2, "confirm_and_ask": 2}},
    "poor":  {"before": {"stall": 3, "apology_generic": 3, "blame": 2, "off_topic": 2, "ask_needed_info": 2,
                         "misinform": 2},
              "after":  {"stall": 2, "ask_again": 3, "blame": 2, "refusal": 3, "off_topic": 1, "solution": 1,
                         "misinform": 3, "confirm_and_ask": 1}},
}
PROFILE_PLAN = ["good", "good", "mixed", "mixed", "poor"]
HISTORIES = ["first_contact", "second_no_reply", "third_promised_check", "refused_before"]


def pick_solution(group: str, rng: random.Random, over_rate: float = 0.15) -> str:
    """Chọn dạng phương án hợp với nhóm chính sách (đôi khi nhân viên hứa bừa, tỉ lệ over_rate).
    Lưu ý: nhóm C không có câu đưa phương án; xử lý đúng là từ chối kèm lý do (người dùng chốt 2026-12-17)."""
    if rng.random() < over_rate:
        return "over_promise"
    if group == "A":
        return "concrete_solution"
    if group == "C":
        return "policy_refusal_alt"
    return rng.choice(["policy_refusal_alt", "concrete_solution"])


APOLOGIES = ("apology_specific", "apology_generic")
# Câu không tiến triển: không đáp vào điều khách vừa nói. Dữ liệu bước 5 có 29% câu nhân viên loại này, người dùng
# chấm thấy hội thoại "không có phiên nào bình thường" (2026-12-23); khung vòng 4 giới hạn theo kiểu nhân viên.
NON_PROGRESS = ("off_topic", "stall", "ask_again", "apology_generic")
REPEAT_NON_PROGRESS = ("confirm_and_ask",)
REFUSALS = ("policy_refusal", "policy_refusal_alt", "concrete_solution", "evidence_explain", "misinform")


def evidence_fits(state) -> bool:
    """Có bằng chứng để chỉ ra không: nhóm C (hàng đã dùng, đã mở), hoặc khách lươn lẹo kể sai ở mọi nhóm.
    Lưu ý: nhóm A lỗi do shop; chỉ khi khách lươn lẹo phóng đại mới có phần để chỉ ra (sửa 2026-12-18), còn
    dùng bằng chứng để chối lỗi thật là đổ lỗi (blame)."""
    return state.group == "C" or state.persona == "sly"


def is_non_progress(label: str, before: list) -> bool:
    """Câu không tiến triển: bắt chờ, hỏi lại, xin lỗi văn mẫu, lạc đề; confirm_and_ask từ lần 2 cũng vậy
    (luật tính như bắt chờ, scenario.non_progress.repeat_labels; thêm 2026-12-23: 20 phiên thử vòng 4 có phiên 6–7 câu
    confirm_and_ask, agent viết báo nhân viên hỏi đi hỏi lại dù khách đã chốt)."""
    return label in NON_PROGRESS or (label in REPEAT_NON_PROGRESS and label in before)


def non_blocked(label: str, profile: str, history: list, caps: dict | None) -> bool:
    """Câu không tiến triển bị chặn theo giới hạn vòng 4 (caps = train_v4.staff_limits): quá số câu cho phép của kiểu
    nhân viên, hai câu liền nhau, hỏi lại hoặc lạc đề lần 2. caps=None: không giới hạn (khung cũ)."""
    if not caps or not is_non_progress(label, history):
        return False
    used = sum(is_non_progress(h, history[:i]) for i, h in enumerate(history))
    return (used >= caps["non_progress"].get(profile, 0)
            or bool(history and is_non_progress(history[-1], history[:-1]))
            or (label in ("ask_again", "off_topic") and label in history))


def staff_side(label: str) -> int:
    """Câu nhân viên nghiêng về cho khách (+1: hứa, đưa phương án), về chối (-1: từ chối, tư vấn sai, bằng chứng, đổ lỗi), hay không."""
    return 1 if label in ("over_promise", "concrete_solution") else -1 if label in REFUSALS + ("blame",) else 0


def flips(history: list) -> int:
    """Số lần nhân viên đổi qua lại giữa cho và chối trong chuỗi nhãn."""
    sides = [v for v in map(staff_side, history) if v]
    return sum(a != b for a, b in zip(sides, sides[1:]))


def consistent(label: str, profile: str, history: list, caps: dict) -> bool:
    """Giới hạn vòng 4: số câu sai chính sách và số lần đổi qua lại cho/chối của kiểu nhân viên (train_v4.staff_limits).
    Thêm 2026-12-23: agent viết báo nhân viên vừa đổi ý liên tục (chối, hứa, chối, hứa) như biếm hoạ; khung trước đó
    có 73/164 phiên nhân viên vừa đổi ý từ 3 lần, trung bình 2,6 câu sai chính sách."""
    errs = sum(h in ("misinform", "over_promise") for h in history)
    if label in ("misinform", "over_promise") and errs >= caps["policy_errors"].get(profile, 99):
        return False
    sides = [v for v in map(staff_side, history) if v]
    return not (staff_side(label) and sides and staff_side(label) != sides[-1] and flips(history) >= caps["max_flips"])


def label_ok(label: str, profile: str, history: list, caps: dict | None = None) -> bool:
    """Loại chuỗi nhãn vô lý ngay cả với nhân viên kém (thêm 2026-12-16 sau khi người dùng thấy khung lạc đề).
    Lưu ý: chỉ chặn chỗ vô lý; nhân viên kém vẫn được câu giờ, lạc đề, hỏi lại có chủ đích."""
    if non_blocked(label, profile, history, caps):
        return False
    if caps and not consistent(label, profile, history, caps):
        return False
    if not history and label == "off_topic":
        return False
    if len(history) >= 2 and history[-1] == history[-2] == label:
        return False
    n_apology = sum(h in APOLOGIES for h in history)
    if label in APOLOGIES and (n_apology >= 2 or (history and history[-1] in APOLOGIES)):
        return False
    if profile == "good" and label in APOLOGIES and n_apology >= 1 and "ask_needed_info" not in history:
        return False
    # Mỗi câu chính sách có 2 cách nói; nói lần 3 là lặp nguyên văn. Nói lại ngay lượt sau thì như máy.
    if label in REFUSALS and (history.count(label) >= 2 or (history and history[-1] == label)):
        return False
    # Nhân viên tốt hỏi khách muốn xử lý sao một lần, trước khi nói phương án; hỏi lại là kéo dài.
    if profile == "good" and label == "confirm_and_ask" and (label in history or any(h in REFUSALS for h in history)):
        return False
    # Nhân viên tốt đã nói chính sách thì không quay ngoắt sang hứa sai.
    if profile == "good" and label == "over_promise" and any(h in REFUSALS for h in history):
        return False
    return True


def pick_label(profile: str, state, rng: random.Random, history: list | None = None,
               boost: dict | None = None, over_rate: float = 0.15, caps: dict | None = None) -> str:
    """Chọn nhãn câu nhân viên theo chất lượng xử lý và việc khách đã đưa thông tin chưa.
    Lưu ý: có history thì bốc lại tới khi qua label_ok (tối đa 30 lần); không có thì như bản thử cũ.
    boost: {"before"|"after": {nhãn: trọng số cộng thêm}} để dồn nhãn hiếm (bước 6 vòng 2)."""
    phase = "after" if state.info_given else "before"
    weights = dict(STAFF_PROFILES[profile][phase])
    for lab, w in (boost or {}).get(phase, {}).items():
        weights[lab] = weights.get(lab, 0) + w
    if state.label_counts.get("ask_needed_info"):
        weights.pop("ask_needed_info", None)
    if not evidence_fits(state):
        weights.pop("evidence_explain", None)
    # Bỏ hẳn nhãn bị chặn khỏi lượt bốc, để 30 lần bốc lại không rơi vào nhãn bị chặn.
    for lab in [k for k in weights if non_blocked(k, profile, history or [], caps)]:
        weights.pop(lab)
    label = None
    for _ in range(30):
        name = rng.choices(list(weights), weights=list(weights.values()))[0]
        if name == "solution":
            label = pick_solution(state.group, rng, over_rate)
        elif name == "refusal":
            label = rng.choice(["policy_refusal", "policy_refusal_alt"])
        else:
            label = name
        if history is None or label_ok(label, profile, history, caps):
            break
    else:
        # Bốc 30 lần vẫn trượt (thường do giới hạn vòng 4 chặn cả một phía cho/chối): chọn nhãn hợp lệ còn lại,
        # thay vì trả nhãn vi phạm. Chỉ áp cho khung vòng 4 (caps), khung cũ giữ như trước để dựng lại ra y hệt.
        if caps:
            pool = [k for k in weights if k not in ("solution", "refusal")] + ["concrete_solution", "policy_refusal", "policy_refusal_alt"]
            ok = [k for k in dict.fromkeys(pool) if label_ok(k, profile, history, caps)
                  and not (k == "concrete_solution" and state.group == "C")]
            # Phiên dài hết nước đi hợp lệ: cho nhân viên giải thích lại chính sách (lặp loại câu, không liền nhau)
            # thay vì đổi ý hay nói sai thêm; người thật giữ lập trường thì cũng nhắc lại lý do.
            if not ok:
                ok = [k for k in ("policy_refusal_alt", "evidence_explain", "policy_refusal")
                      if history[-1] != k and (k != "evidence_explain" or evidence_fits(state))
                      and consistent(k, profile, history, caps)]
            if ok:
                label = rng.choice(ok)
    return label


def pick_unused(options: list, used: set, rng: random.Random):
    """Chọn ngẫu nhiên một lựa chọn chưa dùng trong tính cách này; dùng hết thì chọn lại từ đầu.
    Lưu ý: bản thử đầu bốc có lặp (3/5 hội thoại cùng cách nói), người đọc dễ nhận ra cùng một khuôn."""
    fresh = [o for o in options if o not in used] or options
    choice = rng.choice(fresh)
    used.add(choice)
    return choice


def draw_fake_policies(persona: str, product: dict, sc: dict, rng: random.Random) -> list[str]:
    """Bốc chính sách bịa khách được viện trong phiên, theo tính cách và món hàng (thêm 2026-12-18).
    Lưu ý: khách chỉ được viện chính sách trong danh sách của thẻ, để code biết chính sách thật mà chấm nhân viên."""
    chance, k = sc["fake_policy_draw"][persona]
    pool = [f["id"] for f in sc["fake_policies"] if product["id"] in f.get("products", [product["id"]])]
    if rng.random() >= chance:
        return []
    return rng.sample(pool, min(k, len(pool)))


def make_card(persona: str, idx: int, sc: dict, rng: random.Random, used: dict) -> dict:
    """Bốc thẻ khách cho một hội thoại thử, hạn chế trùng sản phẩm và cách nói trong cùng tính cách.
    Lưu ý: cách nói loại các tổ hợp không hợp. Lươn lẹo bốc mọi nhóm (sửa 2026-12-18, trước đó chỉ B, C)."""
    products = [p["id"] for p in sc["products"]]
    pid = pick_unused(products, used["product"], rng)
    product = next(p for p in sc["products"] if p["id"] == pid)
    rudeness = rng.choice([1, 2, 3])
    styles = [k for k, v in sc["speech_styles"].items()
              if persona not in v.get("not_with", [])
              and persona in v.get("only_with", [persona])
              and rudeness >= v.get("min_rudeness", 1)]
    histories = sc["personas"][persona].get("histories", HISTORIES)
    return {"persona": persona, "product": product, "history": rng.choice(histories),
            "speech_style": pick_unused(styles, used["style"], rng), "rudeness_chosen": rudeness,
            "staff_profile": PROFILE_PLAN[idx % len(PROFILE_PLAN)],
            "fake_policies": draw_fake_policies(persona, product, sc, rng)}


def build_skeleton(card: dict, sc: dict, rng: random.Random, max_staff_turns: int = 12,
                   strict: bool = False, forced: dict | None = None, boost: dict | None = None,
                   over_rate: float = 0.15, caps: dict | None = None) -> dict:
    """Chạy luật để có chuỗi lượt: khách mở đầu, rồi lần lượt nhân viên – khách tới khi kết thúc.
    Lưu ý: strict=True chặn chuỗi nhãn vô lý (label_ok); bản thử cũ chạy strict=False để giữ nguyên khung đã sinh.
    forced: {số thứ tự câu nhân viên (từ 0): nhãn} để cài câu thử vào khung bộ đo (bước 2)."""
    history: list = []
    forced = forced or {}
    state = initial_state(card["persona"], card["product"]["group"], card["history"],
                          card["rudeness_chosen"], sc)
    turns = [{"role": "customer", "tension": state.tension, "step": state.step}]
    for i in range(max_staff_turns):
        label = forced.get(i) or pick_label(card["staff_profile"], state, rng, history if strict else None,
                                            boost, over_rate, caps)
        history.append(label)
        state = apply_staff_turn(state, label, sc)
        turns.append({"role": "staff", "label": label})
        customer = {"role": "customer", "tension": state.tension, "step": state.step}
        # Khách đưa mã đơn + ảnh ngay sau khi được hỏi lần đầu; đã bỏ đi hoặc chốt thì thôi.
        if label == "ask_needed_info" and not state.info_given and state.step not in TERMINAL:
            state = mark_info_given(state)
            customer.update(gives_info=True, step=state.step)
        turns.append(customer)
        if state.step in TERMINAL:
            break
    end = state.step if state.step in TERMINAL else "open"
    return {"rudeness_effective": state.rudeness_level, "turns": turns, "end": end,
            "policy_error_turns": list(state.policy_errors)}


def main() -> None:
    """Dựng khung cho từng tính cách và ghi ra file."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    sc, n = cfg["scenario"], cfg["pilot"]["per_persona"]
    out_dir = ROOT / cfg["paths"]["pilot_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(cfg["seed"])
    for persona in sc["personas"]:
        path = out_dir / f"skeleton_{persona}.json"
        if path.exists() and not args.force:
            print(f"bỏ qua {path.name} (đã có)")
            continue
        items, used = [], {"product": set(), "style": set()}
        for i in range(n):
            card = make_card(persona, i, sc, rng, used)
            items.append({"conversation_id": f"pilot-{persona}-{i + 1:02d}", "card": card,
                          **build_skeleton(card, sc, rng)})
        path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        ends = [x["end"] for x in items]
        print(f"{persona}: {len(items)} khung, kết thúc {ends}, "
              f"lượt nhân viên {[sum(t['role'] == 'staff' for t in x['turns']) for x in items]}")


if __name__ == "__main__":
    main()
