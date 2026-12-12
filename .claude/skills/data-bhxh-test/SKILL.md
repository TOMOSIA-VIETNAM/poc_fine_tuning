---
name: data-bhxh-test
description: Bước 2 của POC — thu thập tập test thực tế từ cổng hỏi đáp BHXH Việt Nam (baohiemxahoi.gov.vn/hoidap) - tải lịch sự, chỉ câu đã trả lời, lấy mẫu đều 10 lĩnh vực, ẩn danh, phân loại kiểu câu trả lời (chính sách / tra hồ sơ / chuyển nơi khác). Dùng khi làm bước 2 hoặc cần thu thập thêm câu hỏi thật từ cổng BHXH.
---

# Bước 2 — Tập test thực tế từ cổng BHXH

Script: `src/poc/steps/s02_collect_bhxh.py` → `data/raw/bhxh/` (HTML/JSON thô, có thông tin cá nhân, không đưa đi đâu), `data/processed/bhxh_test.parquet` (đã ẩn danh).

## Cấu trúc trang (khảo sát 2026-11-30)
- Danh sách: `https://baohiemxahoi.gov.vn/hoidap/Pages/default.aspx?CateID={id}&Page={n}` — 7 câu/trang, có tiêu đề, ngày gửi, trạng thái, `?ItemID=`; **không có câu trả lời**. Tham số `FromDate`, `ToDate` (dd/mm/yyyy) dùng được để lọc thời gian.
- Chi tiết: `?ItemID={id}` — các nhãn: `Người gửi:`, `Email:`, `Ngày gửi:`, `Lĩnh vực:`, `Trạng thái:`, `Nội dung câu hỏi:`, `Trả lời bởi:`, `Ngày trả lời:`, `Câu trả lời:`; nội dung kết thúc trước `DANH MỤC HỎI ĐÁP`.
- CateID: 3 Ốm đau, thai sản · 4 Tai nạn lao động, bệnh nghề nghiệp · 5 Hưu trí, tử tuất · 6 Bảo hiểm y tế · 7 BHXH tự nguyện · 8 Thu - nộp BHXH, BHYT, BHTN · 9 BHXH một lần · 10 Câu hỏi khác · 11 BH thất nghiệp · 12 Sổ BHXH - Thẻ BHYT.
- Trang mới nhất phần lớn "Chưa trả lời"; câu đã trả lời từ 2016 đến khoảng 5/2025.

## Cách tải
- ≤ 1 request/giây, User-Agent rõ ràng, retry có backoff, **lưu tiến độ** để chạy tiếp khi bị ngắt.
- Chỉ dùng trang công khai, không thử API SharePoint ẩn.
- Lọc thời gian 2019-01-01 → 2025-05-31, chỉ `Đã trả lời`. Lấy mẫu đều 60 câu/lĩnh vực, ≤ 2 câu mỗi trang danh sách → 590 câu (đã chạy 2026-11-30). Server chậm (~4 giây/trang) → 3 luồng chung một khoá giãn cách, vẫn ≤ 1 request/giây. Trang đã tải là cache.

## Ẩn danh (trước khi ghi `data/interim` trở đi)
Họ tên (dòng `Người gửi`, "Tôi tên là…", "Tôi là …"), email, số điện thoại, mã số BHXH (10 số), CCCD/CMND (9/12 số), mã thẻ BHYT (vd. `SV4313120529428`), số hồ sơ/quyết định. Thay bằng token `[TÊN]`, `[EMAIL]`, `[MÃ_BHXH]`… Đếm số lần thay theo loại → báo cáo. Câu trả lời cũng phải ẩn danh (BHXH hay nhắc lại tên + mã số).

## Phân loại kiểu câu trả lời
- `chinh_sach`: giải thích quy định, thường trích luật → **Test 2 chính**.
- `tra_ho_so`: "Qua tra cứu mã số…", trả lời dựa trên hồ sơ cá nhân → test phụ (đáp án mong đợi: hướng dẫn liên hệ cơ quan BHXH / tổng đài 1900 9068).
- `chuyen_noi_khac`: ngoài thẩm quyền / đề nghị liên hệ nơi khác → test phụ.
Phân loại bằng luật đơn giản (regex trên mẫu câu "Qua tra cứu…", "không thuộc thẩm quyền…", "đề nghị liên hệ…"); ca không khớp luật nào → gán `chinh_sach` và gắn cờ để người dùng xem lại. Kiểm tra tay 30 mẫu, ghi độ khớp. Không dùng API ngoài.

## Số liệu cho `reports/data/step-02.json`
Số trang đã tải, thời gian chạy, số lỗi; số câu theo lĩnh vực; theo kiểu câu trả lời; số lượng thông tin cá nhân đã thay theo loại; độ dài câu hỏi so với hdpl (để thấy khác biệt văn phong); thời gian trả lời (ngày gửi → ngày trả lời); tỉ lệ câu trả lời nhắc luật cũ (Luật BHXH 2014).

## Biểu đồ gợi ý
Mermaid luồng thu thập + ẩn danh · bar số câu theo lĩnh vực tô màu theo kiểu câu trả lời · histogram độ dài câu hỏi BHXH vs hdpl · bar số thông tin cá nhân đã ẩn theo loại.

## Lưu ý cho phân tích
- Câu trả lời của BHXH theo luật trước 7/2025, model train trên hdpl (2023–2026) có thể trích luật mới hơn → không chấm kiểu "giống đáp án".
- Kiểm tra trùng với hdpl (thuvienphapluat có thể đăng lại) — việc so trùng làm ở bước 3.
