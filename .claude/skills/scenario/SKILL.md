---
name: scenario
description: Kịch bản hoàn hàng và luật rẽ nhánh (phần 2) - thẻ khách, trạng thái phiên, nhãn câu nhân viên và mức cộng trừ giận, các bước B1–B5 và điều kiện chuyển, cách sửa kịch bản và giữ đặc tả khớp với config và code. Dùng ở bước 0 khi chốt kịch bản, ở bước 3 khi viết luật, hoặc bất cứ khi nào đổi nhãn, mức giận, bước, thẻ khách.
---

# Kịch bản và luật rẽ nhánh

## Nguồn sự thật
- `docs/kich-ban-hoan-hang.md`: đặc tả bằng chữ, giải thích vì sao. Người dùng duyệt file này.
- `configs/poc.yaml` mục `scenario` (từ bước 3): các con số (mức giận ban đầu, cộng trừ theo nhãn, ngưỡng chốt, ngưỡng leo thang, số lượt tối đa) và thẻ khách.
- `src/poc/sim/rules.py` (từ bước 3): code đọc config, không hardcode số.
Sửa kịch bản thì sửa **cả ba trong cùng lượt** và ghi vào đầu file đặc tả: ngày, đổi gì, vì sao.

## Bước 0: chốt kịch bản
Đi qua mục *Cần chốt* cuối `docs/kich-ban-hoan-hang.md` cùng người dùng:
- Chính sách hoàn hàng thật: ở `docs/chinh-sach-doi-tra.md`, cách hiểu áp vào kịch bản ở `docs/kich-ban-hoan-hang.md` mục 1. Dùng để quyết định phương án nào là "đúng chính sách" và yêu cầu chốt của khách có hợp lý không.
- Sản phẩm, lỗi, kiểu khách sát với khách thật của shop.
- Trần thô lỗ, danh sách dấu hiệu giọng AI (skill `persona-style`).
Báo cáo bước 0: bản kịch bản đã duyệt, những gì đổi so với bản nháp, những gì còn để chỉnh sau khi chạy thử.

## Luật (bước 3)
- Hàm thuần: `(state, staff_label) -> new_state`. Không gọi model, không đọc ngẫu nhiên ngoài seed.
- Mức giận: cộng theo bảng nhãn, giữ trong 2–10, **giảm tối đa 2 mỗi lượt**. Nhãn có "lần đầu / từ lần 2" đếm bằng biến đếm trong state.
- Chuyển bước đúng sơ đồ mục 4 của đặc tả; điều kiện kết thúc (chốt, bỏ đi, quá số lượt) kiểm tra sau mỗi lượt.
- Test trong `tests/test_rules.py`: mỗi nhãn, giới hạn 2–10, giới hạn giảm 2, từng cạnh chuyển bước, hai đoạn minh hoạ ở mục 8 của đặc tả cho ra đúng mức giận đã ghi.

## Đọc câu nhân viên (việc của model, chốt 2026-12-16)
- Model fine-tune gán nhãn trong phần ẩn `<think>` trước tin khách; không dùng LLM lớn lúc chạy. Code kiểm nhãn có trong danh sách của config, không có thì sinh lại.
- Câu nhân viên có thể mang hai ý (xin lỗi + bắt chờ): chọn nhãn chính theo thứ tự ưu tiên ghi trong config. Thứ tự này phải dùng y hệt khi gán nhãn dữ liệu train.
- Nhãn phụ thuộc thẻ khách và chính sách (cùng câu "em hoàn luôn" đúng ở nhóm A, là `over_promise` ở nhóm C): thẻ và chính sách luôn nằm trong prompt.
- Mốc chưa fine-tune (bước 3–4): cùng model gốc gán nhãn bằng prompt, đo độ đúng trên câu nhân viên của bộ đo.
