---
paths:
  - "src/**/*.py"
  - "tests/**/*.py"
  - "notebooks/**"
---

# Quy ước code Python

## YAGNI: chỉ viết cái bước hiện tại cần
- Không dựng trước cho bước sau: hàm, tham số config, lớp trừu tượng, registry khi bước này chưa dùng.
- Không thêm tuỳ chọn, cờ CLI "phòng khi cần", ngoài `--limit` (chạy thử nhỏ) và `--force` (bỏ qua output đã có).
- Logic chỉ dùng một chỗ thì để tại chỗ; chỉ tách vào `src/poc/common/` khi bước thứ hai thực sự cần.
- Ưu tiên hàm thuần + dict/dataclass đơn giản; ưu tiên thư viện có sẵn hơn tự viết.
- Thấy cần mở rộng → ghi vào mục "Việc để sau" của báo cáo, không code luôn.

## Cấu trúc
- Mỗi bước một script `src/poc/steps/sXX_<tên>.py`, đọc tham số từ `configs/poc.yaml`, không hardcode đường dẫn, ngưỡng, tên model.
- Chạy lại được (idempotent): bỏ qua phần đã có output trừ khi `--force`. Seed cố định từ config.
- Log số dòng vào/ra ở mỗi bước lọc: chính các con số này làm biểu đồ trong báo cáo.
- Script ghi số liệu ra `reports/data/step-XX.json` và hình ra `reports/figures/step-XX-*.png`; phần phân tích do Claude viết trong báo cáo.
- Luật kịch bản (`src/poc/sim/`) là hàm thuần, có test trong `tests/` cho: cộng trừ mức giận, giới hạn 2–10, giảm tối đa 2 mỗi lượt, từng điều kiện chuyển bước.
- Notebook mỏng: cài thư viện GPU, lấy code + dữ liệu đã ẩn danh, gọi hàm trong `src/poc/`, nén kết quả. Không viết logic trong notebook.

## Comment
- Tiếng Việt, ngắn. Tên biến, hàm tiếng Anh.
- Docstring đầu file: bước này làm gì, input → output, cách chạy.
- Mỗi hàm (kể cả hàm lồng) có docstring một dòng. Có bẫy dữ liệu, tác dụng phụ, giả định → thêm 1–2 dòng `Lưu ý: …`.
- Comment trong thân hàm chỉ giải thích **vì sao**: quyết định, ngưỡng, bẫy dữ liệu. Không diễn giải lại điều code đã nói. Không để code bị comment-out, không comment kiểu nhật ký.

```python
def apply_anger_delta(anger: int, delta: int) -> int:
    """Cộng mức giận theo nhãn câu nhân viên, giữ trong 2–10.
    Lưu ý: giảm tối đa 2 mỗi lượt để khách không dịu ngay sau một câu dễ nghe."""

# Tốt: giải thích quyết định
# Giữ sàn 2: khách khó tính không về mức bình thường trong một phiên.

# Không viết: lặp lại điều code đã nói
# cộng delta vào anger
```
