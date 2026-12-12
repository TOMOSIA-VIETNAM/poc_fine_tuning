"""Bước 0 — kiểm tra môi trường.

Kiểm tra phiên bản Python/thư viện, phần cứng, truy cập Hugging Face tới dataset train và model gốc.
Output: reports/data/step-00.json

Chạy: uv run python -m poc.steps.s00_check_env
"""
import importlib.metadata as md
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from fnmatch import fnmatch

from huggingface_hub import HfApi

from poc.common.config import ROOT, load_config
from poc.common.io import write_step_metrics

PACKAGES = ["pandas", "pyarrow", "datasets", "huggingface-hub", "pyyaml", "rapidfuzz",
            "matplotlib", "requests", "tqdm"]


def hardware() -> dict:
    """Thông tin máy: CPU, RAM, ổ đĩa trống, có GPU train local được không."""
    def sysctl(key):
        """Đọc một khoá sysctl của macOS (rỗng nếu không có)."""
        return subprocess.run(["sysctl", "-n", key], capture_output=True, text=True).stdout.strip()

    mem = sysctl("hw.memsize")
    return {
        "machine": platform.machine(),
        "cpu": sysctl("machdep.cpu.brand_string"),
        "ram_gb": round(int(mem) / 2**30, 1) if mem.isdigit() else None,
        # Không có CUDA trên Mac; MPS chỉ có ở Apple Silicon → máy Intel phải train trên Colab/Kaggle.
        "gpu_for_training": platform.machine() == "arm64",
        "disk_free_gb": round(shutil.disk_usage(ROOT).free / 2**30, 1),
    }


def check_dataset(repo: str, pattern: str) -> dict:
    """Kiểm tra truy cập dataset trên HF và dung lượng các file khớp `pattern`."""
    try:
        info = HfApi().dataset_info(repo, files_metadata=True)
    except Exception as e:  # lỗi mạng/HF không nên chặn cả bước kiểm tra
        return {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    # Chỉ tính các file POC thực sự tải — repo còn embeddings/HTML thô nặng hàng GB.
    files = [s for s in info.siblings if fnmatch(s.rfilename, pattern)]
    return {"ok": True, "last_modified": str(info.last_modified), "pattern": pattern,
            "files": len(files), "total_mb": round(sum(s.size or 0 for s in files) / 1e6, 1)}


def check_model(repo: str) -> dict:
    """Kiểm tra model gốc trên HF: có gated không, license gì."""
    try:
        info = HfApi().model_info(repo)
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    card = info.card_data or {}
    return {"ok": True, "gated": info.gated, "license": card.get("license")}


def main() -> None:
    """Chạy mọi kiểm tra, ghi reports/data/step-00.json và in tóm tắt."""
    cfg = load_config()
    metrics = {
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "packages": {p: md.version(p) for p in PACKAGES},
        "hardware": hardware(),
        "dataset": {cfg["hdpl"]["repo_id"]: check_dataset(cfg["hdpl"]["repo_id"], cfg["hdpl"]["files_pattern"])},
        "base_model": {cfg["answer"]["train"]["model"]: check_model(cfg["answer"]["train"]["model"])},
    }
    p = write_step_metrics(0, metrics)

    hw = metrics["hardware"]
    print(f"Python {metrics['python']} | {hw['cpu']} | RAM {hw['ram_gb']} GB | disk trống {hw['disk_free_gb']} GB")
    print("GPU để train local:", "có" if hw["gpu_for_training"] else "không → dùng Colab/Kaggle")
    for repo, r in metrics["dataset"].items():
        print(f"Dataset {repo}: " + (f"OK, {r['files']} file, {r['total_mb']} MB" if r["ok"] else r["error"]))
    for repo, r in metrics["base_model"].items():
        print(f"Model {repo}: " + (f"OK, license={r['license']}, gated={r['gated']}" if r["ok"] else r["error"]))
    print("→", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
