"""Bước 1 — làm sạch dữ liệu hỏi đáp thuvienphapluat (hdpl) và chia train/val/test theo thời gian.

Input : data/raw/hdpl/documents-*.parquet (tải bằng huggingface_hub nếu chưa có)
Output: data/interim/hdpl_units.parquet      — mọi cặp hỏi–đáp sau làm sạch, cột `split` (train/val/test/unused)
        data/processed/hdpl_{train,val,test}.parquet
        reports/data/step-01.json, reports/data/step-01-samples.json, reports/figures/step-01-*.png

Chạy: uv run python -m poc.steps.s01_prepare_hdpl [--limit 300]
"""
import argparse
import collections
import glob
import hashlib
import re

import matplotlib
import matplotlib.ticker
import pandas as pd
import pyarrow.dataset as pads
from huggingface_hub import snapshot_download
from rapidfuzz import fuzz, process

from poc.common.config import load_config, path
from poc.common.io import write_json, write_step_metrics

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLUMNS = ["id", "url", "question", "answer", "area", "published_date"]

# Dòng rác của CMS/SEO: chú thích ảnh lặp lại tiêu đề, câu chốt SEO, quảng cáo chéo.
JUNK_LINE = re.compile(
    r"\(Hình từ Internet\)|^Vừa rồi là thông tin|^Trên đây là|chỉ mang tính(?: chất)? tham khảo|^Mới nhất:|^Xem thêm:|>>>|^\[\.\.\.\]$|^Lưu ý:$",
    re.I)
QUESTION_TAIL = re.compile(r"\s*[-–]?\s*Câu hỏi (?:của|từ)\b.*$", re.I | re.S)
QUESTION_PREFIX = re.compile(r"^\((?:PLO|TBTCO|VnExpress)\)\s*[-–]?\s*", re.I)
FIRST_PERSON = re.compile(r"^(tôi|em|chào|xin chào|cho (tôi|em|mình) hỏi|mình|công ty (tôi|em|mình)|chúng tôi|kính gửi|vợ chồng tôi)\b", re.I)
LEGAL_REF = re.compile(r"\bĐiều\s+\d+|\b(?:Bộ luật|Luật)\s+[A-ZĐ]|\b(?:Nghị định|Thông tư|Nghị quyết|Quyết định)\s+(?:số\s+)?\d+")
DOC_PATTERNS = [
    re.compile(r"\b((?:Bộ luật|Luật)\s+[A-ZĐ][^\d\n,;:.()\"“”]{2,60}?)\s+(?:năm\s+)?((?:19|20)\d{2})\b"),
    re.compile(r"\b((?:Nghị định|Thông tư|Nghị quyết|Quyết định)\s+(?:số\s+)?\d+/\d{4}/[A-ZĐ0-9\-]+)"),
]
# Hai luật đã bị thay thế trong giai đoạn dữ liệu — dùng để đo mức trộn luật cũ/mới.
LAW_VERSIONS = {"Bộ luật Lao động 2012": "cũ", "Bộ luật Lao động 2019": "mới",
                "Luật Bảo hiểm xã hội 2014": "cũ", "Luật Bảo hiểm xã hội 2024": "mới"}

SERIES = ["#257de0", "#f47230", "#00b894", "#9c9c9c"]  # palette dataviz đã validate; xám = không dùng
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def words(s: str) -> int:
    return len(s.split())


def load_articles(cfg: dict, limit: int | None) -> pd.DataFrame:
    raw = path("raw") / "hdpl"
    if not glob.glob(str(raw / "documents-*.parquet")):
        snapshot_download(cfg["repo_id"], repo_type="dataset", allow_patterns=[cfg["files_pattern"]], local_dir=raw)
    # Chỉ đọc cột cần + lọc lĩnh vực ngay lúc đọc: máy 8 GB RAM, đọc cả bảng sẽ tốn vài GB.
    dataset = pads.dataset(sorted(glob.glob(str(raw / "documents-*.parquet"))), format="parquet")
    df = dataset.to_table(columns=COLUMNS, filter=pads.field("area").isin(cfg["areas"])).to_pandas()
    df["year"] = df["published_date"].str[:4].astype(int)
    df = df.sort_values("published_date").reset_index(drop=True)
    return df.sample(n=limit, random_state=0) if limit else df


def clean_question(q: str) -> str:
    q = QUESTION_PREFIX.sub("", q.strip())
    # Bỏ đuôi "Câu hỏi của chị X (Tỉnh)": vừa là thông tin cá nhân vừa là nhiễu cho model.
    return re.sub(r"\s+", " ", QUESTION_TAIL.sub("", q)).strip()


LIST_START = re.compile(r"^(\d+[.)]|[a-zđ]\)|[-+*•]|\[\d+\]|Điều \d+\.)")
SENT_END = re.compile(r"[.:;!?\"”)\]]$")


def clean_lines(lines: list[str]) -> list[str]:
    kept = [l for l in (x.strip() for x in lines) if l and not JUNK_LINE.search(l)]
    # HTML → text làm gãy câu ở mỗi đường link ("Căn cứ Điều 25 / Luật BHXH 2014 / quy định…") → nối lại,
    # trừ khi dòng sau là mục liệt kê hoặc dòng trước là tiêu đề "Điều X. …".
    out = []
    for l in kept:
        if out and not SENT_END.search(out[-1]) and not LIST_START.match(l) and not LIST_START.match(out[-1]):
            out[-1] = f"{out[-1]} {l}"
        else:
            out.append(l)
    return out


def split_units(row) -> list[dict]:
    """Một bài → các cặp hỏi–đáp. Bài SEO gộp nhiều câu hỏi, mỗi câu mở đầu bằng một dòng tiêu đề kết thúc bằng '?'."""
    base = {"article_id": row.id, "url": row.url, "area": row.area,
            "published_date": row.published_date, "year": row.year}
    lines = row.answer.split("\n")
    if row.year < CFG["multi_section_from_year"]:
        body = clean_lines(lines)
        # Bài cũ hay chép lại câu hỏi ở dòng đầu câu trả lời.
        if body and fuzz.ratio(body[0].lower(), row.question.lower()) >= 90:
            body = body[1:]
        return [{**base, "unit_id": f"{row.id}-0", "question": row.question, "answer_lines": body}]

    units, cur = [], None
    for line in lines:
        s = line.strip()
        # Câu chốt SEO cũng kết thúc bằng "?" ("Trên đây là thông tin về …?") → không được coi là tiêu đề câu hỏi.
        if not s or JUNK_LINE.search(s):
            continue
        if s.endswith("?") and words(s) <= 40:
            cur = {**base, "unit_id": f"{row.id}-{len(units)}", "question": s, "answer_lines": []}
            units.append(cur)
        elif cur is not None:  # đoạn trước tiêu đề đầu tiên không có câu hỏi đi kèm → bỏ
            cur["answer_lines"].append(s)
    for u in units:
        u["answer_lines"] = clean_lines(u["answer_lines"])
    return units


def cited_docs(text: str) -> set[str]:
    flat = re.sub(r"\s+", " ", text)  # TVPL hay xuống dòng giữa "Điều 6" và tên luật
    docs = set()
    for m in DOC_PATTERNS[0].finditer(flat):
        docs.add(f"{m.group(1).strip()} {m.group(2)}")
    for m in DOC_PATTERNS[1].finditer(flat):
        docs.add(re.sub(r"\s+số\s+", " ", m.group(1)))
    return docs


def near_dup_drop(questions: list[str], answers: list[str], threshold: int, chunk: int = 1500) -> dict[int, int]:
    """Giữ bản đầu tiên (đã sắp mới nhất trước), bỏ các câu sau trùng. Trả về {chỉ số bị bỏ: chỉ số được giữ}.
    Trùng = câu hỏi giống ≥ threshold VÀ câu trả lời giống ≥ 80: chỉ so câu hỏi sẽ loại oan cặp khác nghĩa
    ("thẻ BHYT được đổi" vs "được cấp lại", "chậm đóng" vs "trốn đóng").
    Dùng `ratio` thay vì `token_set_ratio`: token_set cho 100 điểm khi câu ngắn là tập con của câu dài → loại oan."""
    heads = [a[:600] for a in answers]
    pairs = collections.defaultdict(list)
    for start in range(0, len(questions), chunk):
        m = process.cdist(questions[start:start + chunk], questions, scorer=fuzz.ratio,
                          score_cutoff=threshold, dtype="uint8", workers=-1)
        for i, j in zip(*m.nonzero()):
            if start + i < j and fuzz.ratio(heads[start + i], heads[j]) >= 80:
                pairs[start + i].append(int(j))
    dropped = {}
    for i in range(len(questions)):
        if i not in dropped:
            for j in pairs.get(i, []):
                dropped.setdefault(j, i)
    return dropped


def main(limit: int | None) -> None:
    rng_seed = load_config()["seed"]
    df = load_articles(CFG, limit)
    funnel = [("Bài thuộc 2 lĩnh vực", len(df))]
    article_words = df["answer"].map(words)

    units = pd.DataFrame([u for row in df.itertuples() for u in split_units(row)])
    funnel.append(("Cặp hỏi–đáp sau khi tách bài", len(units)))
    units["question"] = units["question"].map(clean_question)
    units["answer"] = units["answer_lines"].map("\n".join)
    units["answer_words"] = units["answer"].map(words)
    units = units.drop(columns="answer_lines")

    samples = {}
    def drop(mask, label, sample_key=None):
        nonlocal units
        if sample_key:
            samples[sample_key] = units[mask].sample(min(20, int(mask.sum())), random_state=rng_seed)[
                ["area", "year", "question", "answer"]].assign(answer=lambda d: d["answer"].str[:300]).to_dict("records")
        units = units[~mask].reset_index(drop=True)
        funnel.append((label, len(units)))

    drop((units["answer_words"] < CFG["min_answer_words"]) | (units["answer_words"] > CFG["max_answer_words"]),
         "Độ dài trả lời hợp lệ", "length")
    drop(~units["answer"].str.contains(LEGAL_REF), "Có căn cứ pháp luật", "no_legal_ref")
    off = re.compile("|".join(map(re.escape, CFG["offtopic_keywords"])), re.I)
    drop(units["question"].str.contains(off), "Không phải nội dung câu view")
    topic = re.compile("|".join(map(re.escape, CFG["topic_keywords"])), re.I)
    drop(~(units["question"] + " " + units["answer"]).str.contains(topic), "Đúng chủ đề lao động/BHXH", "off_topic")

    # Loại trùng: ưu tiên bản mới nhất vì trích luật cập nhật hơn.
    units = units.sort_values("published_date", ascending=False).reset_index(drop=True)
    units["q_norm"] = units["question"].map(lambda q: " ".join(re.sub(r"[^\w\s]", " ", q.lower()).split()))
    body_hash = units["answer"].map(lambda a: hashlib.md5(" ".join(a.lower().split()).encode()).hexdigest())
    drop(units["q_norm"].duplicated() | body_hash.duplicated(), "Bỏ trùng chính xác")
    near = near_dup_drop(units["q_norm"].tolist(), units["answer"].tolist(), CFG["near_dup_threshold"])
    # Mẫu cặp bị coi là gần trùng — để người đọc báo cáo tự đánh giá ngưỡng có hợp lý không.
    samples["near_dup"] = [{"kept": units.loc[i, "question"], "dropped": units.loc[j, "question"]}
                           for j, i in list(near.items())[:20]]
    drop(units.index.isin(list(near)), "Bỏ gần trùng")

    units["question_style"] = units["question"].map(
        lambda q: "reader" if FIRST_PERSON.search(q) or len(q.split()) > 40 else "editorial")
    units["docs"] = units["answer"].map(lambda a: sorted(cited_docs(a)))

    # Chia theo năm thay vì ngẫu nhiên: TVPL đăng lại cùng chủ đề mỗi năm → chia ngẫu nhiên sẽ lọt đáp án sang test.
    sp = CFG["split"]
    units["split"] = "unused"
    is_train = units["published_date"].str[:10] <= sp["train_until"]  # published_date có kèm giờ
    units.loc[is_train, "split"] = "train"
    train_q = units.loc[is_train, "q_norm"].tolist()
    cross_dropped = {}
    for name, year, size in (("val", sp["val_year"], sp["val_size"]), ("test", sp["test_year"], sp["test_size"])):
        pool = units[(units["year"] == year) & (units["split"] == "unused")]
        scores = process.cdist(pool["q_norm"].tolist(), train_q, scorer=fuzz.ratio, dtype="uint8", workers=-1).max(axis=1) \
            if len(pool) and train_q else []
        clean_pool = pool[pd.Series(scores, index=pool.index) < CFG["cross_split_dup_threshold"]] if len(pool) else pool
        cross_dropped[name] = int(len(pool) - len(clean_pool))
        # Cân bằng 2 lĩnh vực: Bảo hiểm ít bài hơn, chia ngẫu nhiên sẽ khiến test gần như chỉ có Lao động.
        per_area = size // len(CFG["areas"])
        picked = clean_pool.groupby("area", group_keys=False).apply(
            lambda g: g.sample(min(per_area, len(g)), random_state=rng_seed))
        units.loc[picked.index, "split"] = name

    out_cols = ["unit_id", "article_id", "url", "area", "published_date", "year", "question", "answer",
                "answer_words", "question_style", "docs", "split"]
    units = units[out_cols]
    suffix = f"_limit{limit}" if limit else ""
    units.to_parquet(path("interim") / f"hdpl_units{suffix}.parquet", index=False)
    if not limit:
        for name in ("train", "val", "test"):
            units[units["split"] == name].to_parquet(path("processed") / f"hdpl_{name}.parquet", index=False)

    metrics = build_metrics(units, funnel, article_words, cross_dropped)
    if limit:
        print(pd.DataFrame(funnel, columns=["bước", "còn lại"]).to_string(index=False))
        print(units.groupby(["split", "area"]).size())
        for r in units.sample(min(3, len(units)), random_state=1).itertuples():
            print(f"\n--- {r.year} {r.area} [{r.split}]\nQ: {r.question}\nA: {r.answer[:400]}")
        return
    write_step_metrics(1, metrics)
    write_json({**samples, "kept": units[units["split"] != "unused"].sample(5, random_state=rng_seed)[
        ["area", "year", "split", "question", "answer"]].to_dict("records")},
        path("report_data") / "step-01-samples.json")
    plot_all(metrics)
    print(pd.DataFrame(funnel, columns=["bước", "còn lại"]).to_string(index=False))
    print(metrics["split_area"])


def build_metrics(units: pd.DataFrame, funnel, article_words: pd.Series, cross_dropped: dict) -> dict:
    used = units[units["split"] != "unused"]
    doc_counts = collections.Counter(d for ds_ in used["docs"] for d in ds_)
    versions = collections.defaultdict(collections.Counter)
    for r in used.itertuples():
        for d in r.docs:
            if d in LAW_VERSIONS:
                versions[str(r.year)][f"{d} ({LAW_VERSIONS[d]})"] += 1
    # Một điều luật bị chép lại trong hàng trăm bài (vd. Điều 112 BLLĐ về nghỉ lễ) → model dễ học vẹt đoạn đó.
    provision = re.compile(DOC_PATTERNS[0].pattern.replace(r"\b((?:Bộ luật", r"\bĐiều\s+(\d+)\s+((?:Bộ luật"))
    provisions = collections.Counter()
    for a in used["answer"]:
        provisions.update({f"Điều {m.group(1)} {m.group(2).strip()} {m.group(3)}"
                           for m in provision.finditer(re.sub(r"\s+", " ", a))})
    q = lambda s: {"median": float(s.median()), "p10": float(s.quantile(.1)), "p90": float(s.quantile(.9))}
    return {
        "funnel": [{"step": s, "remaining": n} for s, n in funnel],
        "split_area": units.groupby(["split", "area"]).size().unstack(fill_value=0).to_dict(orient="index"),
        "year_split": units.groupby(["year", "split"]).size().unstack(fill_value=0).to_dict(orient="index"),
        "answer_words": {"article_before": q(article_words), "unit_after": q(units["answer_words"]),
                         "hist_after": units["answer_words"].tolist()},
        "question_words": q(units["question"].map(words)),
        "question_style_by_split": units.groupby(["split", "question_style"]).size().unstack(fill_value=0).to_dict(orient="index"),
        "units_without_doc_match": int((used["docs"].map(len) == 0).sum()),
        "top_docs": doc_counts.most_common(15),
        "top_provisions": provisions.most_common(10),
        "law_versions_by_year": {y: dict(c) for y, c in sorted(versions.items())},
        "cross_split_dropped": cross_dropped,
    }


def vn(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


def style(ax, title, xlabel=None, ylabel=None):
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)


def plot_all(m: dict) -> None:
    fig_dir = path("figures")
    thousands = matplotlib.ticker.FuncFormatter(lambda v, _: vn(v))

    # Chỉ vẽ các bước đếm theo cặp hỏi–đáp; bước đầu (đếm theo bài) nói bằng chữ trong báo cáo — một biểu đồ một đơn vị.
    steps = [f["step"] for f in m["funnel"][1:]][::-1]
    vals = [f["remaining"] for f in m["funnel"][1:]][::-1]
    fig, ax = plt.subplots(figsize=(8.5, 4))
    ax.barh(steps, vals, color=SERIES[0], height=0.6)
    for y, v in enumerate(vals):
        ax.text(v, y, f" {vn(v)}", va="center", fontsize=9, color=INK)
    ax.xaxis.set_major_formatter(thousands)
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.set_xlim(0, max(vals) * 1.12)
    style(ax, "Phễu làm sạch: số cặp hỏi–đáp còn lại sau mỗi bước", xlabel="Số cặp hỏi–đáp")
    fig.tight_layout(); fig.savefig(fig_dir / "step-01-funnel.png", dpi=150); plt.close(fig)

    ys = m["year_split"]
    years = sorted(ys, key=int)
    order = ["train", "val", "test", "unused"]
    labels = {"train": "train", "val": "val", "test": "test", "unused": "không dùng"}
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    bottom = [0] * len(years)
    for k, name in enumerate(order):
        h = [ys[y].get(name, 0) for y in years]
        ax.bar([str(y) for y in years], h, bottom=bottom, color=SERIES[k], label=labels[name],
               width=0.6, edgecolor="white", linewidth=1)
        bottom = [b + x for b, x in zip(bottom, h)]
    for x, tot in enumerate(bottom):
        ax.text(x, tot, vn(tot), ha="center", va="bottom", fontsize=8, color=INK)
    ax.yaxis.set_major_formatter(thousands)
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, title="Tập dữ liệu", title_fontsize=9)
    style(ax, "Số cặp hỏi–đáp theo năm đăng bài và tập dữ liệu",
          xlabel="Năm đăng bài", ylabel="Số cặp hỏi–đáp")
    fig.tight_layout(); fig.savefig(fig_dir / "step-01-years.png", dpi=150); plt.close(fig)

    # Chỉ vẽ phân bố theo cặp hỏi–đáp; độ dài cả bài (đơn vị khác: bài) ghi bằng chữ trong báo cáo.
    aw = m["answer_words"]
    after = aw["unit_after"]["median"]
    fig, ax = plt.subplots(figsize=(8.5, 4))
    ax.hist(aw["hist_after"], bins=range(0, 1501, 50), color=SERIES[0], edgecolor="white", linewidth=1)
    ax.axvline(after, color=INK, linestyle="--", linewidth=1)
    ax.text(after, ax.get_ylim()[1] * 0.95, f" trung vị {vn(after)} từ", fontsize=8, color=INK)
    ax.xaxis.set_major_formatter(thousands); ax.yaxis.set_major_formatter(thousands)
    style(ax, "Độ dài câu trả lời của các cặp hỏi–đáp sau làm sạch",
          xlabel="Độ dài câu trả lời (số từ; mỗi cột rộng 50 từ)", ylabel="Số cặp hỏi–đáp")
    fig.tight_layout(); fig.savefig(fig_dir / "step-01-answer-length.png", dpi=150); plt.close(fig)

    docs = m["top_docs"][::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.barh([d for d, _ in docs], [n for _, n in docs], color=SERIES[0], height=0.6)
    for y, (_, n) in enumerate(docs):
        ax.text(n, y, f" {vn(n)}", va="center", fontsize=8, color=INK)
    ax.xaxis.set_major_formatter(thousands)
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    style(ax, "15 văn bản được trích nhiều nhất (train + val + test)",
          xlabel="Số cặp hỏi–đáp có trích văn bản")
    fig.tight_layout(); fig.savefig(fig_dir / "step-01-top-docs.png", dpi=150); plt.close(fig)

    lv = m["law_versions_by_year"]
    years = [y for y in sorted(lv) if sum(lv[y].values()) >= 20]
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.9))
    for ax, (law, old, new) in zip(axes, [("Luật Bảo hiểm xã hội", "Luật Bảo hiểm xã hội 2014 (cũ)", "Luật Bảo hiểm xã hội 2024 (mới)"),
                                          ("Bộ luật Lao động", "Bộ luật Lao động 2012 (cũ)", "Bộ luật Lao động 2019 (mới)")]):
        x = range(len(years))
        o = [lv[y].get(old, 0) for y in years]; n = [lv[y].get(new, 0) for y in years]
        ax.bar([i - 0.2 for i in x], o, width=0.4, color=SERIES[1], label="bản " + old.split(" (")[0][-4:] + " (cũ)")
        ax.bar([i + 0.2 for i in x], n, width=0.4, color=SERIES[0], label="bản " + new.split(" (")[0][-4:] + " (mới)")
        for i, (a, b) in enumerate(zip(o, n)):
            ax.text(i - 0.2, a, vn(a), ha="center", va="bottom", fontsize=7, color=INK)
            ax.text(i + 0.2, b, vn(b), ha="center", va="bottom", fontsize=7, color=INK)
        ax.set_xticks(list(x), years); ax.yaxis.set_major_formatter(thousands)
        ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8)
        style(ax, law, xlabel="Năm đăng bài", ylabel="Số cặp hỏi–đáp có trích")
    fig.suptitle("Phiên bản luật được trích theo năm đăng bài", x=0.02, ha="left", fontsize=12, color=INK)
    fig.tight_layout(); fig.savefig(fig_dir / "step-01-law-versions.png", dpi=150); plt.close(fig)


CFG = load_config()["hdpl"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="chỉ lấy N bài ngẫu nhiên để chạy thử")
    main(ap.parse_args().limit)
