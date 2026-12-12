"""Bước 6.4, chặng 1 (GPU) — model 0,6B GỐC trả lời câu hỏi theo 5 điều luật đã tìm sẵn, để biết nó yếu ở đâu trước khi fine-tune.

Ba cách đưa prompt, để bản gốc không bị đo thấp hơn khả năng: prompt ngắn, prompt dài của model 4B, và ví dụ tách thành lượt hỏi–đáp.
Input : data/processed/answer_questions.jsonl, configs/poc.yaml (answer, rag.system_prompt)
Output: outputs/predictions/nho_{ngan,dai,vi_du}__dev.jsonl

Chạy: PYTHONPATH=src python -m poc.steps.s05_answer_base [--limit 2]   (--limit = số câu mỗi nhóm; chạy thử ghi vào outputs/thu/)
"""
import argparse
import re
from collections import defaultdict

import torch

from poc.common.config import load_config, path
from poc.common.io import read_jsonl
from poc.common.llm import generate, load
from poc.common.prompt import rag_messages

CFG, RAG = load_config()["answer"], load_config()["rag"]


def short_messages(r: dict) -> list[dict]:
    """Prompt ngắn, không ví dụ."""
    return rag_messages(CFG["system_prompt"], r["articles"], r["question"])


def long_messages(r: dict) -> list[dict]:
    """Prompt dài mà model 4B dùng ở Bước 6.2: quy tắc và ví dụ nằm chung trong system prompt."""
    return rag_messages(RAG["system_prompt"], r["articles"], r["question"])


def chat_messages(r: dict) -> list[dict]:
    """Cùng quy tắc và ví dụ của prompt dài, nhưng mỗi ví dụ là một lượt hỏi–đáp."""
    system, user = long_messages(r)
    rules, *examples = re.split(r"\n*VÍ DỤ \d+\n", system["content"])
    turns = []
    for e in examples:
        law, rest = e.split("\nCâu hỏi: ")
        q, a = rest.split("\nTrả lời: ")
        turns += [{"role": "user", "content": f"CÁC ĐIỀU LUẬT\n\n{law.removeprefix('Trong các điều luật có: ')}\n\nCÂU HỎI\n{q}"}, {"role": "assistant", "content": a.strip()}]
    return [{"role": "system", "content": rules}, *turns, user]


def answer(model, tok, system: str, messages, questions: list[dict], out, device: str, testset: str = "dev") -> None:
    """Một bản trả lời mọi câu hỏi (greedy) vào <system>__<testset>.jsonl, câu có prompt dài chạy với batch nhỏ hơn."""
    parts = defaultdict(list)
    for r in questions:
        row = {"messages": messages(r), "meta": {"id": r["id"]}}
        n = len(tok(tok.apply_chat_template(row["messages"], add_generation_prompt=True, tokenize=False))["input_ids"])
        parts["long" if n > CFG["long_prompt_tokens"] else "short"].append(row)
    for size, part in parts.items():
        generate(model, tok, part, out / f"{system}__{testset}.jsonl", device, system, CFG["batch_size"][size], CFG["max_new_tokens"])


def main(limit: int | None) -> None:
    """Nạp model gốc một lần, chạy lần lượt ba cách đưa prompt."""
    assert torch.cuda.is_available(), "cần GPU"
    groups = defaultdict(list)
    for r in read_jsonl(path("processed") / "answer_questions.jsonl"):
        groups[r["group"]].append(r)
    questions = [r for rs in groups.values() for r in rs[:limit]]
    out = path("outputs") / ("thu" if limit else ".") / "predictions"
    out.mkdir(parents=True, exist_ok=True)
    model, tok = load(CFG["train"]["model"], "cuda")
    for system, messages in (("nho_ngan", short_messages), ("nho_dai", long_messages), ("nho_vi_du", chat_messages)):
        answer(model, tok, system, messages, questions, out, "cuda")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi nhóm (chạy thử)")
    main(ap.parse_args().limit)
