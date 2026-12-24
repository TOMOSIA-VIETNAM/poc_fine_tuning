"""Bước 6: tính kết quả người dùng chấm "giống người" trên base-v2 (phiếu của s06_human_sheet).

Input:  <out_dir>/ket-qua-giong-nguoi.json (hoặc bản tạm ket-qua-giong-nguoi-tam.json), key.json, items.jsonl,
        phiếu Claude chấm 120 lượt vòng 2 và vòng 3 (so dải căng thẳng).
Output: reports/data/step-06-giong-nguoi.json
Chạy:   uv run python -m poc.steps.s06_human_score
"""
import json
import re
from collections import Counter

from poc.common.config import ROOT, load_config
from poc.steps.s04_baseline_score import rate

# Nhóm ghi chú theo từ khoá (Claude đọc hết ghi chú rồi đặt từ khoá; số chỉ là ước lượng).
NOTE_TAGS = {
    "xưng hô": r"xưng hô",
    "khó hiểu, vô nghĩa, thiếu chữ": r"khó hiểu|vô nghĩa|không hiểu|chả hiểu|gượng|thiếu chữ|là sao",
    "không bám câu nhân viên, sai ngữ cảnh": r"ngữ cảnh|bám|không trả lời theo|không đúng|vô lý|tự khai|đâu đúng",
    "giống AI": r"\bAI\b",
    "bỏ tình huống hỏi khách có phải AI": r"bỏ case|loại bỏ case|loại cái case|bỏ case",
}


def judged_band(sheet_dir, key_name: str) -> dict:
    """Dải căng thẳng Claude chấm cho tin base-v2 ở một lần chấm: {(phiên, lượt): dải}."""
    sheet = {json.loads(x)["id"]: json.loads(x) for x in (sheet_dir / "turns_sheet.jsonl").read_text(encoding="utf-8").splitlines()}
    key = json.loads((sheet_dir / "key.json").read_text(encoding="utf-8"))
    out = {}
    for v in map(json.loads, (sheet_dir / "turns_verdicts.jsonl").read_text(encoding="utf-8").splitlines()):
        if key[v["id"]][v["slot"]] == key_name:
            s = sheet[v["id"]]
            out[(s["session"], s["turn"])] = v["band"]
    return out


def main() -> None:
    """Gộp phiếu người dùng: so cặp, chấm từng tin, dải căng thẳng, nhóm ghi chú."""
    cfg = load_config()
    hc = cfg["finetune"]["human"]
    out = ROOT / hc["out_dir"]
    res_path = next(p for p in (out / "ket-qua-giong-nguoi.json", out / "ket-qua-giong-nguoi-tam.json") if p.exists())
    res = json.loads(res_path.read_text(encoding="utf-8"))
    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    items = {x["id"]: x for x in map(json.loads, (out / "items.jsonl").read_text(encoding="utf-8").splitlines())}

    # So cặp: bootstrap theo phiên như các số khác của bước 6.
    pair_rows, ties = [], 0
    for pid, a in res["pairs"].items():
        if not a.get("choice"):
            ties += bool(a.get("note"))
            continue
        it = items[key[pid]["item"]]
        pair_rows.append((it["session"], a["choice"] == key[pid]["model"]))
    per_session = {}
    for s, won in pair_rows:
        n, k = per_session.get(s, (0, 0))
        per_session[s] = (n + 1, k + won)
    model_pref = rate([(k, n) for n, k in per_session.values()], cfg["seed"])

    singles = [(items[key[g]["item"]], a) for g, a in res["singles"].items() if a.get("score")]
    per_session = {}
    for it, a in singles:
        n, k = per_session.get(it["session"], (0, 0))
        per_session[it["session"]] = (n + 1, k + (a["score"] == 3))
    sure_ai = rate([(k, n) for n, k in per_session.values()], cfg["seed"])

    ft = ROOT / cfg["finetune"]["out_dir"]
    claude_v2, claude_v3 = judged_band(ft / "judge-v2", "base-v2"), judged_band(ft / "judge-v3", "base-v2")
    bands = []
    for it, a in [(items[key[g]["item"]], a) for g, a in res["singles"].items() if a.get("band")]:
        k = (it["session"], it["turn"])
        bands.append({"item": it["id"], "rule": it["band"], "user": a["band"], "claude_v2": claude_v2.get(k),
                      "claude_v3": claude_v3.get(k)})

    notes = [a["note"] for part in ("pairs", "singles") for a in res[part].values() if a.get("note")]
    tags = {t: sum(bool(re.search(p, n, re.I)) for n in notes) for t, p in NOTE_TAGS.items()}

    data = {
        "source_file": res_path.name,
        "pairs": {"decided": len(pair_rows), "model_chosen": sum(w for _, w in pair_rows), "no_choice_with_note": ties,
                  "model_preferred": model_pref},
        "singles": {"scored": len(singles), "scores": dict(Counter(a["score"] for _, a in singles)), "sure_ai": sure_ai},
        "bands": {"n": len(bands), "user_eq_rule": sum(b["user"] == b["rule"] for b in bands),
                  "user_eq_claude_v2": sum(b["user"] == b["claude_v2"] for b in bands),
                  "user_eq_claude_v3": sum(b["user"] == b["claude_v3"] for b in bands), "rows": bands},
        "notes": {"n": len(notes), "tags": tags},
    }
    path = ROOT / "reports/data/step-06-giong-nguoi.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in data.items() if k != "bands"} | {"bands": {k: v for k, v in data["bands"].items() if k != "rows"}},
                     ensure_ascii=False, indent=1))
    print(f"-> {path}")


if __name__ == "__main__":
    main()
