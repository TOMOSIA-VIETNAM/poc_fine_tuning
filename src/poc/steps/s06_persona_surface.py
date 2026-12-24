"""Bước 6 (thêm 2026-12-23): đếm dấu hiệu tính cách bề mặt theo từ khoá, để thấy tính cách nào dễ nhầm với nhau.

Đếm % lượt khách có từng loại dấu hiệu (dọa, nói sợ, hỏi tiền về, viện quy định, mặc cả, ra lệnh, lời mềm,
tao – mày) theo tính cách, trên dữ liệu train đã viết và đầu ra base-v2 trên bộ đo. Đếm theo từ khoá nên là ước lượng:
gõ không dấu ("so" thay "sợ") bị đếm thiếu, câu nhắc lại lời nhân viên bị đếm thừa.

Input:  <train_dir>/{skeletons,written}/; <eval_dir>/sessions.jsonl; <finetune.out_dir>/<finetune.human.run_id>/eval/FT/.
Output: reports/data/step-06-tinh-cach-be-mat.json; in bảng.
Chạy:   uv run python -m poc.steps.s06_persona_surface
"""
import json
import re
from collections import defaultdict

from poc.common.config import ROOT, load_config

PERSONAS = ["angry", "anxious", "sly", "easygoing"]
FEATURES = {
    "dọa (1 sao, sàn, phốt, quản lý)": r"1 sao|một sao|lên sàn|báo sàn|khiếu nại|bóc phốt|phốt|đăng (lên|hết)|group|quản lý|review",
    "nói sợ, lỡ, hỏi chắc": r"\bsợ\b|\blỡ\b|lo quá|lo lắm|chắc (chưa|ko|không)|có chắc|yên tâm",
    "hỏi tiền về, bao lâu": r"bao lâu|mấy ngày|khi nào|bao giờ|tiền về|có tiền",
    "viện quy định, luật": r"quy định|luật|chính sách|sàn ghi|sàn nói|24 ?h|24 giờ|dùng thử|7 ngày",
    "mặc cả, đòi thêm": r"voucher|\bbù\b|đền|quà|ngoại lệ|chia đôi|linh động|thêm cho",
    "ra lệnh, hạn chót": r"(làm|hoàn|trả|xử lý)\s+(đi|ngay|lẹ)|nhanh lên|ngay (đi|lập tức)|lẹ lên|tới \d+ ?h|trước \d+ ?h|hôm nay (ko|không)",
    "lời mềm (cảm ơn, không sao, nhờ)": r"cảm ơn|cám ơn|ko sao|không sao|\bnhờ\b|dạ\b",
    "tao – mày": r"\btao\b|\bmày\b",
}


def rates(turns: dict) -> dict:
    """% lượt có từng dấu hiệu, theo tính cách."""
    pats = {k: re.compile(v, re.I) for k, v in FEATURES.items()}
    return {p: {"n_turns": len(turns[p]), **{k: round(sum(bool(pat.search(m)) for m in turns[p]) / max(1, len(turns[p])), 3)
                                              for k, pat in pats.items()}} for p in PERSONAS}


def main() -> None:
    """Đếm trên dữ liệu train và đầu ra base-v2, ghi số liệu, in bảng."""
    cfg = load_config()
    d = ROOT / cfg["paths"]["train_dir"]
    skels = {s["session_id"]: s for f in (d / "skeletons").glob("*.json") for s in json.loads(f.read_text(encoding="utf-8"))}
    train = defaultdict(list)
    for f in (d / "written").glob("*.jsonl"):
        for c in map(json.loads, filter(str.strip, f.read_text(encoding="utf-8").splitlines())):
            p = skels[c["session_id"]]["card"]["persona"]
            train[p] += ["\n".join(t["messages"]) for t in c["turns"] if t["role"] == "customer"]
    ev = {s["session_id"]: s for s in map(json.loads, (ROOT / cfg["paths"]["eval_dir"] / "sessions.jsonl").read_text(encoding="utf-8").splitlines())}
    model = defaultdict(list)
    run = cfg["finetune"]["human"]["run_id"]
    for f in (ROOT / cfg["finetune"]["out_dir"] / run / "eval" / "FT").glob("*.jsonl"):
        p = ev[f.stem]["card"]["persona"]
        model[p] += [r["customer"]["text"] for r in map(json.loads, f.read_text(encoding="utf-8").splitlines()) if r.get("customer")]
    res = {"train": rates(train), run: rates(model)}
    out = ROOT / cfg["paths"]["reports_data"] / "step-06-tinh-cach-be-mat.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, r in res.items():
        print(f"\n== {name}: % lượt khách có dấu hiệu\n{'':34s}" + "".join(f"{p:>10s}" for p in PERSONAS))
        for k in FEATURES:
            print(f"{k:34s}" + "".join(f"{100 * r[p][k]:9.0f}%" for p in PERSONAS))
        print(f"{'(số lượt)':34s}" + "".join(f"{r[p]['n_turns']:10d}" for p in PERSONAS))
    print("->", out)


if __name__ == "__main__":
    main()
