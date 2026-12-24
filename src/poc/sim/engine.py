"""Một phiên AI đóng vai khách hàng: model gán nhãn câu nhân viên → luật tính căng thẳng, bước → model viết tin khách
→ bộ kiểm tra (sinh lại tối đa N lần) → hết phiên thì luật tính kết quả, model viết nhận xét.

Dùng chung cho màn hình chat (src/poc/sim/app.py) và script chạy bộ đo (bước 3–4).
Tham số: configs/poc.yaml mục `sim`; prompt: configs/prompts/sim.yaml.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from poc.common.config import ROOT
from poc.sim.checker import check_customer, long_no_diacritics
from poc.sim.model import generate
from poc.sim.prompt import LABEL_PREFIX, build_system, hidden_text, parse_label, reminder_text, render
from poc.sim.rules import LABELS, TERMINAL, State, apply_staff_turn, initial_state, mark_info_given

STOP_LABEL = [" ·", "·", "\n", "</think>"]
STOP_MESSAGE = ["<|im_end|>", "<|im_start|>", "<think>"]


def load_prompts() -> dict:
    """Đọc configs/prompts/sim.yaml."""
    return yaml.safe_load((ROOT / "configs/prompts/sim.yaml").read_text(encoding="utf-8"))


@dataclass
class Session:
    """Trạng thái và lịch sử một phiên."""
    session_id: str
    card: dict
    xung: str
    state: State
    system: str
    turns: list = field(default_factory=list)      # lịch sử để dựng prompt (xem prompt.render)
    log: list = field(default_factory=list)        # từng lượt, ghi ra outputs/sessions
    review: str | None = None

    @property
    def ended(self) -> bool:
        """Phiên đã chốt hoặc khách đã bỏ đi."""
        return self.state.step in TERMINAL


def start_session(session_id: str, card: dict, xung: str, cfg: dict, sp: dict, promise: str | None = None) -> Session:
    """Mở phiên: trạng thái đầu theo luật, system prompt theo thẻ khách."""
    sc = cfg["scenario"]
    state = initial_state(card["persona"], card["product"]["group"], card["history"], card["rudeness_chosen"], sc)
    system = build_system(card, xung, state.rudeness_level, sp, sc, promise, examples=cfg["sim"]["examples"])
    return Session(session_id, card, xung, state, system)


def clean_message(text: str) -> str:
    """Bỏ phần model viết thừa: nhãn vai ở đầu, ngoặc kép bao ngoài, dòng trống."""
    text = re.sub(r"^\s*(khách|khach|customer)\s*:\s*", "", text.strip(), flags=re.I)
    lines = [ln.strip().strip('"').strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def write_customer(sess: Session, hidden: str, cfg: dict, sp: dict) -> dict:
    """Viết tin khách sau phần ẩn đã điền; bộ kiểm tra bắt lỗi thì sinh lại, hết lượt thì lấy bản ít lỗi nhất."""
    sim = cfg["sim"]
    prompt = render(sess.system, sess.turns, sp, hidden + "\n</think>\n\n")
    tries = []
    staff_prev = sess.turns[-1]["text"] if sess.turns and sess.turns[-1]["role"] == "staff" else ""
    earlier = tuple(t["text"] for t in sess.turns if t["role"] == "customer")
    for k in range(sim["max_regen"] + 1):
        # Seed đổi theo lượt và lần sinh lại để chạy lại ra đúng kết quả cũ.
        opts = {**sim["options"], "seed": sim["options"]["seed"] + 100 * len(sess.log) + k}
        out = generate(prompt, sim["model"], sim["ollama_url"], opts, STOP_MESSAGE, keep_alive=sim["keep_alive"])
        text = clean_message(out["text"])
        flags = check_customer(text, sess.card, sess.state.rudeness_level, sess.state.tension, cfg,
                               staff_prev=staff_prev, earlier=earlier, xung=sess.xung,
                               labels=tuple(sess.state.label_counts))
        # Chỉ chặn ở khung chạy: dữ liệu train còn tin không dấu (người dùng chốt 2026-12-21, bước 6 vòng 2).
        if long_no_diacritics(text, cfg["checker"]["no_diacritics_max_chars"]):
            flags.append("tin dài gõ không dấu")
        tries.append({"text": text, "raw": out["text"], "flags": flags,
                      **{k2: out[k2] for k2 in ("seconds", "gen_tokens", "tok_per_s")}})
        if not flags:
            break
    best = min(tries, key=lambda t: len(t["flags"]))
    return {"text": best["text"], "raw": best["raw"], "bubbles": best["text"].splitlines(), "flags": best["flags"],
            "regen": len(tries) - 1, "tries": tries, "seconds": round(sum(t["seconds"] for t in tries), 2)}


def predict_label(sess: Session, cfg: dict, sp: dict) -> dict:
    """Model gán nhãn câu nhân viên vừa gửi; nhãn ngoài danh sách thì sinh lại có ép danh sách."""
    sim = cfg["sim"]
    prompt = render(sess.system, sess.turns, sp, LABEL_PREFIX)
    out = generate(prompt, sim["model"], sim["ollama_url"], sim["label_options"], STOP_LABEL,
                   keep_alive=sim["keep_alive"])
    label, raw, regen, secs = parse_label(out["text"], sorted(LABELS)), out["text"], 0, out["seconds"]
    if label is None:
        fmt = {"type": "string", "enum": sorted(LABELS)}
        out2 = generate(prompt, sim["model"], sim["ollama_url"], sim["label_options"], STOP_LABEL, fmt,
                        keep_alive=sim["keep_alive"])
        label, regen, secs = parse_label(out2["text"], sorted(LABELS)), 1, secs + out2["seconds"]
    return {"label": label, "raw": raw.strip(), "regen": regen, "seconds": round(secs, 2),
            "prompt_tokens": out["prompt_tokens"], "prompt_seconds": out["prompt_seconds"]}


def reminder(sess: Session, cfg: dict, sp: dict) -> str | None:
    """Dòng nhắc vai theo trạng thái hiện tại, chỉ khi config bật (mốc B, C ở bước 4)."""
    if not cfg["sim"]["reminder"]:
        return None
    st = sess.state
    return reminder_text(sp, cfg["scenario"], sess.card["persona"], st.rudeness_level, st.tension, st.step)


def opening(sess: Session, cfg: dict, sp: dict) -> dict:
    """Khách mở đầu phiên."""
    hidden = hidden_text(sp, None, sess.state.tension, sess.state.tension, sess.state.step,
                         reminder=reminder(sess, cfg, sp))
    msg = write_customer(sess, hidden, cfg, sp)
    sess.turns.append({"role": "customer", "hidden": hidden, "raw": msg["raw"], "text": msg["text"]})
    entry = {"turn": 0, "staff": None, "hidden": hidden, "tension": sess.state.tension, "step": sess.state.step,
             "customer": msg}
    sess.log.append(entry)
    return entry


def staff_turn(sess: Session, staff_text: str, cfg: dict, sp: dict, gold_label: str | None = None) -> dict:
    """Một lượt: nhân viên gửi câu → nhãn → luật → tin khách.
    gold_label: chạy bộ đo thì luật dùng nhãn đúng để mọi model đi cùng diễn biến; nhãn model gán vẫn ghi lại để chấm."""
    sess.turns.append({"role": "staff", "text": staff_text})
    pred = predict_label(sess, cfg, sp)
    label = gold_label or pred["label"]
    before = sess.state
    sess.state = apply_staff_turn(sess.state, label, cfg["scenario"])
    gives_info = False
    # Khách đưa mã đơn + ảnh ngay sau khi được hỏi lần đầu (như khung bộ đo); đã chốt hay bỏ đi thì thôi.
    if label == "ask_needed_info" and not sess.state.info_given and not sess.ended:
        sess.state = mark_info_given(sess.state)
        gives_info = True
    hidden = hidden_text(sp, label, before.tension, sess.state.tension, sess.state.step, gives_info,
                         reminder(sess, cfg, sp))
    msg = write_customer(sess, hidden, cfg, sp)
    sess.turns.append({"role": "customer", "hidden": hidden, "raw": msg["raw"], "text": msg["text"]})
    entry = {"turn": sess.state.turn, "staff": staff_text, "label_pred": pred, "label_gold": gold_label,
             "label_used": label, "tension_before": before.tension, "tension": sess.state.tension,
             "step": sess.state.step, "gives_info": gives_info, "hidden": hidden, "customer": msg,
             "policy_error": len(sess.state.policy_errors) > len(before.policy_errors)}
    sess.log.append(entry)
    return entry


def outcome(sess: Session) -> dict:
    """Kết quả hai chiều (khách đồng ý? đúng chính sách?), lỗi chính sách, diễn biến căng thẳng."""
    st = sess.state
    agreed = st.step == "B5ok"
    errors = [e for e in sess.log if e.get("policy_error")]
    passed = agreed and not errors
    return {"step": st.step, "agreed": agreed, "policy_ok": not errors, "passed": passed,
            "policy_errors": [{"turn": e["turn"], "label": e["label_used"], "staff": e["staff"]} for e in errors],
            "tension_path": [e["tension"] for e in sess.log]}


def review_prompt(persona: str, turns: list[dict], res: dict, sp: dict) -> str:
    """Prompt nhận xét cuối phiên, dùng y hệt khi chạy và khi dựng dữ liệu train (bước 5).
    turns: {"role", "text"}; res: kết quả như outcome() (step, agreed, policy_ok, policy_errors)."""
    lines = []
    for t in turns:
        who = "Nhân viên" if t["role"] == "staff" else "Khách"
        lines += [f"{who}: {ln}" for ln in t["text"].splitlines()]
    result = ("khách đồng ý" if res["agreed"] else "khách bỏ đi" if res["step"] == "B5fail" else "chưa ngã ngũ") + \
             (", đúng chính sách" if res["policy_ok"] else ", có lỗi chính sách")
    errors = "; ".join(f'lượt {e["turn"]} ({e["label"]}): "{e["staff"]}"' for e in res["policy_errors"]) or "không"
    h = sp["handling"][persona]
    user = sp["review"].format(persona_name=sp["personas"][persona]["name"], good=h["good"], poor=h["poor"],
                               outcome=result, errors=errors, transcript="\n".join(lines)).strip()
    # Tắt suy nghĩ như template gốc khi enable_thinking=false: nhận xét viết thẳng, không cần phần ẩn.
    return f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def write_review(sess: Session, cfg: dict, sp: dict) -> dict:
    """Việc 3: model chọn tin để lộ kiểu khách và nhận xét cách xử lý (tính cách do code đưa sẵn)."""
    sim = cfg["sim"]
    res = outcome(sess)
    prompt = review_prompt(sess.card["persona"], sess.turns, res, sp)
    out = generate(prompt, sim["model"], sim["ollama_url"], sim["review_options"], STOP_MESSAGE,
                   keep_alive=sim["keep_alive"])
    sess.review = out["text"].strip()
    return {"text": sess.review, "seconds": out["seconds"], **res}


def save_log(sess: Session, cfg: dict) -> Path:
    """Ghi từng lượt của phiên ra outputs/sessions/<session_id>.jsonl (dòng cuối là kết quả phiên)."""
    path = ROOT / cfg["sim"]["sessions_dir"] / f"{sess.session_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sess.log + [{"session_end": outcome(sess), "review": sess.review, "card": sess.card, "xung": sess.xung}]
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path
