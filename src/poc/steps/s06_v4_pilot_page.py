"""Bước 6, vòng 4: trang đọc mù 20 phiên viết thử, người dùng chấm giống người và đoán tính cách.

Người dùng chốt 2026-12-23: đạt khi đoán đúng tính cách ít nhất train_v4.pilot_guess_min / 20 phiên.
Trang dùng lại trang chấm bước 5 (có ô đoán tính cách), phiếu xáo phiên, ẩn tính cách và nhãn.
Chấm xong một tin khách thì trang hiện mức căng thẳng khung của lượt đó.

Input:  <train_dir>/{skeletons,written}/<tính cách>-v4-00 (20 phiên thử, trước là -v4-01); <train_dir>/doc-mu-v4/phieu-doc-mu-*.csv (người đọc xuất) nếu có.
Output: <train_dir>/doc-mu-v4/phieu-doc-mu.{csv,html} + phieu-doc-mu-dap-an.json (dựng một lần, --force để dựng lại);
        reports/data/step-06-v4-pilot-doc-mu.json khi đã có phiếu chấm.
Chạy:   uv run python -m poc.steps.s06_v4_pilot_page [--force]
"""
import argparse
import json

from poc.common.config import ROOT, load_config
from poc.steps.s05_blind_page import TEMPLATE, read_sheet
from poc.steps.s05_blind_score import score_reader
from poc.steps.s05_pilot_check import write_blind_sheet

PERSONAS = ["angry", "anxious", "sly", "easygoing"]


def main() -> None:
    """Dựng phiếu và trang chấm nếu chưa có; tổng hợp các phiếu đã chấm."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    d = ROOT / cfg["paths"]["train_dir"]
    out = d / "doc-mu-v4"
    out.mkdir(exist_ok=True)
    sheet = out / "phieu-doc-mu.csv"
    if args.force or not sheet.exists():
        pairs = []
        for p in PERSONAS:
            batch = f"{p}-v4-00"
            skels = json.loads((d / "skeletons" / f"{batch}.json").read_text(encoding="utf-8"))
            convs = {c["session_id"]: c for c in map(json.loads, filter(str.strip, (d / "written" / f"{batch}.jsonl").read_text(encoding="utf-8").splitlines()))}
            pairs += [({**s, "conversation_id": s["session_id"]}, convs[s["session_id"]]) for s in skels]
        write_blind_sheet(pairs, sheet, cfg["seed"])
        payload = json.dumps(read_sheet(sheet), ensure_ascii=False).replace("</", "<\\/")
        # Mức căng thẳng theo khung cho từng lượt khách, trang hiện sau khi người đọc chấm tin (người dùng yêu cầu 2026-12-23).
        code_of = {sid: code for code, sid in json.loads((out / "phieu-doc-mu-dap-an.json").read_text(encoding="utf-8")).items()}
        tension = {f"{code_of[s['session_id']]}:{i}": t["tension"] for s, _ in pairs
                   for i, t in enumerate(s["turns"]) if t["role"] == "customer"}
        html = (TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/[]", payload)
                .replace("/*__TENSION__*/{}", json.dumps(tension)))
        (out / "phieu-doc-mu.html").write_text(html, encoding="utf-8")
        n = sum(len(t["messages"]) for _, c in pairs for t in c["turns"] if t["role"] == "customer")
        print(f"{len(pairs)} phiên, {n} tin khách -> {out / 'phieu-doc-mu.html'}")

    # score_reader đọc tính cách ở phần thứ 2 của mã phiên (định dạng bước 5: "<tiền tố>-<tính cách>-NNN"),
    # mã vòng 4 là "train-v4-<tính cách>-NNN" nên đổi về dạng đó.
    key = {code: "v4-" + sid.split("-")[2] for code, sid in json.loads((out / "phieu-doc-mu-dap-an.json").read_text(encoding="utf-8")).items()}
    filled = sorted(out.glob("phieu-doc-mu-*.csv"))
    if not filled:
        print("chưa có phiếu đã chấm (phieu-doc-mu-<tên>.csv)")
        return
    res = {p.stem: score_reader(p, key) for p in filled}
    for r in res.values():
        r["dat_doan_tinh_cach"] = r["doan_dung"] >= cfg["train_v4"]["pilot_guess_min"]
    path = ROOT / cfg["paths"]["reports_data"] / "step-06-v4-pilot-doc-mu.json"
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: {x: v[x] for x in ("diem_tong", "doan_dung", "so_hoi_thoai", "dat_doan_tinh_cach")} for k, v in res.items()},
                     ensure_ascii=False), "->", path)


if __name__ == "__main__":
    main()
