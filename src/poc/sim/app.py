"""Màn hình chat cho nhân viên CSKH tập với khách mô phỏng (bước 3; bước 8 thay model đã fine-tune).

Hai bước (2026-12-23, theme Ink của Hallmark): bước 1 chọn khách (tính cách, vấn đề của đơn hàng tức nhóm chính sách, hoặc ngẫu nhiên,
mức thô lỗ, có thẻ xem trước); bước 2 hội thoại, nút "Đổi khách" quay về bước 1. Nhân viên không thấy tính cách,
nhóm tới cuối phiên. Ba công tắc hiển thị (thêm 2026-12-23, tắt hết khi cho nhân viên luyện thật):
thanh cảm xúc (mức căng thẳng, ngưỡng leo thang, bỏ đi), dấu hiệu tính cách dưới mỗi tin khách (code dò theo
configs/eval/persona_cues.yaml, chỉ là gợi ý), bảng kiểm tra (bước, nhãn, sinh lại, cờ). Phần vẽ HTML ở app_view.py. sim.app_model có giá trị thì chạy bản
fine-tune đó (không tin mẫu, không dòng nhắc vai, không nhận xét cuối phiên).
Hết phiên: tổng kết 5 phần (kịch bản mục 4), nút "Khách quay lại" khi phiên có lỗi chính sách.
Cần Ollama đang chạy với model ở configs/poc.yaml (sim.model). Mỗi phiên ghi vào outputs/sessions/.

Chạy: uv run python -m poc.sim.app   rồi mở http://127.0.0.1:7860 (Colab: notebooks/s06_demo_colab.ipynb, link công khai)
"""
import random
import time

import gradio as gr

from poc.common.config import load_config
from poc.sim import app_view as view
from poc.sim.engine import load_prompts, opening, outcome, save_log, staff_turn, start_session, write_review
from poc.sim.persona_cues import notes
from poc.steps.s01_roleplay_page import fake_order_code
from poc.steps.s05_pilot_skeleton import draw_fake_policies

CFG, SP = load_config(), load_prompts()
if CFG["sim"].get("app_model"):
    # Bản fine-tune: cùng công tắc như lúc đo (finetune.eval_variant).
    CFG = {**CFG, "sim": {**CFG["sim"], **CFG["finetune"]["eval_variant"], "model": CFG["sim"]["app_model"],
                          "keep_alive": CFG["sim"]["app_keep_alive"],
                          "options": {**CFG["sim"]["options"], "presence_penalty": CFG["sim"]["app_presence_penalty"]}}}
SC = CFG["scenario"]
RANDOM = "Ngẫu nhiên"
FREE = "Tự chọn"
SCENARIOS = {x["name"]: x for x in CFG["sim"]["demo_scenarios"]}
# Giá trị là khoá tính cách (angry…), chữ hiện lấy theo app_view.persona_label.
PERSONA_CHOICES = [(RANDOM, RANDOM)] + [(view.persona_label(SP, k), k) for k in SC["personas"]]


def scenario_card(sc_choice: str, rng: random.Random) -> tuple[dict, str]:
    """Thẻ khách cố định của tình huống mẫu (sim.demo_scenarios); chỉ mã đơn bốc mới."""
    x = SCENARIOS[sc_choice]
    product = next(p for p in SC["products"] if p["name"] == x["product"])
    card = {"persona": x["persona"], "product": product, "history": x["history"], "speech_style": x["speech_style"],
            "rudeness_chosen": x["rudeness"], "fake_policies": x["fake_policies"], "order_code": fake_order_code(rng),
            "scenario": sc_choice}
    return card, x["xung"]


def draw_card(persona_choice: str, group_choice: str, rudeness: int, rng: random.Random) -> tuple[dict, str]:
    """Bốc thẻ khách theo lựa chọn ở màn mở phiên; "Ngẫu nhiên" bốc theo tỉ lệ ở configs/poc.yaml (sim)."""
    w = CFG["sim"]["persona_weights"]
    persona = persona_choice if persona_choice in SC["personas"] else rng.choices(list(w), weights=list(w.values()))[0]
    gw = CFG["sim"]["group_weights"]
    group = group_choice if group_choice in gw else rng.choices(list(gw), weights=list(gw.values()))[0]
    product = rng.choice([p for p in SC["products"] if p["group"] == group])
    styles = [k for k, v in SC["speech_styles"].items()
              if persona not in v.get("not_with", []) and persona in v.get("only_with", [persona])
              and rudeness >= v.get("min_rudeness", 1)]
    history = rng.choice(SC["personas"][persona].get("histories", list(SC["history_bonus"])))
    card = {"persona": persona, "product": product, "history": history, "speech_style": rng.choice(styles),
            "rudeness_chosen": rudeness, "fake_policies": draw_fake_policies(persona, product, SC, rng),
            "order_code": fake_order_code(rng)}
    xung = rng.choice(["cô", "chú"] if card["speech_style"] == "lon_tuoi" else ["chị", "anh"])
    return card, xung


def entry_notes(sess, k: int) -> dict:
    """Ghi chú dấu hiệu tính cách cho tin khách ở lượt thứ k của log."""
    e = sess.log[k]
    seen = [x["label_used"] for x in sess.log[1:k + 1]]
    return notes(e["customer"]["text"], sess.card["persona"], sess.card, e["turn"], seen, CFG["rudeness_lexicon"],
                 e["step"])


def render(sess, display: list, pending: str | None = None, typing: bool = False) -> tuple:
    """Vẽ lại khung chat, thanh căng thẳng, bảng kiểm tra theo các công tắc hiển thị đang bật."""
    emo, notes_on, insp_on = (x in display for x in DISPLAY)
    marks = [entry_notes(sess, k) for k in range(len(sess.log))] if sess else []
    return (view.chat_html(sess, entry_notes, SP, SC, notes_on, emo, pending, typing),
            gr.update(value=view.emotion_html(sess, SP, SC), visible=emo),
            gr.update(value=view.inspector_html(sess, marks, SP), visible=insp_on),
            gr.update(visible=emo or insp_on or bool(sess and sess.card.get("scenario"))))


def open_session(sc_choice, persona_choice, group_choice, rudeness, display, promise_from=None):
    """Mở phiên mới (hoặc phiên "Khách quay lại" từ phiên trước), cho khách nhắn tin đầu."""
    rng = random.Random(time.time_ns())
    sid = time.strftime("app-%Y%m%d-%H%M%S")
    if promise_from is not None:
        card = {**{k: v for k, v in promise_from.card.items() if k != "scenario"}, "history": "refused_before"}
        xung, promise = promise_from.xung, outcome(promise_from)["policy_errors"][0]["staff"]
        sid += "-quay-lai"
    elif sc_choice in SCENARIOS:
        card, xung = scenario_card(sc_choice, rng)
        promise = None
    else:
        card, xung = draw_card(persona_choice, group_choice, int(rudeness), rng)
        promise = None
    sess = start_session(sid, card, xung, CFG, SP, promise)
    # Hiện "khách đang nhập" ngay: model phải đọc lại cả system prompt của thẻ khách mới nên tin đầu chậm hơn các lượt sau.
    # Sang bước hội thoại ngay, không chờ model.
    yield (None, *render(None, display, typing=True), gr.update(value="", visible=False), gr.update(visible=False),
           *TO_TALK, *hint_view(None, 0))
    opening(sess, CFG, SP)
    save_log(sess, CFG)
    yield (sess, *render(sess, display), gr.update(value="", visible=False), gr.update(visible=False), *TO_TALK,
           *hint_view(sess, 0))


def hint_lines(sess) -> list[str]:
    """Câu nhân viên mẫu của phiên; rỗng khi phiên không mở từ tình huống mẫu."""
    sc = sess.card.get("scenario") if sess else None
    return SCENARIOS[sc]["lines"] if sc in SCENARIOS else []


def hint_view(sess, i: int) -> tuple:
    """Thanh câu mẫu trên ô nhập: số thứ tự câu đang gợi ý, nội dung, ẩn khi không có câu mẫu."""
    lines = hint_lines(sess)
    if not lines:
        return 0, gr.update(value=""), gr.update(visible=False)
    i = max(0, min(int(i), len(lines)))
    return i, view.hint_html(lines, i), gr.update(visible=True)


def hint_after_send(sess) -> tuple:
    """Sau mỗi lần gửi, gợi ý câu kế tiếp theo số câu nhân viên đã gửi."""
    sent = sum(1 for e in sess.log if e.get("staff")) if sess else 0
    return hint_view(sess, sent)


def hint_fill(sess, i: int):
    """Điền câu mẫu đang gợi ý vào ô nhập để sửa rồi gửi."""
    lines = hint_lines(sess)
    return lines[i] if i < len(lines) else gr.update()


def reopen(prev, display):
    """Phiên "Khách quay lại": cùng thẻ khách, nhắc lại lời hứa sai ở phiên trước."""
    yield from open_session(None, None, None, None, display, promise_from=prev)


def send(text, sess, display):
    """Nhân viên gửi một tin: hiện tin ngay kèm "khách đang nhập", rồi model gán nhãn, luật tính, khách trả lời."""
    if sess is None or sess.ended or not text.strip():
        yield (sess, *render(sess, display), text, gr.update(), gr.update())
        return
    yield (sess, *render(sess, display, pending=text.strip(), typing=True), "", gr.update(), gr.update())
    staff_turn(sess, text.strip(), CFG, SP)
    if sess.ended:
        yield finish(sess, display)
        return
    save_log(sess, CFG)
    yield (sess, *render(sess, display), "", gr.update(), gr.update())


def finish(sess, display):
    """Kết thúc phiên (tự động khi chốt hoặc bỏ đi, hoặc nhân viên bấm dừng): nhận xét + tổng kết."""
    if sess is None:
        return (sess, *render(sess, display), "", gr.update(), gr.update())
    # Bản fine-tune chưa học viết nhận xét (bước 6): tắt thì tổng kết chỉ có phần code tính.
    if CFG["sim"]["review"] and not sess.review:
        write_review(sess, CFG, SP)
    save_log(sess, CFG)
    res = outcome(sess)
    return (sess, *render(sess, display), "", gr.update(value=view.summary_html(sess, res, SP, SC), visible=True),
            gr.update(visible=not res["policy_ok"]))


DISPLAY = ["Thanh căng thẳng", "Dấu hiệu tính cách", "Bảng kiểm tra"]


def step_updates(step: int) -> tuple:
    """Ẩn hiện hai bước và đổi thanh trên theo bước đang mở."""
    return gr.update(visible=step == 1), gr.update(visible=step == 2), view.topbar(step)


TO_TALK = step_updates(2)


def preview(sc_choice, persona_choice, group_choice, rudeness) -> str:
    """Thẻ xem trước ở bước chọn khách."""
    if sc_choice in SCENARIOS:
        x = SCENARIOS[sc_choice]
        group = next(p["group"] for p in SC["products"] if p["name"] == x["product"])
        return view.card_html(x["persona"], group, x["rudeness"], SP, SC, CFG["sim"]["persona_weights"], x)
    return view.card_html(persona_choice if persona_choice in SC["personas"] else None,
                          group_choice if group_choice != RANDOM else None,
                          int(rudeness), SP, SC, CFG["sim"]["persona_weights"])


def pick_scenario(sc_choice):
    """Chọn tình huống mẫu thì ba lựa chọn hiện đúng tính cách, nhóm, mức thô lỗ của thẻ và khoá lại; "Tự chọn" thì mở."""
    if sc_choice not in SCENARIOS:
        return tuple(gr.update(interactive=True) for _ in range(3))
    x = SCENARIOS[sc_choice]
    group = next(p["group"] for p in SC["products"] if p["name"] == x["product"])
    rude = min(x["rudeness"], SC["personas"][x["persona"]]["rudeness_cap"])
    return (gr.update(value=x["persona"], interactive=False),
            gr.update(value=group, interactive=False), gr.update(value=rude, interactive=False))


def build() -> gr.Blocks:
    """Dựng giao diện: bước 1 chọn khách, bước 2 hội thoại."""
    with gr.Blocks(title="Phòng tập CSKH, khách mô phỏng") as demo:
        sess = gr.State(None)
        bar = gr.HTML(view.topbar(1))
        with gr.Column(visible=True) as step1:
            gr.HTML(view.pick_head())
            with gr.Row(equal_height=False):
                with gr.Column(scale=3, elem_classes="pick-form"):
                    scenario = gr.Radio([FREE, *SCENARIOS], value=FREE, label="Tình huống",
                                        info="Tình huống mẫu: thẻ khách cố định, có sẵn câu nhân viên gợi ý theo thứ tự.",
                                        elem_classes="choice cols-1")
                    persona = gr.Radio(PERSONA_CHOICES, value=RANDOM, label="Tính cách", elem_classes="choice cols-5")
                    group = gr.Radio([(RANDOM, RANDOM)] + [(t, g) for g, t in view.GROUP_UI.items()], value=RANDOM,
                                     label="Vấn đề của đơn hàng", elem_classes="choice cols-4")
                    rudeness = gr.Radio([("Mức 1", 1), ("Mức 2", 2), ("Mức 3", 3)], value=1, label="Mức thô lỗ",
                                        info="Nhân viên mới tập từ mức 1 rồi tăng dần.", elem_classes="choice cols-3")
                    start = gr.Button("Bắt đầu hội thoại", variant="primary", elem_classes="pick-start")
                with gr.Column(scale=2):
                    card = gr.HTML(preview(FREE, RANDOM, RANDOM, 1))
        with gr.Column(visible=False) as step2:
            with gr.Row(equal_height=False, elem_classes="talk-bar"):
                back = gr.Button("Đổi khách", variant="secondary", scale=0, min_width=120)
                display = gr.CheckboxGroup(DISPLAY, value=DISPLAY, show_label=False, container=False, scale=4,
                                           elem_classes="toggles", info="Tắt hết khi cho nhân viên luyện thật.")
            # Khung chat cao bằng màn hình, cuộn riêng: tin mới không kéo dài trang, ô nhập và nút đứng yên.
            with gr.Row(equal_height=False, elem_classes="talk-main"):
                with gr.Column(scale=3, elem_classes="chat-col"):
                    chat = gr.HTML(view.chat_html(None, entry_notes, SP, SC, True, True))
                    with gr.Row(equal_height=False, visible=False, elem_classes="hint-bar") as hint_bar:
                        hint_text = gr.HTML(scale=6, min_width=200)
                        hint_prev = gr.Button("‹ Trước", variant="secondary", scale=0, min_width=88)
                        hint_next = gr.Button("Sau ›", variant="secondary", scale=0, min_width=76)
                        hint_use = gr.Button("Điền câu này", variant="secondary", scale=0, min_width=120,
                                             elem_classes="hint-use")
                    with gr.Row(equal_height=False, elem_classes="composer"):
                        box = gr.Textbox(placeholder="Trả lời khách, Enter để gửi", show_label=False,
                                         container=False, scale=6, lines=1, max_lines=5)
                        send_btn = gr.Button("Gửi", variant="primary", scale=1, min_width=80)
                        stop = gr.Button("Kết thúc", variant="secondary", scale=1, min_width=96)
                with gr.Column(scale=2, elem_classes="side-col") as side:
                    emo = gr.HTML(view.emotion_html(None, SP, SC))
                    insp = gr.HTML(view.inspector_html(None, [], SP))
            report = gr.HTML(visible=False)
            again = gr.Button("Khách quay lại vì lời hứa sai ở phiên trước", variant="secondary", visible=False)

        shown = [chat, emo, insp, side]
        outs = [sess, *shown, box, report, again]
        hint_i = gr.State(0)
        hint_outs = [hint_i, hint_text, hint_bar]
        opened = [sess, *shown, report, again, step1, step2, bar, *hint_outs]
        # Ẩn lớp "processing" Gradio phủ lên khung chat, bảng bên: chờ model thì đã có "khách đang nhập".
        quiet = {"show_progress": "hidden"}
        for c in (scenario, persona, group, rudeness):
            c.change(preview, [scenario, persona, group, rudeness], card, **quiet)
        scenario.change(pick_scenario, scenario, [persona, group, rudeness], **quiet)
        start.click(open_session, [scenario, persona, group, rudeness, display], opened, **quiet)
        hint_prev.click(lambda s, i: hint_view(s, i - 1), [sess, hint_i], hint_outs, **quiet)
        hint_next.click(lambda s, i: hint_view(s, i + 1), [sess, hint_i], hint_outs, **quiet)
        hint_use.click(hint_fill, [sess, hint_i], box, **quiet)
        back.click(lambda: step_updates(1), None, [step1, step2, bar], **quiet)
        again.click(reopen, [sess, display], opened, **quiet)
        box.submit(send, [box, sess, display], outs, **quiet).then(hint_after_send, sess, hint_outs, **quiet)
        send_btn.click(send, [box, sess, display], outs, **quiet).then(hint_after_send, sess, hint_outs, **quiet)
        stop.click(finish, [sess, display], outs, **quiet)
        display.change(render, [sess, display], shown, **quiet)
        # Trang không cuộn theo tin nhắn, nên khi phiên kết thúc phải đưa bảng tổng kết vào tầm mắt.
        report.change(None, None, None, js="() => setTimeout(() => document.querySelector('.sum')?.scrollIntoView({behavior: 'smooth'}), 100)")
    return demo


def serve(share: bool = False, debug: bool = False):
    """Chạy giao diện; Gradio 6 nhận theme, css ở launch() chứ không ở Blocks().
    Lưu ý: debug=True giữ ô Colab chạy để thấy lỗi."""
    demo = build().queue(default_concurrency_limit=CFG["sim"]["app_concurrency"])
    demo.launch(share=share, debug=debug, theme=view.theme(), css=view.CSS, head=view.HEAD, js=view.FORCE_LIGHT)


if __name__ == "__main__":
    serve()
