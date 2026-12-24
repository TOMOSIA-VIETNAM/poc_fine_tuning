# POC — AI đóng vai khách hàng đòi hoàn hàng nhiều tính cách

Kế hoạch đầy đủ, lý do các lựa chọn: `README.md`. Kịch bản: `docs/kich-ban-hoan-hang.md`, chính sách đổi trả: `docs/chinh-sach-doi-tra.md`. Trạng thái từng bước: `reports/PROGRESS.md`.

## Mục tiêu
Fine-tune một model nhỏ đóng vai **khách hàng đòi hoàn hàng, với 4 tính cách: nổi nóng, lo lắng, lươn lẹo, dễ tính** (mở rộng 2026-12-16, trước đó chỉ có khách nổi nóng; danh mục: `docs/tinh-cach-khach.md`). Người nói chuyện với nó là nhân viên CSKH. AI đóng vai khách hàng phải giữ vai suốt hội thoại dài, phản ứng theo cách nhân viên xử lý, và **viết như người thật nhắn tin, không có giọng AI**.

## Phạm vi (chốt 2026-12-15, sửa 2026-12-16)
- **Chỉ làm bản chat bằng chữ.** Giọng nói để sau, làm POC riêng.
- **Một model fine-tune duy nhất** (chốt 2026-12-16, thay cho "chỉ fine-tune phần khách nói"): việc cần hiểu hoặc viết tiếng Việt giao model; việc cần chính xác tuyệt đối, chỉnh được ngay, giải thích bằng con số giao code. Lúc dùng không cần LLM lớn; Claude chỉ dùng lúc làm dữ liệu.
  - **Model làm 3 việc:**
    1. Đọc câu nhân viên → một nhãn trong danh sách cố định, viết trong phần suy nghĩ ẩn (`<think>`) trước tin khách. Thẻ khách và chính sách nằm trong prompt để xét được "hứa sai" theo nhóm.
    2. Viết tin khách đúng tính cách, đúng mức căng thẳng và bước do code điền vào.
    3. Nhận xét cuối phiên: khách thuộc kiểu nào (kèm tin để lộ), nhân viên xử lý có hợp kiểu khách không. **Hoãn (chốt 2026-12-21): bước 6 chưa train việc này**, chỉ train việc 1 + 2; mẫu nhận xét đã dựng ở bước 5 giữ lại. Khi làm lại: đo riêng, kém thì dùng LLM lớn; nếu train chung làm tin khách lộ giọng AI thì tách ra một LoRA riêng trên cùng model gốc (skill `train-lora`).
  - **Code làm:** bốc thẻ khách; cộng trừ căng thẳng, chuyển bước, kết thúc phiên (`src/poc/sim/rules.py`); ghi lỗi chính sách, kết quả hai chiều, diễn biến căng thẳng; bộ kiểm tra sau mỗi tin khách; màn hình chat.
  - **Một lượt:** nhân viên gửi tin → model viết `<think>nhãn` → code dừng, kiểm nhãn có trong danh sách, tính căng thẳng và bước, điền nốt phần ẩn → model viết tiếp tin khách → bộ kiểm tra.
  - **Chạy không có app** (dự phòng): dữ liệu train có cả mức căng thẳng và bước trong phần ẩn (do luật sinh), nên model tự tính được, kém chính xác hơn. Có app thì code đè số đúng.
- Model gốc, thử theo thứ tự: **Qwen3.5-4B → Qwen3.5-2B → Qwen3-1.7B**, mỗi model so bản base + LoRA với bản instruct + LoRA. Chỉ xuống model nhỏ hơn khi model lớn hơn đã đạt ngưỡng.
- Luôn đo mốc chưa fine-tune (mốc A–C: cùng model gốc làm cả gán nhãn lẫn viết tin bằng prompt) trước. Mốc C đã đạt ngưỡng → dừng, không fine-tune.
- Giai đoạn phụ trong README (phân loại cảm xúc ticket để ưu tiên hàng chờ): chưa làm, chưa có skill.

## Dữ liệu (chốt 2026-12-16)
Shop không có chat thật, không có nhân viên đóng vai. Dữ liệu do Claude (agent phụ) viết: cả tin khách lẫn tin nhân viên, tin nhân viên phải ăn khớp với tin khách. Người dùng đọc mù để đo độ chân thật và tự đóng vai khách một số hội thoại (chỉ dùng cho bộ đo, làm mốc người). Chi tiết: `reports/PROGRESS.md`.

## Quy trình: làm TỪNG BƯỚC, dừng sau mỗi bước
| Bước | Nội dung | Skill |
|---|---|---|
| 0 | Chốt đầu vào: kịch bản hoàn hàng, trần thô lỗ, danh sách dấu hiệu giọng AI | `scenario`, `persona-style` |
| 1 | Gom hội thoại thật, ẩn danh, đưa về định dạng chung (shop không có chat thật: thay bằng hội thoại người dùng đóng vai, chỉ cho bộ đo) | `real-data` |
| 2 | Dựng bộ đo + cách chấm, chốt ngưỡng đạt | `evaluate` |
| 3 | Dựng khung chạy: luật kịch bản, định dạng lượt (phần ẩn + tin khách), model gốc chạy bằng prompt cho cả 3 việc, bộ kiểm tra, màn hình chat | `simulator`, `scenario` |
| 4 | Đo mốc A–C chưa fine-tune theo thứ tự model | `evaluate` |
| 5 | Dựng dữ liệu train cho 3 việc (đảo vai, phần ẩn có nhãn + trạng thái, nhận xét cuối phiên) | `build-dataset`, `persona-style` |
| 6 | SFT bằng LoRA trên T4, một model cho cả 3 việc | `train-lora` |
| 7 | DPO chống giọng AI | `build-dataset`, `train-lora` |
| 8 | Ghép vào khung, cho nhân viên dùng thử, báo cáo tổng kết | `simulator`, `step-report` |

Quy tắc bắt buộc:
- **Mỗi lượt chỉ làm một bước.** Bước nào cũng bắt đầu bằng skill `poc-step` và skill của bước đó.
- Kết thúc bước = báo cáo `reports/step-XX-*.md` + cập nhật `reports/PROGRESS.md`, rồi **dừng lại hỏi người dùng**.
- Lựa chọn có đánh đổi → nêu phương án + khuyến nghị trong báo cáo, không tự chốt âm thầm.
- Mọi model, mọi mốc so trên **cùng một bộ đo**; bộ đo không bao giờ dùng để train.

## Môi trường & phần cứng
- Máy local: MacBook Intel i5, 8 GB RAM, **không GPU** → xử lý dữ liệu, chấm điểm, chạy luật, chạy model 4-bit để thử.
- Train và sinh hàng loạt: Colab/Kaggle T4 qua notebook trong `notebooks/`. Notebook chỉ chứa phần cần GPU, gọi lại code trong `src/poc/`.
- Python 3.12 qua `uv`. Chạy: `uv run python -m poc.steps.sXX_<tên>`.

## Cấu trúc thư mục
```
docs/                     # tài liệu đầu vào do người dùng duyệt
  kich-ban-hoan-hang.md   # đặc tả kịch bản, nguồn sự thật cho luật
  chinh-sach-doi-tra.md   # chính sách đổi trả của shop, chuẩn "đúng chính sách"
  tinh-cach-khach.md      # danh mục tính cách khách, POC làm 4
  ke-hoach-du-lieu.md     # cách thu thập dữ liệu (đóng vai, nháp + sửa, chat thật)
configs/poc.yaml          # tham số dùng chung (đường dẫn, seed, model, số liệu kịch bản)
src/poc/common/           # io, config, ẩn danh, bộ kiểm tra, style biểu đồ
src/poc/sim/              # luật kịch bản, định dạng lượt, gọi model, bộ kiểm tra (từ bước 3)
src/poc/steps/            # sXX_<tên>.py, mỗi bước một script
tests/                    # test cho luật kịch bản và bộ kiểm tra
notebooks/                # chỉ phần chạy GPU
data/{raw,interim,processed}/   # KHÔNG commit
outputs/{predictions,sessions,adapters}/  # KHÔNG commit
reports/PROGRESS.md, reports/step-XX-*.md, reports/figures/, reports/data/
```
Chỉ tạo thư mục khi bước đang làm cần tới.

Quy ước code, dữ liệu cá nhân và báo cáo: `.claude/rules/`.
