"""Bước 5, phần 4: phiếu đọc mù cho các lô thử của dữ liệu train, và tổng hợp khi người đọc đã chấm.

Người đọc chấm từng tin khách: 1 chắc người, 2 không chắc, 3 chắc AI; có ghi chú. Không đoán tính cách
(đọc mù chỉ đo giọng văn, người dùng chốt 2026-12-16). Phiếu xáo phiên, ẩn tính cách và nhãn.

Input:  <train_dir>/{skeletons,written}/<lô> với lô trong train.blind_batches;
        <train_dir>/doc-mu/phieu-doc-mu-*.csv (người đọc xuất từ trang chấm) nếu có.
Output: <train_dir>/doc-mu/phieu-doc-mu.{csv,html} + phieu-doc-mu-dap-an.json (dựng một lần, --force để dựng lại);
        reports/data/step-05-doc-mu.json khi đã có phiếu chấm.
Chạy:   uv run python -m poc.steps.s05_train_blind [--force]
"""
import argparse
import json

from poc.common.config import ROOT, load_config
from poc.steps.s05_blind_page import TEMPLATE, read_sheet
from poc.steps.s05_blind_score import score_reader
from poc.steps.s05_pilot_check import write_blind_sheet


def main() -> None:
    """Dựng phiếu và trang chấm nếu chưa có; tổng hợp các phiếu đã chấm."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    d = ROOT / cfg["paths"]["train_dir"]
    out = d / "doc-mu"
    out.mkdir(exist_ok=True)
    sheet = out / "phieu-doc-mu.csv"
    if args.force or not sheet.exists():
        pairs = []
        for batch in cfg["train"]["blind_batches"]:
            skels = json.loads((d / "skeletons" / f"{batch}.json").read_text(encoding="utf-8"))
            convs = {c["session_id"]: c for c in map(json.loads, (d / "written" / f"{batch}.jsonl").read_text(encoding="utf-8").splitlines())}
            # write_blind_sheet đọc conversation_id (định dạng vòng thử).
            pairs += [({**s, "conversation_id": s["session_id"]}, convs[s["session_id"]]) for s in skels]
        write_blind_sheet(pairs, sheet, cfg["seed"])
        payload = json.dumps(read_sheet(sheet), ensure_ascii=False).replace("</", "<\\/")
        html = (TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/[]", payload)
                .replace("/*__GUESS__*/true", "false"))
        (out / "phieu-doc-mu.html").write_text(html, encoding="utf-8")
        n = sum(len(t["messages"]) for _, c in pairs for t in c["turns"] if t["role"] == "customer")
        print(f"{len(pairs)} phiên, {n} tin khách -> {out / 'phieu-doc-mu.html'}")

    key = json.loads((out / "phieu-doc-mu-dap-an.json").read_text(encoding="utf-8"))
    filled = sorted(p for p in out.glob("phieu-doc-mu-*.csv"))
    if not filled:
        print("chưa có phiếu đã chấm (phieu-doc-mu-<tên>.csv)")
        return
    res = {}
    for p in filled:
        r = score_reader(p, key)
        # Bỏ phần đoán tính cách: trang chấm bước 5 không hỏi.
        res[p.stem] = {k: v for k, v in r.items() if "doan" not in k and "nham" not in k and k != "so_hoi_thoai"}
    path = ROOT / cfg["paths"]["reports_data"] / "step-05-doc-mu.json"
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v.get("diem_tong") for k, v in res.items()}, ensure_ascii=False), "->", path)


if __name__ == "__main__":
    main()
