"""Bước 6 vòng 4: trang cho người dùng chấm "giống người" trên bộ đo giống người vòng 4.

Mỗi mục: ngữ cảnh (các lượt trước, bản Claude viết) + một tin khách. Tin cần chấm là tin bản fine-tune viết
(s06_heval_run), trộn mù với một số tin Claude viết ở cùng bộ đo làm mốc. Người chấm không biết tin nào của ai.
Chấm 3 mức như phiếu base-v2: chắc người / không chắc / chắc AI.

Input:  <human_eval_v4.dir>/{skeletons,written}/*; <finetune.out_dir>/<sheet.run_id>/heval/turns.jsonl.
Output: <sheet.out_dir>/{items.jsonl, key.json, phieu-giong-nguoi-v4.html}.
Chạy:   uv run python -m poc.steps.s06_heval_sheet [--force]   (--force: bốc và xáo lại)
"""
import argparse
import json
import random

from poc.common.config import ROOT, load_config
from poc.steps.s06_human_sheet import TEMPLATE, page_context

# Không nói tỉ lệ tin Claude viết, để người chấm không đoán theo tỉ lệ.
HELP_SINGLES = """<b>Chấm từng tin, {n} mục.</b> Mỗi mục là một tin khách trong đoạn chat hoàn hàng. Có tin do AI đóng vai khách hàng
    (model) viết, có tin do Claude viết, trộn ngẫu nhiên. Chấm tin có giống người thật nhắn không.
    <ul><li><b>Chắc người</b>: đọc không thấy gì lạ. <b>Không chắc</b>: có chỗ hơi lạ. <b>Chắc AI</b>: lộ rõ máy viết
    (ghi chú chỗ lộ nếu được).</li>
    <li>Tính cả chuyện tin có ăn khớp câu nhân viên vừa gửi không, có câu vô nghĩa, thiếu chữ, sai chữ không.
    Đúng hay sai chính sách không tính.</li>
    <li>Chỉ chấm tin trong khung xanh; đoạn chat trước chỉ để hiểu tình huống.</li>
    <li>Phím: <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> chấm, <kbd>←</kbd> <kbd>→</kbd> chuyển mục. Tự lưu trong trình duyệt;
    chấm dở thì bấm <b>Xuất kết quả</b> để lưu file tạm.</li></ul>"""


def load_sessions(hd) -> dict:
    """{session_id: (khung, bản viết)} của bộ đo giống người."""
    out = {}
    for f in sorted((hd / "skeletons").glob("*.json")):
        convs = {c["session_id"]: c for c in map(json.loads, filter(str.strip, (hd / "written" / f"{f.stem}.jsonl")
                                                                       .read_text(encoding="utf-8").splitlines()))}
        out |= {s["session_id"]: (s, convs[s["session_id"]]) for s in json.loads(f.read_text(encoding="utf-8"))
                if s["session_id"] in convs}
    return out


def item(sessions: dict, sid: str, j: int, text: str, source: str) -> dict:
    """Một mục chấm: lịch sử bản Claude viết tới trước lượt j, tin cần chấm, nguồn (model | claude)."""
    skel, conv = sessions[sid]
    history = [{"role": t["role"], "text": t["text"].strip() if t["role"] == "staff" else
                "\n".join(m.strip() for m in t["messages"])} for t in conv["turns"][:j]]
    return {"session": sid, "turn": j, "persona": skel["card"]["persona"], "card": skel["card"],
            "tension": skel["turns"][j]["tension"], "history": history, "text": text, "source": source}


def main() -> None:
    """Bốc mục (mọi tin model + tin Claude làm mốc), xáo, dựng trang chấm và khoá giải mã."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    hc = cfg["human_eval_v4"]
    sc = hc["sheet"]
    out = ROOT / sc["out_dir"]
    out.mkdir(parents=True, exist_ok=True)
    page = out / "phieu-giong-nguoi-v4.html"
    if page.exists() and not args.force:
        print(f"đã có {page} (dùng --force để dựng lại, kết quả chấm lưu trong trình duyệt sẽ lệch mã mục)")
        return
    sessions = load_sessions(ROOT / hc["dir"])
    turns = [json.loads(x) for x in (ROOT / cfg["finetune"]["out_dir"] / sc["run_id"] / "heval" / "turns.jsonl")
             .read_text(encoding="utf-8").splitlines()]
    items = [item(sessions, t["session_id"], t["turn_index"], t["text"], "model") for t in turns]

    rng = random.Random(f'{hc["seed"]}-sheet')
    # Mốc: tin Claude viết ở lượt khách ngẫu nhiên, chia đều tính cách.
    for persona in sorted({x["persona"] for x in items}):
        pool = [(sid, j) for sid, (s, c) in sessions.items() if s["card"]["persona"] == persona
                for j, t in enumerate(c["turns"]) if t["role"] == "customer"]
        for sid, j in rng.sample(pool, sc["controls_per_persona"]):
            text = "\n".join(m.strip() for m in sessions[sid][1]["turns"][j]["messages"])
            items.append(item(sessions, sid, j, text, "claude"))

    rng.shuffle(items)
    key, singles = {}, []
    for n, it in enumerate(items):
        gid = f"V{n + 1:03d}"
        it["id"] = gid
        key[gid] = {"session": it["session"], "turn": it["turn"], "source": it["source"]}
        singles.append({"id": gid, **page_context(it), "text": it["text"], "ask_band": False})
    (out / "items.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8")
    (out / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    data = {"pairs": [], "singles": singles, "store": "phieu-giong-nguoi-v4", "file": "ket-qua-giong-nguoi-v4.json",
            "help_singles": HELP_SINGLES.format(n=len(singles))}
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page.write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/{}", payload), encoding="utf-8")
    n_model = sum(x["source"] == "model" for x in items)
    print(f"{len(items)} mục ({n_model} tin model, {len(items) - n_model} tin Claude làm mốc) -> {page}")


if __name__ == "__main__":
    main()
