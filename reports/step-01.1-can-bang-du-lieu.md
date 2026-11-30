# Bước 01.1 — Cân bằng lại tập train
> Ngày: 2026-11-30 · Trạng thái: Hoàn thành (có 1 rủi ro cần theo dõi) · Script: `src/poc/steps/s01_1_rebalance.py` · Số liệu: `reports/data/step-01.1.json`

## Tóm tắt
- Áp dụng các quyết định đã chốt ở bước 1: **1B** bỏ cặp trích luật đã bị thay thế · **2** chưa dùng dữ liệu 2025–2026 · **3** giới hạn số cặp mỗi điều luật · **4** giữ nguyên ngưỡng lọc.
- Tập train mới: **3.000 cặp**, chia **50% Lao động / 50% Bảo hiểm** (trước: 63/37), mỗi điều luật **tối đa 15 cặp** (trước: Điều 112 BLLĐ có 346 cặp), vẫn **phủ 640/643 điều luật** của toàn bộ train.
- Val còn 195, test còn 299 (bỏ 5 và 1 cặp trích luật cũ).
- Rủi ro mới: bỏ luật cũ làm mất **54% cặp về ốm đau, thai sản** và **53% cặp về BHXH một lần** — đúng các chủ đề người dân hỏi nhiều trên cổng BHXH.

## Trả lời câu hỏi mở số 3
> "Giới hạn số mẫu mỗi điều luật có đúng là xử lý việc data mỗi luật không đồng đều không?"

Đúng, nhưng mới xử lý **một trong hai tầng** không đồng đều:

| Tầng không đồng đều | Ví dụ | Cách xử lý ở bước này |
|---|---|---|
| Từng điều luật bị chép lặp | Điều 112 BLLĐ (nghỉ lễ) nằm trong 346 cặp | Giới hạn 15 cặp/điều |
| Chủ đề lệch | Lương khu vực công 14,5%, BHXH một lần 0,7% | Chia 50/50 hai nhóm + lấy mẫu theo căn bậc hai số lượng chủ đề |

Ngoài ra, việc ưu tiên chọn cặp mang điều luật chưa có trong mẫu giúp giữ độ phủ: nếu chọn ngẫu nhiên, 3.000 cặp chỉ phủ 381/643 điều; cách mới phủ 640/643. Đây là phần trả lời trực tiếp cho lo ngại "model quên các mục còn lại".

## Luồng xử lý
```mermaid
flowchart LR
    A["train bước 1<br/>10.122 cặp"] -- "bỏ luật cũ<br/>(−1.158)" --> B["8.964 cặp"]
    B -- "gán 16 chủ đề" --> C["2 nhóm: LĐ / BH"]
    C -- "mỗi nhóm 1.500 cặp<br/>chia theo √ số lượng" --> D["lấy mẫu:<br/>ưu tiên câu người dân viết,<br/>ưu tiên điều luật mới,<br/>≤ 15 cặp/điều"]
    D --> E["train cân bằng<br/>3.000 cặp"]
```

## Kết quả

### Tỉ trọng chủ đề
![Tỉ trọng chủ đề trước và sau](figures/step-01.1-topics.png)

Chủ đề lớn bị giảm tỉ trọng (Lương khu vực công 14,5% → 9,4%), chủ đề nhỏ được tăng (BHXH tự nguyện 1,1% → 3,0%, BHXH một lần 0,7% → 2,2%) mà **không nhân bản mẫu nào**. Phân chia 16 chủ đề dựa trên từ khoá ở câu hỏi, rồi đến văn bản được trích; 15% cặp (nhóm "Khác") không xếp được vào chủ đề cụ thể.

### Điều luật lặp nhiều
![Điều luật lặp nhiều trước và sau](figures/step-01.1-provisions.png)

Không điều luật nào vượt 15 cặp. Tỉ lệ cặp trích Bộ luật Lao động 2019 giảm từ 25,7% xuống 16,9%.

### Các chỉ số khác

| Chỉ số | Trước (8.964 cặp) | Sau (3.000 cặp) |
|---|---:|---:|
| Nhóm Lao động / Bảo hiểm | 63,0% / 37,0% | 50,0% / 50,0% |
| Số điều luật khác nhau được trích | 643 | 640 |
| Nhiều nhất một điều luật | 346 cặp | 15 cặp |
| Câu hỏi do người dân tự viết | 4,5% | 13,6% |
| Độ dài câu trả lời (trung vị) | 325 từ | 322 từ |

Test 1 (299 cặp) có 59,5% thuộc nhóm Bảo hiểm theo cách gán chủ đề này, gần với tỉ lệ 50% của train mới hơn trước.

## Phân tích & đánh giá

**Đạt kỳ vọng**
- Hết lệch cấp điều luật và giảm mạnh lệch cấp chủ đề, đồng thời giữ được gần như toàn bộ độ phủ điều luật — model vẫn thấy hầu hết các mục, chỉ không thấy cùng một đoạn luật hàng trăm lần.
- Câu hỏi do người dân tự viết tăng từ 4,5% lên 13,6% nhờ được ưu tiên — gần hơn với kiểu câu hỏi của Test 2.
- Độ dài câu trả lời không đổi, nên việc cân bằng không làm thay đổi kiểu câu trả lời.

**Rủi ro: bỏ luật cũ lấy mất nhiều nhất ở các chủ đề BHXH người dân hay hỏi**

| Chủ đề | Trước khi bỏ luật cũ | Bị bỏ | Còn lại | Trên cổng BHXH (tỉ trọng câu hỏi) |
|---|---:|---:|---:|---:|
| Ốm đau, thai sản | 673 | 54% | 310 | 15,0% |
| BHXH một lần | 138 | 53% | 65 | 10,2% |
| Thu nộp, sổ BHXH | 862 | 41% | 507 | ~40% (gồm thu nộp + sổ, thẻ) |
| Hưu trí, tử tuất | 715 | 31% | 495 | 2,1% |

Lý do: năm 2023 các bài về BHXH đều theo Luật BHXH 2014. Với BHXH một lần, chỉ còn 65 cặp cho cả tập train (đã dùng hết). Hệ quả dự kiến: Test 2 sẽ yếu ở đúng những chủ đề này. Lấy mẫu theo căn bậc hai đã đẩy các chủ đề này lên tối đa có thể, nhưng không thể vượt quá số mẫu đang có.

**Giới hạn của cách đo**
- Chủ đề gán bằng từ khoá nên chỉ là ước lượng; 15% không xác định được.
- "Không đồng đều" chỉ được đo theo điều luật nhận ra bằng regex; 17% cặp không nhận ra trích dẫn nên không bị giới hạn bởi quy tắc 15 cặp/điều.

## Quyết định cần chốt
Không có quyết định bắt buộc. Một việc cần theo dõi:
- **Thiếu mẫu ốm đau – thai sản và BHXH một lần.** Nếu Test 2 ở bước 6 cho thấy model yếu rõ ở các chủ đề này, phương án đã có sẵn: bổ sung riêng các cặp thuộc 2 chủ đề này từ dữ liệu 2025 theo luật mới (đang để "chưa dùng"), sau khi loại câu giống val/test. Tạm thời giữ đúng quyết định 2 (chưa dùng).

## Bước tiếp theo
Bước 2 — thu thập ~450 câu hỏi thật từ cổng BHXH. Bước 3 sẽ dùng `data/processed/hdpl_balanced_{train,val,test}.parquet` thay cho bản chưa cân bằng.
