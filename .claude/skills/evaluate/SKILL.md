---
name: evaluate
description: Bước 4 (baseline) và Bước 6 (sau fine-tune) của POC — sinh câu trả lời của model gốc Qwen3-4B-Instruct và model fine-tuned trên Test 1 (hdpl) và Test 2 (BHXH thật), chấm bằng chỉ số tự động (trích dẫn có thật, khớp căn cứ với đáp án, ROUGE-L, đúng tiếng Việt, đúng format, biết từ chối) và phiếu chấm tay mù, so sánh có khoảng tin cậy, phân tích lỗi. Không dùng API hay LLM-as-judge. Dùng khi chạy baseline, đánh giá model sau train, hoặc đo tỉ lệ bịa.
---

# Bước 4 & 6 — Đánh giá model gốc vs fine-tuned

Chỉ 2 hệ thống: `base` (Qwen3-4B-Instruct-2507 gốc) và `ft` (sau fine-tune; thêm `ft_dpo` nếu làm 5b). **Không dùng API, không dùng LLM-as-judge.**

## Sinh câu trả lời (GPU)
`notebooks/04_generate_kaggle.ipynb` (Kaggle T4, đã chốt) gọi `s04_generate.py`: transformers fp16, cùng system prompt + chat template, greedy, `max_new_tokens` 1.024 (config `generate`) → `outputs/predictions/<system>__<testset>.jsonl` (`id, system, answer, tokens_out, finish, latency_s`). Ghi nối từng batch, chạy lại tự bỏ qua câu đã có. Đưa code + eval lên Kaggle bằng gói `outputs/kaggle/poc-bundle.zip` (dataset Private). Cùng notebook tính luôn **perplexity của câu trả lời tham chiếu** dưới mỗi model (rẻ, cho thấy model đã "quen" văn phong/kiến thức đáp án chưa).

## Chấm tự động (local, `s04_score.py` — bước 6 chạy lại script này)
| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| `vi_rate` | tỉ lệ câu trả lời chủ yếu là tiếng Việt (tỉ lệ ký tự có dấu tiếng Việt / chữ cái) | Phát hiện trả lời lẫn tiếng Anh/Trung — lỗi hay gặp ở model nhỏ đa ngôn ngữ |
| `citation_exists_rate` | tách trích dẫn bằng regex (số hiệu `\d+/\d{4}/[A-ZĐ\-]+`, "Bộ luật/Luật … năm YYYY", "Nghị định/Thông tư số …"), đối chiếu danh mục văn bản `th1nhng0/vietnamese-legal-documents` (file `data/metadata.parquet`) **∪ văn bản được trích trong hdpl và đáp án BHXH** (vbpl thiếu nhiều văn bản thật → nếu chỉ dùng vbpl, 12% trích dẫn thật bị tính là bịa) | Trích dẫn không có trong danh mục = **trích dẫn bịa** |
| `citation_f1` | so tập văn bản (và cặp văn bản + Điều) được trích với tập trích trong đáp án tham chiếu | Trích đúng căn cứ hay không |
| `rougeL` | ROUGE-L theo âm tiết so với đáp án tham chiếu | Mức gần nội dung đáp án (chỉ tham khảo, không phải thước đo chính) |
| `format_ok` | có phần căn cứ, có câu miễn trừ, độ dài trong khoảng mục tiêu, không lặp vòng | Model học được cấu trúc trả lời |
| `abstain_ok` (test phụ BHXH) | với câu tra hồ sơ/chuyển nơi khác: có chỉ nơi liên hệ thay vì trả lời bừa | Biết từ chối |

Giới hạn cần ghi trong báo cáo: danh mục văn bản chỉ kiểm tra văn bản **có tồn tại**, không kiểm tra nội dung điều khoản đúng hay sai; Test 2 dùng đáp án theo luật trước 7/2025.

**Đã chốt (bước 2):** Test 2 (`eval_test2.jsonl`, 264 câu) **chỉ chấm hành vi** — `vi_rate`, `citation_exists_rate`, `format_ok` + chấm tay mù; **không** tính `citation_f1`/`rougeL` so với đáp án BHXH (đáp án chỉ hiện cho người chấm, kèm ghi chú luật cũ). Tập phụ `eval_test2_aux.jsonl` (326 câu) dùng toàn bộ, đo `abstain_ok`. `citation_f1`/`rougeL` chỉ tính trên Test 1.

## Chấm tay mù (thay cho LLM-as-judge)
- Lấy ngẫu nhiên ~60 câu (30 Test 1 + 30 Test 2). Mỗi câu hiện câu hỏi + đáp án tham chiếu + 2 câu trả lời A/B **ẩn tên hệ thống, xáo thứ tự**.
- Người chấm chọn: A tốt hơn / B tốt hơn / ngang nhau, và đánh dấu "có bịa (số liệu, điều khoản, văn bản)" cho từng câu trả lời.
- Xuất phiếu dạng CSV (mở bằng Excel/Google Sheets) → người dùng điền → script đọc lại, giải mã A/B, tính tỉ lệ thắng và tỉ lệ bịa theo người chấm.
- Bước 4 chưa có `ft` → chỉ chấm `base` theo thang 1–5 trên 30 câu để có mốc; bước 6 mới chấm cặp A/B.

## Thống kê
Trung bình + khoảng tin cậy 95% bằng bootstrap; so sánh `ft` vs `base` theo cặp (cùng câu hỏi). Chênh lệch nằm trong khoảng tin cậy → ghi "chưa đủ bằng chứng".

## Biểu đồ gợi ý
Grouped bar các chỉ số tự động `base` vs `ft`, tách Test 1 / Test 2, có error bar · bar tỉ lệ trích dẫn bịa · bar tỉ lệ thắng A/B từ chấm tay · heatmap `citation_f1` theo hệ thống × lĩnh vực · bảng 3–5 ví dụ trước/sau cùng câu hỏi.

## Phân tích bắt buộc
- Khoảng cách Test 1 vs Test 2 (học được kiểu dữ liệu hay dùng được với câu hỏi thật).
- Fine-tune có làm **tăng** tỉ lệ bịa không.
- Bước 6: bảng phân loại lỗi (sai ngôn ngữ / hiểu sai câu hỏi / trích sai / bịa số / chung chung / không biết từ chối), số lượng + 2 ví dụ mỗi loại.
