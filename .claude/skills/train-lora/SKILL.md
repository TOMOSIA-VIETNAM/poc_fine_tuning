---
name: train-lora
description: Bước 5 của POC — fine-tune Qwen3-4B-Instruct-2507 bằng LoRA/QLoRA với Unsloth + TRL trên GPU Colab/Kaggle T4, theo dõi loss train/val, dừng sớm, lưu adapter; bước 5b tùy chọn DPO chống bịa trích dẫn. Dùng khi làm bước 5, chỉnh siêu tham số, train lại, hoặc chuẩn bị notebook train.
---

# Bước 5 — Fine-tune LoRA (+ 5b DPO tùy chọn)

Máy local không có GPU → train trong `notebooks/05_train.ipynb` (chạy được cả Kaggle lẫn Colab, T4 16 GB). Notebook mỏng: cài unsloth, lấy `poc-bundle.zip` (Kaggle dataset / Drive), gọi `src/poc/steps/s05_train.py`, nén adapter + metrics.

## Trước khi train
- Model gốc: `Qwen/Qwen3-4B-Instruct-2507` (đã xác minh bước 0, Apache-2.0, không gated). Bản 4-bit `unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit` dùng cho QLoRA trên T4.
- Đảm bảo chat template Qwen3 khi train = khi sinh câu trả lời ở bước 4/6 (cùng system prompt, cùng template). Bản Instruct-2507 là bản không suy nghĩ (non-thinking) — xác nhận lại trên model card, và kiểm tra output không có thẻ `<think>`.
- Chạy thử 20 step với 50 mẫu để kiểm tra pipeline trước khi chạy thật.

## Cấu hình khởi điểm (đưa vào config, ghi lại trong báo cáo)
| Tham số | Giá trị | Lý do |
|---|---|---|
| Phương pháp | QLoRA 4-bit | Vừa T4 16 GB |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 | Mặc định an toàn cho ~2–3k mẫu |
| target modules | q,k,v,o,gate,up,down | |
| lr | 2e-4, cosine, warmup 5% | |
| epochs | 2 (tối đa 3) | Train lâu làm model học vẹt và bịa tự tin hơn |
| batch hiệu dụng | 16 (gradient accumulation) | |
| max_seq_length | 1024 | Đã chốt ở bước 3 (p95 = 677 token, mẫu dài nhất 988) |
| Loss | chỉ trên phần assistant | Không học lại câu hỏi/system |
- Đánh giá val mỗi ~50 step, lưu checkpoint tốt nhất theo val loss, dừng sớm khi val loss tăng 2 lần liên tiếp.
- Log: train/val loss theo step, thời gian, VRAM đỉnh → `outputs/train/<run_id>/metrics.json`.

## Sau khi train
- Lưu LoRA adapter (`outputs/adapters/<run_id>/`, không commit; đẩy lên HF private repo hoặc Google Drive nếu cần).
- Sinh câu trả lời trên val/test bằng `notebooks/generate_small_model.ipynb` (cùng decoding với baseline) → chuyển sang skill `evaluate` (bước 6).
- Tùy chọn: merge + xuất GGUF (Q4_K_M) để chạy demo bằng llama.cpp/Ollama trên CPU.

## Bước 5b — DPO chống bịa (tùy chọn, làm sau khi có kết quả bước 6 lần đầu)
- Cặp dữ liệu: `chosen` = câu trả lời đúng (tham chiếu đã cắt gọn); `rejected` = câu trả lời của model có trích dẫn không tồn tại hoặc bịa số liệu (lấy từ kết quả chấm bước 6 trên tập train/val, **không dùng test**).
- β = 0.1, 1 epoch, lr thấp (5e-6 với LoRA). So sánh tỉ lệ bịa SFT vs SFT+DPO ở bước 6.

## Số liệu & biểu đồ cho báo cáo
Line chart loss train/val theo step (đánh dấu checkpoint được chọn) · bảng cấu hình + thời gian + VRAM + chi phí GPU · 3 câu trả lời mẫu trên val ở checkpoint đầu/giữa/cuối để thấy model thay đổi ra sao.

## Phân tích cần có
Có overfit không (khoảng cách train/val), checkpoint nào được chọn và vì sao, rủi ro còn lại trước khi đánh giá.
