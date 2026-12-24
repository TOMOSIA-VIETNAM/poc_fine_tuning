"""Bước 6, phần đo: chạy các bản fine-tune (GGUF Q4_K_M) trên bộ đo qua Ollama, cùng khung, bộ đo, tham số sinh như
mốc A–C ở bước 4. Chấm điểm là script riêng, chạy trên máy sau khi tải kết quả về.

- System prompt đúng như lúc train (finetune.eval_variant: không tin mẫu, không dòng nhắc vai), có bộ kiểm tra sinh lại
  như màn hình chat. Không viết nhận xét cuối phiên: model chưa học việc này.
- Cả hội thoại: 68 phiên bộ đo; gán nhãn riêng: 136 câu nhân viên không nằm trong phiên (như bước 4).

Input:  <finetune.out_dir>/<run_id>/gguf/*.gguf (s06_train), <eval_dir>/sessions.jsonl, labels.jsonl; Ollama đang chạy.
Output: <finetune.out_dir>/<run_id>/eval/{FT/<session_id>.jsonl, labels.jsonl, run_info.json}.
Chạy:   python -m poc.steps.s06_eval_run [--force] [--limit N]
        --limit N: N phiên và N câu gán nhãn mỗi bản, để kiểm nhanh Ollama nạp được GGUF.
Bản chưa có GGUF thì bỏ qua; chạy lại thì làm tiếp phần còn thiếu.
"""
import argparse
import json
import subprocess
import time

from poc.common.config import ROOT, load_config
from poc.sim.engine import load_prompts
from poc.steps.s04_baseline_run import environment, run_labels, run_variant, variant_cfg

VARIANT = "FT"


def ollama_create(name: str, gguf) -> None:
    """Đưa file GGUF vào Ollama dưới tên name.
    Lưu ý: khung chạy dựng sẵn chuỗi prompt (chế độ raw) nên Modelfile không cần template."""
    # Đường dẫn tuyệt đối: Ollama hiểu FROM tương đối là tính từ thư mục chứa Modelfile, không phải thư mục đang chạy.
    modelfile = gguf.parent / "Modelfile"
    modelfile.write_text(f"FROM {gguf.resolve()}\n", encoding="utf-8")
    subprocess.run(["ollama", "create", name, "-f", str(modelfile)], check=True)


def main() -> None:
    """Với mỗi bản đã có GGUF: nạp vào Ollama, gán nhãn riêng rồi chạy 68 phiên bộ đo; ghi run_info.json."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    ft = cfg["finetune"]
    eval_dir = ROOT / cfg["paths"]["eval_dir"]
    skels = [json.loads(x) for x in (eval_dir / "sessions.jsonl").read_text(encoding="utf-8").splitlines()]
    labels = [json.loads(x) for x in (eval_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    # Câu mẫu đã nằm trong phiên, nhãn model gán lấy từ log phiên; chỉ câu còn lại cần gán riêng (như bước 4).
    items = [(i, it) for i, it in enumerate(labels) if it["source"] != "template"]
    workers = cfg["baseline"]["workers"]

    for run_id in ft["runs"]:
        run_dir = ROOT / ft["out_dir"] / run_id
        ggufs = sorted((run_dir / "gguf").glob("*.gguf"))
        if not ggufs:
            print(f"{run_id}: chưa có GGUF, bỏ qua")
            continue
        name = f"khach-{run_id}"
        ollama_create(name, ggufs[0])
        rcfg = {**cfg, "sim": {**cfg["sim"], "model": name},
                "baseline": {**cfg["baseline"], "variants": {VARIANT: ft["eval_variant"]}}}
        out = run_dir / "eval"
        out.mkdir(parents=True, exist_ok=True)
        info = {**environment(rcfg), "gguf": ggufs[0].name, "workers": workers, "seconds": {}, "failed": {}}
        print(info)

        t0 = time.time()
        info["failed"]["labels"] = run_labels(items[: args.limit], variant_cfg(rcfg, VARIANT, out), sp,
                                              out / "labels.jsonl", workers, args.force)
        info["seconds"]["labels"] = round(time.time() - t0)
        t0 = time.time()
        info["failed"][VARIANT] = run_variant(VARIANT, skels[: args.limit], rcfg, sp, out, workers, args.force)
        info["seconds"][VARIANT] = round(time.time() - t0)
        info["done"] = {"labels": len((out / "labels.jsonl").read_text(encoding="utf-8").splitlines()),
                        VARIANT: len(list((out / VARIANT).glob("*.jsonl")))}
        (out / "run_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        failed = sum(len(v) for v in info["failed"].values())
        print(f"{run_id}: " + ("XONG" if not failed else f"CÒN {failed} PHẦN LỖI: chạy lại ô này để làm tiếp"))
        # Dỡ model khỏi GPU trước khi nạp bản sau.
        subprocess.run(["ollama", "stop", name], check=False)


if __name__ == "__main__":
    main()
