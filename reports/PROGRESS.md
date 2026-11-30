# Tiến độ POC

| Bước | Nội dung | Trạng thái | Ngày | Báo cáo | Quyết định đang chờ |
|---|---|---|---|---|---|
| 0 | Thiết lập môi trường | Cần chốt quyết định | 2026-11-30 | [step-00](step-00-moi-truong.md) | Kaggle hay Colab |
| 1 | Dữ liệu train hdpl | Hoàn thành | 2026-11-30 | [step-01](step-01-du-lieu-hdpl.md) | Đã chốt: 1B, 2 chưa dùng, 3 làm ở 1.1, 4 giữ nguyên |
| 1.1 | Cân bằng tập train (3.000 cặp) | Hoàn thành | 2026-11-30 | [step-01.1](step-01.1-can-bang-du-lieu.md) | Theo dõi: thiếu mẫu ốm đau–thai sản, BHXH một lần |
| 2 | Tập test thực tế BHXH | Chưa làm | | | |
| 3 | Dataset SFT | Chưa làm | | | |
| 4 | Baseline model gốc Qwen3-4B | Chưa làm | | | |
| 5 | Fine-tune LoRA (5b DPO tùy chọn) | Chưa làm | | | |
| 6 | Đánh giá sau fine-tune | Chưa làm | | | |
| 7 | Trang demo | Chưa làm | | | |
| 8 | Báo cáo tổng kết | Chưa làm | | | |

Trạng thái: Chưa làm · Đang làm · Cần chốt quyết định · Hoàn thành

## Ghi chú khảo sát trước khi bắt đầu (2026-11-30)
- Cổng BHXH: ~45.400 câu hỏi, ~32.500 đã trả lời (2016 → 5/2025); 60 mẫu: ~60% giải thích chính sách, ~25% tra hồ sơ cá nhân, ~12% chuyển nơi khác; câu trả lời trung vị ~200 từ, thời gian trả lời trung vị 6 ngày; 13/60 câu trích Luật BHXH 2014.
- hdpl (1/4 dữ liệu, 27.386 dòng): Lao động - Tiền lương 1.856, Bảo hiểm 876; ~28% câu hỏi dạng người đọc hỏi; câu trả lời trung vị ~1.000 từ; ~89% bài có cờ rác.
