"""Bước 6 vòng 2, phần 1: dựng khung phiên train bổ sung, dồn các nhãn vòng 1 gán kém.

Dùng lại cách dựng khung của bước 5 (s05_train_skeleton.build_persona) với tham số train_v2 đè lên train:
nhiều hứa sai hơn (nhất là nhóm B, C), thêm từ chối cụt, đổ lỗi, xin lỗi đúng chuyện. Agent viết theo
configs/prompts/train_writer.md (phần vòng 2), không viết nhận xét cuối phiên.

Input:  configs/poc.yaml (scenario, eval, train, train_v2), <eval_dir>/sessions.jsonl (để tránh trùng).
Output: <train_dir>/skeletons/<persona>-v2-NN.json; in số nhãn câu nhân viên so với dữ liệu vòng 1.
Chạy:   uv run python -m poc.steps.s06_v2_skeleton [--force] [--limit N]   (--limit: số phiên mỗi tính cách)
"""
import argparse
import json
import random
from collections import Counter

from poc.common.config import ROOT, load_config
from poc.steps.s05_train_skeleton import build_persona, signature


def main() -> None:
    """Dựng khung vòng 2 cho từng tính cách, chia lô, in phân bố nhãn."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg = load_config()
    tr = {**cfg["train"], **cfg["train_v2"]}
    out_dir = ROOT / cfg["paths"]["train_dir"] / "skeletons"
    if any(out_dir.glob("*-v2-*.json")) and not args.force:
        print(f"bỏ qua: {out_dir} đã có khung vòng 2 (dùng --force để dựng lại)")
        return
    for old in out_dir.glob("*-v2-*.json"):
        old.unlink()
    eval_rows = map(json.loads, (ROOT / cfg["paths"]["eval_dir"] / "sessions.jsonl").read_text(encoding="utf-8").splitlines())
    eval_sigs = {signature(s["card"]["persona"], s["card"], s) for s in eval_rows}
    rng = random.Random(tr["seed"])
    n = args.limit or tr["per_persona"]
    labels: Counter = Counter()
    for persona in cfg["scenario"]["personas"]:
        items = build_persona(persona, n, {**cfg, "train": tr}, rng, eval_sigs)
        for b in range(0, len(items), tr["batch_size"]):
            path = out_dir / f"{persona}-v2-{b // tr['batch_size'] + 1:02d}.json"
            path.write_text(json.dumps(items[b:b + tr["batch_size"]], ensure_ascii=False, indent=1), encoding="utf-8")
        labels.update(t["label"] for s in items for t in s["turns"] if t["role"] == "staff")
        turns = [sum(t["role"] == "customer" for t in s["turns"]) for s in items]
        print(f"{persona}: {len(items)} khung, {sum(turns)} lượt khách, kết thúc {dict(Counter(s['end'] for s in items))}, "
              f"nhóm {dict(Counter(s['card']['product']['group'] for s in items))}")
    print("nhãn câu nhân viên vòng 2:", dict(labels.most_common()))


if __name__ == "__main__":
    main()
