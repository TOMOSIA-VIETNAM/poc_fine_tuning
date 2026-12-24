"""Đọc configs/poc.yaml. Đường dẫn trong config tính từ gốc dự án."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def load_config(path: Path | None = None) -> dict:
    """Đọc file config YAML, mặc định configs/poc.yaml."""
    with open(path or ROOT / "configs" / "poc.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
