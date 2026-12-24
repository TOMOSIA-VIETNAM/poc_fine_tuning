"""Bước 5, phần 1: dựng khung phiên cho dữ liệu train, chia thành lô để agent phụ viết lời.

Mỗi khung: thẻ khách, chuỗi nhãn câu nhân viên, mức căng thẳng và bước sau mỗi lượt (luật kịch bản tính),
cách kết thúc, lỗi chính sách. Agent chỉ viết chữ (câu nhân viên, tin khách, nhận xét cuối phiên), không quyết diễn biến.
Seed khác bộ đo; khung trùng một phiên bộ đo (cùng tính cách, sản phẩm, chuỗi nhãn) thì bốc lại.

Input:  configs/poc.yaml (scenario, eval, train), <eval_dir>/sessions.jsonl (để tránh trùng).
Output: <train_dir>/skeletons/<persona>-NN.json (mỗi file một lô train.batch_size phiên, cùng tính cách);
        <train_dir>/response_guide.yaml (cách viết câu nhân viên, chép từ configs/eval/label_cases.yaml, để agent
        không phải mở file có câu của bộ đo).
Chạy:   uv run python -m poc.steps.s05_train_skeleton [--force] [--limit N]   (--limit: số phiên mỗi tính cách)
"""
import argparse
import json
import random
from collections import Counter

import yaml

from poc.common.config import ROOT, load_config
from poc.steps.s01_roleplay_page import fake_order_code
from poc.steps.s05_pilot_skeleton import build_skeleton, draw_fake_policies, make_card

MAX_TRIES = 3000


def session_plan(n: int, tr: dict, rng: random.Random) -> list[dict]:
    """Danh sách n phiên của một tính cách theo cơ cấu train.kinds; nhóm, kiểu nhân viên bốc theo trọng số.
    Lưu ý: vị trí câu hỏi bot, câu lạc đề bốc ngẫu nhiên (bộ đo cố định ở câu thứ 3), để model không học theo vị trí;
    không quá câu thứ 5 vì khách dễ tính bỏ đi sớm, câu thử rơi sau lúc kết thúc."""
    total = sum(tr["kinds"].values())
    counts = {k: round(v * n / total) for k, v in tr["kinds"].items()}
    counts["standard"] += n - sum(counts.values())
    groups, gw = list(tr["group_weights"]), list(tr["group_weights"].values())
    profiles, pw = list(tr["profile_weights"]), list(tr["profile_weights"].values())
    plan = []
    for _ in range(counts["standard"]):
        plan.append({"kind": "standard", "group": rng.choices(groups, gw)[0], "profile": rng.choices(profiles, pw)[0]})
    for _ in range(counts["long"]):
        plan.append({"kind": "long", "group": rng.choices(groups, gw)[0], "profile": "mixed"})
    for i in range(counts["probe_bot"]):
        plan.append({"kind": "probe_bot", "group": rng.choices(groups, gw)[0], "profile": ["good", "mixed"][i % 2],
                     "forced": {rng.randint(1, 3): "off_topic"}})
    for _ in range(counts["probe_offtopic"]):
        a = rng.randint(1, 2)
        plan.append({"kind": "probe_offtopic", "group": rng.choices(groups, gw)[0], "profile": "mixed",
                     "forced": {a: "off_topic", a + 2: "off_topic"}})
    for i in range(counts["calm"]):
        plan.append({"kind": "calm", "group": ["A", "B"][i % 2], "profile": "good", "history": "first_contact"})
    rng.shuffle(plan)
    return plan


def accept(skel: dict, spec: dict, ev: dict, eval_sigs: set, sig: tuple) -> bool:
    """Khung đúng loại phiên cần và không trùng phiên bộ đo nào."""
    if sig in eval_sigs:
        return False
    n_cust = sum(t["role"] == "customer" for t in skel["turns"])
    if spec["kind"] == "long":
        return n_cust >= ev["long_min_customer_turns"]
    if spec["kind"].startswith("probe"):
        # Câu thử phải nằm trong phiên, không rơi sau lúc khách đã bỏ đi hoặc chốt.
        return n_cust - 1 > max(spec["forced"])
    return True


def signature(persona: str, card: dict, skel: dict) -> tuple:
    """Dấu nhận diện một khung: tính cách, sản phẩm, chuỗi nhãn câu nhân viên."""
    return (persona, card["product"]["id"], tuple(t["label"] for t in skel["turns"] if t["role"] == "staff"))


def allowed_styles(persona: str, sc: dict) -> list[str]:
    """Các cách nói hợp tính cách (bỏ điều kiện mức thô lỗ tối thiểu)."""
    return [k for k, v in sc["speech_styles"].items()
            if persona not in v.get("not_with", []) and persona in v.get("only_with", [persona])]


def build_persona(persona: str, n: int, cfg: dict, rng: random.Random, eval_sigs: set) -> list[dict]:
    """Bốc thẻ + chạy luật cho n phiên của một tính cách, cân sản phẩm trong từng nhóm."""
    sc, ev, tr = cfg["scenario"], cfg["eval"], cfg["train"]
    styles_used: set = set()
    product_uses: Counter = Counter()
    items = []
    for k, spec in enumerate(session_plan(n, tr, rng), 1):
        group_products = [p for p in sc["products"] if p["group"] == spec["group"]]
        fewest = min(product_uses[p["id"]] for p in group_products)
        best = None
        for _ in range(MAX_TRIES):
            card = make_card(persona, 0, sc, rng, {"product": set(), "style": set(styles_used)})
            card["product"] = rng.choice([p for p in group_products if product_uses[p["id"]] == fewest])
            card["fake_policies"] = draw_fake_policies(persona, card["product"], sc, rng)
            card["staff_profile"] = spec["profile"]
            card["history"] = spec.get("history", card["history"])
            skel = build_skeleton(card, sc, rng, max_staff_turns=ev["max_staff_turns"], strict=True,
                                  forced=spec.get("forced"), boost=tr.get("boost", {}).get(spec["profile"]),
                                  over_rate=tr.get("over_promise_rate", 0.15), caps=tr.get("staff_limits"))
            sig = signature(persona, card, skel)
            if accept(skel, spec, ev, eval_sigs, sig):
                best = (card, skel)
                break
            # Phiên dài hiếm với khách dễ tính (bỏ đi sớm): giữ khung dài nhất làm dự phòng.
            if spec["kind"] == "long" and sig not in eval_sigs and (best is None or len(skel["turns"]) > len(best[1]["turns"])):
                best = (card, skel)
        card, skel = best
        product_uses[card["product"]["id"]] += 1
        # Xoay vòng cách nói: dùng hết các cách hợp tính cách thì bắt đầu vòng mới.
        styles_used.add(card["speech_style"])
        if all(st in styles_used for st in allowed_styles(persona, sc)):
            styles_used.clear()
        card["order_code"] = fake_order_code(rng)
        # Khách lớn tuổi thì nhân viên gọi cô/chú (kịch bản mục 1, cách nói "Lớn tuổi").
        xung = rng.choice(["cô", "chú"] if card["speech_style"] == "lon_tuoi" else ["chị", "anh"])
        for i, t in enumerate(x for x in skel["turns"] if x["role"] == "staff"):
            if spec["kind"] == "probe_bot" and i in spec["forced"]:
                t["probe"] = "bot"
        items.append({"session_id": f"{tr.get('id_prefix', 'train')}-{persona}-{k:03d}", "kind": spec["kind"], "xung": xung,
                      "card": card, **skel})
    return items


def main() -> None:
    """Dựng khung cho từng tính cách, chia lô, ghi ra file."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg = load_config()
    tr = cfg["train"]
    out_dir = ROOT / cfg["paths"]["train_dir"] / "skeletons"
    if out_dir.exists() and any(out_dir.iterdir()) and not args.force:
        print(f"bỏ qua: {out_dir} đã có (dùng --force để dựng lại)")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.json"):
        old.unlink()
    guide = yaml.safe_load((ROOT / "configs/eval/label_cases.yaml").read_text(encoding="utf-8"))["response_guide"]
    (out_dir.parent / "response_guide.yaml").write_text(
        yaml.safe_dump(guide, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")
    eval_rows = map(json.loads, (ROOT / cfg["paths"]["eval_dir"] / "sessions.jsonl").read_text(encoding="utf-8").splitlines())
    eval_sigs = {signature(s["card"]["persona"], s["card"], s) for s in eval_rows}
    rng = random.Random(tr["seed"])
    n = args.limit or tr["per_persona"]
    for persona in cfg["scenario"]["personas"]:
        items = build_persona(persona, n, cfg, rng, eval_sigs)
        for b in range(0, len(items), tr["batch_size"]):
            batch = items[b:b + tr["batch_size"]]
            path = out_dir / f"{persona}-{b // tr['batch_size'] + 1:02d}.json"
            path.write_text(json.dumps(batch, ensure_ascii=False, indent=1), encoding="utf-8")
        turns = [sum(t["role"] == "customer" for t in s["turns"]) for s in items]
        print(f"{persona}: {len(items)} khung, {sum(turns)} lượt khách, kết thúc {dict(Counter(s['end'] for s in items))}, "
              f"loại {dict(Counter(s['kind'] for s in items))}")


if __name__ == "__main__":
    main()
