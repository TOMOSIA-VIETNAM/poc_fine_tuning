"""Bước 6 vòng 4, phần đo giống người: model viết từng lượt khách trên ngữ cảnh 32 phiên bộ đo giống người vòng 4.

Ngữ cảnh (tin khách, câu nhân viên các lượt trước) là bản Claude viết, không phải tin model; phần ẩn của lượt đang viết
lấy từ khung (nhãn, căng thẳng, bước do luật tính, như khi có app). Có bộ kiểm tra sinh lại như màn hình chat.
Người dùng chấm trên trang dựng sau, trên máy. Phiên bộ đo này không bao giờ dùng để train.

Input:  <human_eval_v4.dir>/{skeletons,written}/*; GGUF <finetune.out_dir>/<run_id>/gguf/*.gguf của các bản trong
        finetune.runs; Ollama đang chạy.
Output: <finetune.out_dir>/<run_id>/heval/turns.jsonl (mỗi dòng một lượt khách: phiên, lượt, phần ẩn, tin model, cờ).
Chạy:   python -m poc.steps.s06_heval_run [--force] [--limit N]   (--limit: N phiên mỗi bản)
Bản chưa có GGUF thì bỏ qua; chạy lại thì làm tiếp lượt còn thiếu.
"""
import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

from poc.common.config import ROOT, load_config
from poc.sim.engine import Session, load_prompts, write_customer
from poc.sim.prompt import build_system, hidden_text
from poc.sim.rules import apply_staff_turn, initial_state, mark_info_given
from poc.steps.s06_eval_run import ollama_create


def contexts(skel: dict, conv: dict, cfg: dict, sp: dict) -> list[tuple[Session, str, int]]:
    """Mỗi lượt khách của phiên thành một ngữ cảnh: (phiên dựng tới trước lượt đó, phần ẩn, số thứ tự lượt).
    Lưu ý: trạng thái chạy lại theo luật từ nhãn khung, để bộ kiểm tra thấy đúng căng thẳng, số lần mỗi nhãn."""
    card, sc = skel["card"], cfg["scenario"]
    state = initial_state(card["persona"], card["product"]["group"], card["history"], card["rudeness_chosen"], sc)
    system = build_system(card, skel["xung"], skel["rudeness_effective"], sp, sc, examples=False)
    out, turns, label, before = [], [], None, None
    for j, (e, t) in enumerate(zip(skel["turns"], conv["turns"])):
        if t["role"] == "staff":
            label = e["label"]
            before = state.tension
            state = apply_staff_turn(state, label, sc)
            turns.append({"role": "staff", "text": t["text"].strip()})
            continue
        if e.get("gives_info"):
            state = mark_info_given(state)
        # Phần ẩn theo khung (đúng số luật tính lúc dựng); state chỉ để bộ kiểm tra dùng.
        hidden = hidden_text(sp, label, before if before is not None else e["tension"], e["tension"], e["step"],
                             bool(e.get("gives_info")))
        sess = Session(skel["session_id"], card, skel["xung"], state, system, turns=list(turns), log=[None] * j)
        out.append((sess, hidden, j))
        raw = "\n".join(m.strip() for m in t["messages"])
        turns.append({"role": "customer", "hidden": hidden, "raw": raw, "text": raw})
    return out


def main() -> None:
    """Với mỗi bản đã có GGUF: nạp vào Ollama, viết mọi lượt khách của bộ đo giống người, ghi turns.jsonl."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    ft, hd = cfg["finetune"], ROOT / cfg["human_eval_v4"]["dir"]
    items = []
    for f in sorted((hd / "skeletons").glob("*.json")):
        convs = {c["session_id"]: c for c in map(json.loads, filter(str.strip, (hd / "written" / f"{f.stem}.jsonl")
                                                                       .read_text(encoding="utf-8").splitlines()))}
        items += [(s, convs[s["session_id"]]) for s in json.loads(f.read_text(encoding="utf-8")) if s["session_id"] in convs]
    items = items[: args.limit]

    for run_id in ft["runs"]:
        run_dir = ROOT / ft["out_dir"] / run_id
        ggufs = sorted((run_dir / "gguf").glob("*.gguf"))
        if not ggufs:
            print(f"{run_id}: chưa có GGUF, bỏ qua")
            continue
        name = f"khach-{run_id}"
        ollama_create(name, ggufs[0])
        rcfg = {**cfg, "sim": {**cfg["sim"], "model": name, "max_regen": ft["eval_variant"]["max_regen"]}}
        path = run_dir / "heval" / "turns.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if args.force:
            path.unlink(missing_ok=True)
        done = {(r["session_id"], r["turn_index"]) for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())} \
            if path.exists() else set()
        todo = [c for s, conv in items for c in contexts(s, conv, rcfg, sp) if (s["session_id"], c[2]) not in done]
        print(f"{run_id}: {len(done)} lượt đã có, còn {len(todo)}")

        def one(c):
            """Viết một lượt khách."""
            sess, hidden, j = c
            msg = write_customer(sess, hidden, rcfg, sp)
            return {"session_id": sess.session_id, "persona": sess.card["persona"], "turn_index": j, "hidden": hidden,
                    "text": msg["text"], "flags": msg["flags"], "regen": msg["regen"], "seconds": msg["seconds"]}

        failed = 0
        with open(path, "a", encoding="utf-8") as fh, ThreadPoolExecutor(cfg["baseline"]["workers"]) as ex:
            for fut in as_completed([ex.submit(one, c) for c in todo]):
                try:
                    fh.write(json.dumps(fut.result(), ensure_ascii=False) + "\n")
                    fh.flush()
                except Exception as err:  # noqa: BLE001
                    failed += 1
                    print("lỗi:", err)
        print(f"{run_id}: " + ("XONG" if not failed else f"CÒN {failed} LƯỢT LỖI: chạy lại ô này để làm tiếp"))
        subprocess.run(["ollama", "stop", name], check=False)


if __name__ == "__main__":
    main()
