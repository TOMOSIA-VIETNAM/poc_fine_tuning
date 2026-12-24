---
name: real-data
description: Bước 1 - gom hội thoại thật của khách đòi hoàn hàng, ẩn danh, lọc hội thoại nhiều lượt, đưa về định dạng chung, chia train/val/bộ đo theo hội thoại, đo đặc trưng văn phong của khách thật. Dùng khi làm bước 1, khi nhận thêm dữ liệu thật, hoặc khi cần làm lại ẩn danh.
---

# Bước 1: hội thoại thật

Nguồn chưa chốt. Dataset công khai đã tìm (2026-12-15): không có nguồn đạt, xem `reports/step-01-tim-nguon-du-lieu.md`. Trước khi viết code, hỏi người dùng: hệ thống nào xuất dữ liệu, định dạng gì, khoảng bao nhiêu hội thoại, ai cho phép dùng để train. Không có quyền dùng thì dừng.

## Luồng
`data/raw/` (bản thô, có thông tin cá nhân, không đi đâu) → `data/interim/conversations.jsonl` (đã ẩn danh) → `data/processed/{train,val,eval}.jsonl`.

## Ẩn danh (trước khi ghi `data/interim/`)
- Tên, số điện thoại, email, địa chỉ, mã đơn, mã vận đơn, số tài khoản, link. Ở cả tin khách lẫn tin nhân viên.
- Ở `interim`, thay bằng token (`[TÊN]`, `[SĐT]`, `[MÃ_ĐƠN]`…) và đếm số lần thay theo loại.
- Khi xuất dữ liệu train và bộ đo, thay token bằng **giá trị giả trông tự nhiên**: token là tín hiệu lạ người thật không gõ, model sẽ học theo (bài học từ `../fine-tuning-poc`).
- Kiểm tra tay 30 hội thoại sau ẩn danh, ghi số chỗ còn sót vào báo cáo. Còn sót thì sửa luật rồi chạy lại.

## Định dạng chung
```json
{"conversation_id": "...", "channel": "chat|app|san",
 "turns": [{"role": "customer|staff", "text": "...", "ts": "..."}],
 "meta": {"source": "real", "product": "...", "outcome": "refunded|exchanged|abandoned|unknown"}}
```
Tin khách gửi liên tiếp giữ thành nhiều turn liền nhau: kiểu nhắn nhiều tin ngắn là đặc trưng cần học.

## Lọc
- Chỉ giữ hội thoại về hoàn hàng, đổi trả, hàng lỗi (từ khoá + xem mẫu bằng mắt). In 20 mẫu bị loại để kiểm tra.
- Ưu tiên hội thoại nhiều lượt; ghi phân bố số lượt.
- Gắn mức thô lỗ 1–3 cho từng tin khách, giữ cả tin chửi tục nặng. Tin rơi vào mục cấm (`docs/kich-ban-hoan-hang.md` mục 7): sửa hoặc loại, đếm số lượng.

## Chia tập
- Quy tắc người dùng chốt (2026-12-15): nguồn nào nhiều thì chia một phần train, một phần test; nguồn nào ít thì chỉ dùng để test.
- Chia theo **hội thoại**, không cắt một hội thoại vào hai tập. Có ngày thì chia theo thời gian (mới nhất làm bộ đo).
- Loại gần trùng giữa các tập (cùng khách nhắn lại nhiều kênh).
- Phần bộ đo giao cho skill `evaluate`, không bao giờ dùng để train.

## Số liệu cho `reports/data/step-01.json`
Số hội thoại sau từng bước lọc; phân bố số lượt; độ dài tin khách (từ); số thông tin cá nhân đã thay theo loại; **đặc trưng văn phong khách thật**: tỉ lệ tin có viết tắt, không dấu, viết hoa, "???", tỉ lệ tin có dấu hiệu giọng AI (dùng danh sách trong skill `persona-style`, kỳ vọng gần 0). Các con số này là mốc "giống người" cho bước 2 và 4.
