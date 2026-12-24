"""Bước 6 vòng 4, phần 1: dựng khung phiên train mới, ít câu nhân viên không tiến triển, nhiều phiên bình thường.

Dùng lại cách dựng khung của bước 5 (s05_train_skeleton.build_persona) với tham số train_v4 đè lên train:
bỏ phiên hỏi bot, phiên lạc đề liên tiếp; nhân viên tốt khoảng một nửa; giới hạn bắt chờ, hỏi lại, xin lỗi văn mẫu,
lạc đề mỗi phiên. Agent viết lại cả câu nhân viên lẫn tin khách theo configs/prompts/train_writer.md (phần vòng 4).

Giữ nguyên lô thử train_v4.pilot_batch (20 phiên người dùng đã đọc). Dựng thêm khung bộ đo giống người vòng 4
(human_eval_v4): seed riêng, không trùng dấu khung với bộ đo cũ và train vòng 4, ghi ngoài train_dir.

Input:  configs/poc.yaml (scenario, eval, train, train_v4, human_eval_v4), <eval_dir>/sessions.jsonl (để tránh trùng).
Output: <train_dir>/skeletons/<persona>-v4-NN.json; <human_eval_v4.dir>/skeletons/<persona>-heval-01.json;
        in tỉ lệ câu không tiến triển, phiên sạch, nhãn.
Chạy:   uv run python -m poc.steps.s06_v4_skeleton [--force] [--limit N]   (--limit: số phiên mỗi tính cách, chạy thử)
"""
import argparse
import json
import random
from collections import Counter

from poc.common.config import ROOT, load_config
from poc.steps.s05_pilot_skeleton import NON_PROGRESS
from poc.steps.s05_train_skeleton import build_persona, signature

# Nhãn sai chính sách hoặc xử lý kém: phiên không có nhãn nào trong đây là "bình thường từ đầu tới cuối".
POOR_HANDLING = set(NON_PROGRESS) | {"misinform", "blame", "over_promise", "policy_refusal"}


def main() -> None:
    """Dựng khung vòng 4 cho từng tính cách, chia lô, in phân bố."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg = load_config()
    tr = {**cfg["train"], **cfg["train_v4"]}
    out_dir = ROOT / cfg["paths"]["train_dir"] / "skeletons"
    pilot = f"-v4-{tr['pilot_batch']}"
    olds = [f for f in out_dir.glob("*-v4-*.json") if pilot not in f.name]
    if olds and not args.force:
        print(f"bỏ qua: {out_dir} đã có khung vòng 4 (dùng --force để dựng lại)")
        return
    for old in olds:
        old.unlink()
    eval_rows = map(json.loads, (ROOT / cfg["paths"]["eval_dir"] / "sessions.jsonl").read_text(encoding="utf-8").splitlines())
    eval_sigs = {signature(s["card"]["persona"], s["card"], s) for s in eval_rows}
    rng = random.Random(tr["seed"])
    n = args.limit or tr["per_persona"]
    all_items = []
    for persona in cfg["scenario"]["personas"]:
        items = build_persona(persona, n, {**cfg, "train": tr}, rng, eval_sigs)
        for b in range(0, len(items), tr["batch_size"]):
            path = out_dir / f"{persona}-v4-{b // tr['batch_size'] + 1:02d}.json"
            path.write_text(json.dumps(items[b:b + tr["batch_size"]], ensure_ascii=False, indent=1), encoding="utf-8")
        all_items += items
        print(f"{persona}: {len(items)} khung, kết thúc {dict(Counter(s['end'] for s in items))}, "
              f"nhân viên {dict(Counter(s['card']['staff_profile'] for s in items))}")
    seqs = [[t["label"] for t in s["turns"] if t["role"] == "staff"] for s in all_items]
    labels = Counter(x for q in seqs for x in q)
    total = sum(labels.values())
    non = sum(labels[x] for x in NON_PROGRESS)
    print(f"{len(all_items)} phiên, {total} câu nhân viên; không tiến triển {non} ({non / total:.1%}); "
          f"phiên không có câu không tiến triển {sum(not set(q) & set(NON_PROGRESS) for q in seqs)}; "
          f"phiên không có câu xử lý kém {sum(not set(q) & POOR_HANDLING for q in seqs)}")
    print("nhãn:", dict(labels.most_common()))

    # Bộ đo giống người: dấu khung không trùng bộ đo cũ, train vòng 4 (kể cả lô thử).
    he = cfg["human_eval_v4"]
    he_dir = ROOT / he["dir"] / "skeletons"
    he_dir.mkdir(parents=True, exist_ok=True)
    train_sigs = {signature(s["card"]["persona"], s["card"], s) for f in out_dir.glob("*-v4-*.json")
                  for s in json.loads(f.read_text(encoding="utf-8"))}
    tr_he = {**tr, "seed": he["seed"], "id_prefix": he["id_prefix"]}
    rng_he = random.Random(he["seed"])
    for persona in cfg["scenario"]["personas"]:
        items = build_persona(persona, args.limit or he["per_persona"], {**cfg, "train": tr_he}, rng_he, eval_sigs | train_sigs)
        (he_dir / f"{persona}-heval-01.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"bộ đo giống người, {persona}: {len(items)} khung, nhân viên {dict(Counter(s['card']['staff_profile'] for s in items))}")


if __name__ == "__main__":
    main()
