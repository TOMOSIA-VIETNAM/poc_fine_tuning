# Bước 01 — Dữ liệu train từ thuvienphapluat (hdpl)
> Ngày: 2026-11-30 · Trạng thái: Cần chốt quyết định · Script: `src/poc/steps/s01_prepare_hdpl.py` · Số liệu: `reports/data/step-01.json`, mẫu: `reports/data/step-01-samples.json`

## Tóm tắt
- Từ **10.841 bài** thuộc 2 lĩnh vực (Lao động – Tiền lương 7.334, Bảo hiểm 3.507; trên tổng 109.543 bài của bộ dữ liệu) thu được **16.895 cặp hỏi–đáp sạch**.
- Chia theo thời gian: **train 10.122** (≤ 2024) · **val 200** (2025) · **test 300** (2026), val/test cân bằng 2 lĩnh vực. 6.273 cặp năm 2025–2026 còn lại chưa dùng.
- Phát hiện quan trọng nhất: từ 2023 mỗi bài là **bài SEO gộp 2–3 câu hỏi**, mở đầu mỗi câu bằng một dòng tiêu đề con kết thúc "?". Khoảng 21% bài có câu đầu là nội dung câu view (lịch âm, mẫu đơn, tuyển dụng…) hoặc không trích luật, so với 6% ở các câu sau. Tách theo tiêu đề con biến mỗi câu thành một cặp riêng → các bộ lọc sau loại được đúng phần câu view mà giữ phần hỏi–đáp luật trong cùng bài, đồng thời rút câu trả lời từ trung vị **1.018 → 321 từ**.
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

## Dữ liệu trước và sau khi xử lý
Phần này theo dõi một bài thật đi qua bước 1: bài id `138032585` (Bảo hiểm, đăng 27/8/2024, [link gốc](https://thuvienphapluat.vn/hoi-dap-phap-luat/thoi-gian-huong-che-do-om-dau-co-tinh-ngay-nghi-hang-tuan-khong-138032585.html)). Bài dài 859 từ. Sau bước 1, bài này còn đúng một cặp hỏi–đáp 197 từ.

```mermaid
flowchart LR
    A["Bài 138032585<br/>859 từ, 3 tiêu đề con"] -- "tách theo<br/>tiêu đề con" --> U0["Cặp -0: Ốm đau có tính<br/>ngày nghỉ hằng tuần?"]
    A --> U1["Cặp -1: Hồ sơ hưởng<br/>trợ cấp ốm đau?"]
    A --> U2["Cặp -2: Nộp hồ sơ ốm đau<br/>chậm nhất khi nào?"]
    U0 -- "trùng câu hỏi với<br/>bài 138035531 (10/2024)" --> X["Bị loại<br/>(giữ bản đăng sau)"]
    U1 -- "gần trùng với<br/>bài 138096329 (7/2026)" --> X
    U2 -- "nối dòng gãy, bỏ rác,<br/>gắn năm 2024" --> K["hdpl_train.parquet<br/>1 dòng"]
```

**Trước: một dòng trong `documents-*.parquet` của HF.** Bảng gốc có 18 cột. Script chỉ đọc 6 cột dưới đây; các cột `answer_html`, `citations`, `keywords`, `content_flags`… không dùng. Câu trả lời là văn bản thô, các dòng ngăn bằng `\n`, nhiều câu bị gãy giữa chừng khi chuyển từ HTML:

```json
{
  "id": "138032585",
  "url": "https://thuvienphapluat.vn/hoi-dap-phap-luat/thoi-gian-huong-che-do-om-dau-...-138032585.html",
  "area": "Bảo hiểm",
  "published_date": "2024-08-27T16:25:00+07:00",
  "question": "Thời gian hưởng chế độ ốm đau có tính ngày nghỉ hằng tuần không? Hồ sơ đề nghị hưởng trợ cấp ốm đau gồm những giấy tờ gì?",
  "answer": "Thời gian hưởng chế độ ốm đau có tính ngày nghỉ hằng tuần không?\nCăn cứ theo khoản 1 Điều 43\nLuật Bảo hiểm xã hội 2024\nquy định về thời gian hưởng chế độ ốm đau như sau:\n… (trích Điều 43) …\nThời gian hưởng chế độ ốm đau có tính ngày nghỉ hằng tuần không? (Hình từ Internet)\nHồ sơ đề nghị hưởng trợ cấp ốm đau gồm những giấy tờ gì?\nCăn cứ theo Điều 47\n… (trích Điều 47) …\nNgười lao động phải nộp hồ sơ hưởng trợ cấp ốm đau chậm nhất là khi nào?\nCăn cứ theo khoản 1 Điều 48\nLuật Bảo hiểm xã hội 2024\nquy định như sau:\nĐiều 48. Giải quyết hưởng trợ cấp ốm đau\n1. Người lao động có trách nhiệm nộp hồ sơ … chậm nhất là 45 ngày kể từ ngày trở lại làm việc.\n2. …\n3. …\nNhư vậy, người lao động phải nộp hồ sơ hưởng trợ cấp ốm đau chậm nhất là 45 ngày kể từ ngày trở lại làm việc."
}
```

**Sau: một dòng trong `data/processed/hdpl_train.parquet`.** Mỗi dòng bây giờ là một cặp hỏi–đáp, không còn là một bài:

```json
{
  "unit_id": "138032585-2",
  "article_id": "138032585",
  "url": "https://thuvienphapluat.vn/hoi-dap-phap-luat/thoi-gian-huong-che-do-om-dau-...-138032585.html",
  "area": "Bảo hiểm",
  "published_date": "2024-08-27T16:25:00+07:00",
  "year": 2024,
  "question": "Người lao động phải nộp hồ sơ hưởng trợ cấp ốm đau chậm nhất là khi nào?",
  "answer": "Căn cứ theo khoản 1 Điều 48 Luật Bảo hiểm xã hội 2024 quy định như sau:\nĐiều 48. Giải quyết hưởng trợ cấp ốm đau\n1. Người lao động có trách nhiệm nộp hồ sơ … chậm nhất là 45 ngày kể từ ngày trở lại làm việc.\n2. …\n3. …\nNhư vậy, người lao động phải nộp hồ sơ hưởng trợ cấp ốm đau chậm nhất là 45 ngày kể từ ngày trở lại làm việc.",
  "answer_words": 197,
  "question_style": "editorial",
  "docs": ["Luật Bảo hiểm xã hội 2024"],
  "split": "train"
}
```

| Trường | Lấy từ đâu / làm gì |
|---|---|
| `unit_id` | `id` của bài + số thứ tự tiêu đề con (`-0`, `-1`, `-2`) |
| `question` | Dòng tiêu đề con kết thúc bằng "?". Tiêu đề bài (`question` gốc) chỉ dùng cho bài trước 2023, vì bài cũ có một câu hỏi |
| `answer` | Các dòng giữa tiêu đề con này và tiêu đề con kế tiếp; bỏ dòng rác ("(Hình từ Internet)", "Trên đây là…"); nối dòng gãy ("Căn cứ theo khoản 1 Điều 48⏎Luật Bảo hiểm xã hội 2024⏎quy định…" thành một dòng) |
| `answer_words` | Số từ của `answer`, dùng cho bộ lọc 40–1.500 từ |
| `question_style` | `reader` nếu câu hỏi do người đọc viết (mở đầu "Tôi…", "Cho em hỏi…" hoặc dài > 40 từ), còn lại `editorial` |
| `docs` | Tên văn bản luật nhận ra bằng regex trong `answer`, dùng để đo luật cũ/mới |
| `year`, `split` | Năm đăng bài → train (≤ 2024), val (2025), test (2026) hoặc chưa dùng |

Ví dụ cho thấy hai việc chính của bước 1. Một bài bị tách thành nhiều cặp. Mỗi cặp sau đó bị lọc riêng: ở bài này, hai cặp đầu đã có bài khác đăng lại gần như nguyên văn, nên chỉ giữ bản mới hơn.

## Kết quả

### Các bước lọc
10.841 bài được tách thành 31.649 cặp hỏi–đáp (~2,9 cặp/bài với bài 2023–2026). Biểu đồ dưới đếm theo cặp hỏi–đáp từ bước tách bài trở đi.

![Số cặp còn lại sau từng bước lọc](figures/step-01-funnel.png)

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
- Tách theo tiêu đề con là quyết định đúng: phần câu view thành cặp riêng nên lọc bỏ được mà không mất cả bài, và câu trả lời về độ dài phù hợp model nhỏ.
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
