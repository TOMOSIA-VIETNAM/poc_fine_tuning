---
name: step-report
description: Mẫu và tiêu chuẩn viết báo cáo cho từng bước của POC AI đóng vai khách hàng (reports/step-XX-*.md) và báo cáo tổng kết bước 8 - cấu trúc mục, cách chọn biểu đồ và sơ đồ, cách viết phân tích, cách đưa ví dụ tin nhắn. Dùng khi kết thúc một bước, khi viết hoặc sửa báo cáo, hoặc khi người dùng hỏi kết quả một bước.
---

# Báo cáo bước

File `reports/step-XX-<tên>.md` (XX hai chữ số). Bước chạy nhiều vòng (4, 6, 7): mỗi vòng một file `step-XX-vN-<tên>.md`, đầu file có link sang vòng trước/sau, vòng sau có bảng so với vòng trước. Quy tắc chung: `.claude/rules/reports.md`.

## Cấu trúc
```markdown
# Bước XX — <Tên bước>
> Ngày: YYYY-MM-DD · Trạng thái: Hoàn thành / Cần chốt quyết định · Script: `src/poc/steps/sXX_...py`

## Tóm tắt
3–5 dòng: làm gì, kết quả chính (có số), điều quan trọng nhất cần biết.

## Luồng xử lý
Sơ đồ Mermaid: input → xử lý → output (ghi số lượng trên mũi tên nếu có).

## Kết quả
Bảng số liệu chính + biểu đồ, mỗi biểu đồ có một câu nói nó cho thấy điều gì.

## Ví dụ
2–4 đoạn hội thoại ngắn: tin khách thật (đã ẩn danh) và tin do AI đóng vai khách hàng viết cùng ngữ cảnh, đánh dấu chỗ lộ giọng AI hoặc chỗ làm tốt.

## Phân tích & đánh giá
- Điểm đạt kỳ vọng (so với ngưỡng đã chốt)
- Vấn đề, rủi ro (kèm ví dụ cụ thể)
- Ảnh hưởng tới các bước sau

## Quyết định cần chốt
Mỗi quyết định: các phương án → khuyến nghị + lý do. Không có thì ghi "Không".

## Việc để sau

## Bước tiếp theo
```

## Chọn hình minh hoạ
Nạp skill `dataviz` trước khi vẽ. Ảnh `reports/figures/step-XX-<tên>.png`, nhúng bằng `![mô tả](figures/...)`.

| Muốn cho thấy | Dùng |
|---|---|
| Luồng xử lý, kiến trúc, các bước kịch bản | Mermaid (`flowchart LR`, `stateDiagram-v2`), ≤ 10 node |
| Dữ liệu bị lọc qua từng bước | Bar ngang theo thứ tự bước lọc, ghi số còn lại + % bị loại |
| Phân bố số lượt, độ dài tin | Histogram |
| So nhiều model/mốc trên một tiêu chí | Bar có khoảng tin cậy, đường ngưỡng có ghi giá trị |
| Mức giận theo lượt | Line chart: mức kịch bản yêu cầu vs mức chấm được |
| Lỗi theo lượt (trôi vai) | Line chart tỉ lệ lỗi theo số thứ tự lượt |
| Quá trình train | Line chart loss train/val theo step |

Mỗi biểu đồ một đơn vị đo; nhãn trục ghi đại lượng + đơn vị; số kiểu Việt Nam (10.841; 0,85).

## Viết phân tích
- Câu đầu mỗi mục là kết luận, sau đó mới là bằng chứng.
- So với ngưỡng đã chốt, không chỉ liệt kê số.
- Nói rõ giới hạn: mẫu nhỏ, người chấm ít, LLM chấm có thể lệch, số ước lượng.

## Báo cáo tổng kết (bước 8)
`reports/step-08-tong-ket.md`, viết cho người không đọc các báo cáo bước:
1. Bài toán và cách tiếp cận (một sơ đồ: một model làm 3 việc, code làm luật và kiểm tra).
2. Dữ liệu: nguồn, ẩn danh, chia tập.
3. Kết quả: mốc A–C vs fine-tune theo 7 tiêu chí, thử nghiệm mù.
4. Ví dụ trước/sau (3–5 đoạn).
5. Chi phí, thời gian, độ trễ.
6. Phản hồi buổi dùng thử, giới hạn, hướng phát triển (voice, kịch bản khác).
Đề nghị người dùng đăng thành tài liệu chia sẻ nếu cần.
