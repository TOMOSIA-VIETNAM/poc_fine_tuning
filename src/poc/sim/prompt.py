"""Định dạng lượt và dựng prompt cho khung chạy.

Một lượt khách trong model: `<think>\\nnhãn: X · căng thẳng: a → b · bước: B4\\n</think>\\n\\n<tin khách>`.
Dữ liệu train ở bước 5 dùng đúng định dạng này. Chuỗi prompt theo chat template của Qwen3.5
(bản chat_template.jinja của Qwen/Qwen3.5-4B), có một chỗ khác: lượt khách cũ trong lịch sử GIỮ phần <think>
(template gốc bỏ đi). Lý do: Qwen3.5 có lớp hồi quy nên Ollama chỉ dùng lại bộ nhớ đệm khi prompt mới nối dài đúng prompt cũ;
bỏ <think> cũ thì mỗi lượt phải đọc lại cả system prompt (khoảng 1 phút trên CPU). Giữ <think> thì model còn thấy
căng thẳng các lượt trước. Người dùng chốt giữ 2026-12-19: dữ liệu train ở bước 5 dựng lịch sử đúng như hàm render.
Mốc chưa fine-tune ở bước 4 thêm tin mẫu người thật vào system prompt (mốc A) và dòng nhắc vai trong phần ẩn (mốc B, C).
Nội dung prompt: configs/prompts/sim.yaml.
"""
from poc.sim.checker import TAO_MAY, contains_term

# Không có dấu cách cuối (sửa 2026-12-21): tokenizer Qwen gộp dấu cách vào token đầu của nhãn (" stall"). Prompt kết
# thúc bằng dấu cách thì model thấy token dấu cách đứng riêng, thứ chỉ gặp trước con số ("căng thẳng: 8"), nên viết số
# thay cho nhãn. Lỗi này làm 70% lần gán nhãn ở bước 4 và 95% ở bản fine-tune instruct ra số.
LABEL_PREFIX = "nhãn:"


def money(v: int) -> str:
    """Giá kiểu Việt Nam: 450.000đ."""
    return f"{v:,}".replace(",", ".") + "đ"


def build_card(card: dict, xung: str, sp: dict, fake_policies: dict, promise: str | None = None) -> str:
    """Thẻ khách bằng chữ cho system prompt; lươn lẹo có thêm lời kể, sự thật, lời bịa."""
    p = card["product"]
    extra = []
    if card["persona"] == "sly":
        extra.append(sp["sly_extra"].format(sly_claim=p["sly_claim"], sly_truth=p["sly_truth"],
                                            lie1=p["sly_lies"][0], lie2=p["sly_lies"][1]).strip())
    if card.get("fake_policies"):
        texts = "; ".join(f'"{fake_policies[f]["text"]}"' for f in card["fake_policies"])
        extra.append(sp["fake_policy_extra"].format(policies=texts).strip())
    if promise:
        extra.append(sp["callback_extra"].format(promise=promise).strip())
    return sp["card"].format(
        name=p["name"], price=money(p["price"]), ordered=p["ordered_days_ago"], received=p["received_days_ago"],
        order_code=card["order_code"], defect=p["defect"], tag_box=p["tag_box"], evidence=p["evidence"],
        history=sp["histories"][card["history"]], xung=xung, pair=sp["pairs"][xung], demand=sp["demands"][card["persona"]],
        extra="\n".join(extra)).strip()


def build_examples(sp: dict, sc: dict, persona: str, rudeness: int) -> str:
    """Mục tin mẫu người thật: chỉ tin có mức thô lỗ ≤ mức của phiên, tin cùng tính cách lên trước.
    Lưu ý: tính cách không được xưng tao – mày thì bỏ tin mẫu có tao – mày, vì model chép tin mẫu."""
    picked = [e for e in sp["examples"] if e["rudeness"] <= rudeness and (
        sc["personas"][persona]["tao_may"] or not any(contains_term(e["text"], w) for w in TAO_MAY))]
    picked.sort(key=lambda e: e["persona"] != persona)
    return "\n".join([sp["examples_header"]] + [f"Tin mẫu {i}:\n{e['text']}" for i, e in enumerate(picked, 1)])


def rudeness_text(sp: dict, sc: dict, persona: str, rudeness: int) -> str:
    """Mô tả mức thô lỗ của phiên; chỉ tính cách được xưng tao – mày mới có câu về tao – mày (kịch bản mục 7)."""
    text = sp["rudeness"][rudeness]
    if sc["personas"][persona]["tao_may"] and rudeness in sp["rudeness_tao"]:
        text += " " + sp["rudeness_tao"][rudeness]
        if sc["personas"][persona].get("tao_after"):
            text += " " + sp["rudeness_tao_after"]
    return text


def build_system(card: dict, xung: str, rudeness: int, sp: dict, sc: dict, promise: str | None = None,
                 examples: bool = False) -> str:
    """System prompt của một phiên: chỉ đưa phần của tính cách, cách nói, nhóm của phiên này.
    examples: thêm tin mẫu người thật (mốc chưa fine-tune ở bước 4)."""
    p, persona = card["product"], sp["personas"][card["persona"]]
    fake = {f["id"]: f for f in sc["fake_policies"]}
    policy = sp["policy_common"].format(policy_case=p["policy_case"], window=p["window_days"]).strip()
    policy += "\n" + sp["groups"][p["group"]]
    if p.get("facts"):
        policy += f"\nThông tin sản phẩm (nhân viên chỉ được nói đúng như vậy): {p['facts']}."
    labels = "\n".join(f"{k}: {v}" for k, v in sp["labels"].items())
    return sp["system"].format(
        card=build_card(card, xung, sp, fake, promise), persona_name=persona["name"], persona=persona["who"].strip(),
        steps=persona["steps"].strip(), tension=persona["tension"].strip(), reactions=persona["reactions"].strip(),
        style_name=sc["speech_styles"][card["speech_style"]]["name"], style=sp["styles"][card["speech_style"]],
        rudeness=rudeness, rudeness_rules=rudeness_text(sp, sc, card["persona"], rudeness), writing=sp["writing"].strip(),
        examples=build_examples(sp, sc, card["persona"], rudeness) if examples else "",
        policy=policy, labels=labels, priority=" → ".join(sc["label_priority"])).strip()


def reminder_text(sp: dict, sc: dict, persona: str, rudeness: int, tension: int, step: str) -> str:
    """Dòng nhắc vai (mốc B, C ở bước 4): lấy đúng dòng mức căng thẳng và dòng bước trong mô tả tính cách."""
    pr = sp["personas"][persona]
    tension_line = ""
    for ln in pr["tension"].strip().splitlines():
        lo, hi = ln.split(":")[0].split("–")
        if int(lo) <= tension <= int(hi):
            tension_line = ln.split(":", 1)[1].strip()
    step_line = next(ln for ln in pr["steps"].strip().splitlines() if ln.split()[0] == step)
    return sp["reminder"].format(persona_name=pr["name"].lower(), rudeness=rudeness, tension=tension,
                                 rudeness_rule=rudeness_text(sp, sc, persona, rudeness).rstrip("."), tension_line=tension_line.rstrip("."),
                                 step_line=step_line.rstrip("."))


def hidden_text(sp: dict, label: str | None, before: int, after: int, step: str, gives_info: bool = False,
                reminder: str | None = None) -> str:
    """Nội dung phần ẩn của một lượt khách; lượt mở đầu không có nhãn. reminder: dòng nhắc vai (mốc B, C)."""
    if label is None:
        text = sp["opening_hidden"].format(tension=after, step=step)
    else:
        text = sp["hidden"].format(label=label, before=before, after=after, step=step)
    text += sp["gives_info"] if gives_info else ""
    return text + (f"\n{reminder}" if reminder else "")


def render(system: str, turns: list[dict], sp: dict, prefill: str) -> str:
    """Chuỗi prompt theo chat template Qwen3.5, kết thúc bằng lượt khách đang viết dở (prefill).
    turns: staff {"role", "text"}; customer {"role", "hidden", "raw"} (raw: đúng chữ model đã sinh, để prompt mới
    nối dài đúng prompt cũ). Lượt cuối là câu nhân viên (không có ở lượt mở đầu).
    Lưu ý: lượt khách đầu tiên đứng sau một tin "nhân viên" giả (opening_user) vì template cần tin người dùng trước."""
    out = [f"<|im_start|>system\n{system}<|im_end|>\n", f"<|im_start|>user\n{sp['opening_user']}<|im_end|>\n"]
    for t in turns:
        if t["role"] == "staff":
            out.append(f"<|im_start|>user\n{t['text'].strip()}<|im_end|>\n")
        else:
            out.append(f"<|im_start|>assistant\n<think>\n{t['hidden']}\n</think>\n\n{t['raw']}<|im_end|>\n")
    out.append(f"<|im_start|>assistant\n<think>\n{prefill}")
    return "".join(out)


def parse_label(text: str, labels: list[str]) -> str | None:
    """Đọc nhãn model viết sau "nhãn: ": lấy mã nhãn xuất hiện sớm nhất (model hay viết "1. stall", "`stall`")."""
    head = text.lower()
    hits = [(head.find(n), -len(n), n) for n in labels if n in head]
    return min(hits)[2] if hits else None
