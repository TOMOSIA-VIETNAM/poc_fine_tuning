"""Bước 6.4, chặng 2 (GPU) — fine-tune 0,6B trả lời theo 5 điều luật, rồi cho bản fine-tune trả lời đúng các câu đã đo ở bản gốc.

Bản fine-tune dùng y hệt prompt ngắn, câu hỏi và 5 điều luật của bản gốc (nho_ngan), nên khác biệt chỉ đến từ fine-tune.
Vòng 2 (answer.round = 2): train trên answer_train.jsonl.
Vòng 3 (answer.round = 3): train trên answer_train_v3.jsonl, rồi cho cả bản gốc, bản vòng 2 và bản vòng 3 trả lời câu đo Có/Không.
Input : data/processed/{answer_train,answer_train_v3,answer_questions,answer_pairs}.jsonl, configs/poc.yaml (answer)
        Vòng 3 cần adapter vòng 2 ở outputs/adapters/answer/
Output: outputs/adapters/answer{,_v3}/, outputs/train/answer{,_v3}.json, outputs/predictions/nho_ft{,_v3}__dev.jsonl
        Vòng 3: outputs/predictions/{nho_ngan,nho_ft,nho_ft_v3}__pairs.jsonl

Chạy: PYTHONPATH=src python -m poc.steps.s08_train [--limit 2]   (--limit = số câu mỗi loại; chạy thử ghi vào outputs/thu/)
"""
import argparse
import gc
from collections import defaultdict

import torch
from peft import PeftModel

from poc.common.config import path
from poc.common.io import read_jsonl
from poc.common.llm import load, train
from poc.steps.s05_answer_base import CFG, answer, short_messages

ROUND = CFG["round"]
TRAIN = {**CFG["train"], **CFG.get(f"v{ROUND}", {})}
TAG = f"_v{ROUND}" if ROUND > 2 else ""


def examples(tok, rows: list[dict]) -> list[tuple[list[int], list[int]]]:
    """Cặp (token prompt, token câu trả lời mẫu); prompt dựng bằng đúng hàm dùng lúc trả lời."""
    return [(tok(tok.apply_chat_template(short_messages(r), add_generation_prompt=True, tokenize=False))["input_ids"],
             tok(r["answer"].strip() + "<|im_end|>")["input_ids"]) for r in rows]


def take(rows: list[dict], key: str, limit: int | None) -> list[dict]:
    """Lấy tối đa limit câu mỗi loại."""
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    return [r for rs in groups.values() for r in rs[:limit]]


def tuned(adapter):
    """Model gốc gắn sẵn adapter (gộp vào trọng số); adapter None thì là model gốc."""
    model, tok = load(TRAIN["model"], "cuda")
    return (PeftModel.from_pretrained(model, str(adapter)).merge_and_unload().eval() if adapter else model), tok


def main(limit: int | None) -> None:
    """Train (bỏ qua nếu đã xong), rồi sinh câu trả lời của bản fine-tune; vòng 3 thêm câu đo Có/Không cho bản gốc và các bản trước."""
    assert torch.cuda.is_available(), "cần GPU"
    out = path("outputs") / ("thu" if limit else ".")
    adapter, log, pred = out / "adapters" / f"answer{TAG}", out / "train" / f"answer{TAG}.json", out / "predictions"
    pred.mkdir(parents=True, exist_ok=True)
    rows = read_jsonl(path("processed") / f"answer_train{TAG}.jsonl")
    if limit:   # chạy thử với câu dài nhất mỗi loại, để lỗi hết bộ nhớ lộ ra ngay
        rows = sorted(rows, key=lambda r: -sum(len(a["noi_dung"]) for a in r["articles"]))
    if not log.exists():
        train(take(rows, "kind", limit), examples, TRAIN, adapter, log, "cuda")
        gc.collect()   # model vừa train còn bị peft giữ tham chiếu vòng, không dọn thì chiếm chỗ lúc trả lời
        torch.cuda.empty_cache()
    print("bộ nhớ GPU cao nhất (GB):", round(torch.cuda.max_memory_allocated() / 1e9, 1), flush=True)
    model, tok = tuned(adapter)
    answer(model, tok, f"nho_ft{TAG}", short_messages, take(read_jsonl(path("processed") / "answer_questions.jsonl"), "group", limit), pred, "cuda")
    if ROUND == 3:
        pairs = take(read_jsonl(path("processed") / "answer_pairs.jsonl"), "part", limit)
        answer(model, tok, "nho_ft_v3", short_messages, pairs, pred, "cuda", "pairs")
        # Bản vòng 2 luôn lấy từ thư mục thật, kể cả khi chạy thử.
        for system, other in (("nho_ngan", None), ("nho_ft", path("outputs") / "adapters" / "answer")):
            del model
            gc.collect()
            torch.cuda.empty_cache()
            model, tok = tuned(other)
            answer(model, tok, system, short_messages, pairs, pred, "cuda", "pairs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="số câu mỗi loại (chạy thử)")
    main(ap.parse_args().limit)
