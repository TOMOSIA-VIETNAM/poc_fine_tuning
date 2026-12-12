"""Đọc configs/poc.yaml và trả đường dẫn tuyệt đối theo thư mục gốc dự án."""
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


@lru_cache
def load_config() -> dict:
    """Đọc configs/poc.yaml (cache — chỉ đọc một lần mỗi tiến trình)."""
    with open(ROOT / "configs" / "poc.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def path(key: str) -> Path:
    """Đường dẫn tuyệt đối của `paths.<key>` trong config.
    Lưu ý: tự tạo thư mục nếu chưa có."""
    p =ROOT / load_config()["paths"][key]
    p.mkdir(parents=True, exist_ok=True)
    return p
