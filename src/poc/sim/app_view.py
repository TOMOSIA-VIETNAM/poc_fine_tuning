"""Phần hiển thị của màn hình chat (app.py): khung chat, thanh cảm xúc, bảng kiểm tra, tổng kết, dựng bằng HTML + CSS.

Tách khỏi app.py cho app.py chỉ còn luồng phiên. Mọi chữ từ model, nhân viên đều qua html.escape.
"""
import html
import re
from pathlib import Path

import gradio as gr

# Bảng màu, chữ, bề mặt theo theme Ink của Hallmark: ở app.css, dòng đầu là dấu Hallmark.
CSS = (Path(__file__).with_name("app.css")).read_text(encoding="utf-8")
# Epilogue có bộ chữ tiếng Việt; Plex Mono chỉ cho mã nhãn, mã bước trong bảng kiểm tra.
HEAD = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link href="https://fonts.googleapis.com/css2?family=Epilogue:wght@400;600;700'
        '&family=IBM+Plex+Mono:wght@400&display=swap" rel="stylesheet">')

# Trang chỉ có bản sáng: Gradio tự sang nền tối theo máy người xem, làm lệch các màu đã chọn.
FORCE_LIGHT = """() => { const u = new URL(location.href);
  if (u.searchParams.get('__theme') !== 'light') { u.searchParams.set('__theme', 'light'); location.replace(u.href); } }"""

BANDS = [("low", "Thấp"), ("mid", "Giữa"), ("high", "Cao")]


def theme() -> gr.themes.Base:
    """Theme nền: chỉ đặt chữ và góc bo; màu lấy từ token Ink trong app.css (đè biến của Gradio)."""
    f = gr.themes.Font
    return gr.themes.Base(font=[f("Epilogue"), f("ui-sans-serif"), f("system-ui"), f("sans-serif")],
                          font_mono=[f("IBM Plex Mono"), f("ui-monospace"), f("monospace")],
                          radius_size=gr.themes.sizes.radius_md)


def esc(s) -> str:
    """Thoát ký tự HTML."""
    return html.escape(str(s or ""))


def strip_code(note: str) -> str:
    """Bỏ mã dấu hiệu "(ax0, ax1)" ở cuối ghi chú: mã chỉ để đối chiếu danh sách, người xem demo không cần."""
    return re.sub(r"\s*\([a-z]{2}\d(?:,\s*[a-z]{2}\d)*(?: nếu [^)]*)?\)\s*$", "", note)


def band_of(t: int, sc: dict) -> str:
    """Dải căng thẳng: thấp 2–4, giữa 5–7, cao 8–10 (kịch bản mục 5)."""
    return "low" if t <= 4 else "mid" if t <= 7 else "high"


def band_text(persona_prompt: dict, band: str) -> str:
    """Mô tả dải căng thẳng theo tính cách, lấy từ configs/prompts/sim.yaml (personas.<p>.tension)."""
    key = {"low": "2–4", "mid": "5–7", "high": "8–10"}[band]
    for line in persona_prompt["tension"].splitlines():
        if line.startswith(key):
            return line.split(":", 1)[1].strip().rstrip(".")
    return ""


def topbar(step: int) -> str:
    """Thanh trên: tên công cụ, hai bước (chọn khách, hội thoại), nhãn "khách mô phỏng"."""
    names = ["1. Chọn khách", "2. Hội thoại"]
    items = "".join(f'<li class="{"on" if k + 1 == step else "done" if k + 1 < step else ""}"'
                    f'{" aria-current=\"step\"" if k + 1 == step else ""}>{n}</li>' for k, n in enumerate(names))
    return (f'<header class="topbar"><span class="name">Phòng tập CSKH đổi trả</span>'
            f'<ol class="steps">{items}</ol><span class="sim">Khách mô phỏng</span></header>')


def pick_head() -> str:
    """Đầu màn chọn khách: tiêu đề và một câu."""
    return ('<div class="pick-head"><h1>Chọn khách để luyện</h1>'
            '<p>Khách nhắn trước. Nhân viên không thấy tính cách và vấn đề của đơn hàng tới cuối phiên.</p></div>')


# Tên hiện trên màn hình; prompt của model vẫn dùng tên trong configs (model đã học theo tên đó).
PERSONA_UI = {"sly": "Không trung thực"}
GROUP_UI = {"A": "Lỗi do shop", "B": "Khách đổi ý", "C": "Đã dùng, đã sửa"}


def persona_label(sp: dict, key: str) -> str:
    """Tên tính cách hiện trên màn hình."""
    return PERSONA_UI.get(key, sp["personas"][key]["name"])


GROUP_TEXT = {"A": "lỗi do shop: hàng lỗi, giao sai mẫu, sai size",
              "B": "khách đổi ý: hàng không lỗi, không vừa nhu cầu",
              "C": "hàng đã dùng hoặc đã sửa ngoài"}
RUDE_TEXT = {1: "khó chịu: cộc, mỉa, dọa 1 sao, đòi gặp quản lý",
             2: "gắt: thêm chửi thề thường, chê năng lực nhân viên",
             3: "nặng: chửi thẳng vào nhân viên, dọa dẫm chung chung"}


def card_html(persona: str | None, group: str | None, rudeness: int, sp: dict, sc: dict, weights: dict,
              scenario: dict | None = None) -> str:
    """Thẻ xem trước ở bước chọn khách: tính cách đã chọn, ngưỡng leo thang, bỏ đi, nhóm, mức thô lỗ có hiệu lực.
    persona, group là khoá (angry, A…) hoặc None khi chọn ngẫu nhiên; scenario là tình huống mẫu nếu có."""
    rows = []
    if persona:
        p, who = sc["personas"][persona], sp["personas"][persona]["who"].split("\n")[0]
        title, lead = PERSONA_UI.get(persona, p["name"]), who.split(". ")[0].rstrip(".") + "."
        rows += [("Căng thẳng gốc", f'{p["base"]} trên {sc["tension_max"]}, cộng thêm theo lịch sử đơn'),
                 ("Leo thang từ", str(p["escalate_at"])), ("Bỏ đi ở", str(p["leave_at"]))]
        cap = p["rudeness_cap"]
        eff = min(int(rudeness), cap)
        rude = f"Mức {eff}, {RUDE_TEXT[eff]}" + (f" (tính cách này tối đa mức {cap})" if eff < int(rudeness) else "")
    else:
        title = "Ngẫu nhiên"
        mix = ", ".join(f'{PERSONA_UI.get(k, sc["personas"][k]["name"]).lower()} {v}%' for k, v in weights.items())
        lead = f"Bốc một trong bốn tính cách theo tỉ lệ: {mix}."
        rude = f"Mức {int(rudeness)}, {RUDE_TEXT[int(rudeness)]} (thấp hơn nếu tính cách bốc được có trần thấp hơn)"
    rows.append(("Vấn đề của đơn hàng", f"{GROUP_UI[group]}: {GROUP_TEXT[group].split(': ')[-1]}" if group
                 else "Ngẫu nhiên: lỗi do shop 60%, khách đổi ý 25%, đã dùng hoặc đã sửa 15%"))
    rows.append(("Mức thô lỗ", rude))
    note = "Mỗi phiên được ghi lại để đánh giá. Sản phẩm và lịch sử đơn bốc ngẫu nhiên trong nhóm."
    if scenario:
        title = scenario["name"]
        rows.insert(0, ("Sản phẩm", f'{scenario["product"]}, khách xưng {scenario["xung"]}'))
        note = (f'Thẻ khách cố định. Ở bước hội thoại có sẵn {len(scenario["lines"])} câu nhân viên mẫu theo thứ tự: '
                "bấm một câu để điền vào ô nhập, sửa nếu muốn rồi gửi. Mỗi phiên được ghi lại để đánh giá.")
    dl = "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in rows)
    return (f'<div class="card-well"><h2>{esc(title)}</h2><p class="who">{esc(lead)}</p><dl>{dl}</dl>'
            f'<p class="note">{esc(note)}</p></div>')


def hint_html(lines: list[str], i: int) -> str:
    """Câu mẫu đang gợi ý (thứ i trong lines); i = len(lines) là đã gửi hết."""
    if i >= len(lines):
        return (f'<div class="hint"><div class="hint-num">Đã gửi hết {len(lines)} câu mẫu</div>'
                '<p>Tự viết tiếp, hoặc bấm Kết thúc để xem tổng kết.</p></div>')
    return (f'<div class="hint"><div class="hint-num">Câu mẫu {i + 1} trên {len(lines)}</div>'
            f'<p title="{esc(lines[i])}">{esc(lines[i])}</p></div>')


def sparkline(values: list[int], sc: dict, marks: list[int]) -> str:
    """Đường căng thẳng theo lượt (SVG, màu theo chữ), có vạch ngưỡng leo thang, bỏ đi."""
    if len(values) < 2:
        return ""
    w, h, lo, hi = 280, 46, sc["tension_min"], sc["tension_max"]
    y = lambda v: 4 + (hi - v) / (hi - lo) * (h - 8)
    x = lambda i: 4 + i * (w - 8) / (len(values) - 1)
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
    lines = "".join(f'<line class="guide" x1="0" x2="{w}" y1="{y(m):.1f}" y2="{y(m):.1f}" stroke-dasharray="3 3"/>'
                    for m in marks)
    dots = "".join(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="2.6" fill="currentColor"/>' for i, v in enumerate(values))
    return (f'<div class="emo-spark"><span class="cap">Diễn biến theo lượt, vạch đứt là ngưỡng leo thang và bỏ đi</span>'
            f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Căng thẳng theo lượt: {", ".join(map(str, values))}">'
            f'{lines}<polyline points="{pts}" fill="none" stroke="currentColor" stroke-width="1.6"/>{dots}</svg></div>')


def emotion_html(sess, sp: dict, sc: dict) -> str:
    """Thanh căng thẳng: mức hiện tại, thay đổi sau câu nhân viên vừa rồi, ngưỡng leo thang và bỏ đi.
    Lưu ý: dải thấp, giữa, cao có cả màu (xanh, vàng, cam) lẫn chữ, để người mù màu vẫn đọc được."""
    if sess is None:
        return ('<div class="emo"><div class="emo-top"><span class="emo-label">Căng thẳng của khách</span></div>'
                '<div class="emo-desc">Hiện khi khách nhắn tin đầu.</div></div>')
    e, p = sess.log[-1], sc["personas"][sess.card["persona"]]
    t, lo, hi = e["tension"], sc["tension_min"], sc["tension_max"]
    n = hi - lo + 1
    edges, b = {p["escalate_at"], p["leave_at"]}, band_of(t, sc)
    cells = "".join(f'<div class="emo-cell {band_of(v, sc)}{" on" if v <= t else ""}{" edge" if v in edges and v > t else ""}"></div>'
                    for v in range(lo, hi + 1))
    names = {p["escalate_at"]: "leo thang", p["leave_at"]: "bỏ đi"}
    scale = "".join(f'<span class="mark">{names[v]}</span>' if v in names else f"<span>{v if v in (lo, hi) else ''}</span>"
                    for v in range(lo, hi + 1))
    delta = ""
    if e.get("label_used"):
        d = t - e["tension_before"]
        verb = f"Tăng {d}" if d > 0 else f"Giảm {-d}" if d < 0 else "Giữ nguyên"
        delta = f'<div class="emo-delta">{verb} sau câu “{esc(sp["label_names"][e["label_used"]])}”</div>'
    desc = band_text(sp["personas"][sess.card["persona"]], b)
    grid = f"grid-template-columns:repeat({n},1fr)"
    return (f'<div class="emo"><div class="emo-top"><span class="emo-label">Căng thẳng của khách</span>'
            f'<span class="emo-num {b}">{t}</span><span class="emo-max">/{hi}</span></div>{delta}'
            f'<div class="emo-track" style="{grid}" role="meter" aria-valuemin="{lo}" aria-valuemax="{hi}" aria-valuenow="{t}">'
            f'{cells}</div><div class="emo-scale" style="{grid}">{scale}</div>'
            f'<div class="emo-desc"><b>Dải {dict(BANDS)[b].lower()}.</b> {esc(desc)}.</div>'
            f'{sparkline([x["tension"] for x in sess.log], sc, [p["escalate_at"], p["leave_at"]])}</div>')


def bubble_text(text: str) -> str:
    """Chữ trong bong bóng khách; "[ảnh]" (cách dữ liệu train ghi việc khách gửi ảnh) hiện thành ô ảnh đính kèm."""
    return esc(text).replace("[ảnh]", '<span class="attach" role="img" aria-label="Ảnh khách gửi">ảnh đính kèm</span>')


def chat_html(sess, entry_notes, sp: dict, sc: dict, show_notes: bool, show_emotion: bool,
              pending: str | None = None, typing: bool = False) -> str:
    """Khung chat: tin khách bên trái, tin nhân viên bên phải; dưới mỗi lượt khách có thể có thẻ dấu hiệu, căng thẳng.
    pending: tin nhân viên vừa gửi, model chưa trả lời; typing: hiện "khách đang nhập"."""
    head = ('<div class="chat-head"><div class="avatar" aria-hidden="true">K</div><div><div class="who">Khách hàng</div>'
            '<div class="sub">Phiên được ghi lại để đánh giá</div></div></div>')
    rows = []
    if sess is not None:
        for k, e in enumerate(sess.log):
            if e["staff"]:
                rows.append(f'<div class="gap"></div><div class="row staff"><div class="bubble">{esc(e["staff"])}</div></div>')
            rows.append('<div class="gap"></div>')
            rows += [f'<div class="row customer"><div class="bubble">{bubble_text(b)}</div></div>'
                     for b in e["customer"]["bubbles"]]
            tags = []
            if show_emotion:
                t = e["tension"]
                span = f'{e["tension_before"]} → {t}' if e.get("label_used") else f"{t}"
                tags.append(f'<span class="tag t-{band_of(t, sc)}">căng thẳng {span}</span>')
            if show_notes:
                m = entry_notes(sess, k)
                tags += [f'<span class="tag in">{esc(strip_code(x))}</span>' for x in m["signs"]]
                tags += [f'<span class="tag out">lệch vai: {esc(strip_code(x))}</span>' for x in m["off"]]
            if tags:
                rows.append(f'<div class="meta">{"".join(tags)}</div>')
        if sess.ended:
            rows.append(f'<div class="ended">Phiên đã kết thúc: {esc(sp["step_names"][sess.state.step]).lower()}</div>')
    if pending:
        rows.append(f'<div class="gap"></div><div class="row staff"><div class="bubble">{esc(pending)}</div></div>')
    if typing:
        rows.append('<div class="gap"></div><div class="row customer"><div class="typing" role="status" '
                    'aria-label="Khách đang nhập"><i></i><i></i><i></i></div></div>')
    if not rows:
        rows.append('<div class="empty">Khách sắp nhắn tin đầu.<br>Trả lời như đang trực chat của shop.</div>')
    return (f'<div class="chat-card">{head}<div class="chat-scroll" aria-live="polite">'
            f'<div class="chat-inner">{"".join(rows)}</div></div></div>')


def inspector_html(sess, marks: list, sp: dict) -> str:
    """Bảng kiểm tra cho người hướng dẫn: tính cách, bước, nhãn câu nhân viên, sinh lại, cờ, dấu hiệu tính cách."""
    if sess is None:
        return '<div class="insp"><h3>Bảng kiểm tra</h3><p class="hint">Hiện khi khách nhắn tin đầu.</p></div>'
    e, card = sess.log[-1], sess.card
    label = e.get("label_used")
    secs = e["customer"]["seconds"] + e.get("label_pred", {}).get("seconds", 0)
    rows = [("Tính cách", esc(persona_label(sp, card["persona"]))),
            ("Sản phẩm", f'{esc(card["product"]["name"])} ({esc(GROUP_UI[card["product"]["group"]].lower())})'),
            ("Mức thô lỗ", str(sess.state.rudeness_level)),
            ("Bước", f'{esc(sp["step_names"][sess.state.step])} <code>{esc(sess.state.step)}</code>'),
            ("Model gán nhãn cho câu trả lời của nhân viên",
             f'{esc(sp["label_names"][label])} <code>{esc(label)}</code>' if label else "chưa có"),
            ("Sinh lại", f'{e["customer"]["regen"]} lần'),
            ("Bộ kiểm tra", esc(", ".join(e["customer"]["flags"])) or "không bắt lỗi"),
            ("Thời gian lượt", f"{secs:.0f} giây"),
            ("Mã phiên", f"<code>{esc(sess.session_id)}</code>"),
            ("Dấu hiệu tính cách", f'{sum(bool(m["signs"]) for m in marks)} trên {len(marks)} tin, '
                                   f'lệch vai {sum(bool(m["off"]) for m in marks)}')]
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    hint = ('<p class="hint">Nhãn model viết lần đầu không có trong danh sách, đã sinh lại.</p>'
            if e.get("label_pred", {}).get("regen") else "")
    return (f'<div class="insp"><h3>Bảng kiểm tra</h3><dl>{dl}</dl>{hint}'
            '<p class="hint">Dấu hiệu tính cách do code dò theo cụm từ, chỉ là gợi ý.</p></div>')


def summary_html(sess, res: dict, sp: dict, sc: dict) -> str:
    """Tổng kết cuối phiên: kết quả, lỗi chính sách, diễn biến căng thẳng, kiểu khách."""
    passed = res["passed"]
    why = ("Khách đồng ý" if res["agreed"] else "Khách bỏ đi" if res["step"] == "B5fail" else "Phiên dừng khi chưa ngã ngũ")
    why += ", đúng chính sách." if res["policy_ok"] else ", nhưng có lỗi chính sách."
    errors = "".join(f'<li>Lượt {x["turn"]} ({esc(sp["label_names"][x["label"]])}): "{esc(x["staff"])}"</li>'
                     for x in res["policy_errors"])
    path = "".join(f'<li>Lượt {e["turn"]}: {e["tension_before"]} → {e["tension"]}, sau câu '
                   f'{esc(sp["label_names"][e["label_used"]]).lower()}</li>' for e in sess.log[1:])
    p, persona = sess.card["product"], sc["personas"][sess.card["persona"]]
    review = (f"<p>{esc(sess.review)}</p>" if sess.review else
              "<p>Bản model này chưa học viết nhận xét cuối phiên; xem dấu hiệu tính cách dưới từng tin khách.</p>")
    return (f'<section class="sum"><div class="sum-top"><span class="tag {"in" if passed else "out"}">'
            f'{"Đạt" if passed else "Không đạt"}</span><span>{why}</span></div><div class="sum-grid">'
            f'<div><h3>Kiểu khách</h3><p>{esc(persona_label(sp, sess.card["persona"]))}, {esc(p["name"]).lower()} '
            f'({esc(GROUP_UI[p["group"]].lower())})</p>{review}</div>'
            f'<div><h3>Lỗi chính sách</h3>{f"<ul>{errors}</ul>" if errors else "<p>Không có.</p>"}</div>'
            f'<div><h3>Diễn biến căng thẳng</h3>'
            f'{sparkline([x["tension"] for x in sess.log], sc, [persona["escalate_at"], persona["leave_at"]])}'
            f'<p>Bắt đầu ở {sess.log[0]["tension"]}.</p><ul>{path}</ul></div></div></section>')
