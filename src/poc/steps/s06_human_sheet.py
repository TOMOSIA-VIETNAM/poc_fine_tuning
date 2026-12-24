"""Bước 6: phiếu cho người dùng chấm "giống người" trên tin khách của bản fine-tune đã chọn (base-v2).

Lần chạy 1: bốc 150 lượt khách (120 lượt phiếu Claude chấm + 30 lượt thêm), ghi
    <out_dir>/items.jsonl      ngữ cảnh + tin model (riêng, không đưa người chấm)
    <out_dir>/ref_tasks.jsonl  ngữ cảnh cho agent Claude viết tin đối chứng (không có tin model của lượt đó)
Agent ghi <out_dir>/refs.jsonl ({"id", "text"} mỗi dòng). Lần chạy 2: dựng
    <out_dir>/phieu-giong-nguoi.html  trang chấm (mở bằng trình duyệt, không cần mạng)
    <out_dir>/key.json                giải mã so cặp (tin model ở bên A hay B)
Chạy: uv run python -m poc.steps.s06_human_sheet [--force]
"""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from poc.common.config import ROOT, load_config
from poc.steps.s04_baseline_score import BANDS, band, customer_turns

TEMPLATE = Path(__file__).with_name("s06_human_page.html")
PERSONAS = ("angry", "anxious", "sly", "easygoing")


def pick_turns(logs: dict, skels: dict, base_sheet: list, n_items: int, rng: random.Random) -> list:
    """120 lượt của phiếu Claude chấm + lượt thêm chia đều tính cách và dải căng thẳng.
    Lưu ý: lượt thêm không trùng 120 lượt cũ, để vẫn so được người – Claude trên 120 lượt."""
    picked = [(x["session"], x["turn"]) for x in base_sheet]
    extra = n_items - len(picked)
    for i, persona in enumerate(PERSONAS):
        need = extra // len(PERSONAS) + (i < extra % len(PERSONAS))
        pool = defaultdict(list)
        for sid in sorted(s for s in logs if skels[s]["card"]["persona"] == persona):
            for r in customer_turns(logs[sid]):
                if (sid, r["turn"]) not in picked:
                    pool[band(r["tension"])].append((sid, r["turn"]))
        for k in range(need):
            b = list(BANDS)[k % len(BANDS)]
            # Lưu ý: có tính cách gần như không có lượt ở một dải (khách nổi nóng ít khi xuống thấp): lấy dải khác.
            left = [x for x in pool[b] if x not in picked] or [x for v in pool.values() for x in v if x not in picked]
            picked.append(rng.choice(left))
    return picked


def build_items(logs: dict, skels: dict, picked: list, n_judged: int) -> list:
    """Ngữ cảnh từng lượt: thẻ khách, lịch sử phiên của model tới câu nhân viên, tin model; n_judged lượt đầu đã có Claude chấm."""
    items = []
    for n, (sid, turn) in enumerate(picked):
        sk, rows = skels[sid], customer_turns(logs[sid])
        history = []
        for r in rows:
            if r["turn"] > turn:
                break
            if r.get("staff"):
                history.append({"role": "staff", "text": r["staff"]})
            if r["turn"] < turn:
                history.append({"role": "customer", "text": r["customer"]["text"]})
        r = next(x for x in rows if x["turn"] == turn)
        items.append({"id": f"H{n + 1:03d}", "session": sid, "turn": turn, "card": sk["card"], "xung": sk["xung"],
                      "rudeness": sk["rudeness_effective"], "tension": r["tension"], "band": band(r["tension"]),
                      "step": r["step"], "gives_info": r.get("gives_info", False), "history": history,
                      "model_text": r["customer"]["text"], "judged": n < n_judged})
    return items


def page_context(it: dict) -> dict:
    """Phần ngữ cảnh hiện cho người chấm: món hàng, tin khách liền trước, câu nhân viên vừa gửi."""
    p = it["card"]["product"]
    prev = next((h["text"] for h in reversed(it["history"]) if h["role"] == "customer"), None)
    staff = it["history"][-1]["text"] if it["history"] and it["history"][-1]["role"] == "staff" else None
    # Các tin trước tin khách liền trước: hiện thu gọn, người chấm mở khi cần xem cả đoạn chat.
    cut = max([i for i, h in enumerate(it["history"]) if h["role"] == "customer"], default=len(it["history"]))
    return {"product": f'{p["name"]} ({p["price"]:,}đ)'.replace(",", "."), "defect": p["defect"],
            "earlier": it["history"][:cut], "prev": prev, "staff": staff}


def main() -> None:
    """Lần 1 bốc lượt và ghi việc cho agent viết tin đối chứng; lần 2 (đã có refs.jsonl) dựng trang chấm."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    hc = cfg["finetune"]["human"]
    out = ROOT / hc["out_dir"]
    out.mkdir(parents=True, exist_ok=True)
    items_path = out / "items.jsonl"
    if args.force or not items_path.exists():
        eval_dir = ROOT / cfg["paths"]["eval_dir"]
        skels = {s["session_id"]: s for s in map(json.loads, (eval_dir / "sessions.jsonl").read_text(encoding="utf-8").splitlines())}
        run_dir = ROOT / cfg["finetune"]["out_dir"] / hc["run_id"] / "eval" / "FT"
        logs = {p.stem: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] for p in sorted(run_dir.glob("*.jsonl"))}
        base_dir = ROOT / cfg["baseline"]["out_dir"] / cfg["sim"]["model"].replace(":", "-")
        base_sheet = [json.loads(x) for x in (base_dir / "judge" / "turns_sheet.jsonl").read_text(encoding="utf-8").splitlines()]
        picked = pick_turns(logs, skels, base_sheet, hc["n_items"], random.Random(hc["seed"]))
        items = build_items(logs, skels, picked, len(base_sheet))
        items_path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8")
        # Việc cho agent: bỏ tin model của lượt cần viết, bỏ mã phiên để agent không tra ngược log.
        tasks = [{k: v for k, v in x.items() if k not in ("model_text", "session", "band", "judged")} for x in items]
        (out / "ref_tasks.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in tasks), encoding="utf-8")
        print(f"bốc {len(items)} lượt -> {items_path}, việc cho agent -> {out / 'ref_tasks.jsonl'}")
    items = [json.loads(x) for x in items_path.read_text(encoding="utf-8").splitlines()]

    refs_path = out / "refs.jsonl"
    if not refs_path.exists():
        print(f"chưa có {refs_path}: cho agent Claude viết tin đối chứng rồi chạy lại")
        return
    refs = {r["id"]: r["text"] for r in map(json.loads, refs_path.read_text(encoding="utf-8").splitlines())}
    missing = [x["id"] for x in items if not refs.get(x["id"], "").strip()]
    assert not missing, f"thiếu tin đối chứng: {missing[:10]}"

    # Seed riêng cho phần dựng trang: dựng lại trang không đổi thứ tự, kể cả khi bốc lượt chạy lại.
    rng = random.Random(f'{hc["seed"]}-page')
    # Hỏi dải căng thẳng ở các lượt đã có Claude chấm (120 lượt đầu), chia đều 3 dải.
    judged = [x for x in items if x["judged"]]
    per_band = hc["band_items"] // len(BANDS)
    band_ids = {x["id"] for b in BANDS for x in rng.sample([y for y in judged if y["band"] == b], per_band)}

    key, pairs, singles = {}, [], []
    for n, it in enumerate(rng.sample(items, len(items))):
        sid = f"S{n + 1:03d}"
        model_side = rng.choice("AB")
        key[sid] = {"item": it["id"], "model": model_side}
        a, b = (it["model_text"], refs[it["id"]]) if model_side == "A" else (refs[it["id"]], it["model_text"])
        pairs.append({"id": sid, **page_context(it), "a": a, "b": b})
    for n, it in enumerate(rng.sample(items, len(items))):
        gid = f"G{n + 1:03d}"
        key[gid] = {"item": it["id"]}
        ask = it["id"] in band_ids
        # Tính cách chỉ hiện ở mục hỏi dải căng thẳng: mô tả dải khác nhau theo tính cách (kịch bản mục 5).
        singles.append({"id": gid, **page_context(it), "text": it["model_text"], "ask_band": ask}
                       | ({"persona": it["card"]["persona"]} if ask else {}))
    (out / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    payload = json.dumps({"pairs": pairs, "singles": singles}, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/{}", payload)
    (out / "phieu-giong-nguoi.html").write_text(html, encoding="utf-8")
    print(f"{len(pairs)} cặp, {len(singles)} tin ({len(band_ids)} hỏi dải căng thẳng) -> {out / 'phieu-giong-nguoi.html'}")


if __name__ == "__main__":
    main()
