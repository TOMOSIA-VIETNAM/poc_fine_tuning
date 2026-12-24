---
name: poc-step
description: Quy trình chung để làm MỘT bước của POC AI đóng vai khách hàng khó tính (bước 0–8) - đọc trạng thái, nói kế hoạch, viết code, chạy thử nhỏ rồi chạy thật, sinh số liệu và biểu đồ, viết báo cáo, cập nhật PROGRESS và dừng chờ duyệt. Dùng khi người dùng nói "làm bước X", "tiếp tục", "bước tiếp theo", hoặc khi bắt đầu bất kỳ bước nào. Có hướng dẫn thiết lập môi trường cho lần đầu cần code.
---

# Làm một bước của POC

## Vòng làm việc (theo đúng thứ tự)
1. **Xác định bước:** đọc `reports/PROGRESS.md`. Chỉ làm bước người dùng yêu cầu, hoặc bước kế tiếp đang "Chưa làm". Không gộp nhiều bước.
2. **Đọc bối cảnh:** báo cáo bước trước, nhất là mục "Quyết định cần chốt"; `docs/kich-ban-hoan-hang.md` nếu bước động tới kịch bản. Nạp skill riêng của bước (bảng trong `CLAUDE.md`).
3. **Nói kế hoạch ngắn** (3–6 gạch đầu dòng): làm gì, input → output, ước tính thời gian. Việc chạy lâu hơn 30 phút, việc tốn tiền (API, GPU thuê), việc gửi dữ liệu ra ngoài → hỏi người dùng trước.
4. **Viết code** theo `.claude/rules/python-code.md`. Tham số đưa vào `configs/poc.yaml`.
5. **Chạy thử nhỏ** với `--limit`, in 2–3 mẫu để xem bằng mắt, rồi mới chạy đầy đủ.
6. **Sinh số liệu và biểu đồ:** `reports/data/step-XX.json`, `reports/figures/step-XX-*.png`. Nạp skill `dataviz` trước khi vẽ.
7. **Viết báo cáo** theo skill `step-report`.
8. **Cập nhật** `reports/PROGRESS.md`: trạng thái, ngày, link báo cáo, quyết định đang chờ (viết nội dung quyết định thành chữ).
9. **Dừng lại.** Tin nhắn cuối: kết quả chính (3–5 dòng, có số), link báo cáo, quyết định cần người dùng chốt, đề xuất bước tiếp theo. Không tự sang bước sau.

Bước không cần code (vd. bước 0 chốt kịch bản): bỏ qua 4–6, vẫn viết báo cáo ngắn và cập nhật PROGRESS.

## Điểm dừng bắt buộc
- Mốc C ở bước 4 đã đạt ngưỡng → báo cáo và đề xuất dừng, không tự sang fine-tune.
- Model lớn hơn chưa đạt ngưỡng → không xuống model nhỏ hơn.
- Kết quả đo không đổi so với vòng trước sau khi sửa → dừng, phân tích vì sao trước khi thử tiếp.

## Thiết lập môi trường (lần đầu bước nào cần code)
- `uv init` với Python 3.12 (`uv python pin 3.12`), package `src/poc`. Máy có Python mới hơn, quá mới cho nhiều thư viện ML.
- Dependency local: chỉ thêm khi bước đang làm cần (thường `pandas`, `pyarrow`, `pyyaml`, `matplotlib`, `tqdm`, `pytest`). Thư viện train (`unsloth`, `trl`, `peft`) **không** cài local, chỉ trong notebook GPU.
- Tạo `configs/poc.yaml` chỉ với tham số bước đó cần, `.gitignore` (`data/`, `outputs/`, `.env`, `.venv/`).
- Trước khi viết code dùng thư viện (transformers, unsloth, trl, llama.cpp, gradio…): tra tài liệu hiện hành qua Context7, nhất là chỗ hỗ trợ Qwen3.5 (kiến trúc mới, có thể chưa được mọi công cụ hỗ trợ).
