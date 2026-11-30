# Bước 01 — Dữ liệu train từ thuvienphapluat (hdpl)
> Ngày: 2026-11-30 · Trạng thái: Cần chốt quyết định · Script: `src/poc/steps/s01_prepare_hdpl.py` · Số liệu: `reports/data/step-01.json`, mẫu: `reports/data/step-01-samples.json`

## Tóm tắt
- Từ **10.841 bài** thuộc 2 lĩnh vực (Lao động – Tiền lương 7.334, Bảo hiểm 3.507; trên tổng 109.543 bài của bộ dữ liệu) thu được **16.895 cặp hỏi–đáp sạch**.
- Chia theo thời gian: **train 10.122** (≤ 2024) · **val 200** (2025) · **test 300** (2026), val/test cân bằng 2 lĩnh vực. 6.273 cặp năm 2025–2026 còn lại chưa dùng.
- Phát hiện quan trọng nhất: mỗi bài là **bài SEO gộp 2–3 câu hỏi**, câu đầu thường là nội dung câu view. Tách theo tiêu đề con giúp bỏ phần câu view và rút câu trả lời từ trung vị **1.018 → 321 từ**.
- Hai rủi ro cần chốt: **11% tập train (1.158 cặp) trích luật đã bị thay thế** (Luật BHXH 2014, BLLĐ 2012), và **toàn bộ val/test là câu hỏi dạng tiêu đề biên tập**, không phải câu người dân tự viết.

## Luồng xử lý
```mermaid
flowchart LR
    A["4 file documents<br/>109.543 bài"] -- "lọc 2 lĩnh vực" --> B["10.841 bài"]
    B -- "tách theo tiêu đề con" --> C["31.649 cặp"]
    C -- "độ dài · căn cứ luật<br/>· chủ đề · câu view" --> D["23.208 cặp"]
    D -- "bỏ trùng + gần trùng" --> E["16.895 cặp"]
    E -- "≤ 2024" --> TR["train 10.122"]
    E -- "2025, bỏ câu giống train" --> VA["val 200"]
    E -- "2026, bỏ câu giống train" --> TE["test 300"]
```

## Kết quả

### Phễu làm sạch
10.841 bài được tách thành 31.649 cặp hỏi–đáp (~2,9 cặp/bài với bài 2023–2026). Biểu đồ dưới đếm theo cặp hỏi–đáp từ bước tách bài trở đi.

![Phễu làm sạch](figures/step-01-funnel.png)

| Bước | Còn lại | Bị loại | Ghi chú |
|---|---:|---:|---|
| Bài thuộc 2 lĩnh vực | 10.841 bài | | |
| Tách thành cặp hỏi–đáp | 31.649 | | ~2,9 cặp/bài (bài 2023–2026); bài 2016–2021 giữ nguyên 1 cặp |
| Độ dài trả lời 40–1.500 từ | 30.781 | 868 | Chủ yếu tiêu đề không có nội dung, câu hỏi trắc nghiệm |
| Có căn cứ pháp luật | 27.973 | 2.808 | Địa chỉ cơ quan BHXH, lịch âm dương, mẫu văn bản không trích luật |
| Không phải nội dung câu view | 27.923 | 50 | Lịch vạn niên, tử vi, điểm chuẩn… |
| Đúng chủ đề lao động/BHXH | 23.208 | 4.715 | Bảo hiểm thương mại (cháy nổ, môi giới), giáo dục, thi hành án… bị gắn nhãn sai lĩnh vực |
| Bỏ trùng chính xác | 18.790 | 4.418 | Cùng câu hỏi hoặc cùng nguyên văn câu trả lời đăng lại nhiều lần |
| Bỏ gần trùng | 16.895 | 1.895 | Câu hỏi giống ≥ 90 **và** câu trả lời giống ≥ 80 |

Riêng việc gắn nhãn lĩnh vực sai và đăng lại bài cũ đã chiếm ~9.100 cặp bị loại, tức hơn một nửa lượng hao hụt.

### Chia tập theo thời gian
![Số cặp theo năm và tập](figures/step-01-years.png)

| Tập | Lao động – Tiền lương | Bảo hiểm | Tổng | Năm |
|---|---:|---:|---:|---|
| train | 6.223 | 3.899 | 10.122 | 2016–2024 |
| val | 100 | 100 | 200 | 2025 |
| test (Test 1) | 150 | 150 | 300 | 2026 |
| chưa dùng | 4.379 | 1.894 | 6.273 | 2025–2026 |

Trước khi lấy mẫu val/test, đã bỏ **591 câu (2025)** và **270 câu (2026)** giống câu hỏi trong train (ratio ≥ 85), để test không chứa câu model đã thấy.

### Độ dài câu trả lời
Trước khi tách, câu trả lời của cả bài dài trung vị 1.018 từ (P10 771, P90 1.374). Sau khi tách, mỗi cặp hỏi–đáp còn trung vị 321 từ:

![Độ dài câu trả lời](figures/step-01-answer-length.png)

| | Trung vị | P10 | P90 |
|---|---:|---:|---:|
| Cả bài (trước) | 1.018 từ | 771 | 1.374 |
| Cặp hỏi–đáp (sau) | 321 từ | 154 | 577 |
| Câu hỏi | 17 từ | 11 | 27 |

### Văn bản được trích
![Top văn bản được trích](figures/step-01-top-docs.png)

Bộ luật Lao động 2019 chiếm áp đảo (2.500 cặp). Có sự tập trung cao ở vài điều luật: **Điều 112 BLLĐ 2019 (nghỉ lễ, tết) xuất hiện trong 363 cặp**, Điều 98 (lương làm thêm giờ) 141, Điều 113 (nghỉ hằng năm) 139. 1.859 cặp (17%) trích văn bản theo cách regex chưa bắt được (viết tắt, thiếu năm) — không ảnh hưởng dữ liệu, chỉ ảnh hưởng thống kê này.

### Phiên bản luật
![Luật cũ / mới theo năm](figures/step-01-law-versions.png)

Luật BHXH 2024 (thay Luật BHXH 2014, hiệu lực 01/7/2025) mới xuất hiện từ 2024. Năm 2023 toàn bộ 603 cặp về BHXH trích luật 2014; năm 2024 trộn 459 cũ / 392 mới; 2025–2026 gần như chỉ còn luật mới. Bộ luật Lao động đã nhất quán (2019) từ 2023.

## Phân tích & đánh giá

**Đạt kỳ vọng**
- Dữ liệu đủ lớn: train 10.122 cặp, gấp 3–4 lần nhu cầu của bước 3 (2.000–3.000 mẫu) → còn chỗ để lọc chặt hơn.
- Tách theo tiêu đề con là quyết định đúng: bỏ được phần câu view ở đầu bài và đưa câu trả lời về độ dài phù hợp model nhỏ.
- Bỏ gần trùng theo cả câu hỏi lẫn câu trả lời tránh loại oan. Ngưỡng chỉ theo câu hỏi ban đầu đã gộp nhầm "thẻ BHYT được **đổi**" với "được **cấp lại**", "**chậm** đóng" với "**trốn** đóng". Các cặp còn bị coi là gần trùng hiện nay đều là cùng một câu hỏi viết khác (xem `near_dup` trong file mẫu).

**Vấn đề phát hiện**
1. **Trộn luật cũ/mới (rủi ro bịa):** 1.158 cặp train (11%) trích Luật BHXH 2014 hoặc BLLĐ 2012. Cùng một câu hỏi (vd. điều kiện hưởng chế độ ốm đau) có đáp án theo hai luật với số điều khác nhau → model dễ trộn số điều, trích sai.
2. **Câu hỏi gần như toàn dạng tiêu đề biên tập:** chỉ 485 cặp train (4,8%) là câu người dân tự viết — hầu hết từ năm 2016, và 78 trong số đó trích luật cũ. Val/test 0%. Test 1 vì vậy chỉ đo được "model học kiểu dữ liệu TVPL"; Test 2 (câu hỏi thật từ cổng BHXH) là bắt buộc để biết model dùng được thực tế không.
3. **Câu trả lời thiên về chép nguyên văn luật:** 89% câu trả lời train mở đầu bằng "Căn cứ/Theo Điều…" rồi chép điều luật; chỉ 69% có câu kết luận ("Như vậy…"). Nếu train nguyên dạng này, model sẽ học chép luật dài thay vì trả lời thẳng — và chép luật từ trí nhớ là nơi dễ bịa nhất.
4. **Điều luật lặp nhiều:** Điều 112 BLLĐ chép lại trong 363 cặp → model dễ học vẹt, và trả lời mọi câu về ngày nghỉ bằng cùng một đoạn.
5. **Lỗi nhỏ còn sót:** tiêu đề và nội dung đôi khi lệch nhau (vd. tiêu đề hỏi nghỉ 30/4 nhưng nội dung nói lịch 2/9); vài chữ bị tách đôi khi chuyển HTML ("như sa u:"); 11% câu hỏi train thuộc lương khu vực công (công chức, viên chức, giáo viên, lực lượng vũ trang) — vẫn đúng lĩnh vực nhưng khác loại câu hỏi người lao động hay hỏi.

**Ảnh hưởng tới các bước sau**
- Bước 3 phải: tái cấu trúc câu trả lời (kết luận trước, căn cứ ngắn gọn), giới hạn số mẫu mỗi điều luật, và áp dụng quyết định về luật cũ.
- Bước 4/6: Test 1 toàn câu hỏi dạng tiêu đề → kết quả Test 1 sẽ đẹp hơn thực tế; phải đọc cùng Test 2.

## Quyết định cần chốt
1. **Luật đã bị thay thế trong tập train**
   - A. Giữ nguyên tất cả.
   - B. **Bỏ 1.158 cặp trích Luật BHXH 2014 / BLLĐ 2012** (train còn ~8.960). *Khuyến nghị:* test 2026 theo luật mới, tránh model trộn hai phiên bản. Hệ quả cần biết: đáp án tham chiếu của Test 2 (cổng BHXH, trước 7/2025) trích Luật BHXH 2014 → chỉ số khớp căn cứ trên Test 2 sẽ thấp hơn dù model trả lời đúng luật hiện hành; báo cáo đánh giá sẽ tách riêng điểm này.
   - C. Giữ nhưng gắn nhãn năm luật vào câu trả lời.
2. **6.273 cặp 2025–2026 chưa dùng:** *khuyến nghị* chưa đưa vào train — train đã dư, và giữ ranh giới thời gian sạch giữa train/val/test. Xem lại nếu bước 6 cho thấy model thiếu kiến thức luật mới.
3. **Giới hạn số mẫu mỗi điều luật** (vd. tối đa 15 cặp/điều) và **tái cấu trúc câu trả lời**: *khuyến nghị* làm ở bước 3 khi lấy mẫu 2.000–3.000 cặp train.
4. **Ngưỡng lọc hiện tại** (độ dài 40–1.500 từ, gần trùng 90 + câu trả lời 80, loại test giống train ≥ 85): *khuyến nghị* giữ nguyên — mẫu bị loại đã kiểm tra bằng mắt đều hợp lý.

## Việc để sau
- Sửa các chữ bị tách đôi khi chuyển HTML (cần đối chiếu với HTML gốc trong config `pages`) — chưa đáng làm ở POC.
- Bắt thêm các kiểu trích dẫn regex chưa nhận ra (viết tắt "BLLĐ", thiếu năm) — cần cho bộ kiểm tra trích dẫn ở bước 4.

## Bước tiếp theo
Bước 2 — thu thập ~450 câu hỏi thật đã có trả lời từ cổng BHXH (2019 → 5/2025), ẩn danh, phân loại kiểu câu trả lời; tải ≤ 1 trang/giây, ước tính 15–20 phút.
