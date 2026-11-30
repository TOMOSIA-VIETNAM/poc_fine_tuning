---
name: demo-app
description: Bước 7 của POC — dựng trang demo nhỏ để hỏi thử model fine-tuned (so sánh song song với model gốc), kèm kiểm tra trích dẫn và câu miễn trừ. Dùng khi làm bước 7 hoặc cần chuẩn bị phần trình diễn.
---

# Bước 7 — Trang demo

Mục tiêu: người xem gõ câu hỏi → thấy câu trả lời của model gốc và model fine-tuned cạnh nhau, trích dẫn được đánh dấu có thật / không tìm thấy.

## Cách chạy model (máy local không có GPU)
Chọn một, ghi rõ trong báo cáo:
- A. **GGUF Q4 + llama.cpp/Ollama trên CPU local:** không tốn GPU, nhưng chậm (model 4B trên i5 8 GB có thể vài token/giây) → cân nhắc dùng bản 1.7B cho demo.
- B. **Chạy trên Colab/Kaggle GPU** và mở giao diện Gradio bằng link share tạm thời: nhanh, nhưng phiên có giới hạn thời gian.
Khuyến nghị: B cho buổi demo trực tiếp, A làm phương án dự phòng.

## Giao diện (Gradio, một file `src/poc/demo/app.py`)
- Ô nhập câu hỏi + vài câu hỏi mẫu (lấy từ Test 2, đã ẩn danh).
- Hai cột: model gốc | model fine-tuned (cùng system prompt và decoding như bước 6).
- Dưới mỗi câu trả lời: danh sách trích dẫn, gắn nhãn "có trong danh mục văn bản" / "không tìm thấy" (dùng lại bộ kiểm tra trích dẫn của bước 6).
- Câu miễn trừ cố định và ghi nguồn dữ liệu (thuvienphapluat.vn, Cổng TTĐT BHXH Việt Nam).
- Không lưu câu hỏi người dùng nhập.

## Báo cáo bước 7
Mermaid kiến trúc demo · ảnh chụp màn hình 2–3 câu hỏi · độ trễ đo được theo phương án chạy · kịch bản trình diễn 10 phút (vấn đề → model gốc → fine-tune → kết quả → giới hạn & hướng phát triển).
