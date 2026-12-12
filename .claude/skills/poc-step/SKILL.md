---
name: poc-step
description: Quy trình chung để thực hiện MỘT bước của POC fine-tuning (bước 0–8) — đọc trạng thái, lập kế hoạch, viết code có comment ngắn, chạy thử nhỏ rồi chạy thật, sinh số liệu + biểu đồ, viết báo cáo phân tích, cập nhật PROGRESS và dừng chờ duyệt. Dùng khi người dùng nói "làm bước X", "tiếp tục", "bước tiếp theo", hoặc khi bắt đầu bất kỳ bước nào của POC. Cũng chứa hướng dẫn Bước 0 (thiết lập môi trường).
---

# Thực hiện một bước của POC

## Vòng làm việc (bắt buộc theo thứ tự)
1. **Xác định bước:** đọc `reports/PROGRESS.md`. Chỉ làm bước người dùng yêu cầu, hoặc bước kế tiếp đang "Chưa làm". Không gộp nhiều bước.
2. **Đọc bối cảnh:** báo cáo của bước trước (`reports/step-XX-*.md`) — đặc biệt mục "Quyết định cần chốt". Nạp skill riêng của bước (bảng trong `CLAUDE.md`).
3. **Nói kế hoạch ngắn** (3–6 gạch đầu dòng): làm gì, input → output, ước tính thời gian. Việc chạy lâu > 30 phút → hỏi người dùng trước. POC không dùng API LLM bên ngoài.
4. **Viết code** trong `src/poc/steps/sXX_<tên>.py` (theo quy ước comment bên dưới). Tham số đưa vào `configs/poc.yaml`, không hardcode.
5. **Chạy thử nhỏ** với `--limit` (vd. 50 dòng) → kiểm tra output bằng mắt (in 2–3 mẫu) → rồi mới chạy đầy đủ.
6. **Sinh số liệu & biểu đồ:** script ghi `reports/data/step-XX.json` + `reports/figures/step-XX-*.png`.
7. **Viết báo cáo** theo skill `step-report`, rồi **xuất lại PDF** (`uv run --with markdown-it-py python -m poc.export_reports` → `reports/pdf/`).
8. **Cập nhật** `reports/PROGRESS.md` (trạng thái, ngày, link báo cáo, quyết định đang chờ).
9. **Dừng lại.** Tin nhắn cuối: tóm tắt kết quả chính (3–5 dòng), link báo cáo, các quyết định cần người dùng chốt, đề xuất bước tiếp theo. Không tự sang bước sau.

## Quy ước comment
- Tiếng Việt, ngắn gọn. Tên hàm/biến tiếng Anh.
- Docstring đầu file: bước này làm gì, input → output, cách chạy.
- **Mỗi hàm (kể cả hàm lồng) có docstring một dòng** nói hàm làm gì. Có điểm cần chú ý (bẫy dữ liệu, tác dụng phụ, giả định, khác biệt khi chạy `--limit`) → thêm 1–2 dòng `Lưu ý: …`, ngắn gọn. Không có gì đáng chú ý thì chỉ một dòng.
- Comment trong thân hàm chỉ để giải thích **vì sao**: quyết định thiết kế, ngưỡng được chọn, bẫy dữ liệu. Không diễn giải lại điều code đã thể hiện.
- Không để code bị comment-out; không comment kiểu nhật ký ("đã sửa…").

```python
def sample_topic(group, k, used, cap):
    """Chọn ≤ k cặp của một chủ đề, mỗi điều luật không quá `cap` cặp.
    Lưu ý: sửa `used` tại chỗ — dùng chung giữa các chủ đề."""

# Tốt: giải thích quyết định / bẫy dữ liệu
# Chia theo năm thay vì ngẫu nhiên: TVPL đăng lại cùng chủ đề mỗi năm → chia ngẫu nhiên sẽ lọt đáp án sang test.
# Bỏ đuôi "Câu hỏi của chị X (Tỉnh)": vừa là thông tin cá nhân vừa là nhiễu cho model.

# Không viết: lặp lại điều code đã nói
# lặp qua từng dòng và lọc theo area
```

## Quy ước code chung
- Script chạy lại được (idempotent): bỏ qua phần đã có output trừ khi `--force`.
- Ghi log số dòng vào/ra ở mỗi bước lọc → chính các con số này làm biểu đồ các bước lọc trong báo cáo.
- Seed cố định (`configs/poc.yaml: seed`).
- Hàm dùng chung (đọc/ghi jsonl/parquet, ẩn danh, chuẩn hoá văn bản, style biểu đồ) đặt ở `src/poc/common/`, không chép lặp giữa các bước.
- Không commit `data/`, `outputs/`, khóa API.

## Bước 0 — Thiết lập môi trường
Mục tiêu: dự án chạy được `uv run python -m poc.steps.s00_check_env`.
- `uv init` với Python 3.12 (`uv python pin 3.12`), package `src/poc`.
- Dependency local: `pandas`, `pyarrow`, `datasets`, `huggingface_hub`, `pyyaml`, `rapidfuzz`, `matplotlib`, `requests`, `tqdm`. Phần train (unsloth, trl, peft) **không** cài local — chỉ trong notebook GPU.
- Tạo `configs/poc.yaml` (chỉ tham số bước 0–1 cần), `.gitignore` (data/, outputs/, .env), các thư mục trong `CLAUDE.md`.
- `s00_check_env.py`: in phiên bản Python/thư viện, phần cứng, kiểm tra truy cập Hugging Face tới dataset train và model gốc, ghi kết quả vào `reports/data/step-00.json`.
- Báo cáo bước 0: sơ đồ cấu trúc dự án + luồng dữ liệu toàn POC (Mermaid), bảng môi trường, phân chia việc local vs GPU.
