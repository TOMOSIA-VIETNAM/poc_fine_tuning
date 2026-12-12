"""Gộp adapter vòng 3 vào Qwen3-0.6B, kiểm tra prompt, rồi tạo model Ollama từ file GGUF cho dịch vụ API.

Input : Qwen/Qwen3-0.6B, adapter vòng 3 (demo.adapter), configs/poc.yaml (mục deploy)
Output: outputs/ollama/merged/          model đã gộp (safetensors fp16) + tokenizer
        outputs/ollama/Modelfile        tham số chạy, dùng chung cho máy này và Space
        model Ollama `deploy.ollama_model` trên máy này
Cần   : outputs/ollama/luat-poc.gguf — bản đã gộp chuyển sang GGUF (lượng tử hoá deploy.quantize) bằng công cụ của llama.cpp,
        người dùng tự chạy; Ollama 0.24 không tự nhập được Qwen3 từ safetensors (báo unsupported architecture).
Chạy  : uv run --with "torch==2.2.2" --with "transformers==4.51.3" --with "peft==0.15.2" --with "numpy<2" \
            python -m poc.deploy.export_ollama          (cần Ollama đang chạy)
"""
import subprocess

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from poc.common.config import load_config, path
from poc.common.prompt import chat_prompt

CFG = load_config()
DEP = CFG["deploy"]
OUT = path("outputs") / "ollama"


def merge() -> None:
    """Gộp adapter vào model gốc, lưu fp16 như lúc đo ở Bước 6.4 (GPU T4 chạy fp16)."""
    base = AutoModelForCausalLM.from_pretrained(CFG["answer"]["train"]["model"], torch_dtype=torch.float32)
    model = PeftModel.from_pretrained(base, str(path("outputs") / CFG["demo"]["adapter"])).merge_and_unload()
    model.to(torch.float16).save_pretrained(OUT / "merged", safe_serialization=True)
    AutoTokenizer.from_pretrained(CFG["answer"]["train"]["model"]).save_pretrained(OUT / "merged")


def check_prompt() -> None:
    """Prompt tự ghép trong API phải giống hệt chat template của tokenizer lúc train (tắt suy nghĩ).
    Lưu ý: API gửi prompt thô cho Ollama để không phụ thuộc template của Ollama; template mà lệch thì model nhận prompt khác lúc train."""
    tok = AutoTokenizer.from_pretrained(OUT / "merged")
    msgs = [{"role": "system", "content": "Lời dặn."}, {"role": "user", "content": "CÁC ĐIỀU LUẬT\n\nĐiều 1\n\nCÂU HỎI\nHỏi?"}]
    expected = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False)
    assert chat_prompt(msgs) == expected, f"Prompt lệch template:\n{chat_prompt(msgs)!r}\n{expected!r}"


def modelfile(source: str) -> str:
    """Modelfile: tham số sinh giống lúc đo (greedy, không phạt lặp), ngữ cảnh đủ dài cho prompt RAG."""
    return (f"FROM {source}\n"
            "PARAMETER temperature 0\n"
            "PARAMETER repeat_penalty 1.0\n"
            f"PARAMETER num_ctx {DEP['num_ctx']}\n"
            f"PARAMETER num_predict {CFG['answer']['max_new_tokens']}\n"
            'PARAMETER stop "<|im_end|>"\n')


def create() -> None:
    """Ghi Modelfile trỏ vào file GGUF rồi tạo model Ollama trên máy này."""
    (OUT / "Modelfile").write_text(modelfile("./luat-poc.gguf"), encoding="utf-8")
    subprocess.run(["ollama", "create", DEP["ollama_model"], "-f", "Modelfile"], cwd=OUT, check=True)


def main() -> None:
    """Gộp (bỏ qua nếu đã có), kiểm tra prompt; có file GGUF thì tạo model Ollama."""
    if not (OUT / "merged" / "model.safetensors").exists():
        merge()
    check_prompt()
    if not (OUT / "luat-poc.gguf").exists():
        raise SystemExit(f"Chưa có {OUT / 'luat-poc.gguf'}: chuyển {OUT / 'merged'} sang GGUF ({DEP['quantize']}) rồi chạy lại.")
    create()
    print(f"Đã tạo model Ollama `{DEP['ollama_model']}` từ {OUT / 'luat-poc.gguf'} "
          f"({(OUT / 'luat-poc.gguf').stat().st_size / 1e6:.0f} MB).")


if __name__ == "__main__":
    main()
