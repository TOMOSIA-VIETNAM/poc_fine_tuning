---
name: step-report
description: Mẫu và tiêu chuẩn viết báo cáo phân tích, đánh giá cho từng bước của POC fine-tuning (reports/step-XX-*.md) và báo cáo tổng kết bước 8 — gồm cấu trúc mục, cách chọn biểu đồ/sơ đồ (matplotlib, Mermaid), cách viết phần phân tích. Dùng khi kết thúc một bước, khi cần viết/cập nhật báo cáo, hoặc khi người dùng hỏi kết quả một bước.
---

# Báo cáo bước

File: `reports/step-XX-<tên>.md` (XX hai chữ số). Viết cho người đọc là team kỹ thuật + quản lý, tiếng Việt, câu ngắn. Mỗi con số trong báo cáo phải lấy từ `reports/data/step-XX.json` hoặc output thật — không ước đoán.

Bước chạy nhiều vòng (bước 3, 5, 6): **mỗi vòng một báo cáo riêng** `step-XX-vN-<tên>.md`, không gộp hai vòng vào một file. Đầu file có link sang vòng trước/sau; báo cáo vòng sau được có bảng so với vòng trước.

## Cấu trúc
```markdown
# Bước XX — <Tên bước>
> Ngày: YYYY-MM-DD · Trạng thái: Hoàn thành / Cần chốt quyết định · Script: `src/poc/steps/sXX_...py`

## Tóm tắt
3–5 dòng: làm gì, kết quả chính (có số), điều quan trọng nhất cần biết.

## Luồng xử lý
Sơ đồ Mermaid: input → các bước xử lý → output (ghi số dòng trên mũi tên nếu có).

## Kết quả
Bảng số liệu chính + biểu đồ (mỗi biểu đồ có 1 câu nói nó cho thấy điều gì).

## Phân tích & đánh giá
- Điểm tốt / đạt kỳ vọng
- Vấn đề, rủi ro phát hiện được (kèm ví dụ cụ thể, đã ẩn danh)
- Ảnh hưởng tới các bước sau

## Quyết định cần chốt
Mỗi quyết định: các phương án → khuyến nghị + lý do. Không có thì ghi "Không".

## Bước tiếp theo
```

## Chọn hình minh hoạ
Nạp skill `dataviz` trước khi vẽ biểu đồ. Ảnh lưu `reports/figures/step-XX-<tên>.png`, nhúng bằng `![mô tả](figures/...)`.

| Muốn cho thấy | Dùng |
|---|---|
| Luồng xử lý, kiến trúc, quy trình | Mermaid `flowchart LR` |
| Dữ liệu bị lọc qua từng bước | Bar ngang theo thứ tự bước lọc, ghi số còn lại + % bị loại |
| Phân bố độ dài, theo năm | Histogram / bar theo năm |
| Cơ cấu theo nhóm (lĩnh vực, loại câu trả lời) | Bar (không dùng pie) |
| So sánh nhiều hệ thống trên nhiều tiêu chí | Grouped bar có khoảng tin cậy |
| Điểm theo hệ thống × lĩnh vực | Heatmap |
| Quá trình train | Line chart loss train/val theo step |
| Chia tập dữ liệu | Mermaid hoặc bar xếp chồng theo năm, tô màu theo tập |

**Mỗi biểu đồ chỉ một đơn vị đo.** Trước khi vẽ, kiểm tra mọi cột/đường/điểm có cùng đơn vị không (vd. "cặp hỏi–đáp" và "bài viết" là hai đơn vị khác nhau). Nếu không:
1. Quy về một đơn vị nếu được (vd. đổi sang %, hoặc chỉ đếm cặp hỏi–đáp).
2. Không quy được → tách thành nhiều biểu đồ riêng, mỗi biểu đồ một đơn vị.
3. Phần khác đơn vị chỉ có 1–3 con số → không vẽ, viết thành câu trong báo cáo (vd. "10.841 bài được tách thành 31.649 cặp").
Nói chung: nếu vài con số diễn đạt được bằng một câu thì không cần biểu đồ.

**Đơn vị phải rõ:** nhãn trục x và y luôn ghi đại lượng + đơn vị ("Số cặp hỏi–đáp", "Độ dài câu trả lời (số từ)", "Năm đăng bài"); số lớn định dạng kiểu Việt Nam (10.841); đường tham chiếu (trung vị, ngưỡng) có chữ ghi giá trị kèm đơn vị.

Mermaid phải xem được trong VS Code (extension "Markdown Preview Mermaid Support") và GitHub. Giữ nhãn ngắn, ≤ 10 node mỗi sơ đồ.

## Viết phần phân tích
- Câu đầu mỗi mục = kết luận, sau đó mới là bằng chứng.
- So với kỳ vọng / ngưỡng đặt ra trong config, không chỉ liệt kê số.
- Luôn có ít nhất 2–3 ví dụ thật (đã ẩn danh) cho vấn đề quan trọng.
- Nói rõ giới hạn: mẫu nhỏ, judge có thể lệch, số liệu ước tính.
- Báo cáo phải đọc hiểu được khi không theo dõi cuộc trò chuyện: không gọi quyết định/câu hỏi bằng mã ("1B", "câu hỏi mở số 3"). Nêu lại câu hỏi (kèm ví dụ) → hướng đi đã chọn → vì sao. Ở PROGRESS, "Đã chốt" cũng viết nội dung quyết định thành chữ.

## Xuất PDF (bắt buộc sau mỗi lần viết/sửa báo cáo)
Báo cáo được chia sẻ dưới dạng PDF (`reports/pdf/step-*.pdf`) → mỗi lần tạo hoặc sửa bất kỳ `reports/step-*.md` nào (kể cả sửa nhỏ, đổi biểu đồ), xuất lại ngay trong cùng lượt:
```bash
uv run --with markdown-it-py python -m poc.export_reports
```
Script xuất lại toàn bộ báo cáo (cần Node cho Mermaid, Google Chrome để in PDF). Kiểm tra dòng `→ reports/pdf/...` cho file vừa sửa và không có cảnh báo `không tìm thấy ảnh`. Trong tin nhắn cuối, nói rõ PDF đã được cập nhật.

## Báo cáo tổng kết (Bước 8)
`reports/step-08-tong-ket.md` — viết cho người không đọc các báo cáo bước:
1. Bài toán & cách tiếp cận (1 sơ đồ toàn POC).
2. Dữ liệu: nguồn, các bước lọc, chia tập (1 hình).
3. Kết quả: bảng + grouped bar so sánh model gốc vs fine-tuned trên Test 1 và Test 2 (chỉ số tự động + chấm tay mù), tỉ lệ bịa.
4. Ví dụ trước/sau (3–5 câu).
5. Chi phí & thời gian (GPU train, inference).
6. Giới hạn & hướng phát triển (RAG với kho luật hiện hành, DPO, dữ liệu thật hơn).
Đề nghị người dùng xuất bản thành Artifact nếu cần chia sẻ.
