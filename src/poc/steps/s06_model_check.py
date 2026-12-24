"""Bước 6 vòng 4: kiểm bản model trên ollama.com (sim.app_model) đúng là bản đã đo (sim.model_check.run_id).

File GGUF lúc đo đã mất, bản trên ollama.com xuất lại từ cùng LoRA, nên không so mã băm được; so hành vi thay thế:
- Gán nhãn lại 136 câu gán nhãn riêng (nhiệt độ 0) với cùng prompt, so từng nhãn với lần đo.
  Mốc: hai model khác nhau ở vòng 2–4 chỉ trùng 106–114/136 nhãn; cùng model phải trùng gần hết.
- Chạy lại vài phiên bộ đo cùng seed, so nhãn và tin khách từng lượt. Tin khách lấy mẫu nên có thể lệch vì phần cứng,
  bản Ollama, số luồng chạy song song; số này chỉ để tham khảo.

Input:  Ollama đang chạy, đã kéo sim.app_model; <eval_dir>/{sessions,labels}.jsonl;
        <finetune.out_dir>/<run_id>/eval/{labels.jsonl, FT/*.jsonl}.
Output: <model_check.out_dir>/{labels.jsonl, FT/*.jsonl, ket-qua.json}.
Chạy:   python -m poc.steps.s06_model_check [--force]   (Colab: notebooks/s06_demo_colab.ipynb)
"""
import argparse
import json

from poc.common.config import ROOT, load_config
from poc.sim.engine import load_prompts
from poc.steps.s04_baseline_run import environment, run_labels, run_variant, variant_cfg

VARIANT = "FT"


def read_jsonl(path) -> list:
    """Đọc file jsonl."""
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def main() -> None:
    """Gán nhãn lại, chạy lại vài phiên, so với lần đo của run_id, ghi ket-qua.json."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    mc = cfg["sim"]["model_check"]
    eval_dir = ROOT / cfg["paths"]["eval_dir"]
    old = ROOT / cfg["finetune"]["out_dir"] / mc["run_id"] / "eval"
    out = ROOT / mc["out_dir"]
    out.mkdir(parents=True, exist_ok=True)
    rcfg = {**cfg, "sim": {**cfg["sim"], "model": cfg["sim"]["app_model"]},
            "baseline": {**cfg["baseline"], "variants": {VARIANT: cfg["finetune"]["eval_variant"]}}}
    workers = cfg["baseline"]["workers"]

    labels = read_jsonl(eval_dir / "labels.jsonl")
    items = [(i, it) for i, it in enumerate(labels) if it["source"] != "template"]
    failed = run_labels(items, variant_cfg(rcfg, VARIANT, out), sp, out / "labels.jsonl", workers, args.force)
    skels = [s for s in read_jsonl(eval_dir / "sessions.jsonl") if s["session_id"] in mc["sessions"]]
    failed += run_variant(VARIANT, skels, rcfg, sp, out, workers, args.force)
    if failed:
        # Lỗi gọi Ollama (chưa kéo model, sai tên, server tắt): báo lý do thay vì so trên file rỗng.
        raise SystemExit(f"{len(failed)} phần lỗi, vd. {failed[0]}. Chạy lại ô này để làm tiếp phần còn thiếu.")

    before = {x["idx"]: x["label_pred"]["label"] for x in read_jsonl(old / "labels.jsonl")}
    now = {x["idx"]: x["label_pred"]["label"] for x in read_jsonl(out / "labels.jsonl")}
    turns = same_label = same_text = 0
    for s in mc["sessions"]:
        a = [r for r in read_jsonl(old / VARIANT / f"{s}.jsonl") if "customer" in r]
        b = [r for r in read_jsonl(out / VARIANT / f"{s}.jsonl") if "customer" in r]
        for x, y in zip(a, b):
            turns += 1
            # Lượt mở đầu không có câu nhân viên nên không có nhãn: không tính vào số nhãn trùng.
            same_label += bool(x.get("staff")) and x["label_pred"]["label"] == y["label_pred"]["label"]
            same_text += x["customer"]["text"] == y["customer"]["text"]
    res = {"model": cfg["sim"]["app_model"], "compared_to": mc["run_id"], **environment(rcfg),
           "labels_same": sum(now.get(i) == v for i, v in before.items()), "labels_of": len(before),
           "session_turns": turns, "session_staff_turns": sum(1 for s in mc["sessions"] for r in
                                                              read_jsonl(old / VARIANT / f"{s}.jsonl") if r.get("staff")),
           "session_labels_same": same_label, "session_texts_same": same_text,
           "reference_other_models_labels_same": "106–114/136"}
    (out / "ket-qua.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    ok = res["labels_same"] >= mc["labels_same_min"] * res["labels_of"]
    print("KẾT LUẬN:", "khớp bản đã đo" if ok else "KHÁC bản đã đo, gửi Claude kết quả này")


if __name__ == "__main__":
    main()
