"""Đọc/ghi JSON, JSONL dùng chung cho các bước."""
import json
from pathlib import Path
from typing import Iterable

from poc.common.config import path


def write_json(obj, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def write_jsonl(rows: Iterable[dict], p: Path) -> int:
    p.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            n += 1
    return n


def read_jsonl(p: Path) -> list[dict]:
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_step_metrics(step: int, metrics: dict) -> Path:
    """Số liệu của mỗi bước nằm ở reports/data/step-XX.json — báo cáo chỉ được lấy số từ đây."""
    p = path("report_data") / f"step-{step:02d}.json"
    write_json(metrics, p)
    return p
