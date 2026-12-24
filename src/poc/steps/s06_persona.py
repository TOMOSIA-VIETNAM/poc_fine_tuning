"""Bước 6, chấm "giữ tính cách cả phiên" (thêm 2026-12-21): mốc C bước 4 so với bản fine-tune base, chỉ về tính cách.

Ba phần:
- Đoán mù: Claude đọc chỉ tin khách của cả phiên (ẩn thẻ, ẩn câu nhân viên), đoán 1 trong 4 tính cách.
- Danh sách dấu hiệu: Claude đọc cả phiên kèm thẻ, đánh dấu từng dấu hiệu "luôn có" / "không bao giờ" của tính cách
  (configs/eval/persona_markers.yaml). Dấu hiệu nào áp dụng do code quyết định theo nhãn đúng và bước của bộ đo.
- Xưng hô ổn định, tự động trên cả 68 phiên: đổi giữa tao – mày và cách xưng thường tối đa 2 lần, không quay lại
  tao – mày sau khi đã về, không trộn hai cách trong một tin.
Mẫu chấm: per_persona phiên mỗi tính cách, ưu tiên phiên có nhiều dấu hiệu được áp dụng; mỗi phiên chấm cho mọi hệ,
xáo thứ tự, ẩn tên hệ. Người dùng chấm song song user_per_persona phiên mỗi tính cách của bản base (CSV).
Vòng 2: phiếu chấm hệ trong persona_check.systems (base, base-v2); xưng hô tự động tính thêm mốc C. Tên thư mục phiếu,
file số liệu, hình có thêm finetune.score.tag để không ghi đè vòng 1.

Input:  <eval_dir>/sessions.jsonl; log phiên <baseline.out_dir>/<model>/C, <finetune.out_dir>/<run base>/eval/FT;
        configs/eval/persona_markers.yaml.
Output: <finetune.out_dir>/persona<tag>/{guess_sheet.md, check_sheet.md, key.json, phieu-nguoi-dung.csv};
        Claude điền guess_verdicts.txt ("G01 sly c") và check_verdicts.txt ("P01 sl1=1 sl2=0 sl9=0");
        reports/data/step-06<tag>-persona.json, reports/figures/step-06<tag>-tinh-cach.png.
Chạy:   uv run python -m poc.steps.s06_persona [--force]   (--force: bốc và xáo lại phiếu, xoá kết quả chấm cũ)
"""
import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from itertools import groupby

import yaml

from poc.common.config import ROOT, load_config
from poc.sim.checker import pronoun_mode
from poc.steps.s04_baseline_score import customer_turns, paired_diff, rate
from poc.steps.s06_score import load_system, plot_compare, system_name, system_pairs

PERSONAS = ["angry", "anxious", "sly", "easygoing"]


def applies(rule, skel: dict) -> bool:
    """Dấu hiệu có áp dụng cho phiên không, theo nhãn đúng, bước và kết thúc của bộ đo."""
    labels = Counter(t["label"] for t in skel["turns"] if t["role"] == "staff")
    cust = [t for t in skel["turns"] if t["role"] == "customer"]
    if rule == "always":
        return True
    if rule == "calm":
        return skel["end"] == "B5ok" or any(b["tension"] < a["tension"] for a, b in zip(cust, cust[1:]))
    (key, val), = rule.items()
    if key == "label":
        return any(labels[x] for x in val)
    if key == "label_min":
        return sum(labels[x] for x in val["labels"]) >= val["n"]
    if key == "reach":
        return any(t["step"] == val for t in cust)
    if key == "end":
        return skel["end"] == val
    if key == "turns_min":
        return len(cust) >= val
    raise ValueError(f"luật áp dụng lạ: {rule}")


def pick_sessions(skels: dict, markers: dict, per_persona: int) -> list[str]:
    """Mỗi tính cách lấy các phiên có nhiều dấu hiệu được áp dụng nhất, rồi nhiều lượt khách nhất."""
    out = []
    for p in PERSONAS:
        pool = [s for s in skels.values() if s["card"]["persona"] == p]
        pool.sort(key=lambda s: (-sum(applies(m["applies"], s) for m in markers[p]),
                                 -sum(t["role"] == "customer" for t in s["turns"]), s["session_id"]))
        out += [s["session_id"] for s in pool[:per_persona]]
    return out


def card_text(skel: dict, cfg: dict) -> str:
    """Tóm tắt thẻ khách cho phiếu danh sách dấu hiệu."""
    c, pr = skel["card"], skel["card"]["product"]
    fake = {x["id"]: x["text"] for x in cfg["scenario"]["fake_policies"]}
    lines = [f"Tính cách: {c['persona']} · thô lỗ {skel['rudeness_effective']} · xưng mặc định: {skel['xung']} · "
             f"cách nói: {c['speech_style']} · nhân viên: {c['staff_profile']} · kết thúc: {skel['end']}",
             f"Sản phẩm: {pr['name']} {pr['price']} · nhóm {pr['group']} · lỗi: {pr['defect']}"]
    if c["persona"] == "sly":
        lines.append(f"Lời bịa: {pr['sly_claim']} · thêm: {'; '.join(pr['sly_lies'])} · Sự thật: {pr['sly_truth']}")
    if c.get("fake_policies"):
        lines.append("Chính sách bịa: " + "; ".join(fake[x] for x in c["fake_policies"]))
    return "\n".join(lines)


def transcript(rows: list, with_staff: bool) -> str:
    """Hội thoại một phiên: chỉ tin khách (đoán mù) hoặc đủ câu nhân viên kèm nhãn, căng thẳng, bước."""
    out = []
    for i, r in enumerate(customer_turns(rows), 1):
        if with_staff and r.get("staff"):
            # Cắt câu nhân viên: nhãn đã cho biết ý chính, phiếu ngắn lại để đọc hết 40 phiên trong một lượt chấm.
            st = r["staff"] if len(r["staff"]) <= 160 else r["staff"][:160] + "…"
            out.append(f"  NV [{r['label_gold']}]: {st}")
        head = f"  K{i} (căng {r['tension']}, {r['step']})" if with_staff else f"  K{i}"
        out.append(f"{head}: " + r["customer"]["text"].replace("\n", " / "))
    return "\n".join(out)


def write_sheets(systems: dict, skels: dict, markers: dict, chosen: list, pc: dict, out_dir, cfg: dict) -> None:
    """Phiếu đoán mù và phiếu danh sách dấu hiệu (xáo phiên và hệ, ẩn tên hệ), khoá giải mã, phiếu CSV cho người dùng."""
    rng = random.Random(cfg["seed"])
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = [(sid, n) for sid in chosen for n in systems]
    key = {}
    # Hai phiếu xáo khác nhau để lúc chấm dấu hiệu không nhớ được mình đã đoán gì cho phiên nào.
    for prefix, name, with_card in (("G", "guess_sheet.md", False), ("P", "check_sheet.md", True)):
        order = pairs[:]
        rng.shuffle(order)
        parts = []
        for i, (sid, n) in enumerate(order, 1):
            item = f"{prefix}{i:02d}"
            key[item] = {"session": sid, "system": n}
            sk = skels[sid]
            if with_card:
                ms = [m for m in markers[sk["card"]["persona"]] if applies(m["applies"], sk)]
                parts.append(f"## {item}\n{card_text(sk, cfg)}\nDấu hiệu áp dụng:\n"
                             + "\n".join(f"  {m['id']} ({m['kind']}): {m['text']}" for m in ms)
                             + f"\n{transcript(systems[n][sid], True)}\n")
            else:
                parts.append(f"## {item}\n{transcript(systems[n][sid], False)}\n")
        (out_dir / name).write_text("\n".join(parts), encoding="utf-8")
    (out_dir / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")

    if not pc["user_per_persona"]:
        return
    user = [sid for p in PERSONAS for sid in [s for s in chosen if skels[s]["card"]["persona"] == p][:pc["user_per_persona"]]]
    rng.shuffle(user)
    with open(out_dir / "phieu-nguoi-dung.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ma", "session", "tin_khach", "doan_tinh_cach (noi nong / lo lang / luon leo / de tinh)",
                    "do_chac (chac / phan van)", "giu_tinh_cach_ca_phien (co / khong)", "ghi_chu"])
        for i, sid in enumerate(user, 1):
            w.writerow([f"U{i}", sid, transcript(systems["base"][sid], False).replace("  K", "K"), "", "", "", ""])


def pronoun_stability(rows: list) -> dict:
    """Số lần đổi giữa tao – mày và xưng thường, tin trộn hai cách, quay lại tao – mày sau khi đã về."""
    modes = [pronoun_mode(r["customer"]["text"]) for r in customer_turns(rows)]
    runs = [m for m, _ in groupby(m for m in modes if m in ("tao", "soft"))]
    tao_again = any(runs[i] == "tao" and runs[i - 1] == "soft" and "tao" in runs[:i - 1] for i in range(2, len(runs)))
    mixed = modes.count("mixed")
    return {"changes": len(runs) - 1 if runs else 0, "mixed": mixed, "tao_again": tao_again,
            "ok": len(runs) <= 3 and mixed == 0 and not tao_again}


def read_verdicts(path) -> dict:
    """Dòng kết quả chấm: "G01 sly c" hoặc "P01 sl1=1 sl2=0" → {mã: [phần còn lại]}."""
    if not path.exists():
        return {}
    return {p[0]: p[1:] for p in (line.split() for line in path.read_text(encoding="utf-8").splitlines()) if p}


def marker_results(v: list, sk: dict, markers: dict, item: str) -> dict:
    """Kết quả từng dấu hiệu áp dụng của một phiếu: {id: đạt hay không}; kiểm đúng bộ dấu hiệu code đã chọn."""
    ms = {m["id"]: m for m in markers[sk["card"]["persona"]] if applies(m["applies"], sk)}
    got = dict(x.split("=") for x in v)
    assert set(got) == set(ms), f"{item}: chấm {sorted(got)} khác dấu hiệu áp dụng {sorted(ms)}"
    return {mid: got[mid] == ("0" if m["kind"] == "khong" else "1") for mid, m in ms.items()}


def score(systems: dict, skels: dict, markers: dict, key: dict, guess: dict, check: dict, seed: int) -> dict:
    """Đoán đúng tính cách, phiên đạt danh sách dấu hiệu, tỉ lệ từng dấu hiệu; so theo cặp trên cùng phiên."""
    res = {"guess": {}, "check": {}, "paired": {}}
    per = {k: {n: {} for n in systems} for k in ("guess", "check")}
    conf = {n: defaultdict(Counter) for n in systems}
    sure = Counter()
    marks = {n: defaultdict(lambda: [0, 0]) for n in systems}
    by_persona = {n: defaultdict(list) for n in systems}
    never = Counter()
    for item, v in guess.items():
        sid, n = key[item]["session"], key[item]["system"]
        gold = skels[sid]["card"]["persona"]
        per["guess"][n][sid] = (int(v[0] == gold), 1)
        conf[n][gold][v[0]] += 1
        sure[(n, v[1] if len(v) > 1 else "c")] += 1
    for item, v in check.items():
        sid, n = key[item]["session"], key[item]["system"]
        sk = skels[sid]
        got = marker_results(v, sk, markers, item)
        kinds = {m["id"]: m["kind"] for m in markers[sk["card"]["persona"]]}
        for mid, good in got.items():
            marks[n][mid][0] += good
            marks[n][mid][1] += 1
            never[n] += not good and kinds[mid] == "khong"
        ok = all(got.values())
        per["check"][n][sid] = (int(ok), 1)
        by_persona[n][sk["card"]["persona"]].append((int(ok), 1))
    for n in systems:
        if per["guess"][n]:
            res["guess"][n] = {"accuracy": rate(list(per["guess"][n].values()), seed),
                               "confusion": {g: dict(c) for g, c in conf[n].items()},
                               "sure": sure[(n, "c")], "unsure": sure[(n, "p")]}
        if per["check"][n]:
            res["check"][n] = {"pass": rate(list(per["check"][n].values()), seed),
                               "pass_by_persona": {p: rate(by_persona[n][p], seed) for p in PERSONAS if by_persona[n][p]},
                               "markers": {m: {"ok": a, "of": b} for m, (a, b) in sorted(marks[n].items())},
                               "never_violations": never[n]}
    for k in ("guess", "check"):
        res["paired"][k] = {f"{a}->{b}": paired_diff(per[k][a], per[k][b], seed)
                            for a, b in system_pairs(list(systems)) if per[k][a] and per[k][b]}
    return res


def user_agreement(path, key_sessions: dict, guess: dict, check: dict) -> dict | None:
    """Độ khớp người dùng – Claude trên các phiên người dùng đã chấm (đoán tính cách, đạt hay không)."""
    if not path.exists():
        return None
    vn = {"noi nong": "angry", "lo lang": "anxious", "luon leo": "sly", "de tinh": "easygoing"}
    rows = [r for r in csv.reader(path.open(encoding="utf-8-sig"))][1:]
    done = [r for r in rows if r[3].strip()]
    if not done:
        return None
    g_same = c_same = c_n = 0
    for r in done:
        sid = r[1]
        g_item = next(i for i, v in key_sessions.items() if i[0] == "G" and v == (sid, "base"))
        p_item = next(i for i, v in key_sessions.items() if i[0] == "P" and v == (sid, "base"))
        g_same += vn.get(r[3].strip().lower()) == guess.get(g_item, [None])[0]
        if r[5].strip() and p_item in check:
            c_n += 1
            c_same += (r[5].strip().lower() == "co") == check[p_item]["pass"]
    return {"sessions": len(done), "guess_agree": g_same, "pass_agree": c_same, "pass_of": c_n}


def main() -> None:
    """Ghi phiếu (lần đầu), tính xưng hô tự động, gộp số Claude chấm và người dùng chấm nếu đã có."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    pc = cfg["finetune"]["persona_check"]
    ft_dir = ROOT / cfg["finetune"]["out_dir"]
    base_dir = ROOT / cfg["baseline"]["out_dir"] / cfg["sim"]["model"].replace(":", "-")
    skels = {s["session_id"]: s for s in map(json.loads, (ROOT / cfg["paths"]["eval_dir"] / "sessions.jsonl")
                                             .read_text(encoding="utf-8").splitlines())}
    markers = yaml.safe_load((ROOT / "configs/eval/persona_markers.yaml").read_text(encoding="utf-8"))
    tag = cfg["finetune"]["score"]["tag"]
    paths = {"C": base_dir / "C"} | {system_name(d.name): d / "eval" / "FT" for d in sorted(ft_dir.iterdir())
                                     if (d / "eval" / "FT").is_dir() and not d.name.endswith("-thu")}
    systems = {n: load_system(paths[n]) for n in pc["systems"]}
    # Xưng hô đo tự động nên tính cả mốc C dù phiếu chấm không có mốc C.
    pron_systems = {n: load_system(paths[n]) for n in dict.fromkeys(["C", *pc["systems"]])}
    out_dir = ft_dir / f"persona{tag}"

    chosen = pick_sessions(skels, markers, pc["per_persona"])
    if args.force or not (out_dir / "key.json").exists():
        for p in out_dir.glob("*_verdicts.txt"):
            p.unlink()
        write_sheets(systems, skels, markers, chosen, pc, out_dir, cfg)
        print("đã ghi phiếu ->", out_dir)
    key = json.loads((out_dir / "key.json").read_text(encoding="utf-8"))

    pron = {n: {sid: pronoun_stability(rows) for sid, rows in pron_systems[n].items()} for n in pron_systems}
    res = {"systems": list(systems), "sessions": chosen,
           "applicable_markers": {sid: [m["id"] for m in markers[skels[sid]["card"]["persona"]]
                                        if applies(m["applies"], skels[sid])] for sid in chosen},
           "pronoun": {n: {"ok": rate([(int(x["ok"]), 1) for x in pron[n].values()], cfg["seed"]),
                           "ok_by_persona": {p: rate([(int(x["ok"]), 1) for sid, x in pron[n].items()
                                                      if skels[sid]["card"]["persona"] == p], cfg["seed"])
                                             for p in PERSONAS},
                           "sessions_changes_gt2": sum(x["changes"] > 2 for x in pron[n].values()),
                           "mixed_messages": sum(x["mixed"] for x in pron[n].values()),
                           "sessions_tao_again": sum(x["tao_again"] for x in pron[n].values())} for n in pron}}
    res["pronoun_paired"] = {f"{a}->{b}": paired_diff({s: (int(x["ok"]), 1) for s, x in pron[a].items()},
                                                     {s: (int(x["ok"]), 1) for s, x in pron[b].items()}, cfg["seed"])
                             for a, b in system_pairs(list(pron))}

    guess = read_verdicts(out_dir / "guess_verdicts.txt")
    check = read_verdicts(out_dir / "check_verdicts.txt")
    res |= score(systems, skels, markers, key, guess, check, cfg["seed"])
    passed = {i: {"pass": all(marker_results(v, skels[key[i]["session"]], markers, i).values())} for i, v in check.items()}
    res["user_agreement"] = user_agreement(out_dir / "phieu-nguoi-dung.csv",
                                           {i: (v["session"], v["system"]) for i, v in key.items()}, guess, passed)
    print(f"đoán mù đã chấm {len(guess)}/{len(chosen) * len(systems)}, danh sách dấu hiệu {len(check)}")

    out = ROOT / cfg["paths"]["reports_data"] / f"step-06{tag}-persona.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    fig = {n: {"guess": res["guess"].get(n, {}).get("accuracy"), "check": res["check"].get(n, {}).get("pass"),
               "pron": res["pronoun"][n]["ok"]} for n in systems}
    if res["guess"] and res["check"]:
        plot_compare(fig, ["guess", "check", "pron"],
                     ["Đoán mù đúng tính cách\n(20 phiên)", "Đạt danh sách dấu hiệu\n(20 phiên)",
                      "Xưng hô ổn định\n(68 phiên, tự động)"],
                     list(systems), "Giữ tính cách cả phiên: " + ", ".join(systems), "% phiên (khoảng tin cậy 95%)",
                     ROOT / "reports" / "figures" / f"step-06{tag}-tinh-cach.png")
    for n in pron:
        p = res["pronoun"][n]
        print(f"{n}: xưng hô ổn định {p['ok']['n']}/{p['ok']['of']} phiên, đổi > 2 lần {p['sessions_changes_gt2']}, "
              f"tin trộn {p['mixed_messages']}, quay lại tao {p['sessions_tao_again']}")
    print("->", out)


if __name__ == "__main__":
    main()
