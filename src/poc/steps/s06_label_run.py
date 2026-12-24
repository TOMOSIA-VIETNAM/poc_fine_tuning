"""Bước 6, đo lại riêng việc gán nhãn sau khi sửa lỗi prompt gán nhãn (2026-12-21: prompt kết thúc bằng "nhãn: " có dấu
cách thừa, model viết số thay cho nhãn). Chạy trên GPU T4 Colab qua Ollama, cho mốc C bước 4 và mọi bản fine-tune.

Tin khách không sinh lại: luật ở bộ đo dùng nhãn đúng, nên nhãn model gán không đổi diễn biến phiên. Script dựng lại
lịch sử từng phiên từ log cũ (đúng phần ẩn, đúng chữ model đã sinh) rồi gán nhãn ở mỗi câu nhân viên; 136 câu ngoài
phiên gán lại như bước 4.

Input:  log phiên cũ (Colab: label-fix-logs.zip): <baseline.out_dir>/<model>/C/*.jsonl, <finetune.out_dir>/<run_id>/eval/FT/*.jsonl;
        GGUF <finetune.out_dir>/<run_id>/gguf/*.gguf; <eval_dir>/labels.jsonl; Ollama đang chạy.
Output: <thư mục log của hệ>/../labels_fix/{sessions.jsonl, labels.jsonl}.
Chạy:   python -m poc.steps.s06_label_run [--force] [--limit N]   (--limit: N phiên và N câu ngoài phiên mỗi hệ)
"""
import argparse
import json
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from poc.common.config import ROOT, load_config
from poc.sim.engine import load_prompts, predict_label, start_session
from poc.steps.s04_baseline_run import run_labels, variant_cfg
from poc.steps.s06_eval_run import ollama_create


def relabel_session(path, cfg: dict, sp: dict) -> list[dict]:
    """Dựng lại lịch sử một phiên từ log và gán nhãn ở mỗi câu nhân viên."""
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    end = rows[-1]
    sess = start_session(path.stem, end["card"], end["xung"], cfg, sp)
    out = []
    for r in rows[:-1]:
        if r.get("staff"):
            sess.turns.append({"role": "staff", "text": r["staff"]})
            out.append({"session_id": path.stem, "turn": r["turn"], "label_gold": r["label_gold"],
                        "label_pred": predict_label(sess, cfg, sp)})
        sess.turns.append({"role": "customer", "hidden": r["hidden"], "raw": r["customer"]["raw"],
                           "text": r["customer"]["text"]})
    return out


def run_system(name: str, logs_dir, cfg: dict, sp: dict, items: list, limit: int | None, force: bool) -> None:
    """Gán nhãn lại cho một hệ: các phiên chưa có trong file kết quả, rồi các câu ngoài phiên."""
    if not any(logs_dir.glob("*.jsonl")):
        raise SystemExit(f"{name}: không thấy log phiên ở {logs_dir}. Chạy lại ô thứ 3 của notebook (giải nén label-fix-logs.zip) rồi chạy lại.")
    out = logs_dir.parent / "labels_fix"
    out.mkdir(exist_ok=True)
    path = out / "sessions.jsonl"
    if force and path.exists():
        path.unlink()
    done = {json.loads(x)["session_id"] for x in path.read_text(encoding="utf-8").splitlines()} if path.exists() else set()
    todo = [p for p in sorted(logs_dir.glob("*.jsonl")) if p.stem not in done][:limit]
    print(f"{name}: {len(done)} phiên đã có, gán lại {len(todo)} phiên")
    lock = threading.Lock()
    with ThreadPoolExecutor(cfg["baseline"]["workers"]) as pool:
        futs = {pool.submit(relabel_session, p, cfg, sp): p.stem for p in todo}
        for f in as_completed(futs):
            rows = f.result()
            with lock, path.open("a", encoding="utf-8") as fh:
                fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
            ok = sum(r["label_pred"]["label"] == r["label_gold"] and r["label_pred"]["regen"] == 0 for r in rows)
            print(f"  {futs[f]}: đúng lần đầu {ok}/{len(rows)}")
    failed = run_labels(items[:limit], cfg, sp, out / "labels.jsonl", cfg["baseline"]["workers"], force)
    print(f"{name}: XONG" + (f", {len(failed)} câu lỗi: chạy lại để làm tiếp" if failed else ""))


def main() -> None:
    """Gán nhãn lại cho mốc C (model Ollama của bước 4) và mọi bản fine-tune có GGUF."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    ft = cfg["finetune"]
    labels = [json.loads(x) for x in (ROOT / cfg["paths"]["eval_dir"] / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    items = [(i, it) for i, it in enumerate(labels) if it["source"] != "template"]

    base_dir = ROOT / cfg["baseline"]["out_dir"] / cfg["sim"]["model"].replace(":", "-")
    run_system("C", base_dir / "C", variant_cfg(cfg, "C", base_dir), sp, items, args.limit, args.force)
    subprocess.run(["ollama", "stop", cfg["sim"]["model"]], check=False)

    for run_dir in sorted((ROOT / ft["out_dir"]).iterdir()):
        ggufs = sorted((run_dir / "gguf").glob("*.gguf"))
        if not (run_dir / "eval" / "FT").is_dir():
            continue
        if not ggufs:
            print(f"{run_dir.name}: BỎ QUA, không thấy GGUF ở {run_dir / 'gguf'}")
            continue
        name = f"khach-{run_dir.name}"
        ollama_create(name, ggufs[0])
        rcfg = {**cfg, "sim": {**cfg["sim"], "model": name},
                "baseline": {**cfg["baseline"], "variants": {"FT": ft["eval_variant"]}}}
        run_system(run_dir.name, run_dir / "eval" / "FT", variant_cfg(rcfg, "FT", run_dir / "eval"), sp, items,
                   args.limit, args.force)
        subprocess.run(["ollama", "stop", name], check=False)


if __name__ == "__main__":
    main()
