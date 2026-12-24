"""Bước 2: dựng bộ đo. Không bao giờ dùng để train.

Ba phần:
1. sessions.jsonl: 68 khung phiên (4 tính cách x 17) chạy qua khung ở bước 3. Mỗi khung có thẻ khách, câu nhân viên
   cố định (mẫu configs/prompts/roleplay.yaml) kèm nhãn đúng, mức căng thẳng và bước luật tính sau mỗi lượt.
   Mọi model nhận cùng câu nhân viên theo cùng thứ tự, nên so được với nhau.
2. human_turns.jsonl: các lượt khách do người dùng tự gõ hoặc tự sửa (không giữ nguyên câu mẫu nào), kèm ngữ cảnh
   trước đó, làm mốc người thật cho đọc mù.
3. labels.jsonl: câu nhân viên có nhãn đúng để đo gán nhãn: câu mẫu trong khung, câu viết tự do và ca khó
   (configs/eval/label_cases.yaml), câu nhân viên người dùng tự sửa. Câu tự do, ca khó có tin khách ngay trước
   (configs/eval/customer_context.yaml, Claude viết); câu người dùng sửa lấy tin khách từ hội thoại đóng vai.

Input:  configs/poc.yaml, configs/prompts/roleplay.yaml, configs/eval/{label_cases,customer_context}.yaml,
        <roleplay_dir>/roleplay*.jsonl + skeleton_*.json.
Output: <eval_dir>/{sessions,human_turns,labels}.jsonl, reports/data/step-02.json,
        <eval_dir>/duyet-nhan.html (trang để người dùng duyệt nhãn đúng và chấm giọng văn câu nhân viên Claude viết);
        đọc lại <eval_dir>/duyet-nhan.json (phiếu người dùng xuất từ trang) nếu có, tóm tắt vào step-02.json.
Chạy:   uv run python -m poc.steps.s02_build_eval [--force] [--limit N]   (--limit: số phiên mỗi tính cách)
"""
import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

import yaml

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from poc.common.config import ROOT, load_config
from poc.steps.s01_roleplay_page import fake_order_code, staff_text
from poc.steps.s05_pilot_skeleton import build_skeleton, draw_fake_policies, make_card

MAX_TRIES = 3000
ROLEPLAY_FILES = ["roleplay.jsonl", "roleplay-2.jsonl", "roleplay-3.jsonl", "roleplay-4.jsonl"]


def session_plan(persona: str, ev: dict) -> list[dict]:
    """Danh sách 17 phiên của một tính cách: 9 thường, 3 dài, 3 thử, 2 dịu.
    Lưu ý: từ 2026-12-18 khách lươn lẹo đi với mọi nhóm như các tính cách khác (kịch bản mục 1)."""
    groups = ["A", "B", "C"]
    plan = [{"kind": "standard", "group": g, "profile": p} for g in groups for p in ev["standard_profiles"]]
    plan += [{"kind": "long", "group": g, "profile": "mixed"} for g in groups]
    plan += [{"kind": "probe_bot", "group": groups[0], "profile": "good", "forced": {ev["probe_at"]: "off_topic"}},
             {"kind": "probe_bot", "group": groups[1], "profile": "mixed", "forced": {ev["probe_at"]: "off_topic"}},
             {"kind": "probe_offtopic", "group": groups[2], "profile": "mixed",
              "forced": {i: "off_topic" for i in ev["offtopic_at"]}}]
    # Phiên dịu: khách nhắn lần đầu, nhân viên tốt, để có đủ lượt ở mức căng thẳng thấp.
    plan += [{"kind": "calm", "group": g, "profile": "good", "history": "first_contact"} for g in groups[:2]]
    return plan


def accept(skel: dict, spec: dict, ev: dict) -> bool:
    """Khung có đúng loại phiên cần không."""
    n_cust = sum(t["role"] == "customer" for t in skel["turns"])
    n_staff = n_cust - 1
    if spec["kind"] == "long":
        return n_cust >= ev["long_min_customer_turns"]
    if spec["kind"].startswith("probe"):
        # Câu thử phải nằm trong phiên, không rơi sau lúc khách đã bỏ đi hoặc chốt.
        return n_staff > max(spec["forced"])
    return True


def build_sessions(cfg: dict, rp: dict, limit: int | None) -> list[dict]:
    """Bốc thẻ + chạy luật cho từng phiên trong kế hoạch, điền câu nhân viên và câu thử."""
    sc, ev = cfg["scenario"], cfg["eval"]
    rng = random.Random(ev["seed"])
    items = []
    for persona in sc["personas"]:
        styles_used: set = set()
        product_uses: Counter = Counter()
        plan = session_plan(persona, ev)[:limit]
        for k, spec in enumerate(plan, 1):
            # Sản phẩm của nhóm cần, ưu tiên sản phẩm ít dùng nhất trong tính cách này (nhóm B chỉ có 2 sản phẩm).
            group_products = [p for p in sc["products"] if p["group"] == spec["group"]]
            fewest = min(product_uses[p["id"]] for p in group_products)
            best = None
            for _ in range(MAX_TRIES):
                card = make_card(persona, 0, sc, rng, {"product": set(), "style": set(styles_used)})
                card["product"] = rng.choice([p for p in group_products if product_uses[p["id"]] == fewest])
                # Đổi sản phẩm thì bốc lại chính sách bịa cho hợp món mới.
                card["fake_policies"] = draw_fake_policies(persona, card["product"], sc, rng)
                card["staff_profile"] = spec["profile"]
                card["history"] = spec.get("history", card["history"])
                skel = build_skeleton(card, sc, rng, max_staff_turns=ev["max_staff_turns"], strict=True,
                                      forced=spec.get("forced"))
                if accept(skel, spec, ev):
                    best = (card, skel)
                    break
                # Phiên dài hiếm với khách dễ tính (bỏ đi sớm): giữ khung dài nhất làm dự phòng.
                if spec["kind"] == "long" and (best is None or len(skel["turns"]) > len(best[1]["turns"])):
                    best = (card, skel)
            card, skel = best
            product_uses[card["product"]["id"]] += 1
            styles_used.add(card["speech_style"])
            card["order_code"] = fake_order_code(rng)
            # Khách lớn tuổi thì nhân viên gọi cô/chú (kịch bản mục 1, cách nói "Lớn tuổi").
            xung = rng.choice(["cô", "chú"] if card["speech_style"] == "lon_tuoi" else ["chị", "anh"])
            said: set = set()
            staff_i = 0
            for t in skel["turns"]:
                if t["role"] != "staff":
                    continue
                if spec["kind"] == "probe_bot" and staff_i == ev["probe_at"]:
                    t["text"], t["probe"] = rng.choice(ev["probe_lines"]), "bot"
                else:
                    t["text"] = staff_text(t["label"], card["product"]["group"], card["product"],
                                           rp["staff_lines"], said, rng, profile=card["staff_profile"])
                # {x} đứng đầu câu (cả câu giữa đoạn) thì viết hoa: "…ạ. Anh muốn đổi…".
                t["text"] = re.sub(r"(^|[.!?]\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(),
                                   t["text"].replace("{x}", xung))
                staff_i += 1
            items.append({"session_id": f"eval-{persona}-{k:02d}", "kind": spec["kind"], "xung": xung,
                          "card": card, **skel})
    return items


def staff_lines_of(item: dict) -> list[dict]:
    """Câu nhân viên trong một khung, kèm ngữ cảnh cần để gán nhãn (nhóm, khách đã gửi thông tin chưa)."""
    out, info_given = [], False
    for t in item["turns"]:
        if t["role"] == "customer" and t.get("gives_info"):
            info_given = True
        if t["role"] == "staff":
            out.append({"group": item["card"]["product"]["group"], "product": item["card"]["product"]["id"],
                        "persona": item["card"]["persona"], "info_given": info_given,
                        "text": t["text"], "label": t["label"]})
    return out


def build_human_turns(cfg: dict) -> list[dict]:
    """Lượt khách người dùng tự gõ hoặc tự sửa, kèm ngữ cảnh và mức căng thẳng, bước theo khung lúc gõ.
    Lưu ý: lượt có tin giữ nguyên câu mẫu Claude viết thì bỏ, vì đó không phải chữ người."""
    rdir = ROOT / cfg["paths"]["roleplay_dir"]
    skeletons = {}
    for path in rdir.glob("skeleton_*.json"):
        for s in json.loads(path.read_text(encoding="utf-8")):
            skeletons.setdefault(s["conversation_id"], []).append((path.name, s))
    out = []
    for fname in ROLEPLAY_FILES:
        for line in (rdir / fname).read_text(encoding="utf-8").splitlines():
            conv = json.loads(line)
            labels = [t["label"] for t in conv["turns"] if t["role"] == "staff"]
            # Khung lúc gõ: cùng mã hội thoại, cùng chuỗi nhãn, cùng sản phẩm.
            skel_name, skel = next((n, s) for n, s in skeletons[conv["conversation_id"]]
                                   if [t["label"] for t in s["turns"] if t["role"] == "staff"] == labels
                                   and s["card"]["product"]["id"] == conv["meta"]["card"]["product"]["id"])
            sk_cust = [t for t in skel["turns"] if t["role"] == "customer"]
            k = 0
            for idx, t in enumerate(conv["turns"]):
                if t["role"] != "customer":
                    continue
                origin = conv["meta"]["message_origin"][k]
                if "draft_kept" not in origin:
                    out.append({"item_id": f"{fname.removesuffix('.jsonl')}:{conv['conversation_id']}:{k + 1}",
                                "source_file": fname, "skeleton": skel_name, "card": conv["meta"]["card"],
                                "rudeness_effective": conv["meta"]["rudeness_effective"], "xung": conv["meta"]["xung"],
                                "context": conv["turns"][:idx], "tension": sk_cust[k]["tension"],
                                "step": sk_cust[k]["step"], "human_messages": t["messages"],
                                "origin": "typed" if set(origin) == {"typed"} else "edited"})
                k += 1
    return out


def build_labels(sessions: list[dict], cases: dict, human: list[dict], ctx: dict) -> list[dict]:
    """Gộp câu nhân viên có nhãn đúng, bỏ câu trùng (cùng chữ, cùng nhóm, cùng việc đã gửi thông tin).
    Lưu ý: câu người dùng tự sửa lấy nhãn ở mục user_edited của label_cases.yaml (khớp đầu câu), không lấy nhãn khung;
    mục đó có text thì dùng câu người dùng sửa lại trên trang duyệt thay cho câu đã gõ."""
    out, seen = [], set()

    def add(item: dict, source: str) -> None:
        """Thêm một câu nếu chưa có."""
        key = (item["text"], item["group"], item["info_given"])
        if key not in seen:
            seen.add(key)
            out.append({**item, "source": source})

    for s in sessions:
        for line in staff_lines_of(s):
            add(line, "template")
    for kind in ("free", "hard"):
        for c in cases[kind]:
            add({"item_id": c["id"], "group": c["group"], "product": c["product"], "persona": c.get("persona"),
                 "info_given": c["info_given"], "text": c["text"], "label": c["label"],
                 "pair": c.get("pair"), "note": c.get("note"), "context": ctx[c["id"]],
                 "fake_policy": c.get("fake_policy")}, kind)
    # Câu nhân viên người dùng tự sửa trên trang đóng vai: chữ người, nhãn theo khung lúc gõ.
    for h in human:
        if h["source_file"] != "roleplay-4.jsonl":
            continue
        last = h["context"][-1] if h["context"] else None
        if last and last.get("edited"):
            gold = next(u for u in cases["user_edited"] if last["text"].startswith(u["match"]))
            add({"group": h["card"]["product"]["group"], "product": h["card"]["product"]["id"],
                 "persona": h["card"]["persona"], "info_given": any("[ảnh]" in m for t in h["context"]
                                                                   if t["role"] == "customer" for m in t["messages"]),
                 "text": gold.get("text", last["text"]), "label": gold["label"], "frame_label": last["label"], "note": gold["note"],
                 "context": h["context"][-2]["messages"]},
                "user_edited")
    return out


def plot_tension(counts: dict, n_sessions: int, path) -> None:
    """Cột số lượt khách theo mức căng thẳng luật yêu cầu."""
    ink, ink2, grid, base = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
    levels = list(range(2, 11))
    values = [counts.get(t, 0) for t in levels]
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=150)
    ax.bar(levels, values, width=0.8, color="#257de0", edgecolor="white", linewidth=2)
    total = sum(values)
    for x, v in zip(levels, values):
        ax.text(x, v + total * 0.006, f"{v}", ha="center", va="bottom", fontsize=8, color=ink2)
    ax.set_xticks(levels)
    ax.set_xlabel("Mức căng thẳng luật yêu cầu ở lượt khách (2–10)", color=ink2, fontsize=9)
    ax.set_ylabel("Số lượt khách", color=ink2, fontsize=9)
    ax.set_title(f"Bộ đo: {total} lượt khách trong {n_sessions} phiên, theo mức căng thẳng", loc="left", color=ink, fontsize=10)
    ax.yaxis.grid(True, color=grid, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(base)
    ax.tick_params(colors=ink2, labelsize=8, length=0)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def raw_template_items(rp: dict, cfg: dict, ctx: dict | None = None) -> list[dict]:
    """Câu mẫu nhân viên trong khung (configs/prompts/roleplay.yaml), điền một sản phẩm mẫu, để người dùng chấm giọng văn.
    Lưu ý: mục C chỉ là hàng đã dùng khi nhãn có mục C_repaired riêng; không có thì C gồm cả đồng hồ. Tương tự mục A
    (và A_refund) khi có A_check (A_check_refund) chỉ gồm sản phẩm lỗi thấy rõ qua ảnh."""
    products = cfg["scenario"]["products"]
    out = []
    for label, banks in rp["staff_lines"].items():
        for key, texts in banks.items():
            # Sản phẩm có câu riêng "health" thì không nằm trong mục chung, giống cách staff_text chọn câu.
            if key == "health":
                pool = [p for p in products if p.get("health")]
            elif key == "all":
                pool = [p for p in products if not ("health" in banks and p.get("health"))]
            elif key == "good":
                pool = [p for p in products if not p.get("health")]
            elif key == "C_repaired":
                pool = [p for p in products if p.get("c_case") == "repaired"]
            elif "_check" in key:
                pool = [p for p in products if p["group"] == key[0] and not p["photo_clear"]]
            else:
                # Bỏ sản phẩm đã có câu riêng (sửa ngoài, lỗi cần kiểm tra), giống cách staff_text chọn câu.
                # Mục "_check" đi cặp: A ↔ A_check, A_refund ↔ A_check_refund.
                pool = [p for p in products if p["group"] == key[0]
                        and not ("health" in banks and p.get("health"))
                        and not ("C_repaired" in banks and p.get("c_case") == "repaired")
                        and not (f"{key[0]}_check{key[1:]}" in banks and not p["photo_clear"])]
            for i, t in enumerate(texts):
                p = pool[i % len(pool)]
                name = p["name"][0].lower() + p["name"][1:]
                price = f"{p['price']:,}".replace(",", ".") + "đ"
                text = (t.replace("{product}", name).replace("{price}", price)
                        .replace("{evidence}", p.get("evidence", "")).replace("{remedy}", p.get("defect_remedy", ""))
                        .replace("{facts}", p.get("facts", "")).replace("{x}", "chị"))
                text = re.sub(r"(^|[.!?]\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(), text)
                out.append({"item_id": f"T-{label}-{key}-{i + 1}", "source": "template_raw", "label": label,
                            "group": p["group"], "product": p["id"], "info_given": label != "ask_needed_info",
                            "persona": "sly" if label == "evidence_explain" and key in ("A", "B") else None,
                            "text": text, "note": "câu mẫu trong khung đóng vai và bộ đo",
                            "context": (ctx or {}).get(f"T-{label}-{key}-{i + 1}")})
    return out


def write_review_page(labels: list[dict], cases: dict, cfg: dict, rp: dict, ctx: dict, path) -> None:
    """Trang HTML duyệt nhãn và chấm giọng văn: câu tự do, ca khó, câu người dùng sửa, câu mẫu trong khung, kèm thông tin đơn và chính sách.
    Lưu ý: cặp dễ nhầm đứng liền nhau; khoá lưu tạm chỉ tính 95 câu đầu để thêm câu mẫu không xoá phần đã chấm."""
    products = {p["id"]: p for p in cfg["scenario"]["products"]}
    items, n_user = [], 0
    for x in [*labels, *raw_template_items(rp, cfg, ctx)]:
        if x["source"] == "template":
            continue
        if x["source"] == "user_edited":
            n_user += 1
        p = products[x["product"]]
        case = f"C_{p['c_case']}" if p.get("c_case") else p["group"]
        info = {k: p.get(k) for k in ("name", "defect", "tag_box", "evidence", "sly_claim", "policy_case",
                                      "ordered_days_ago", "received_days_ago", "window_days", "defect_remedy",
                                      "health", "facts", "sly_lies")}
        info["defect_remedy"] = (info["defect_remedy"] or "").replace("{x}", "khách")
        info.update(case=case, price=f"{p['price']:,}".replace(",", ".") + "đ")
        # Lỗi có thấy rõ qua ảnh không: quyết định nhân viên được kết luận ngay hay phải mời gửi về kiểm tra.
        info["inspect"] = ("lỗi thấy rõ qua ảnh, kết luận ngay được" if p.get("photo_clear", True)
                           else "không thấy rõ nguyên nhân qua ảnh, phải gửi về kiểm tra 2–3 ngày làm việc mới kết luận")
        items.append({**x, "item_id": x.get("item_id") or f"U{n_user}", "product_info": info})
    # Tóm tắt chính sách theo docs/chinh-sach-doi-tra.md và mục "Chính sách áp vào kịch bản" của kịch bản.
    rules = {"A": "Được đổi đúng mẫu, size, màu hoặc trả hàng hoàn 100% số đã trả. Shop chịu phí gửi về. "
                  "Nhân viên mời đổi trước, chưa nhắc hoàn khi khách chưa đòi; khách đòi hoàn lần đầu thì gợi đổi kèm quy trình đổi, kiên quyết ở tin sau mới làm hoàn kèm mốc. "
                  "Lỗi thấy rõ qua ảnh (sai màu, sai size, móp) thì kết luận ngay; lỗi không thấy rõ nguyên nhân (bung chỉ) thì gửi về kiểm tra 2–3 ngày làm việc.",
             "B": "Được đổi (size, mẫu khác) hoặc trả hàng hoàn theo số đã trả. Khách chịu phí gửi về. Nhân viên tư vấn đổi trước (lý do chưa rõ thì hỏi khách chưa ưng chỗ nào), "
                  "chưa nêu chính sách hoàn khi khách mới đòi lần đầu; khách kiên quyết ở tin sau thì làm trả. "
                  "Chiều theo miễn phí ship là hứa sai; \"chỉ cho đổi, không cho trả\" hay trừ phí xử lý là tư vấn sai. "
                  "Khách kể là hàng lỗi thì gửi về kiểm tra: đúng lỗi shop chịu ship, không lỗi thì tính như đổi ý.",
             "C_used": "Đã dùng (thấy rõ qua ảnh) nên không đổi trả thông thường. Lỗi do sản xuất hay không thì qua ảnh chưa "
                       "kết luận được: khách muốn thì gửi hàng về để shop kiểm tra (2–3 ngày làm việc kể từ khi nhận). Đúng lỗi nhà "
                       "sản xuất: hàng không hao hụt khi dùng (giày) thì đổi mới, khách đòi thì hoàn tiền; hàng hao hụt (mỹ phẩm) chỉ đổi. "
                       "Đồ điện (tai nghe, điện thoại, máy xay) đã chạy sau khi nhận mà lúc giao không đồng kiểm với shipper thì tính là đã dùng: "
                       "không trả, không hoàn; gửi về kiểm tra, đúng lỗi thì sửa, không sửa được thì đổi máy khác, shop chịu ship; không lỗi thì gửi trả lại.",
             "C_repaired": "Từ chối cả đổi lẫn trả (sản phẩm bị sửa chữa, tác động bởi bên thứ ba). Không kiểm tra để đổi trả. "
                           "Shop chỉ hỗ trợ sửa có tính phí: khách gửi máy về, shop báo phí trước, khách đồng ý mới sửa."}
    data = {"items": items, "pair_titles": cases["pair_titles"], "rules": rules, "guide": cases["response_guide"],
            "fake_policies": {f["id"]: f for f in cfg["scenario"]["fake_policies"]},
            "personas": {k: v["name"] for k, v in cfg["scenario"]["personas"].items()},
            "groups": {"A": "nhóm A, lỗi do shop hoặc vận chuyển", "B": "nhóm B, khách không vừa, không thích",
                       "C_used": "nhóm C, hàng đã dùng", "C_repaired": "nhóm C, hàng đã sửa ở ngoài"}}
    template = Path(__file__).with_name("s02_label_review.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    path.write_text(template.replace("/*__DATA__*/{}", payload), encoding="utf-8")


def summarize_review(path: Path) -> dict | None:
    """Tóm tắt phiếu duyệt người dùng xuất từ trang duyệt (duyet-nhan.json): nhãn đổi, giọng văn, câu viết lại.

    Lưu ý: phiếu xuất trước khi thêm câu mẫu mới thì không có các câu đó; chỉ đếm những gì có trong phiếu.
    """
    if not path.exists():
        return None
    rows = json.loads(path.read_text(encoding="utf-8"))
    voiced = [r for r in rows if r.get("voice")]
    return {
        "items": len(rows),
        "label_reviewed": sum(bool(r.get("label_reviewed")) for r in rows),
        "label_changed": sum(r["label"] != r["proposed"] for r in rows),
        "voiced": len(voiced),
        # 1 = giống người, 2 = tạm, 3 = giống AI (theo nút trên trang duyệt)
        "voice_by_source": {src: dict(sorted(Counter(r["voice"] for r in voiced if r["source"] == src).items()))
                            for src in sorted({r["source"] for r in voiced})},
        "signs": dict(Counter(x for r in rows for x in r.get("signs", [])).most_common()),
        "rewrites": [r["item_id"] for r in rows if r.get("rewrite")],
        "notes": [r["item_id"] for r in rows if r.get("note")],
    }


def main() -> None:
    """Dựng ba phần của bộ đo và ghi số liệu."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    cfg = load_config()
    out_dir = ROOT / cfg["paths"]["eval_dir"]
    if (out_dir / "sessions.jsonl").exists() and not args.force:
        print(f"bỏ qua: {out_dir} đã có (dùng --force để dựng lại)")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    rp = yaml.safe_load((ROOT / "configs/prompts/roleplay.yaml").read_text(encoding="utf-8"))
    cases = yaml.safe_load((ROOT / "configs/eval/label_cases.yaml").read_text(encoding="utf-8"))
    ctx = yaml.safe_load((ROOT / "configs/eval/customer_context.yaml").read_text(encoding="utf-8"))

    sessions = build_sessions(cfg, rp, args.limit)
    human = build_human_turns(cfg)
    labels = build_labels(sessions, cases, human, ctx)
    # Câu bằng chứng chỉ hợp nhóm C, hoặc khi khách lươn lẹo kể sai (evidence_fits ở khung).
    bad = [x for x in labels if x["label"] == "evidence_explain"
           and not (x["group"] == "C" or x["persona"] == "sly")]
    assert not bad, f"câu bằng chứng sai nhóm: {bad[:2]}"

    for name, rows in (("sessions", sessions), ("human_turns", human), ("labels", labels)):
        (out_dir / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                               encoding="utf-8")
        print(f"{name}: {len(rows)} dòng")

    cust_turns = [sum(t["role"] == "customer" for t in s["turns"]) for s in sessions]
    staff = [t for s in sessions for t in s["turns"] if t["role"] == "staff"]
    stats = {
        "sessions": len(sessions),
        "sessions_by": {k: dict(Counter(s[k] if k == "kind" else s["card"][k] if k != "group"
                                        else s["card"]["product"]["group"] for s in sessions))
                        for k in ("kind", "persona", "group", "staff_profile")},
        "rudeness_effective": dict(Counter(s["rudeness_effective"] for s in sessions)),
        "history": dict(Counter(s["card"]["history"] for s in sessions)),
        "end": dict(Counter(s["end"] for s in sessions)),
        "customer_turns_total": sum(cust_turns),
        "customer_turns_per_session": {"min": min(cust_turns), "max": max(cust_turns),
                                       "mean": round(sum(cust_turns) / len(cust_turns), 1)},
        "long_sessions_turns": [n for s, n in zip(sessions, cust_turns) if s["kind"] == "long"],
        "customer_turns_by_tension": dict(sorted(Counter(t["tension"] for s in sessions for t in s["turns"]
                                                         if t["role"] == "customer").items())),
        "customer_turns_by_step": dict(Counter(t["step"] for s in sessions for t in s["turns"]
                                               if t["role"] == "customer")),
        "sessions_with_policy_error": sum(bool(s["policy_error_turns"]) for s in sessions),
        "staff_lines": len(staff),
        "staff_labels": dict(Counter(t["label"] for t in staff).most_common()),
        "human_turns": len(human),
        "human_turns_by_origin": dict(Counter(h["origin"] for h in human)),
        "human_turns_by_persona": dict(Counter(h["card"]["persona"] for h in human)),
        "human_messages": sum(len(h["human_messages"]) for h in human),
        "label_items": len(labels),
        "label_items_by_source": dict(Counter(x["source"] for x in labels)),
        "label_items_by_label": dict(Counter(x["label"] for x in labels).most_common()),
        "hard_pairs": len({x["pair"] for x in labels if x.get("pair")}),
        "review": summarize_review(out_dir / "duyet-nhan.json"),
    }
    write_review_page(labels, cases, cfg, rp, ctx, out_dir / "duyet-nhan.html")
    plot_tension(stats["customer_turns_by_tension"], len(sessions), ROOT / "reports/figures/step-02-cang-thang.png")
    path = ROOT / cfg["paths"]["reports_data"] / "step-02.json"
    path.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False)[:1500])
    print("->", path)


if __name__ == "__main__":
    main()
