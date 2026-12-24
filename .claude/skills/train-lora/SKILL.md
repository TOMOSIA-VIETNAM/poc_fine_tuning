---
name: train-lora
description: Bước 6 (SFT) và bước 7 (DPO) - fine-tune AI đóng vai khách hàng bằng LoRA/QLoRA với Unsloth + TRL trên Colab/Kaggle T4, so bản base và instruct, thứ tự Qwen3.5-4B → Qwen3.5-2B → Qwen3-1.7B, theo dõi loss, lưu adapter, xuất GGUF để chạy trên MacBook. Dùng khi làm bước 6–7, chỉnh siêu tham số, train lại, hoặc chuẩn bị notebook train.
---

# Fine-tune AI đóng vai khách hàng

Máy local không có GPU → train trong `notebooks/` (Kaggle hoặc Colab, T4 16 GB). Notebook mỏng, gọi `src/poc/steps/s06_train.py`.

## Trước khi train
- Tra tài liệu hiện hành qua Context7: Unsloth/TRL đã hỗ trợ Qwen3.5 (kiến trúc lai, có phần đọc hình) chưa, tên bản 4-bit để QLoRA. Chưa hỗ trợ ổn → báo người dùng, đề xuất Qwen3 cùng cỡ.
- Model và thứ tự: Qwen3.5-4B → Qwen3.5-2B → Qwen3-1.7B. Chỉ xuống model nhỏ hơn khi model lớn hơn đạt ngưỡng. 4B không đạt vì năng lực model → Qwen3.5-9B; vì công cụ → Qwen3-4B.
- Mỗi model hai lần chạy: **base + LoRA** và **instruct + LoRA**. Bản base có thể ít giọng AI hơn nhưng cần chat template đặt rõ; dùng cùng template khi train, đo và chạy.
- Phần suy nghĩ ẩn chỉ chứa dòng trạng thái ngắn (nhãn, căng thẳng, bước), không suy luận tự do (chốt 2026-12-16). Dùng đúng chat template có `<think>` của model gốc khi train, đo và chạy; kiểm tra đầu ra có đúng một phần ẩn đúng định dạng trước tin khách.
- **Chỉ train gán nhãn + viết tin khách (mẫu `meta.task = turn`)**; nhận xét cuối phiên hoãn (người dùng chốt 2026-12-21), khi đo đặt `review: false`. Khi làm lại việc nhận xét: trộn hai loại mẫu theo `meta.task`, ghi tỉ lệ trong báo cáo, và kiểm theo phương án dưới.
- **Phương án dự phòng: tách LoRA cho việc nhận xét** (chốt 2026-12-17, chỉ áp dụng khi train lại việc nhận xét). Văn nhận xét là văn phân tích, có thể làm tin khách lộ giọng AI khi train chung. Cách kiểm:
  1. Train hai bản trên cùng model gốc, cùng tham số: **bản chung** (cả hai loại mẫu) và **bản chỉ hội thoại** (chỉ mẫu `turn`).
  2. So tin khách của hai bản trên bộ đo: dấu hiệu giọng AI, đọc mù, độ đúng gán nhãn.
  3. Bản chung xấu hơn rõ (chênh lệch ngoài khoảng tin cậy) → tách: LoRA 1 cho gán nhãn + viết tin khách, LoRA 2 chỉ cho nhận xét, cùng model gốc. Không xấu hơn → giữ một LoRA.
  - Khi tách: llama.cpp nạp và đổi LoRA lúc chạy; Ollama tạo 2 tên model dùng chung model gốc. Báo cáo ghi dung lượng mỗi LoRA và cách đóng gói để người dùng pull về.
  - Gán nhãn và viết tin khách luôn ở chung một LoRA, vì nằm trong cùng một lần sinh.
- Chạy thử ngắn trước khi chạy thật: 2 step với 16 mẫu (có mẫu dài nhất) để kiểm cài đặt, che loss, VRAM, tốc độ; xuất GGUF kiểm ở lần chạy thật, hỏng thì chạy lại chỉ xuất lại (người dùng chốt 2026-12-21: rút ngắn chạy thử).

## Cấu hình khởi điểm (đưa vào config, ghi trong báo cáo)
| Tham số | Giá trị | Lý do |
|---|---|---|
| Phương pháp | LoRA 16-bit (QLoRA 4-bit nếu hết VRAM) | Unsloth khuyên không QLoRA với Qwen3.5 (lệch lượng tử hoá); 4B cần khoảng 10 GB, vừa T4 16 GB (chốt 2026-12-21) |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 | Mặc định an toàn cho vài nghìn lượt |
| target modules | q,k,v,o,gate,up,down | Kiểm tra lại tên module với kiến trúc Qwen3.5 |
| lr | 2e-4, cosine, warmup 5% | |
| epochs | 2 (tối đa 3) | Train lâu → giận một màu, lặp câu cửa miệng |
| max_seq_length | Theo p95 đo ở bước 5 | |
| Loss | Chỉ phần `assistant` (phần ẩn + tin khách) | |
- Đánh giá val mỗi ~50 step, giữ checkpoint tốt nhất theo val loss, dừng sớm khi val loss tăng 2 lần liên tiếp.
- Val loss thấp chưa chắc giống người hơn → chọn checkpoint cuối cùng bằng bộ đo (skill `evaluate`), không chỉ bằng loss.
- Log: loss theo step, thời gian, VRAM đỉnh → `outputs/train/<run_id>/metrics.json`.

## DPO (bước 7)
- Cặp từ skill `build-dataset`. β = 0.1, 1 epoch, lr 5e-6 với LoRA, chạy tiếp trên adapter SFT tốt nhất.
- So SFT với SFT + DPO trên bộ đo, nhất là dấu hiệu giọng AI và "dịu quá nhanh"; kiểm tra DPO không làm hỏng bám kịch bản và độ đúng gán nhãn.
- Có thể thêm cặp "phản ứng sai chiều" (căng thẳng tăng mà tin khách lại dịu): đề xuất, chốt ở bước 7.

## Sau khi train
- Lưu adapter `outputs/adapters/<run_id>/` (không commit).
- Merge + xuất GGUF Q4_K_M, đo token/giây và RAM trên MacBook.
- Sinh đầu ra trên bộ đo cùng tham số sinh với mốc A–C → skill `evaluate`.

## Báo cáo
Line chart loss train/val (đánh dấu checkpoint chọn) · bảng cấu hình, thời gian, VRAM · bảng so base vs instruct · 3 hội thoại mẫu ở checkpoint đầu/giữa/cuối để thấy văn phong thay đổi · có overfit không, checkpoint nào được chọn và vì sao.
