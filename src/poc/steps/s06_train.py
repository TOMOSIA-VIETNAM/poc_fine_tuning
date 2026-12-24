"""Bước 6: SFT bằng LoRA trên GPU T4 (Colab): gán nhãn câu nhân viên trong phần ẩn + viết tin khách, chung một lượt sinh.

Mỗi lần chạy trong finetune.runs (configs/poc.yaml) train một bản trên một model gốc (instruct hoặc base), với loại mẫu
ghi ở tasks (hiện chỉ mẫu hội thoại; nhận xét cuối phiên chưa train). Lần chạy đã xong thì bỏ qua; đang dở thì chạy
tiếp từ checkpoint cuối.
Sau train: lấy checkpoint val loss thấp nhất, sinh thử vài lượt khách val ở từng checkpoint để xem văn phong đổi theo
step, xuất GGUF Q4_K_M để đo trên bộ đo qua Ollama (s06_eval_run) và chạy trên MacBook.

Input:  <sft_dir>/{train,val}.jsonl (trường text: chuỗi prompt dựng y hệt lúc chạy), configs/poc.yaml (finetune, sim).
Output: <finetune.out_dir>/<run_id>/{checkpoints/, adapter/, gguf/, metrics.json, samples.jsonl}.
Chạy:   python -m poc.steps.s06_train [--force] [--limit N]
        --limit N: chạy thử ngắn với N mẫu train (luôn có mẫu dài nhất để đo VRAM), finetune.pilot_steps step, một lần
        đo val, sinh thử một lượt; chỉ lần chạy đầu tiên, ghi vào <run_id>-thu, không xuất GGUF (xuất GGUF và nạp vào
        Ollama được kiểm ở cuối lần chạy thật đầu tiên; lỗi ở đó không mất phần đã train).
Chỉ chạy trên máy có GPU: unsloth, trl cài trong notebook, máy local không cài.
"""
import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

from poc.common.config import ROOT, load_config

USER, ASSISTANT = "<|im_start|>user\n", "<|im_start|>assistant\n"
END = "<|im_end|>"


def load_rows(path: Path, tasks: list[str]) -> list[dict]:
    """Đọc mẫu SFT thuộc các loại cần train.
    Lưu ý: bỏ "\\n" cuối để chuỗi kết thúc bằng <|im_end|>; nếu không, TRL tự nối thêm eos và model học
    viết hai lần <|im_end|> ở lượt cuối."""
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    return [{"text": r["text"].rstrip("\n"), "meta": r["meta"]} for r in rows if r["meta"]["task"] in tasks]


def pick_contexts(rows: list[dict], n: int) -> list[dict]:
    """Chọn n lượt khách val để sinh thử: mỗi tính cách một phiên, cắt ở lượt khách giữa phiên.
    Prompt dừng ở "<think>\\n" như lúc chạy không có app; model tự viết phần ẩn và tin khách."""
    out, seen = [], set()
    for r in rows:
        m = r["meta"]
        if m["task"] != "turn" or m["persona"] in seen:
            continue
        seen.add(m["persona"])
        starts = [i for i in range(len(r["text"])) if r["text"].startswith(ASSISTANT, i)]
        cut = starts[len(starts) // 2] + len(ASSISTANT)
        ref = r["text"][cut:].split(END, 1)[0]
        out.append({"session_id": m["session_id"], "persona": m["persona"], "turn": len(starts) // 2,
                    "prompt": r["text"][:cut] + "<think>\n", "reference": ref.removeprefix("<think>\n")})
        if len(out) == n:
            break
    return out


def trained_text(trainer, tok, idx: int) -> tuple[int, str]:
    """Số token có tính loss và đoạn chữ tương ứng của một mẫu, để kiểm bằng mắt việc che phần system/nhân viên."""
    row = trainer.train_dataset[idx]
    if "labels" not in row:
        return -1, f"không thấy cột labels, các cột: {list(row)}"
    keep = [t for t, lab in zip(row["input_ids"], row["labels"]) if lab != -100]
    return len(keep), tok.decode(keep)


def generate_samples(model, tok, contexts: list[dict], cfg: dict, max_new: int) -> list[dict]:
    """Sinh một lượt khách cho mỗi ngữ cảnh bằng adapter đang nạp, cùng tham số sinh với khung chạy."""
    import torch

    opts = cfg["sim"]["options"]
    end_id = tok.convert_tokens_to_ids(END)
    out = []
    for c in contexts:
        torch.manual_seed(opts["seed"])
        ids = tok(c["prompt"], return_tensors="pt").to("cuda")
        gen = model.generate(**ids, max_new_tokens=max_new, do_sample=True, temperature=opts["temperature"],
                             top_p=opts["top_p"], top_k=opts["top_k"], eos_token_id=end_id)
        out.append(tok.decode(gen[0][ids["input_ids"].shape[1]:], skip_special_tokens=True))
    return out


def checkpoint_samples(model, tok, ckpt_dir: Path, contexts: list[dict], cfg: dict) -> list[dict]:
    """Nạp lần lượt LoRA của từng checkpoint vào cùng model rồi sinh thử; trả về một dòng mỗi checkpoint."""
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    from unsloth import FastLanguageModel

    FastLanguageModel.for_inference(model)
    rows = []
    ckpts = sorted(ckpt_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[1]))
    for ck in ckpts:
        set_peft_model_state_dict(model, load_file(ck / "adapter_model.safetensors"))
        texts = generate_samples(model, tok, contexts, cfg, cfg["sim"]["options"]["num_predict"] + 40)
        rows.append({"step": int(ck.name.split("-")[1]),
                     "samples": [{**{k: c[k] for k in ("session_id", "persona", "turn", "reference")}, "output": t}
                                 for c, t in zip(contexts, texts)]})
        print(f"  checkpoint {rows[-1]['step']}: {texts[0][:160]!r}")
    return rows


def export_gguf(model, tok, run_dir: Path, quant: str) -> Path:
    """Gộp LoRA vào model gốc, xuất GGUF đã lượng tử hoá; chỉ chép file GGUF chữ sang run_dir/gguf.
    Lưu ý: bản 16-bit trung gian (khoảng 9 GB) ghi ra ổ tạm của máy, không ghi lên Drive cho đỡ chậm và đỡ dung lượng."""
    tmp = Path(tempfile.mkdtemp(prefix="gguf-"))
    model.save_pretrained_gguf(str(tmp / "model"), tok, quantization_method=quant)
    files = [p for p in tmp.rglob("*.gguf") if quant.lower() in p.name.lower() and "mmproj" not in p.name.lower()]
    if len(files) != 1:
        raise RuntimeError(f"không tìm thấy đúng một file GGUF {quant}: {[p.name for p in tmp.rglob('*.gguf')]}")
    dest = run_dir / "gguf"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(files[0], dest / files[0].name)
    shutil.rmtree(tmp, ignore_errors=True)
    return dest / files[0].name


def history(trainer) -> dict:
    """Loss train và val theo step từ log của trainer."""
    log = trainer.state.log_history
    return {"train": [{"step": x["step"], "loss": round(x["loss"], 4)} for x in log if "loss" in x],
            "val": [{"step": x["step"], "loss": round(x["eval_loss"], 4)} for x in log if "eval_loss" in x]}


def train_run(run_id: str, run: dict, cfg: dict, limit: int | None, force: bool) -> None:
    """Train một bản; xong thì ghi metrics.json (cờ done) làm dấu đã xong để lần chạy lại bỏ qua."""
    # Unsloth phải nạp trước transformers, trl để vá các hàm của chúng.
    from unsloth import FastLanguageModel
    from unsloth.chat_templates import train_on_responses_only
    import torch
    from datasets import Dataset
    from transformers import EarlyStoppingCallback
    from trl import SFTConfig, SFTTrainer

    ft = cfg["finetune"]
    run_dir = ROOT / ft["out_dir"] / (f"{run_id}-thu" if limit else run_id)
    metrics_path = run_dir / "metrics.json"
    if force and run_dir.exists():
        shutil.rmtree(run_dir)
    old = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}
    # Đã xong mà mất file GGUF (Drive đầy thì file lớn không lên được, 2026-12-23): đi tiếp nhánh "đã train", chỉ xuất lại.
    if old.get("done") and (limit or any((run_dir / "gguf").glob("*.gguf"))):
        print(f"{run_id}: đã xong, bỏ qua")
        return

    sft_dir = ROOT / cfg["paths"]["sft_dir"]
    train_rows = load_rows(sft_dir / "train.jsonl", run["tasks"])
    val_rows = load_rows(sft_dir / "val.jsonl", run["tasks"])
    contexts = pick_contexts(val_rows, ft["sample_turns"])
    per_step = ft["batch_size"] * ft["grad_accum"]
    full_steps = -(-len(train_rows) // per_step) * ft["epochs"]
    if limit:
        longest = max(train_rows, key=lambda r: r["meta"]["n_tokens"])
        train_rows = [longest] + [r for r in train_rows if r is not longest][: limit - 1]
        val_rows, contexts = val_rows[:2], contexts[:1]
    print(f"{run_id}: {len(train_rows)} mẫu train, {len(val_rows)} mẫu val, model {run['model']}")

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=run["model"], max_seq_length=ft["max_seq_length"], load_in_4bit=ft["load_in_4bit"],
        load_in_16bit=not ft["load_in_4bit"], full_finetuning=False)
    # Qwen3.5 là model đọc hình: from_pretrained có thể trả về processor, phần chữ nằm ở .tokenizer.
    # Dữ liệu chỉ có chữ nên trainer nhận tokenizer chữ, tránh nhánh xử lý ảnh của TRL.
    tok = getattr(tokenizer, "tokenizer", tokenizer)
    # Bản base có eos là <|endoftext|>; mỗi lượt khách kết thúc bằng <|im_end|> nên đặt eos chung cho cả hai bản,
    # để TRL không nối thêm token lạ và GGUF dừng đúng chỗ.
    tok.eos_token = END
    model.generation_config.eos_token_id = tok.convert_tokens_to_ids(END)
    lora = ft["lora"]
    model = FastLanguageModel.get_peft_model(
        model, r=lora["r"], lora_alpha=lora["alpha"], lora_dropout=lora["dropout"], bias="none",
        target_modules=lora["target_modules"], use_gradient_checkpointing="unsloth", random_state=ft["seed"],
        max_seq_length=ft["max_seq_length"])
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)

    if old.get("trained"):
        # Lần trước đã train xong nhưng hỏng ở bước xuất GGUF: không train lại (chạy tiếp từ checkpoint cuối sẽ vượt
        # qua chỗ dừng sớm), chỉ xuất lại từ LoRA tốt nhất.
        print(f"{run_id}: đã train xong ở lần trước, chỉ xuất lại GGUF")
        metrics = old
    else:
        bf16 = torch.cuda.is_bf16_supported()
        # Chạy thử: đo val và lưu checkpoint một lần ở step cuối, đủ để thử đường đi checkpoint → sinh thử.
        every = ft["pilot_steps"] if limit else ft["eval_steps"]
        args = SFTConfig(
            output_dir=str(run_dir / "checkpoints"), dataset_text_field="text", max_length=ft["max_seq_length"],
            packing=False, per_device_train_batch_size=ft["batch_size"], per_device_eval_batch_size=1,
            gradient_accumulation_steps=ft["grad_accum"], num_train_epochs=ft["epochs"],
            max_steps=ft["pilot_steps"] if limit else -1, learning_rate=ft["lr"], lr_scheduler_type=ft["scheduler"],
            # Số step khởi động tính sẵn: bản transformers mới bỏ dần warmup_ratio.
            warmup_steps=max(1, round(ft["warmup_ratio"] * (ft["pilot_steps"] if limit else full_steps))),
            optim="adamw_8bit", weight_decay=0.001, fp16=not bf16, bf16=bf16,
            logging_steps=1, eval_strategy="steps", eval_steps=every, save_strategy="steps",
            save_steps=every, load_best_model_at_end=True, metric_for_best_model="eval_loss",
            greater_is_better=False, seed=ft["seed"], report_to="none", dataset_num_proc=1)
        trainer = SFTTrainer(
            model=model, tokenizer=tok, args=args,
            train_dataset=Dataset.from_list([{"text": r["text"]} for r in train_rows]),
            eval_dataset=Dataset.from_list([{"text": r["text"]} for r in val_rows]),
            callbacks=[EarlyStoppingCallback(early_stopping_patience=ft["early_stop_patience"])])
        # Loss chỉ trên phần khách (assistant): phần ẩn + tin khách. System, câu nhân viên bị che.
        trainer = train_on_responses_only(trainer, instruction_part=USER, response_part=ASSISTANT)

        n_keep, text = trained_text(trainer, tok, 0)
        print(f"mẫu 0: {n_keep} token có tính loss; đoạn đầu: {text[:400]!r}")

        resume = any((run_dir / "checkpoints").glob("checkpoint-*"))
        torch.cuda.reset_peak_memory_stats()
        t0 = time.time()
        trainer.train(resume_from_checkpoint=resume or None)
        seconds = round(time.time() - t0)
        peak = round(torch.cuda.max_memory_reserved() / 1024**3, 2)
        best = trainer.state.best_model_checkpoint
        trainer.save_model(str(run_dir / "adapter"))
        hist = history(trainer)
        steps = trainer.state.global_step
        print(f"xong {steps} step trong {seconds} giây ({seconds / max(steps, 1):.1f} giây/step), VRAM đỉnh {peak} GB,"
              f" checkpoint tốt nhất {best}")

        metrics = {
            "run_id": run_id, "model": run["model"], "tasks": run["tasks"], "pilot": bool(limit),
            "n_train": {t: sum(r["meta"]["task"] == t for r in train_rows) for t in run["tasks"]},
            "n_val": len(val_rows), "trainable_params": trainable, "gpu": torch.cuda.get_device_name(0),
            "dtype": "bf16" if bf16 else "fp16", "load_in_4bit": ft["load_in_4bit"],
            "sessions": old.get("sessions", []) + [{"seconds": seconds, "steps_to": steps, "peak_vram_gb": peak}],
            "steps": steps, "steps_per_epoch": -(-len(train_rows) // per_step),
            "best_checkpoint": best and Path(best).name, "loss": hist, "trained_tokens_sample0": n_keep}
        if limit:
            metrics["estimate_full_minutes"] = round(seconds / max(steps, 1) * full_steps / 60)
            print(f"ước lượng thô train đủ {full_steps} step: khoảng {metrics['estimate_full_minutes']} phút"
                  " (step đầu chậm vì dịch kernel nên số này thường cao hơn thật)")

        # Sinh thử ở từng checkpoint chỉ để xem văn phong; lỗi ở đây không được làm mất cả lần train.
        try:
            metrics["samples_checkpoints"] = len(rows := checkpoint_samples(model, tok, run_dir / "checkpoints",
                                                                             contexts, cfg))
            (run_dir / "samples.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                                  encoding="utf-8")
        except Exception as e:
            metrics["samples_error"] = repr(e)
            print(f"sinh thử lỗi: {e!r}")
        metrics["trained"] = True
        metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")

    if not limit:
        from peft import set_peft_model_state_dict
        from safetensors.torch import load_file

        # Nạp lại LoRA tốt nhất (bước sinh thử đã thay LoRA từng checkpoint vào model).
        set_peft_model_state_dict(model, load_file(run_dir / "adapter" / "adapter_model.safetensors"))
        t1 = time.time()
        metrics["gguf"] = export_gguf(model, tokenizer, run_dir, ft["gguf_quant"]).name
        metrics["gguf_seconds"] = round(time.time() - t1)
        metrics["adapter_mb"] = round((run_dir / "adapter" / "adapter_model.safetensors").stat().st_size / 1e6, 1)
        # Bỏ trạng thái optimizer ở checkpoint cũ cho nhẹ Drive; adapter từng checkpoint vẫn giữ để so sau.
        for p in (run_dir / "checkpoints").glob("checkpoint-*/optimizer.pt"):
            p.unlink()
    metrics["done"] = True
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "loss"}, ensure_ascii=False))


def main() -> None:
    """Train lần lượt các bản trong finetune.runs; --limit chỉ chạy thử bản đầu tiên."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg = load_config()
    runs = list(cfg["finetune"]["runs"].items())
    for run_id, run in runs[:1] if args.limit else runs:
        train_run(run_id, run, cfg, args.limit, args.force)


if __name__ == "__main__":
    main()
