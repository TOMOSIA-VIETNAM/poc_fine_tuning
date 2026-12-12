"""Bước 7 — trang demo: gõ một câu hỏi, xem Qwen3-0.6B gốc và chính nó sau fine-tune trả lời cạnh nhau.

Cùng luồng với Bước 6.4: tìm 5 điều luật trong kho SQLite bằng câu hỏi gốc → model trả lời theo prompt ngắn, greedy.
Chỉ nạp một model; bản gốc và bản fine-tune khác nhau ở chỗ tắt hay bật phần LoRA.
Câu hỏi người xem gõ không được ghi lại ở đâu.
Input : data/processed/laws.db, adapter fine-tune vòng 3 (đường dẫn ở demo.adapter), configs/poc.yaml (answer, laws, demo)

Chạy trên Colab: notebooks/07_demo_colab.ipynb (mở link tạm thời)
Chạy trên máy : PYTHONPATH=src python -m poc.demo.app   (không có GPU cũng chạy được nhưng chậm)
"""
import argparse
import html
import re
import sqlite3
import threading
import time

import gradio as gr
import torch
from peft import PeftModel

from poc.common.charts import vn
from poc.common.config import load_config, path
from poc.common.legal import cited
from poc.common.llm import load
from poc.common.prompt import rag_messages
from poc.steps import s03_laws as laws

CFG, ANSWER = load_config()["demo"], load_config()["answer"]
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
LAW_NAMES = {d["so_hieu"]: d["van_ban"] for d in load_config()["laws"]["docs"]}

INTRO = """# Hỏi đáp luật Lao động và Bảo hiểm xã hội
So sánh **Qwen3-0.6B gốc** với **chính nó sau fine-tune**. Hai bản nhận cùng câu hỏi, cùng 5 điều luật và cùng lời dặn."""
WARNING = """<div class="warn"><b>Bản thử nghiệm, không dùng để tư vấn thật.</b> Model có thể trả lời sai dù ghi đúng Điều, nhất là câu hỏi kể hoàn cảnh riêng.
Kết luận "Có"/"Không" ở đầu câu trả lời của bản fine-tune chưa đáng tin: khi đo, cứ khoảng 10 câu Có/Không thì 4 câu kết luận sai.
Hãy đối chiếu với nguyên văn điều luật ở cuối trang. Đừng nhập họ tên, số căn cước hay mã số BHXH thật.</div>"""
SOURCES = """<small>Kho gồm Bộ luật Lao động 2019 và Luật Bảo hiểm xã hội 2024, nguyên văn lấy từ VanBan.org. Dữ liệu fine-tune: thuvienphapluat.vn và Cổng TTĐT BHXH Việt Nam (nghiên cứu nội bộ).
Trang không ghi lại câu hỏi bạn nhập.</small>"""
THEME = gr.themes.Soft(primary_hue="blue", font=["system-ui", "sans-serif"])   # font mặc định của Gradio hiện chữ có dấu tiếng Việt khó đọc
CSS = """
.warn {border-left: 4px solid #f47230; padding: 8px 12px; background: var(--background-fill-secondary); line-height: 1.5}
.cites {display: flex; flex-direction: column; gap: 6px; margin-top: 4px}
.cite {border: 1px solid var(--border-color-primary); border-left-width: 4px; border-radius: 4px; padding: 4px 10px; font-size: 14px}
.ok {border-left-color: #257de0} .bad {border-left-color: #f47230} .none {border-left-color: #8d8a84}
.law {border-bottom: 1px solid var(--border-color-primary); padding: 8px 0}
.law summary {cursor: pointer; font-weight: 600}
.law div {white-space: pre-wrap; line-height: 1.55; padding: 8px 0 0 16px}
.samples .label {display: none}   /* bỏ chữ "Examples" mặc định, tên nhóm đã nằm trên mục gập */
"""


def citation_html(answer: str, articles: list[dict], known: set[str]) -> str:
    """Nhãn cho từng Điều câu trả lời nêu: có trong 5 điều được đưa, chỉ được 5 điều đó dẫn chiếu tới, hay lấy từ ngoài.
    Lưu ý: chỉ kiểm tra Điều lấy từ đâu, không kiểm tra nội dung trả lời đúng hay sai. Điều dẫn chiếu ("khoản 1 Điều 2 của Luật này") không tính là nêu ngoài, giống bộ chấm Bước 6.2."""
    given, referred = {laws.key(a) for a in articles}, set(re.findall(r"Điều\s+(\d+)", " ".join(a["noi_dung"] for a in articles)))
    rows = []
    for c in sorted(cited(answer), key=lambda c: int(c.split("#")[1])):
        law, n = c.split("#")
        name = f"Điều {n} {LAW_NAMES.get(law, '(văn bản khác)' if law == 'khac' else '(không ghi tên luật)')}"
        if c in given:
            css, note = "ok", "✓ có trong 5 điều được đưa"
        elif law != "khac" and n in referred:
            css, note = "none", "được 5 điều luật đó dẫn chiếu tới"
        else:
            css, note = "bad", "⚠ có trong kho nhưng không nằm trong 5 điều được đưa" if c in known else "✗ không tìm thấy trong kho"
        rows.append(f'<div class="cite {css}"><b>{html.escape(name)}</b> — {note}</div>')
    return f'<div class="cites">{"".join(rows) or "<div class=\'cite none\'>Câu trả lời không nêu Điều nào</div>"}</div>'


def laws_html(articles: list[dict]) -> str:
    """Nguyên văn 5 điều luật đã đưa cho model, bấm vào từng điều để mở."""
    return "".join(f'<details class="law"><summary>Điều {a["dieu"]} {html.escape(a["van_ban"])}. {html.escape(a["tieu_de"])}</summary>'
                   f'<div>{html.escape(a["noi_dung"])}</div></details>' for a in articles)


class Demo:
    """Giữ model và kho luật đã nạp để dùng cho mọi câu hỏi."""

    def __init__(self) -> None:
        """Nạp model gốc kèm LoRA và danh sách điều trong kho."""
        base, self.tok = load(ANSWER["train"]["model"], DEVICE)
        self.model = PeftModel.from_pretrained(base, str(path("outputs") / CFG["adapter"])).eval()
        self.lock = threading.Lock()
        con = sqlite3.connect(laws.DB)
        self.known = set(laws.article_ids(con).values())
        laws.search(con, "khởi động")   # nạp sẵn model vector câu để câu hỏi đầu tiên không bị chậm

    def reply(self, messages: list[dict], fine_tuned: bool) -> str:
        """Một bản trả lời (greedy); fine_tuned=False thì tắt LoRA, tức là model gốc.
        Lưu ý: phải khoá, vì tắt LoRA là tắt cho cả model; hai người hỏi cùng lúc thì câu của bản gốc và bản fine-tune sẽ lẫn nhau."""
        enc = self.tok(self.tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False), return_tensors="pt").to(DEVICE)
        args = dict(**enc, max_new_tokens=ANSWER["max_new_tokens"], do_sample=False, temperature=None, top_p=None, top_k=None, pad_token_id=self.tok.pad_token_id)
        with self.lock, torch.no_grad():
            if fine_tuned:
                out = self.model.generate(**args)
            else:
                with self.model.disable_adapter():
                    out = self.model.generate(**args)
        return self.tok.decode(out[0, enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()

    def ask(self, question: str):
        """Trả lời một câu hỏi, hiện dần từng phần: 5 điều luật, bản gốc, bản fine-tune; ô hỏi trống thì chỉ nhắc."""
        question = question.strip()
        if not question:
            gr.Warning("Bạn chưa nhập câu hỏi.")
            return
        con = sqlite3.connect(laws.DB)   # mỗi lượt một kết nối, vì Gradio gọi từ nhiều luồng
        articles = laws.search(con, question)
        messages = rag_messages(ANSWER["system_prompt"], articles, question)
        shown = ["*Đang trả lời…*", "", "*Chờ bản gốc trả lời xong…*", "", laws_html(articles)]
        yield list(shown)
        for i, fine_tuned in ((0, False), (2, True)):
            shown[i] = "*Đang trả lời…*"
            yield list(shown)
            t0 = time.time()
            answer = self.reply(messages, fine_tuned)
            shown[i] = f"{answer}\n\n*Trả lời trong {vn(time.time() - t0, 1)} giây*"
            shown[i + 1] = citation_html(answer, articles, self.known)
            yield list(shown)


def build(demo: Demo) -> gr.Blocks:
    """Dựng giao diện: câu mẫu, ô hỏi, hai cột trả lời, nguyên văn điều luật."""
    with gr.Blocks(title="Hỏi đáp luật Lao động và BHXH", analytics_enabled=False) as page:
        gr.Markdown(INTRO)
        gr.HTML(WARNING, padding=False)
        # Ô hỏi và nút tạo trước để câu mẫu điền vào được, nhưng hiện dưới danh sách câu mẫu.
        question = gr.Textbox(label="Câu hỏi", lines=3, max_length=CFG["max_question_chars"], placeholder="Ví dụ: Tiền lương thử việc được tính như thế nào?", render=False)
        button = gr.Button("Hỏi cả hai bản", variant="primary", render=False)
        out = [gr.Markdown(line_breaks=True, render=False), gr.HTML(padding=False, render=False), gr.Markdown(line_breaks=True, render=False), gr.HTML(padding=False, render=False), gr.HTML(padding=False, render=False)]
        # Mỗi nhóm câu mẫu là một mục gập, bấm tên nhóm mới hiện câu. Bấm câu chỉ điền vào ô hỏi, người trình diễn tự bấm nút để hỏi.
        # Lưu ý: điền câu đi qua máy chủ một lượt, nên chờ câu hiện trong ô rồi hãy bấm nút, kẻo trang hỏi câu cũ.
        gr.Markdown("### Câu hỏi mẫu")
        for group, questions in CFG["examples"].items():
            with gr.Accordion(group, open=False, elem_classes="samples"):
                gr.Examples([[q] for q in questions], question, label=None, cache_examples=False, api_visibility="private")
        question.render()
        button.render()
        with gr.Row(equal_height=False):
            for name, parts in (("Model gốc", out[:2]), ("Sau fine-tune (vòng 3)", out[2:4])):
                with gr.Column(min_width=320):
                    gr.Markdown(f"### {name}")
                    for x in parts:
                        x.render()
        gr.Markdown("### 5 điều luật đã đưa cho cả hai bản")
        out[4].render()
        gr.HTML(SOURCES, padding=False)
        gr.on([button.click, question.submit], demo.ask, question, out, show_progress="minimal", api_visibility="private")
    return page


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--share", action="store_true", help="mở link tạm thời (dùng trên Colab)")
    build(Demo()).launch(share=ap.parse_args().share, css=CSS, theme=THEME, footer_links=[])
