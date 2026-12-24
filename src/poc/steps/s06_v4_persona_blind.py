"""Bước 6, vòng 4 (thêm 2026-12-23, người dùng chốt): kiểm tra mù tính cách trên dữ liệu train mới viết.

Một agent khác chỉ đọc tin khách (không thẻ, không câu nhân viên, không cách nói) rồi đoán tính cách.
Phiên đoán sai được viết lại. Mỗi phiếu trộn 4 lô cùng số (angry-v4-NN, anxious-v4-NN, sly-v4-NN, easygoing-v4-NN),
vì mỗi lô chỉ có một tính cách; phiếu xáo phiên, đổi mã phiên.

Input:  <train_dir>/written/<tính cách>-v4-NN.jsonl; <train_dir>/persona_blind/v4-NN.guess.json (agent đoán) nếu có.
Output: <train_dir>/persona_blind/v4-NN.json (phiếu) + v4-NN.key.json (đáp án, agent không đọc);
        <train_dir>/persona_blind/wrong.json (phiên đoán sai, cần viết lại); reports/data/step-06-v4-persona-blind.json.
Chạy:   uv run python -m poc.steps.s06_v4_persona_blind [--force]
"""
import argparse
import json
import random
from collections import Counter

from poc.common.config import ROOT, load_config

PERSONAS = ["angry", "anxious", "sly", "easygoing"]


def build_sheet(convs: list[dict], seed: str) -> tuple[list, dict]:
    """Phiếu chỉ có tin khách theo lượt, xáo thứ tự, mã P01…; trả cả đáp án mã → session_id."""
    convs = sorted(convs, key=lambda c: c["session_id"])
    random.Random(seed).shuffle(convs)
    sheet, key = [], {}
    for i, c in enumerate(convs, 1):
        pid = f"P{i:02d}"
        key[pid] = c["session_id"]
        sheet.append({"id": pid, "customer_turns": [t["messages"] for t in c["turns"] if t["role"] == "customer"]})
    return sheet, key


def main() -> None:
    """Dựng phiếu cho mỗi số lô đủ 4 tính cách; chấm phiếu đã có lời đoán."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    d = ROOT / cfg["paths"]["train_dir"]
    out = d / "persona_blind"
    out.mkdir(exist_ok=True)
    nums = sorted({f.stem.rsplit("-", 1)[1] for f in (d / "written").glob("*-v4-*.jsonl")})
    res, wrong = {}, []
    for nn in nums:
        files = [d / "written" / f"{p}-v4-{nn}.jsonl" for p in PERSONAS]
        if not all(f.exists() for f in files):
            print(f"v4-{nn}: chưa đủ 4 lô, bỏ qua")
            continue
        convs = {}
        for p, f in zip(PERSONAS, files):
            for c in map(json.loads, filter(str.strip, f.read_text(encoding="utf-8").splitlines())):
                convs[c["session_id"]] = {**c, "persona": p}
        sheet_path, key_path = out / f"v4-{nn}.json", out / f"v4-{nn}.key.json"
        if args.force or not sheet_path.exists():
            sheet, key = build_sheet(list(convs.values()), f"{cfg['train_v4']['seed']}-{nn}")
            sheet_path.write_text(json.dumps(sheet, ensure_ascii=False, indent=1), encoding="utf-8")
            key_path.write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"v4-{nn}: phiếu {len(sheet)} phiên -> {sheet_path}")
        guess_path = out / f"v4-{nn}.guess.json"
        if not guess_path.exists():
            continue
        key, guess = json.loads(key_path.read_text(encoding="utf-8")), json.loads(guess_path.read_text(encoding="utf-8"))
        pairs = [(convs[sid]["persona"], guess.get(pid, {}).get("persona")) for pid, sid in key.items()]
        res[f"v4-{nn}"] = {"n": len(pairs), "correct": sum(a == b for a, b in pairs),
                           "unsure": sum(bool(g.get("unsure")) for g in guess.values()),
                           "confusion": {f"{a}->{b}": n for (a, b), n in Counter(pairs).items() if a != b}}
        wrong += [{"session_id": sid, "persona": convs[sid]["persona"], "guess": guess.get(pid, {}).get("persona"),
                   "why": guess.get(pid, {}).get("why", "")} for pid, sid in key.items()
                  if convs[sid]["persona"] != guess.get(pid, {}).get("persona")]
    if res:
        (out / "wrong.json").write_text(json.dumps(wrong, ensure_ascii=False, indent=1), encoding="utf-8")
        path = ROOT / cfg["paths"]["reports_data"] / "step-06-v4-persona-blind.json"
        path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        for k, v in res.items():
            print(f"{k}: đoán đúng {v['correct']}/{v['n']}, nhầm {v['confusion']}")
        print(f"{len(wrong)} phiên cần viết lại -> {out / 'wrong.json'}")


if __name__ == "__main__":
    main()
