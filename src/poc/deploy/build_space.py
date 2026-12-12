"""Gom các file cần cho Hugging Face Docker Space vào outputs/space/, giữ đúng bố cục thư mục của repo để config tìm thấy đường dẫn.

Input : deploy/space/ (Dockerfile, start.sh, requirements.txt, README.md), src/poc/, configs/poc.yaml, data/processed/laws.db,
        outputs/ollama/luat-poc.gguf + Modelfile (tạo bằng poc.deploy.export_ollama)
Output: outputs/space/  — thư mục đẩy thẳng lên một Space riêng tư (xem câu lệnh in ra ở cuối)
Chạy  : uv run python -m poc.deploy.build_space
Không đẩy gì lên mạng: việc tạo Space và upload do người dùng tự làm bằng token của mình.
"""
import shutil

from poc.common.config import ROOT, path

OUT = path("outputs") / "space"


def main() -> None:
    """Xoá bản cũ rồi chép lại toàn bộ, in kích thước và câu lệnh upload."""
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "deploy" / "space", OUT)
    shutil.copytree(ROOT / "src" / "poc", OUT / "src" / "poc", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (OUT / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "poc.yaml", OUT / "configs" / "poc.yaml")
    (OUT / "data" / "processed").mkdir(parents=True)
    shutil.copy(path("processed") / "laws.db", OUT / "data" / "processed" / "laws.db")
    # Model GGUF (~600 MB) nằm luôn trong repo của Space thay vì một model repo riêng: Space đã riêng tư, bớt một nơi phải cấp token.
    (OUT / "outputs" / "ollama").mkdir(parents=True)
    for name in ("luat-poc.gguf", "Modelfile"):
        shutil.copy(path("outputs") / "ollama" / name, OUT / "outputs" / "ollama" / name)
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1e6
    print(f"Đã gom {OUT} ({size:.0f} MB). Đẩy lên Space riêng tư:")
    print("  hf repos create <owner>/<space> --repo-type space --sdk docker --private")
    print(f"  hf upload <owner>/<space> {OUT} . --repo-type space")


if __name__ == "__main__":
    main()
