---
name: simulator
description: Bước 3 (dựng khung chạy) và bước 8 (ghép model đã fine-tune, cho nhân viên dùng thử) - nối model (gán nhãn trong phần ẩn, viết tin khách, nhận xét cuối phiên), luật kịch bản, bộ kiểm tra thành một vòng hội thoại, màn hình chat Gradio, ghi log phiên. Dùng khi dựng hoặc sửa khung chạy, đổi cách gọi AI đóng vai khách hàng (prompt hay model fine-tune), hoặc chuẩn bị buổi dùng thử.
---

# Khung chạy AI đóng vai khách hàng

## Một lượt (chốt 2026-12-16: một model, code chen giữa)
1. Nhân viên gửi câu → **model** viết phần ẩn `<think>nhãn: <nhãn>` rồi dừng (stop sau nhãn).
2. **Code** kiểm nhãn có trong danh sách (không có → sinh lại); **luật** cập nhật căng thẳng, bước, biến đếm, lỗi chính sách; kiểm tra kết thúc.
3. Code điền nốt phần ẩn (mức căng thẳng, bước) và đóng `</think>`, rồi cho **cùng model** viết tiếp tin khách từ đó. Bước 3–4: model gốc qua prompt (mốc A–C). Bước 8: model đã fine-tune.
4. **Bộ kiểm tra:** dấu hiệu giọng AI, vượt mức thô lỗ của phiên hoặc mục cấm, chi tiết ngoài thẻ khách. Lệch → sinh lại phần tin khách, tối đa 2 lần; vẫn lệch → ghi cờ, gửi câu ít lỗi nhất.
5. Tin có nhiều dòng → tách thành nhiều bong bóng chat.
6. Hết phiên → code tính kết quả hai chiều, lỗi chính sách, diễn biến căng thẳng; **cùng model** (prompt nhận xét) viết phần kiểu khách và nhận xét cách xử lý.

## Định dạng phần ẩn
Cố định, vd. `<think>nhãn: stall · căng thẳng: 7 → 9 · bước: B4</think>`, đặt đầu mỗi lượt khách. **Dùng đúng định dạng này khi tạo dữ liệu train** (skill `build-dataset`). Dữ liệu train có đủ cả ba phần để model chạy được cả khi không có app (tự tính số, kém chính xác hơn); có app thì code đè số đúng. Thẻ khách và chính sách nằm trong system prompt.
Tra tài liệu hiện hành (Context7) về chat template có `<think>` của Qwen3.5 và cách llama.cpp/Ollama tách phần suy nghĩ, tiếp tục sinh từ phần assistant đã điền sẵn, trước khi code.

## Chạy model
- Mốc A–C và thử nhanh: model 4-bit chạy local (llama.cpp/Ollama) hoặc trên Colab/Kaggle. Tra tài liệu hiện hành qua Context7 trước khi chọn, nhất là hỗ trợ Qwen3.5.
- Buổi dùng thử: chạy trên GPU (Colab/Kaggle, link Gradio tạm) cho nhanh; bản 4-bit local làm dự phòng. Ghi độ trễ đo được vào báo cáo.
- Tham số sinh: lấy mẫu (không greedy) để câu đa dạng; nhiệt độ, top_p, seed để trong config, dùng y hệt giữa các model.

## Màn hình chat (Gradio, một file `src/poc/sim/app.py`)
- Khung chat + nút chọn thẻ khách (hoặc ngẫu nhiên).
- Bảng bên cạnh cho người kiểm tra: bước, mức căng thẳng, nhãn câu nhân viên (từ phần ẩn), số lần sinh lại. Có nút ẩn bảng khi cho nhân viên luyện thật.
- Ghi chú rõ trên màn hình: đây là khách mô phỏng.

## Log phiên
`outputs/sessions/<session_id>.jsonl`: từng lượt với nhãn, trạng thái trước/sau, câu AI đóng vai khách hàng viết, cờ bộ kiểm tra, độ trễ. Báo cho người dùng thử biết phiên được ghi lại để đánh giá. Log dùng được làm dữ liệu đo cả hội thoại (skill `evaluate`), không dùng làm bộ đo đã chốt.

## Bước 8: dùng thử
Vài nhân viên dùng thử theo các chiến lược xử lý khác nhau; thu phản hồi bằng phiếu ngắn (khách có giống thật không, chỗ nào lộ là AI, khó ở đâu). Báo cáo: số phiên, độ trễ, tỉ lệ sinh lại, phản hồi, khuyến nghị đi tiếp hay dừng.
