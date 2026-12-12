"""Nạp model, sinh câu trả lời theo batch và fine-tune LoRA. Cần torch/transformers/peft: chỉ dùng trên GPU (Colab) hoặc trong demo."""
import json
import math
import random
import time
from functools import partial

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup

from poc.common.config import load_config

SEED = load_config()["seed"]


def load(name: str, device: str, half: bool = True):
    """Nạp model và tokenizer.
    Lưu ý: Qwen3-0.6B mặc định bật chế độ suy nghĩ, không tắt thì hết token cho phần <think>."""
    tok = AutoTokenizer.from_pretrained(name, padding_side="left")
    tok.apply_chat_template = partial(tok.apply_chat_template, enable_thinking=False)
    model = AutoModelForCausalLM.from_pretrained(name, torch_dtype=torch.float16 if half and device == "cuda" else torch.float32).to(device)
    return model.eval(), tok


def done_ids(p) -> set[str]:
    """Các id đã có trong file kết quả (để chạy tiếp khi bị ngắt)."""
    # Colab có thể ngắt phiên giữa chừng → ghi nối từng batch, chạy lại thì bỏ qua câu đã có.
    return {json.loads(l)["id"] for l in open(p, encoding="utf-8")} if p.exists() else set()


def generate(model, tok, rows: list[dict], out_path, device, system: str, batch_size: int, max_new_tokens: int) -> None:
    """Sinh câu trả lời (greedy) theo batch và ghi nối vào file kết quả.
    Lưu ý: chỉ sinh các câu chưa có trong file."""
    todo = [r for r in rows if r["meta"]["id"] not in done_ids(out_path)]
    prompts = [tok.apply_chat_template(r["messages"], add_generation_prompt=True, tokenize=False) for r in todo]
    # Xếp theo độ dài để mỗi batch ít phải đệm (padding) → nhanh hơn rõ rệt.
    order = sorted(range(len(todo)), key=lambda i: len(prompts[i]))
    eos = model.generation_config.eos_token_id
    eos = set(eos if isinstance(eos, list) else [eos])
    for b in range(0, len(order), batch_size):
        idx = order[b:b + batch_size]
        enc = tok([prompts[i] for i in idx], return_tensors="pt", padding=True).to(device)
        t0 = time.time()
        with torch.no_grad():
            out = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False,
                                 temperature=None, top_p=None, top_k=None, pad_token_id=tok.pad_token_id)
        dt = (time.time() - t0) / len(idx)
        new = out[:, enc["input_ids"].shape[1]:]
        with open(out_path, "a", encoding="utf-8") as f:
            for i, seq in zip(idx, new):
                ids = seq[seq != tok.pad_token_id].tolist()
                finish = "length" if len(ids) >= max_new_tokens and ids[-1] not in eos else "stop"
                f.write(json.dumps({"id": todo[i]["meta"]["id"], "system": system,
                                    "answer": tok.decode(ids, skip_special_tokens=True).strip(),
                                    "tokens_out": len(ids), "finish": finish, "latency_s": round(dt, 2)}, ensure_ascii=False) + "\n")
        print(f"  {out_path.name}: {min(b + batch_size, len(order))}/{len(order)}", flush=True)


def loss_of(model, batch: list[tuple[list[int], list[int]]], device: str) -> torch.Tensor:
    """Loss trung bình trên token của câu mẫu.
    Lưu ý: chỉ chiếu lên từ vựng ở các vị trí cần tính, chiếu cả chuỗi (152 nghìn từ) thì tốn vài GB bộ nhớ."""
    n = max(len(p) + len(a) for p, a in batch)
    ids = torch.zeros(len(batch), n, dtype=torch.long)
    mask, labels = torch.zeros_like(ids), torch.full_like(ids, -100)
    for k, (p, a) in enumerate(batch):
        m = len(p) + len(a)
        ids[k, :m], mask[k, :m], labels[k, len(p):m] = torch.tensor(p + a), 1, torch.tensor(a)
    base = model.get_base_model()
    target = labels[:, 1:].to(device)
    hidden = base.model(input_ids=ids.to(device), attention_mask=mask.to(device), use_cache=False).last_hidden_state[:, :-1]
    return torch.nn.functional.cross_entropy(base.lm_head(hidden[target != -100]).float(), target[target != -100])


def train(rows: list[dict], make, cfg: dict, adapter, log, device: str) -> None:
    """Fine-tune LoRA theo cfg, giữ adapter của epoch có val loss thấp nhất; make(tok, rows) trả về các cặp (token prompt, token câu mẫu)."""
    torch.manual_seed(SEED)
    model, tok = load(cfg["model"], device, half=False)   # trọng số float32 + autocast: train fp16 thuần dễ ra NaN
    rng = random.Random(SEED)
    # Các bản của cùng một câu (cùng group) phải nằm chung một phía, không thì val loss thấp giả.
    groups = sorted({r.get("group", r["id"]) for r in rows})
    held = set(rng.sample(groups, max(1, int(len(groups) * cfg["val_ratio"]))))
    val, data = (make(tok, [r for r in rows if (r.get("group", r["id"]) in held) == side]) for side in (True, False))
    if cfg.get("checkpointing"):   # tính lại các lớp khi lan truyền ngược thay vì giữ trong bộ nhớ: chậm hơn nhưng câu 6.000 token mới vừa T4
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(task_type="CAUSAL_LM", **cfg["lora"]))
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=cfg["lr"])
    step_size = cfg["batch_size"] * cfg["grad_accum"]
    total = math.ceil(len(data) / step_size) * cfg["epochs"]
    sched = get_cosine_schedule_with_warmup(opt, int(total * cfg["warmup_ratio"]), total)
    amp, scaler = partial(torch.autocast, device, dtype=torch.float16, enabled=device == "cuda"), getattr(torch.amp, "GradScaler", torch.cuda.amp.GradScaler)(enabled=device == "cuda")
    history, best, t0 = [], float("inf"), time.time()
    for epoch in range(cfg["epochs"]):
        model.train()
        rng.shuffle(data)
        losses = []
        for b in range(0, len(data), step_size):
            group = data[b:b + step_size]
            for c in range(0, len(group), cfg["batch_size"]):
                part = group[c:c + cfg["batch_size"]]
                with amp():
                    loss = loss_of(model, part, device)
                scaler.scale(loss * len(part) / len(group)).backward()
                losses.append(loss.item())
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(opt)
            scaler.update()
            sched.step()
            opt.zero_grad()
            step = epoch * math.ceil(len(data) / step_size) + b // step_size + 1
            if step % 20 == 0:
                print(f"  bước {step}/{total}, loss {sum(losses[-step_size * 20:]) / len(losses[-step_size * 20:]):.3f}, {(time.time() - t0) / 60:.0f} phút", flush=True)
        model.eval()
        with torch.no_grad(), amp():
            val_loss = sum(loss_of(model, val[c:c + cfg["batch_size"]], device).item() * len(val[c:c + cfg["batch_size"]]) for c in range(0, len(val), cfg["batch_size"])) / len(val)
        history.append({"epoch": epoch + 1, "train_loss": round(sum(losses) / len(losses), 4), "val_loss": round(val_loss, 4)})
        print(history[-1], flush=True)
        if val_loss < best:
            best = val_loss
            model.save_pretrained(adapter)
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps({"n_train": len(data), "n_val": len(val), "steps": total, "minutes": round((time.time() - t0) / 60, 1), "history": history}, indent=1))
