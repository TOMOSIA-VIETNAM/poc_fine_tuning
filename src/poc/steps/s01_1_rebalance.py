"""Bước 1.1 — cân bằng lại tập train hdpl.

Bỏ cặp trích luật đã bị thay thế (mọi tập), gán chủ đề, rồi lấy mẫu train: chia đều 2 nhóm chủ đề (Lao động / Bảo hiểm),
trong mỗi lĩnh vực chia theo căn bậc hai số lượng mỗi chủ đề, giới hạn số cặp mỗi điều luật, không nhân bản.

Input : data/interim/hdpl_units.parquet (bước 1)
Output: data/processed/hdpl_balanced_{train,val,test}.parquet
        reports/data/step-01.1.json, reports/figures/step-01.1-*.png

Chạy: uv run python -m poc.steps.s01_1_rebalance [--limit 2000]
"""
import argparse
import collections
import math
import re

import matplotlib
import matplotlib.ticker
import pandas as pd

from poc.common.config import load_config, path
from poc.common.io import write_json

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CFG = load_config()["rebalance"]
SEED = load_config()["seed"]
AREA_CODE = {"LĐ": "Lao động - Tiền lương", "BH": "Bảo hiểm"}
PROVISION = re.compile(r"\bĐiều\s+(\d+)\s+((?:Bộ luật|Luật)\s+[A-ZĐ][^\d\n,;:.()\"“”]{2,60}?)\s+(?:năm\s+)?((?:19|20)\d{2})\b")

SERIES = ["#9c9c9c", "#257de0"]  # xám = trước, xanh = sau (palette dataviz đã validate)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def assign_topic(row) -> str:
    """Trả về "<nhóm>: <chủ đề>", nhóm là LĐ hoặc BH."""
    q = row.question.lower()
    for code, name, pattern in CFG["topics"]:
        if re.search(pattern, q):
            return f"{code}: {name}"
    for doc in row.docs:
        for prefix, (code, name) in CFG["topic_by_doc"].items():
            if doc.startswith(prefix):
                return f"{code}: {name}"
    return "LĐ: Khác" if row.area == AREA_CODE["LĐ"] else "BH: Khác"  # chỉ khi không xác định được, mới dùng nhãn TVPL


def provisions(answer: str) -> set[str]:
    flat = re.sub(r"\s+", " ", answer)
    return {f"Điều {m.group(1)} {m.group(2).strip()} {m.group(3)}" for m in PROVISION.finditer(flat)}


def sqrt_allocation(sizes: dict[str, int], total: int) -> dict[str, int]:
    """Chia `total` theo căn bậc hai kích thước: giảm tỉ trọng chủ đề lớn, tăng chủ đề nhỏ mà không cần nhân bản.
    Chủ đề không đủ mẫu thì lấy hết, phần thiếu chia lại cho các chủ đề còn dư."""
    alloc, remaining, open_topics = {}, total, dict(sizes)
    while open_topics and remaining > 0:
        w = {t: math.sqrt(n) for t, n in open_topics.items()}
        s = sum(w.values())
        share = {t: remaining * w[t] / s for t in open_topics}
        full = {t for t in open_topics if share[t] >= open_topics[t]}
        if not full:
            alloc.update({t: int(round(share[t])) for t in open_topics})
            break
        for t in full:
            alloc[t] = open_topics.pop(t)
            remaining -= alloc[t]
    return alloc


def sample_topic(group: pd.DataFrame, k: int, used: collections.Counter, cap: int) -> list[int]:
    # Câu hỏi do người dân tự viết hiếm (≈4% train) và gần với Test 2 nhất → ưu tiên lấy trước.
    order = pd.concat([group[group["question_style"] == "reader"].sample(frac=1, random_state=SEED),
                       group[group["question_style"] != "reader"].sample(frac=1, random_state=SEED)])
    picked = []
    # Lượt 1 chỉ nhận cặp mang điều luật chưa có trong mẫu → 3.000 cặp phủ được nhiều điều luật nhất; lượt 2 lấp phần còn thiếu.
    for first_pass in (True, False):
        for idx, provs in zip(order.index, order["provisions"]):
            if len(picked) == k:
                return picked
            if idx in picked or any(used[p] >= cap for p in provs):
                continue
            if first_pass and not any(used[p] == 0 for p in provs):
                continue
            used.update(provs)
            picked.append(idx)
    return picked


def main(limit: int | None) -> None:
    units = pd.read_parquet(path("interim") / "hdpl_units.parquet")
    units = units[units["split"].isin(["train", "val", "test"])].reset_index(drop=True)
    if limit:
        units = units.sample(n=limit, random_state=SEED).reset_index(drop=True)

    superseded = set(CFG["superseded_laws"])
    is_old = units["docs"].map(lambda d: bool(superseded & set(d)))
    old_by_split = units[is_old]["split"].value_counts().to_dict()
    units = units[~is_old].reset_index(drop=True)
    units["topic"] = units.apply(assign_topic, axis=1)
    units["group"] = units["topic"].str[:2]
    units["provisions"] = units["answer"].map(lambda a: sorted(provisions(a)))

    pool = units[units["split"] == "train"]
    used, picked, plan = collections.Counter(), [], {}
    for area, share in CFG["group_share"].items():
        area_pool = pool[pool["group"] == area]
        target = round(CFG["train_size"] * share)
        sizes = area_pool.groupby("topic").size().to_dict()
        alloc = sqrt_allocation(sizes, min(target, len(area_pool)))
        got = {}
        for topic, k in alloc.items():
            got[topic] = sample_topic(area_pool[area_pool["topic"] == topic], k, used, CFG["provision_cap"])
        # Giới hạn mỗi điều luật có thể làm vài chủ đề thiếu mẫu → bù bằng chủ đề còn dư trong cùng lĩnh vực.
        short = target - sum(map(len, got.values()))
        for topic in sorted(alloc, key=lambda t: -sizes[t]):
            if short <= 0:
                break
            rest = area_pool[(area_pool["topic"] == topic) & ~area_pool.index.isin(got[topic])]
            extra = sample_topic(rest, short, used, CFG["provision_cap"])
            got[topic] += extra
            short -= len(extra)
        plan[area] = {t: {"available": sizes[t], "planned": alloc[t], "picked": len(got[t])} for t in alloc}
        picked += [i for ids in got.values() for i in ids]

    balanced = pool.loc[picked]
    out = {"train": balanced, "val": units[units["split"] == "val"], "test": units[units["split"] == "test"]}
    if not limit:
        for name, df in out.items():
            df.to_parquet(path("processed") / f"hdpl_balanced_{name}.parquet", index=False)

    metrics = build_metrics(pool, balanced, out, old_by_split, plan)
    if limit:
        print(pd.DataFrame({"trước": metrics["topic_share_before"], "sau": metrics["topic_share_after"]}))
        return
    write_json(metrics, path("report_data") / "step-01.1.json")
    plot_all(metrics)
    print(pd.DataFrame({"trước %": metrics["topic_share_before"], "sau %": metrics["topic_share_after"]}).round(1))
    print({k: len(v) for k, v in out.items()})


def build_metrics(pool, balanced, out, old_by_split, plan) -> dict:
    pct = lambda s: (s.value_counts(normalize=True) * 100).round(1).to_dict()
    prov = lambda df: collections.Counter(p for ps in df["provisions"] for p in ps)
    before_prov, after_prov = prov(pool), prov(balanced)
    top_before = [p for p, _ in before_prov.most_common(15)]
    has_doc = lambda df, d: round(df["docs"].map(lambda x: d in x).mean() * 100, 1)
    return {
        "old_law_dropped_by_split": old_by_split,
        "sizes": {"train_pool": len(pool), **{k: len(v) for k, v in out.items()}},
        "test_by_area": out["test"]["area"].value_counts().to_dict(),
        "val_by_area": out["val"]["area"].value_counts().to_dict(),
        "group_share_before": pct(pool["group"]), "group_share_after": pct(balanced["group"]),
        "group_share_test": pct(out["test"]["group"]),
        "topic_share_before": pct(pool["topic"]), "topic_share_after": pct(balanced["topic"]),
        "topic_share_test": pct(out["test"]["topic"]),
        "plan": plan,
        "provisions_top15": [{"provision": p, "before": before_prov[p], "after": after_prov.get(p, 0)} for p in top_before],
        "max_per_provision_after": max(after_prov.values()) if after_prov else 0,
        "distinct_provisions": {"before": len(before_prov), "after": len(after_prov)},
        "blld2019_share": {"before": has_doc(pool, "Bộ luật Lao động 2019"), "after": has_doc(balanced, "Bộ luật Lao động 2019")},
        "reader_share": {"before": round((pool["question_style"] == "reader").mean() * 100, 1),
                         "after": round((balanced["question_style"] == "reader").mean() * 100, 1)},
        "answer_words_median": {"before": float(pool["answer_words"].median()), "after": float(balanced["answer_words"].median())},
    }


def style(ax, title, xlabel=None):
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)


def plot_all(m: dict) -> None:
    fig_dir = path("figures")
    vn = lambda v: f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")

    topics = sorted(set(m["topic_share_before"]) | set(m["topic_share_after"]),
                    key=lambda t: (t[:2], m["topic_share_before"].get(t, 0)))
    b = [m["topic_share_before"].get(t, 0) for t in topics]
    a = [m["topic_share_after"].get(t, 0) for t in topics]
    y = range(len(topics))
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.barh([i + 0.2 for i in y], b, height=0.4, color=SERIES[0], label="Trước (toàn bộ train, sau khi bỏ luật cũ)")
    ax.barh([i - 0.2 for i in y], a, height=0.4, color=SERIES[1], label="Sau (3.000 cặp đã cân bằng)")
    for i, (x1, x2) in enumerate(zip(b, a)):
        ax.text(x1, i + 0.2, f" {vn(x1)}%", va="center", fontsize=7, color=INK2)
        ax.text(x2, i - 0.2, f" {vn(x2)}%", va="center", fontsize=7, color=INK)
    ax.set_yticks(list(y), topics)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    style(ax, "Tỉ trọng chủ đề trong tập train trước và sau cân bằng", xlabel="Tỉ trọng trong tập train (%)")
    fig.tight_layout(); fig.savefig(fig_dir / "step-01.1-topics.png", dpi=150); plt.close(fig)

    rows = m["provisions_top15"][::-1]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    y = range(len(rows))
    ax.barh([i + 0.2 for i in y], [r["before"] for r in rows], height=0.4, color=SERIES[0], label="Trước (toàn bộ train)")
    ax.barh([i - 0.2 for i in y], [r["after"] for r in rows], height=0.4, color=SERIES[1], label="Sau (3.000 cặp)")
    for i, r in enumerate(rows):
        ax.text(r["before"], i + 0.2, f" {r['before']}", va="center", fontsize=7, color=INK2)
        ax.text(r["after"], i - 0.2, f" {r['after']}", va="center", fontsize=7, color=INK)
    cap = CFG["provision_cap"]
    ax.axvline(cap, color=INK, linestyle="--", linewidth=1)
    ax.text(cap, len(rows) - 0.4, f" giới hạn {cap} cặp/điều", fontsize=8, color=INK)
    ax.set_yticks(list(y), [r["provision"] for r in rows])
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    style(ax, "15 điều luật lặp nhiều nhất: số cặp trích trước và sau cân bằng", xlabel="Số cặp hỏi–đáp trích điều luật")
    fig.tight_layout(); fig.savefig(fig_dir / "step-01.1-provisions.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="chỉ lấy N cặp ngẫu nhiên để chạy thử")
    main(ap.parse_args().limit)
