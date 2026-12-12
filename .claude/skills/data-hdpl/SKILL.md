---
name: data-hdpl
description: Bước 1 của POC — tải bộ hỏi đáp pháp luật thuvienphapluat (HF tmquan/thuvienphapluat-vn-hdpl), lọc lĩnh vực Lao động - Tiền lương và Bảo hiểm, làm sạch rác SEO, loại bài lạc đề, chia train/val/test theo thời gian và loại gần trùng. Dùng khi làm bước 1 hoặc khi cần làm lại/điều chỉnh tập train hdpl.
---

# Bước 1 — Dữ liệu train từ thuvienphapluat (hdpl)

Script: `src/poc/steps/s01_prepare_hdpl.py` → `data/interim/hdpl_clean.parquet`, `data/processed/hdpl_{train,val,test}.parquet`.

## Nguồn
- HF `tmquan/thuvienphapluat-vn-hdpl`, config `documents`, 4 file `documents-0000X-of-00004.parquet` (~88 MB/file). **Không tải** config `embeddings` (3,6 GB) và `pages`.
- Cột dùng: `id, url, question, answer, area, published_date, citations, num_citations, content_flag_summary, keywords`.
- Lưu bản tải về ở `data/raw/hdpl/`, tải một lần.

## Các bước lọc (log số dòng sau mỗi bước → biểu đồ các bước lọc)
1. Giữ `area` ∈ {`Lao động - Tiền lương`, `Bảo hiểm`} (cấu hình được).
2. **Loại bài lạc đề:** nhãn lĩnh vực nhiễu (gặp cả "Ngày của Mẹ", "điểm chuẩn đại học", "ngày tốt xấu"). Kết hợp: `num_citations ≥ 1` + không chứa từ khoá lạc đề (danh sách trong config). In 20 mẫu bị loại để kiểm tra bằng mắt.
3. **Làm sạch, không loại bỏ:** `content_flag_summary.kinds` đánh dấu ~89% bài có đuôi rác (`junk_hinh_internet`, `junk_seo_footer`, `ad_calendar_mention`, `junk_disclaimer`, `jagged_*`). Cắt phần rác thay vì bỏ cả bài; chỉ bỏ bài nếu sau khi cắt quá ngắn.
4. **Chuẩn hoá câu hỏi:** bỏ đuôi "Câu hỏi của anh/chị X (Tỉnh)", "Câu hỏi từ …" (thông tin cá nhân + nhiễu). Gắn cờ `question_style` = `reader` (ngôi thứ nhất / có "Câu hỏi của") hoặc `editorial` (dạng tiêu đề) — dùng để phân tích, không lọc.
5. **Câu trả lời lặp lại câu hỏi ở đầu** (TVPL thường chép lại tiêu đề) → bỏ đoạn lặp.
6. **Loại trùng:** trùng chính xác theo câu hỏi, rồi gần trùng (rapidfuzz `token_set_ratio` hoặc MinHash, ngưỡng trong config, mặc định 90) — giữ bản mới nhất.

## Chia tập — theo thời gian
- train: `published_date` ≤ 2024-12-31; val: 2025 (lấy ~200); test1: phần còn lại 2025–2026 (lấy ~300, cân bằng hai lĩnh vực).
- Sau khi chia: loại khỏi val/test mọi câu gần trùng với train (ngưỡng thấp hơn, mặc định 85). Ghi số câu bị loại.
- Lưu ý phân bố năm lệch (nhiều bài 2016 và 2023–2026, gần như không có 2018–2022) → báo cáo phải nêu.

## Số liệu cần ghi vào `reports/data/step-01.json`
Số dòng còn lại sau từng bước lọc; số dòng theo lĩnh vực × tập; phân bố năm; độ dài câu hỏi/câu trả lời (từ) trước và sau làm sạch; tỉ lệ `reader` vs `editorial`; top 15 văn bản được trích (từ cột `citations`); số câu bị loại vì gần trùng.

## Biểu đồ gợi ý
Bar ngang số dòng còn lại theo từng bước lọc · bar theo năm tô màu theo tập (train/val/test) · histogram độ dài câu trả lời trước/sau · bar top văn bản được trích · Mermaid luồng xử lý.

## Bước 1.1 — cân bằng train (`s01_1_rebalance.py`, tham số `rebalance` trong config)
Đã chốt: bỏ cặp trích luật đã bị thay thế ở mọi tập; gán chủ đề (từ khoá câu hỏi → văn bản được trích → "Khác" theo nhãn TVPL); chia 50/50 theo nhóm chủ đề LĐ/BH (không theo nhãn TVPL vì nhiễu); trong nhóm chia theo √ số lượng chủ đề; ≤ 15 cặp/điều luật; không nhân bản; ưu tiên câu người dân tự viết và cặp mang điều luật chưa có. Output `data/processed/hdpl_balanced_{train,val,test}.parquet` — bước 3 dùng các file này.

## Quyết định cần đưa ra trong báo cáo
- Ngưỡng gần trùng và từ khoá lạc đề có hợp lý không (dựa trên mẫu bị loại).
- Có cần giới hạn câu trả lời quá dài ngay ở bước này hay để bước 3.
- Bài năm 2016 trích luật cũ (BLLĐ 2012, Luật BHXH 2014): giữ, loại hay gắn cờ — ảnh hưởng tới tính nhất quán luật (chống bịa).
