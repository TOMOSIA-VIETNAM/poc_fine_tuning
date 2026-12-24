"""Bước 3: chạy thử khung trên vài phiên của bộ đo, bằng model gốc chạy qua prompt (Ollama, CPU, bản 4-bit).

Mục đích: kiểm tra khung chạy đúng từ đầu tới cuối (nhãn → luật → tin khách → bộ kiểm tra → nhận xét cuối phiên),
đo tốc độ trên máy. Chưa phải đo mốc A–C (bước 4): số phiên ít, không chấm giọng.
Luật dùng nhãn đúng của bộ đo (để đi đúng khung), nhãn model gán ghi riêng để xem.

Input:  <eval_dir>/sessions.jsonl, configs/poc.yaml (sim, checker), configs/prompts/sim.yaml; Ollama đang chạy.
Output: outputs/sessions/<session_id>.jsonl, reports/data/step-03.json.
Chạy:   uv run python -m poc.steps.s03_sim_smoke [--force] [--limit N]   (--limit: số phiên)
"""
import argparse
import json
import re
from collections import Counter
from statistics import mean, median

from poc.common.config import ROOT, load_config
from poc.sim.checker import check_customer
from poc.sim.engine import load_prompts, opening, save_log, staff_turn, start_session, write_review


def run_session(skel: dict, cfg: dict, sp: dict) -> None:
    """Chạy một phiên bộ đo qua khung, ghi log ra outputs/sessions."""
    sess = start_session(skel["session_id"], skel["card"], skel["xung"], cfg, sp)
    opening(sess, cfg, sp)
    expected = [t for t in skel["turns"] if t["role"] == "customer"]
    mismatch = 0
    for i, t in enumerate(t for t in skel["turns"] if t["role"] == "staff"):
        e = staff_turn(sess, t["text"], cfg, sp, gold_label=t["label"])
        # Luật chạy lại phải ra đúng căng thẳng và bước đã tính khi dựng bộ đo.
        mismatch += (e["tension"], e["step"]) != (expected[i + 1]["tension"], expected[i + 1]["step"])
        print(f"  [{skel['session_id']} lượt {e['turn']}] {e['label_gold']} → model {e['label_pred']['label']} | "
              f"{e['tension_before']}→{e['tension']} {e['step']} | {e['customer']['text'][:90]!r} "
              f"| cờ {e['customer']['flags']} | {e['label_pred']['seconds'] + e['customer']['seconds']:.0f}s")
        if sess.ended:
            break
    if cfg["sim"]["review"]:
        write_review(sess, cfg, sp)
    sess.log[-1]["rules_mismatch"] = mismatch
    save_log(sess, cfg)


def rudeness(rows: list[dict], cfg: dict) -> int:
    """Mức thô lỗ hiệu lực của phiên đã ghi (mức chọn, không vượt trần tính cách)."""
    card = rows[-1]["card"]
    return min(card["rudeness_chosen"], cfg["scenario"]["personas"][card["persona"]]["rudeness_cap"])


def summarize(logs: dict, cfg: dict) -> dict:
    """Số liệu chạy thử: tốc độ, nhãn, sinh lại, cờ bộ kiểm tra, khớp luật."""
    turns = [e for rows in logs.values() for e in rows[:-1]]
    staff = [e for e in turns if e.get("staff")]
    msgs = [e["customer"] for e in turns]
    tries = [t for m in msgs for t in m["tries"]]
    # Gộp cờ cùng loại: bỏ con số, cụm trong ngoặc ("tin dài 63 từ" → "tin dài từ").
    flags = Counter(re.sub(r"\s+", " ", re.sub(r"\d+|\[.*?\]|'.*?'|\(.*?\)", "", f)).strip()
                    for m in msgs for t in m["tries"] for f in t["flags"])
    final_flags = Counter(f for m in msgs for f in m["flags"])
    # Lượt mở đầu phải đọc cả system prompt; các lượt sau dùng lại bộ nhớ đệm của Ollama.
    opening_secs = [rows[0]["customer"]["seconds"] for rows in logs.values()]
    repeats = sum(len(texts) - len(set(texts)) for texts in
                  ([e["customer"]["text"] for e in rows[:-1]] for rows in logs.values()))
    return {
        "model": cfg["sim"]["model"],
        "sessions": len(logs),
        "customer_messages": len(msgs),
        "staff_turns": len(staff),
        "label_correct": sum(e["label_pred"]["label"] == e["label_gold"] for e in staff),
        "label_invalid_first_try": sum(e["label_pred"]["regen"] for e in staff),
        "label_confusion": dict(Counter(f'{e["label_gold"]} → {e["label_pred"]["label"]}' for e in staff
                                        if e["label_pred"]["label"] != e["label_gold"]).most_common()),
        "messages_regenerated": sum(m["regen"] > 0 for m in msgs),
        "generations_total": len(tries),
        "flags_all_tries": dict(flags.most_common()),
        "messages_sent_with_flags": sum(bool(m["flags"]) for m in msgs),
        "flags_sent": dict(final_flags.most_common()),
        # Chấm lại tin đã gửi bằng bộ kiểm tra hiện tại (bộ kiểm tra được sửa sau lần chạy thì số này khác lúc chạy).
        "messages_flagged_by_current_checker": dict(Counter(f for rows in logs.values() for e in rows[:-1]
                                                            for f in check_customer(e["customer"]["text"],
                                                                                    rows[-1]["card"], rudeness(rows, cfg),
                                                                                    e["tension"], cfg))),
        "rules_mismatch_turns": sum(rows[-1].get("rules_mismatch", 0) for rows in logs.values()),
        "system_prompt_tokens": [rows[1]["label_pred"]["prompt_tokens"] for rows in logs.values()
                                 if len(rows) > 2 and rows[1].get("staff")],
        "tok_per_s_median": median(t["tok_per_s"] for t in tries if t["tok_per_s"]),
        "seconds_per_generation_median": median(t["seconds"] for t in tries),
        "seconds_opening": opening_secs,
        "customer_messages_repeated_verbatim": repeats,
        "seconds_per_staff_turn_median": median(e["label_pred"]["seconds"] + e["customer"]["seconds"] for e in staff),
        "seconds_per_staff_turn_max": max(e["label_pred"]["seconds"] + e["customer"]["seconds"] for e in staff),
        "words_per_message_mean": round(mean(len(m["text"].split()) for m in msgs), 1),
        "ends": {sid: rows[-1]["session_end"]["step"] for sid, rows in logs.items()},
    }


def main() -> None:
    """Chạy các phiên trong sim.smoke_sessions, bỏ qua phiên đã có log trừ khi --force."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg, sp = load_config(), load_prompts()
    eval_path = ROOT / cfg["paths"]["eval_dir"] / "sessions.jsonl"
    skels = {s["session_id"]: s for s in map(json.loads, eval_path.read_text(encoding="utf-8").splitlines())}
    ids = cfg["sim"]["smoke_sessions"][: args.limit]
    logs = {}
    for sid in ids:
        path = ROOT / cfg["sim"]["sessions_dir"] / f"{sid}.jsonl"
        if path.exists() and not args.force:
            print(f"bỏ qua {sid} (đã có log)")
        else:
            print(f"chạy {sid}")
            run_session(skels[sid], cfg, sp)
        logs[sid] = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    stats = summarize(logs, cfg)
    out = ROOT / cfg["paths"]["reports_data"] / "step-03.json"
    out.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    print("->", out)


if __name__ == "__main__":
    main()
