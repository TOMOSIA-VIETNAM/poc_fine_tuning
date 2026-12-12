---
name: build-sft-dataset
description: Bước 3 của POC — dựng dataset SFT dạng chat từ hdpl đã làm sạch - system prompt cố định, cắt gọn câu trả lời, chuẩn hoá trích dẫn, thêm mẫu từ chối/chỉ đường, kiểm tra độ dài token, loại trùng với tập test BHXH. Dùng khi làm bước 3, khi đổi định dạng prompt, hoặc khi cần tạo lại file train/val jsonl.
---

# Bước 3 — Dựng dataset SFT

Input: `data/processed/hdpl_balanced_{train,val,test}.parquet` (bước 1.1 — đã cân bằng, không lấy mẫu lại).
Script: `src/poc/steps/s03_build_sft.py` → `data/processed/sft_{train,val}.jsonl`, `data/processed/eval_{test1,test2,test2_aux}.jsonl` (cùng format, chỉ có system + user, đáp án tham chiếu để riêng).

## Format (chat, tương thích Unsloth/TRL)
```json
{"messages": [
  {"role": "system", "content": "<SYSTEM_PROMPT cố định>"},
  {"role": "user", "content": "<câu hỏi>"},
  {"role": "assistant", "content": "<câu trả lời mục tiêu>"}],
 "meta": {"id": "...", "source": "hdpl", "area": "...", "year": 2024, "kind": "answer|abstain"}}
```
- System prompt lưu trong `configs/poc.yaml`, **dùng y hệt** cho train, baseline, đánh giá và demo.
- Nội dung: trợ lý tư vấn luật lao động & BHXH; trả lời ngắn; luôn nêu căn cứ dạng "Điều X, <tên văn bản> năm Y"; nếu không chắc hoặc cần hồ sơ cá nhân thì nói rõ và chỉ nơi liên hệ; kết thúc bằng câu miễn trừ ngắn.

## Câu trả lời mục tiêu — cắt gọn (chống bịa)
Câu trả lời hdpl trung vị ~1.000 từ, quá dài cho model nhỏ và tạo nhiều chỗ để bịa. Mục tiêu 150–300 từ, cấu trúc: **Trả lời ngắn → Căn cứ → Lưu ý (nếu có)**.
Cắt theo quy tắc (không dùng API/LLM ngoài): lấy đoạn trả lời trực tiếp đầu bài + đoạn trích điều luật đầu tiên, cắt ở ranh giới câu, ghép thành cấu trúc trên. Dữ liệu vẫn là chữ gốc, rủi ro là cụt ý → in 10 cặp trước/sau vào báo cáo và đếm số mẫu bị cắt giữa danh sách liệt kê.

## Tính nhất quán luật
- Mỗi câu trả lời ghi rõ năm văn bản. Không trộn hai phiên bản luật mâu thuẫn trong cùng chủ đề (theo quyết định ở bước 1).
- Sửa lỗi trích dẫn hiển nhiên (vd. "Luật Việc làm năm 2103") hoặc bỏ mẫu đó.

## Mẫu từ chối / chỉ đường (~5–10% tập train)
Model cần thấy ví dụ "không trả lời bừa":
- Câu hỏi cần tra hồ sơ cá nhân ("kiểm tra giúp quá trình đóng của tôi") → hướng dẫn liên hệ cơ quan BHXH nơi đóng / tổng đài 1900 9068 / ứng dụng VssID.
- Câu hỏi ngoài lĩnh vực (hình sự, đất đai…) → nói rõ ngoài phạm vi.
Nguồn câu hỏi: viết theo mẫu + diễn đạt lại (ghi rõ là dữ liệu tổng hợp, `kind: abstain`). Không dùng câu hỏi của tập test BHXH.

## Kiểm tra trước khi xuất
- Đếm token bằng tokenizer của model gốc Qwen3 (tải tokenizer từ HF, chạy được trên CPU). Đo thật, không ước theo số từ (đo thử: ~1,3 token/từ tiếng Việt, ~1,3 lần so với cùng nội dung tiếng Anh). `max_seq_length` mặc định 2048; mẫu vượt → cắt hoặc bỏ, ghi số lượng.
- **Trùng giữa test BHXH và train hdpl:** so độ giống câu hỏi (ratio ≥ 85), loại câu gần trùng. Không so câu trả lời: cùng trích một điều luật cho câu hỏi khác nhau không phải lộ đáp án (đã thử, 23 cảnh báo sai).
- Câu hỏi Test 2 đã ẩn danh bằng token `[MÃ_BHXH]`… → khi xuất eval thay bằng giá trị giả trông tự nhiên (token là tín hiệu tra hồ sơ mà người thật không gõ). Mẫu tổng hợp train dùng cùng bộ sinh giá trị giả.
- In 5 mẫu train ngẫu nhiên đầy đủ vào báo cáo.

## Số liệu & biểu đồ
Phân bố độ dài token (so với `max_seq_length`) · cơ cấu tập train theo lĩnh vực × `kind` (bar xếp chồng) · histogram độ dài câu trả lời trước/sau cắt gọn · số mẫu test bị loại vì trùng.
