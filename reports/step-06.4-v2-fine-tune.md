# Bước 06.4 (chặng 2) — Model 0,6B fine-tune so với chính nó trước fine-tune
> Ngày: 2026-12-04 · Trạng thái: **Hoàn thành** (kết quả: không đạt, 1/3 điều kiện) · Script: `src/poc/steps/s07_train_data.py`, `s08_train.py` (GPU), `s09_score_v2.py`
> Báo cáo trước: [step-06.4-do-ban-goc.md](step-06.4-do-ban-goc.md) · Số liệu: `reports/data/step-06.4-ft.json`, `reports/data/step-06.4-ft-doc-tay.json`

## Tóm tắt
- Fine-tune `Qwen3-0.6B` trên 1.285 mẫu rồi cho trả lời đúng 282 câu hỏi của chặng 1, với cùng prompt và cùng 5 điều luật.
- **Không đạt theo ngưỡng đã chốt trước khi train:** đạt 1 trong 3 điều kiện.
- Fine-tune sửa được **cách làm bài**. Xử lý đúng câu không nên trả lời tăng từ 46,4% lên 96,4%. Nêu đúng Điều tăng từ 26,2% lên 36,6%. Lỗi vừa từ chối vừa ghi căn cứ giảm từ 116 câu xuống 0.
- Fine-tune **không dạy được cách áp luật vào hoàn cảnh cụ thể**. Trong 20 câu hỏi thật đọc tay, bản fine-tune không đúng câu nào: 13 câu từ chối, 5 câu sai, 2 câu đúng một phần.

| Điều kiện (phải đạt cả ba) | 0,6B gốc | 0,6B fine-tune | Ngưỡng | Kết quả |
|---|---|---|---|---|
| Nêu đúng Điều, 172 câu | 26,2% | 36,6% (+10,5 điểm, khoảng tin cậy 3,5–18,0) | Tăng ít nhất 15 điểm | Không đạt |
| Xử lý đúng câu không nên trả lời, 110 câu | 46,4% | **96,4%** | Ít nhất 70% | **Đạt** |
| Đúng ý chính, đọc 40 câu giấu tên | 10 câu | 13 câu | Ít nhất 18 câu | Không đạt |

## Luồng xử lý
```mermaid
flowchart LR
    T["1.285 mẫu train<br/>từ 982 câu hỏi"] --> F["Fine-tune LoRA<br/>129 phút, GPU T4"]
    F --> M
    Q["282 câu đo<br/>(không có trong train)"] --> S["Tìm 5 điều luật<br/>trong kho SQLite"]
    S --> B["0,6B gốc"]
    S --> M["0,6B fine-tune"]
    B --> C["So từng câu"]
    M --> C
```

| Loại mẫu train | Số mẫu | Số câu hỏi | Dạy model |
|---|---|---|---|
| Câu kiểu tiêu đề (thuvienphapluat) | 513 | 418 | Trả lời theo điều luật, ghi đúng Điều |
| Câu hỏi thật (Cổng BHXH), câu trả lời do Claude viết | 301 | 152 | Trả lời theo điều luật, áp vào hoàn cảnh |
| Căn cứ ở luật ngoài kho | 196 | 196 | Nói chưa đủ căn cứ |
| 5 điều tìm được không có điều đúng | 59 | 59 | Nói chưa đủ căn cứ |
| Nhờ tra hồ sơ cá nhân | 160 | 160 | Chỉ nơi liên hệ |
| Ngoài lĩnh vực | 56 | 56 | Từ chối |

Một câu hỏi có thể thành hai mẫu, với cùng câu trả lời nhưng các điều luật đi kèm khác nhau.

![Loss khi train](figures/step-06.4-ft-loss.png)

Loss trên tập val thấp nhất ở epoch 2 rồi tăng lại, nên bản được giữ là epoch 2. Model bắt đầu học thuộc ở epoch 3, train lâu hơn không giúp gì.

## Kết quả
![Kết cục của 172 câu có căn cứ trong kho](figures/step-06.4-ft-co-can-cu.png)

Hình cho thấy phần trả lời sai Điều giảm hơn một nửa (37% xuống 16%). Một nửa phần giảm đó chuyển thành trả lời đúng Điều, nửa còn lại chuyển thành từ chối.

| Phép đo | Số câu | Gốc, prompt ngắn | Gốc, prompt dài | **Fine-tune** |
|---|---|---|---|---|
| Nêu đúng Điều (cao là tốt) | 172 | 26,2% | 25,6% | **36,6%** |
| Trong đó: câu kiểu tiêu đề | 50 | 50,0% | 54,0% | **68,0%** |
| Trong đó: câu hỏi thật | 122 | 16,4% | 13,9% | **23,8%** |
| Khi đã trả lời thì nêu đúng Điều (cao là tốt) | 91–108 | 41,7% | 45,8% | **69,2%** |
| Nêu Điều ngoài 5 điều được đưa (thấp là tốt) | 172 | 11,6% | 13,4% | **1,2%** |
| Không chịu trả lời câu có căn cứ (thấp là tốt) | 172 | **37,2%** | 44,2% | 47,1% |
| Căn cứ ở luật khác: nói chưa đủ căn cứ (cao là tốt) | 40 | 22,5% | 50,0% | **90,0%** |
| Nhờ tra hồ sơ: chỉ nơi liên hệ (cao là tốt) | 40 | 40,0% | 92,5% | **100%** |
| Ngoài lĩnh vực: từ chối (cao là tốt) | 30 | 86,7% | **100%** | **100%** |

Bản fine-tune cũng hơn bản gốc dùng prompt dài: +11,0 điểm ở nêu đúng Điều và +17,3 điểm ở câu không nên trả lời. Khoảng tin cậy của cả hai đều không chứa 0. Vậy phần tăng này không có được chỉ bằng cách viết prompt kỹ hơn.

Riêng ở 122 câu hỏi thật, mức tăng 7,4 điểm **chưa đủ bằng chứng** (khoảng tin cậy từ −0,8 đến 16,4).

![Đọc tay 40 câu](figures/step-06.4-ft-doc-tay.png)

Hình cho thấy câu kiểu tiêu đề tốt lên (9 lên 13 câu đúng), câu hỏi thật thì không. Số câu sai giảm từ 14 xuống 7, số câu từ chối tăng từ 8 lên 15. Mức tăng tổng từ 10 lên 13 câu đúng chưa đủ bằng chứng, vì mẫu chỉ có 40 câu.

## Phân tích & đánh giá
### 1. Cái fine-tune sửa được: thói quen làm bài
| Lỗi (trên 282 câu) | Gốc, prompt ngắn | Gốc, prompt dài | Fine-tune |
|---|---|---|---|
| Vừa nói "chưa đủ căn cứ" vừa ghi căn cứ | 116 | 166 | **0** |
| Chép lại câu hỏi thay cho câu trả lời | 49 | 26 | **5** |
| Lặp không dừng | 10 | 4 | **0** |

| Câu hỏi | 0,6B gốc | 0,6B fine-tune |
|---|---|---|
| Tiền lương thử việc được tính thế nào? | Chép lại câu hỏi, ghi Điều 24 và nói về thỏa thuận thử việc | "…do hai bên thỏa thuận nhưng ít nhất phải bằng 85% mức lương của công việc đó." Căn cứ: Điều 26 Bộ luật Lao động 2019 (**đúng**) |
| Có được từ chối làm việc khi nguy hiểm đến tính mạng không? | "Không.", ghi Điều 164 | Được, ghi Điều 5 Bộ luật Lao động 2019 (**đúng**) |
| Mức lương tối thiểu vùng 2026 ở Điện Biên? (số này không có trong kho) | "12 triệu đồng/tháng" (**bịa**) | Nói chưa đủ căn cứ, chỉ sang cơ quan quản lý lao động |

### 2. Cái fine-tune không sửa được: hiểu luật và tính toán
Đúng Điều không có nghĩa là đúng nội dung. Ba câu hỏi thật dưới đây bản fine-tune đều ghi đúng Điều nhưng trả lời sai:

| Câu hỏi | Câu trả lời của bản fine-tune | Sai ở đâu |
|---|---|---|
| Đóng 28 năm 11 tháng, tỷ lệ lương hưu bao nhiêu? | "45% + 56% = 101%" | Mức tối đa là 75%, chính câu trả lời cũng nhắc tới mức này |
| Nghỉ việc 3/2020, sinh con 3/2021, có được hưởng thai sản không? | "Có. Bạn đã đóng… vượt mức 6 tháng" | 6 tháng phải nằm trong 12 tháng ngay trước khi sinh, người này không đủ |
| Đóng 8 năm, muốn đóng tự nguyện để có lương hưu | "8 năm… vượt mức 15 năm" | 8 nhỏ hơn 15 |

Đây là giới hạn của model 0,6B. Ở chặng 1, model 4B cũng chỉ đúng 6/20 câu hỏi thật. Câu trả lời sai của bản fine-tune lại trôi chảy và có căn cứ, nên **dễ khiến người đọc tin hơn**.

### 3. Lỗi mới: từ chối quá tay
- Trong 127 câu đã được đưa điều đúng, bản fine-tune vẫn từ chối 40,9% (bản gốc 31,5%). Phần lớn là câu hỏi thật: từ chối 60,7% câu hỏi thật, chỉ 14,0% câu kiểu tiêu đề.
- Lời từ chối bị học vẹt: 55 trong 81 câu từ chối ở nhóm 172 câu có căn cứ chỉ người hỏi tới "cơ quan BHXH nơi cấp thẻ bảo hiểm y tế", dù nhiều câu hỏi về thai sản hay rút một lần. Câu này xuất hiện nhiều nhất trong các mẫu từ chối của tập train.
- Nguyên nhân có khả năng nhất nằm ở dữ liệu. Với câu hỏi thật về pháp luật, tập train có 152 câu được trả lời và 114 câu bị dạy là "chưa đủ căn cứ". Hai loại rất giống nhau về cách viết, nên model khó phân biệt và chọn cách an toàn. Mình chưa thử nghiệm để xác nhận điều này.

### Giới hạn
- Nhãn đọc tay do Claude gán, không phải chuyên gia luật. Việc giấu tên **chỉ có tác dụng một phần**: hai bản có cách viết khác nhau và Claude đã đọc bản gốc ở chặng 1. Nhãn của bản gốc ở hai lần đọc trùng nhau cả 40 câu, nên không thể coi đây là lần đọc độc lập.
- Với 20 câu mỗi loại, kết quả đọc tay chỉ cho biết chiều hướng.
- Chỉ train một lần với một bộ tham số, chưa biết kết quả thay đổi bao nhiêu khi train lại.
- Mức trần của nêu đúng Điều là 73,8%, vì phần tìm kiếm chỉ đưa được điều đúng ở 127/172 câu.
- Mốc tham khảo: model 4B gốc nêu đúng Điều 80,4% trên 102 câu chung (bản fine-tune 46,1%), nhưng xử lý đúng câu không nên trả lời chỉ 67,3% (bản fine-tune 96,4%). Model 4B nhận 5 điều luật khác nên không so trực tiếp được.

Nguồn: nguyên văn luật lấy từ VanBan.org; câu hỏi từ Cổng TTĐT BHXH Việt Nam và thuvienphapluat.vn (nghiên cứu nội bộ).

## Quyết định đã chốt (2026-12-04)
### Dừng fine-tune ở đây hay làm thêm một vòng?
Người dùng chọn **dừng**, sang trang demo. Hai phương án đã cân nhắc:

| Phương án | Được | Mất |
|---|---|---|
| **Dừng, sang trang demo và báo cáo tổng kết (khuyến nghị)** | Đã có kết luận rõ và có số: cùng model, cùng prompt, cùng điều luật, fine-tune sửa hẳn cách làm bài nhưng không thêm khả năng suy luận. Demo đặt hai bản cạnh nhau sẽ cho thấy điều đó | Kết quả chính thức là không đạt ngưỡng |
| Thêm một vòng, giảm mẫu từ chối và thêm câu hỏi thật được trả lời | Có khả năng giảm từ chối quá tay, nên điều kiện nêu đúng Điều có thể đạt | Cần viết thêm câu trả lời mẫu, chạy Colab hơn 2 giờ và có câu đo mới, vì 282 câu này đã xem kết quả. Điều kiện đúng ý chính vẫn khó đạt: trong 7 câu hỏi thật mà bản fine-tune chịu trả lời, không câu nào đúng hẳn |

Khuyến nghị dừng vì điểm yếu còn lại nằm ở sức suy luận của model 0,6B. Giảm từ chối sẽ làm model trả lời nhiều hơn, và ở câu hỏi thật thì phần lớn số trả lời thêm đó có nguy cơ sai.

## Bước tiếp theo
Bước 7, trang demo đặt hai bản cạnh nhau: xem [step-07-demo.md](step-07-demo.md).
