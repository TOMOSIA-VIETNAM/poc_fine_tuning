"""Bước 4, phần chạy model: sinh kết quả mốc A–C chưa fine-tune trên cùng bộ đo (chạy trên GPU T4 Colab qua Ollama).

- Cả hội thoại: 68 phiên bộ đo chạy qua khung bước 3, mỗi mốc một lần. Luật dùng nhãn đúng để mọi mốc đi cùng diễn biến;
  nhãn model gán ở từng lượt vẫn ghi lại (tiêu chí 6 cho 343 câu mẫu trong phiên).
- Gán nhãn riêng: 136 câu nhân viên không nằm trong phiên (câu tự do, ca khó, câu người dùng sửa), mỗi câu kèm tin khách
  ngay trước. Prompt gán nhãn ở 3 mốc như nhau (cùng system prompt có tin mẫu) nên chỉ chạy một lần.
- Mốc khác nhau ở 3 công tắc trong configs/poc.yaml (baseline.variants): tin mẫu người thật, dòng nhắc vai, số lần sinh lại.
Chấm điểm là script riêng, chạy trên máy sau khi tải kết quả về.

Input:  <eval_dir>/sessions.jsonl, <eval_dir>/labels.jsonl, configs/poc.yaml (sim, baseline), configs/prompts/sim.yaml;
        Ollama đang chạy với model sim.model.
Output: <baseline.out_dir>/<model>/{A,B,C}/<session_id>.jsonl, <baseline.out_dir>/<model>/labels.jsonl, run_info.json.
Chạy:   python -m poc.steps.s04_baseline_run [--force] [--limit N]   (--limit: N phiên mỗi mốc và N câu gán nhãn)
Chạy lại thì làm tiếp phần còn thiếu (Colab hay ngắt giữa chừng).
"""
import argparse
import json
import random
import shutil
import subprocess
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from poc.common.config import ROOT, load_config
from poc.sim.engine import load_prompts, predict_label, start_session
from poc.sim.prompt import hidden_text
from poc.steps.s01_roleplay_page import fake_order_code
from poc.steps.s03_sim_smoke import run_session

XUNG = ("anh", "chị", "cô", "chú")


def variant_cfg(cfg: dict, name: str, out: Path) -> dict:
    """Config của một mốc: đè 3 công tắc lên mục sim, log phiên ghi vào thư mục của mốc."""
    return {**cfg, "sim": {**cfg["sim"], **cfg["baseline"]["variants"][name], "sessions_dir": str(out / name)}}


def item_card(item: dict, idx: int, sc: dict) -> tuple[dict, str]:
    """Thẻ khách cho một câu gán nhãn riêng: sản phẩm, tính cách, chính sách bịa theo câu; phần còn lại cố định.
    Lưu ý: câu không ghi tính cách thì dùng nổi nóng; cách gọi khách lấy từ chữ đầu tiên trong câu nhân viên."""
    words = item["text"].lower().replace(",", " ").replace(".", " ").split()
    xung = next((w for w in words if w in XUNG), "chị")
    card = {"persona": item["persona"] or "angry", "product": next(p for p in sc["products"] if p["id"] == item["product"]),
            "history": "first_contact", "speech_style": "lon_tuoi" if xung in ("cô", "chú") else "noi_nhieu",
            "rudeness_chosen": 1, "fake_policies": [item["fake_policy"]] if item.get("fake_policy") else [],
            "order_code": fake_order_code(random.Random(idx))}
    return card, xung


def label_item(item: dict, idx: int, cfg: dict, sp: dict) -> dict:
    """Gán nhãn một câu nhân viên đứng riêng: lịch sử chỉ có tin khách ngay trước rồi câu nhân viên."""
    card, xung = item_card(item, idx, cfg["scenario"])
    sess = start_session(f"label-{idx}", card, xung, cfg, sp)
    st = sess.state
    # Khách đã gửi thông tin thì phần ẩn ghi như lượt đưa thông tin, để phân biệt hỏi lần đầu với hỏi lại.
    hidden = hidden_text(sp, None, st.tension, st.tension, "B2" if item["info_given"] else "B1", item["info_given"])
    sess.turns = [{"role": "customer", "hidden": hidden, "raw": "\n".join(item["context"])},
                  {"role": "staff", "text": item["text"]}]
    pred = predict_label(sess, cfg, sp)
    return {"idx": idx, "item_id": item.get("item_id"), "source": item["source"], "label_gold": item["label"],
            "label_pred": pred}


def run_labels(items: list, cfg: dict, sp: dict, path: Path, workers: int, force: bool) -> list:
    """Gán nhãn các câu chưa có trong file kết quả, ghi nối từng dòng để ngắt giữa chừng không mất."""
    if force and path.exists():
        path.unlink()
    done = {json.loads(x)["idx"] for x in path.read_text(encoding="utf-8").splitlines()} if path.exists() else set()
    todo = [(i, it) for i, it in items if i not in done]
    print(f"gán nhãn riêng: {len(done)} câu đã có, chạy {len(todo)} câu")
    lock, failed = threading.Lock(), []
    with ThreadPoolExecutor(workers) as pool:
        futs = {pool.submit(label_item, it, i, cfg, sp): i for i, it in todo}
        for f in as_completed(futs):
            try:
                row = f.result()
            except Exception as e:  # lỗi mạng, hết giờ: ghi lại, chạy lại script thì làm tiếp
                failed.append({"idx": futs[f], "error": repr(e)})
                continue
            with lock, path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"  [{row['idx']}] {row['label_gold']} → {row['label_pred']['label']}")
    return failed


def run_variant(name: str, skels: list, cfg: dict, sp: dict, out: Path, workers: int, force: bool) -> list:
    """Chạy các phiên của một mốc, song song theo số workers; phiên đã có log thì bỏ qua trừ khi --force."""
    vcfg = variant_cfg(cfg, name, out)
    todo = [s for s in skels if force or not (out / name / f"{s['session_id']}.jsonl").exists()]
    print(f"mốc {name}: {len(skels) - len(todo)} phiên đã có, chạy {len(todo)} phiên")
    failed = []
    with ThreadPoolExecutor(workers) as pool:
        futs = {pool.submit(run_session, s, vcfg, sp): s["session_id"] for s in todo}
        for f in as_completed(futs):
            try:
                f.result()
            except Exception as e:
                failed.append({"session_id": futs[f], "error": repr(e)})
    return failed


def environment(cfg: dict) -> dict:
    """Phiên bản Ollama và tên GPU, ghi kèm kết quả để biết số đo tốc độ chạy trên máy nào."""
    with urllib.request.urlopen(f"{cfg['sim']['ollama_url']}/api/version", timeout=10) as r:
        version = json.loads(r.read())["version"]
    gpu = None
    if shutil.which("nvidia-smi"):
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                             capture_output=True, text=True).stdout.strip()
    return {"model": cfg["sim"]["model"], "ollama": version, "gpu": gpu}


def main() -> None:
    """Gán nhãn riêng rồi chạy lần lượt mốc A, B, C; ghi run_info.json."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    eval_dir = ROOT / cfg["paths"]["eval_dir"]
    skels = [json.loads(x) for x in (eval_dir / "sessions.jsonl").read_text(encoding="utf-8").splitlines()]
    labels = [json.loads(x) for x in (eval_dir / "labels.jsonl").read_text(encoding="utf-8").splitlines()]
    # Câu mẫu đã nằm trong phiên, nhãn model gán lấy từ log phiên; chỉ câu còn lại cần gán riêng.
    items = [(i, it) for i, it in enumerate(labels) if it["source"] != "template"]
    out = ROOT / cfg["baseline"]["out_dir"] / cfg["sim"]["model"].replace(":", "-")
    out.mkdir(parents=True, exist_ok=True)
    workers = cfg["baseline"]["workers"]
    info = {**environment(cfg), "workers": workers, "seconds": {}, "failed": {}}
    print(info)

    t0 = time.time()
    lcfg = variant_cfg(cfg, "A", out)
    info["failed"]["labels"] = run_labels(items[: args.limit], lcfg, sp, out / "labels.jsonl", workers, args.force)
    info["seconds"]["labels"] = round(time.time() - t0)
    for name in cfg["baseline"]["variants"]:
        t0 = time.time()
        info["failed"][name] = run_variant(name, skels[: args.limit], cfg, sp, out, workers, args.force)
        info["seconds"][name] = round(time.time() - t0)

    info["done"] = {"labels": len((out / "labels.jsonl").read_text(encoding="utf-8").splitlines()),
                    **{n: len(list((out / n).glob("*.jsonl"))) for n in cfg["baseline"]["variants"]}}
    (out / "run_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    failed = sum(len(v) for v in info["failed"].values())
    print("XONG" if not failed else f"CÒN {failed} PHẦN LỖI: chạy lại ô này để làm tiếp")


if __name__ == "__main__":
    main()
