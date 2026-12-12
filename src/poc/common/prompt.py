"""Ghép prompt: lời dặn + 5 điều luật + câu hỏi. Dùng y hệt cho train, đo, demo và API."""
from poc.common.config import load_config

DISCLAIMER = load_config()["disclaimer"]


def law_block(r: dict) -> str:
    """Một điều luật như model nhìn thấy; phần đầu viết đúng dạng cần trích dẫn."""
    y, m, d = r["hieu_luc_tu"].split("-")
    return f"Điều {r['dieu']} {r['van_ban']}. {r['tieu_de']}\n({r['chuong']}; có hiệu lực từ {d}/{m}/{y})\n{r['noi_dung']}"


def rag_messages(system_prompt: str, articles: list[dict], question: str) -> list[dict]:
    """Prompt kèm điều luật: các điều đứng trước, câu hỏi gốc của người dân đứng cuối."""
    blocks = "\n\n".join(law_block(r) for r in articles)
    return [{"role": "system", "content": system_prompt.replace("{disclaimer}", DISCLAIMER)},
            {"role": "user", "content": f"CÁC ĐIỀU LUẬT\n\n{blocks}\n\nCÂU HỎI\n{question}"}]


def chat_prompt(messages: list[dict]) -> str:
    """Prompt thô theo chat template Qwen3 (cho Ollama): các lượt hội thoại rồi lượt trả lời mở sẵn với khối <think> rỗng.
    Lưu ý: khối <think> rỗng là cách template Qwen3 tắt suy nghĩ (enable_thinking=False); thiếu nó model sẽ viết phần nháp."""
    turns = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)
    return turns + "<|im_start|>assistant\n<think>\n\n</think>\n\n"
