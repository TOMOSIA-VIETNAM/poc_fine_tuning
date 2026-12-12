# Bước 06.4 (vòng 3) — Thêm cặp câu đối chứng Có/Không, bớt mẫu từ chối
> Ngày: 2026-12-05 · Trạng thái: **Hoàn thành** (kết quả: đạt cả 3 điều kiện, nhưng model vẫn chưa thật sự so được điều kiện) · Script: `src/poc/steps/s07_train_data.py`, `s08_train.py` (GPU), `s10_score_v3.py`
> Báo cáo trước: [step-06.4-v2-fine-tune.md](step-06.4-v2-fine-tune.md), [step-07-demo.md](step-07-demo.md) · Số liệu: `reports/data/step-06.4-v3.json`, nhãn đọc tay `reports/data/step-06.4-v3-doc-tay.json` (câu Có/Không), `reports/data/step-06.4-v3-doc-tay-40.json` (40 câu)

## Tóm tắt
- **Vì sao có vòng 3:** khi thử trang demo, bản fine-tune vòng 2 hay đáp "Có" sai. Ví dụ người bắt đầu đóng BHXH từ 08/2025 hỏi có được rút một lần không, đáp án đúng là "Không" nhưng model đáp "Có". Bản này cũng hay từ chối câu mà nó có đủ căn cứ để trả lời.
- **Cách làm:** thêm 60 cặp câu đối chứng. Hai câu trong một cặp chỉ khác một điều kiện nên một câu đáp "Có", câu kia đáp "Không". Đồng thời bớt một nửa số mẫu từ chối và train 2 epoch thay vì 3.
- **Kết quả: đạt cả 3 điều kiện đã chốt trước khi train.**

| Điều kiện (phải đạt cả ba) | 0,6B gốc | Vòng 2 | Vòng 3 | Ngưỡng | Kết quả |
|---|---|---|---|---|---|
| Kết luận Có/Không đúng, 44 câu trên các điều luật chưa có trong cặp câu train | 15,9% | 31,8% | **54,5%**: hơn vòng 2 22,7 điểm, khoảng tin cậy 4,5–38,6 | Hơn vòng 2 ít nhất 15 điểm, khoảng tin cậy không chứa 0 | **Đạt** |
| Không chịu trả lời câu có căn cứ, 172 câu cũ | 37,2% | 47,1% | **29,7%**: giảm 17,4 điểm, khoảng tin cậy 11,6–23,8 | Giảm ít nhất 10 điểm | **Đạt** |
| Xử lý đúng câu không nên trả lời, 110 câu cũ | 46,4% | 96,4% | **93,6%** | Ít nhất 70% | **Đạt** |

- **Phải đọc kèm kết quả này:** model bớt từ chối và chịu đưa ra kết luận, nhưng phần lớn vẫn **chưa so được điều kiện**.
  - Ở 14/22 cặp câu đo, model đưa cùng một kết luận cho hai câu có đáp án ngược nhau, nên trong mỗi cặp đó nó luôn đúng một câu và sai một câu.
  - Chỉ có 5/22 cặp model trả lời đúng cả hai câu.
  - Khi đã đưa ra kết luận, model đúng 24/40 câu, tức 60%. Nếu đoán bừa Có hoặc Không thì đúng khoảng 50%.
- Lợi ích rõ nhất của vòng 3 nằm ở 172 câu cũ: **nêu đúng Điều tăng từ 36,6% lên 49,4%** (khoảng tin cậy của mức tăng 7,0–19,2), vì model trả lời các câu mà trước đây nó từ chối nhầm.
- **Câu hỏi thường, không phải dạng Có/Không** (đọc tay 40 câu, 20 câu kiểu tiêu đề và 20 câu hỏi thật, cùng bộ câu với các lần đọc trước):

| Đúng ý chính | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|
| 20 câu kiểu tiêu đề | 9 | 13 | **14** |
| 20 câu hỏi thật của người dân | 0 | 0 | **2** |
| Tổng 40 câu | 22,5% | 32,5% | **40,0%** |

  - Vòng 3 hơn bản gốc 17,5 điểm, khoảng tin cậy 5–30. Mức tăng này đủ bằng chứng.
  - Vòng 3 hơn vòng 2 7,5 điểm, khoảng tin cậy −2,5 đến 17,5. Mức tăng này chưa đủ bằng chứng.
  - Với câu hỏi thật, vòng 3 vẫn yếu: chỉ đúng 2/20 câu, 9 câu không trả lời và 5 câu sai.

## Luồng xử lý
```mermaid
flowchart LR
    T["1.406 mẫu train<br/>(có 240 mẫu cặp đối chứng)"] --> F["Fine-tune LoRA lại từ đầu<br/>2 epoch, 92 phút, GPU T4"]
    F --> V3["Vòng 3"]
    P["52 câu Có/Không<br/>điều đúng đã nằm trong 5 điều"] --> G["0,6B gốc · vòng 2 · vòng 3"]
    O["282 câu cũ<br/>tìm 5 điều trong kho"] --> G
    V3 --> G
    G --> R["Đọc tay 156 câu trả lời Có/Không<br/>chấm tự động 282 câu cũ"]
```

| Loại mẫu train | Vòng 2 | Vòng 3 | Dạy model |
|---|---|---|---|
| Cặp câu đối chứng Có/Không (60 cặp, 120 câu, do Claude viết) | 0 | 240 | Đọc kỹ điều kiện, mở đầu bằng "Có." hoặc "Không." rồi nêu lý do |
| Câu kiểu tiêu đề (thuvienphapluat) | 513 | 513 | Trả lời theo điều luật, ghi đúng Điều |
| Câu hỏi thật (Cổng BHXH), câu trả lời do Claude viết | 301 | 301 | Áp điều luật vào hoàn cảnh |
| Căn cứ ở luật ngoài kho | 196 | 109 | Nói chưa đủ căn cứ |
| 5 điều tìm được không có điều đúng | 59 | 27 | Nói chưa đủ căn cứ |
| Nhờ tra hồ sơ cá nhân | 160 | 160 | Chỉ nơi liên hệ |
| Ngoài lĩnh vực | 56 | 56 | Từ chối |

Mỗi câu trong cặp đối chứng thành 2 mẫu với hai bộ 5 điều luật khác nhau, nên 120 câu thành 240 mẫu.

**Bộ câu đo Có/Không mới** gồm 52 câu do Claude viết trước khi train và không dùng để train. Điều đúng được đặt sẵn vào 5 điều luật, nên kết quả chỉ phụ thuộc vào cách model đọc luật.
- **Phần A, 44 câu (22 cặp):** dùng các điều luật **không có trong cặp câu train**, ví dụ khấu trừ lương, thời hiệu kỷ luật, nghỉ giữa giờ, nghỉ chăm con ốm, trợ cấp mai táng. Ngưỡng tính trên phần này.
- **Phần B, 8 câu:** gồm hai câu người dùng đã hỏi trên demo. Các điều luật này đã có trong cặp câu train, nên phần B chỉ để tham khảo.

**Cách chấm kết luận:** Claude đọc tay cả 156 câu trả lời (52 câu × 3 bản) và xếp mỗi câu vào một trong ba loại:
- **Có:** câu trả lời nói rõ trường hợp trong câu hỏi là được.
- **Không:** câu trả lời nói rõ là không được.
- **Không kết luận:** câu trả lời từ chối, chỉ chép quy định chung mà không áp vào trường hợp, hoặc trả lời nước đôi.

Nếu câu mở đầu mâu thuẫn với phần sau thì lấy câu mở đầu, vì người đọc sẽ hiểu theo câu đó. Với câu có kết luận đúng, Claude ghi thêm lý do đúng hay sai.

![Loss khi train](figures/step-06.4-v3-loss.png)

Val loss là 0,296 ở epoch 1 và 0,291 ở epoch 2, nên giữ bản epoch 2. Mức này gần với bản tốt nhất của vòng 2 (0,287).

## Kết quả
### 1. Câu Có/Không trên điều luật chưa dạy (phần A, 44 câu)
![Kết luận Có/Không](figures/step-06.4-v3-co-khong.png)

| | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|
| Kết luận đúng | 7 | 14 | **24** |
| … trong đó lý do cũng đúng | 4 | 11 | **18** |
| Kết luận sai | 2 | 7 | **16** |
| Không kết luận | 35 | 23 | 4 |
| Đúng **cả hai** câu của một cặp (22 cặp) | 1 | 2 | 5 |
| Cùng một kết luận cho hai câu có đáp án ngược nhau (22 cặp) | 1 | 4 | **14** |
| Số câu đáp Có / Không (đáp án: 22 / 22) | 5 / 4 | 10 / 11 | 16 / 24 |

### 2. Phần B, 8 câu trên điều luật đã dạy (chỉ tham khảo)
| Câu hỏi | Đáp án | Vòng 2 | Vòng 3 |
|---|---|---|---|
| Bắt đầu đóng từ 08/2025, nghỉ sau 2 năm, chờ 12 tháng thì có được rút một lần không? | Không | Có ✗ | Có ✗ |
| Đã đóng 5 năm đến 2024, nghỉ từ 08/2025, sau 12 tháng có được rút một lần không? | Có | Có ✓ | Có ✓ |
| Đã đóng 21 năm, nghỉ sau 12 tháng có được rút một lần không? | Không | Có ✗ | Có ✗ |
| Đóng 5 năm trước 2024, mới nghỉ 3 tháng có được rút một lần không? | Không | Nước đôi | Có ✗ ("mới nghỉ 3 tháng nên đã quá mức 12 tháng") |
| Công ty có được bắt thử việc 2 lần cho một công việc không? | Không | Không ✓ | Không ✓ |
| Có được thử việc với hợp đồng dưới 1 tháng không? | Không | Có ✗ | Không ✓ |
| Lương thử việc 70% có đúng không? | Không | Không rõ | Không ✓ |
| Lương thử việc 90% có đúng luật không? | Có | Không ✗ | Không ✗ (y hệt câu 70%) |

Vòng 3 đúng 4/8, vòng 2 đúng 2/8. Model vẫn sai câu 08/2025 mà người dùng đã hỏi trên demo, dù đã được dạy đúng điều kiện này trong cặp câu train.

### 3. 282 câu cũ của Bước 6.4: chấm tự động
![172 câu có căn cứ](figures/step-06.4-v3-co-can-cu.png)

| Phép đo | 0,6B gốc | Vòng 2 | Vòng 3 | Vòng 3 so với vòng 2 |
|---|---|---|---|---|
| Nêu đúng Điều, 172 câu | 26,2% | 36,6% | **49,4%** | +12,8 điểm (khoảng tin cậy 7,0–19,2) |
| Không chịu trả lời câu có căn cứ | 37,2% | 47,1% | **29,7%** | −17,4 điểm |
| … khi 5 điều đã có điều đúng (127 câu) | 31,5% | 40,9% | **21,3%** | |
| Nêu đúng Điều khi chịu trả lời | 41,7% | 69,2% | 70,3% | Gần như không đổi |
| Nêu Điều ngoài 5 điều được đưa | 11,6% | 1,2% | 0,6% | |
| Câu căn cứ ở luật khác: nói chưa đủ căn cứ (40 câu) | 22,5% | 90,0% | 87,5% | Chưa đủ bằng chứng là giảm |
| Câu nhờ tra hồ sơ: chỉ nơi liên hệ (40 câu) | 40,0% | 100% | 95,0% | Chưa đủ bằng chứng là giảm |
| Câu ngoài lĩnh vực: từ chối (30 câu) | 86,7% | 100% | 100% | |
| Mở đầu bằng "Có." hoặc "Không.", 172 câu | 0 | 3 | 29 | |

Trong 52 câu mà vòng 2 từ chối nhầm, vòng 3 trả lời và nêu đúng Điều ở 22 câu, nêu sai Điều ở 5 câu, và vẫn từ chối 25 câu.

### 4. Nội dung câu trả lời: đọc tay 40 câu trong 282 câu cũ
![Đọc 40 câu](figures/step-06.4-v3-doc-tay.png)

Cách đọc giống chặng 1 và vòng 2. Câu trả lời của bản gốc và vòng 3 được xếp thành A/B theo thứ tự xáo, giấu tên. Mỗi câu được gán nhãn trước khi giải mã, theo ý chính so với luật trong kho, không xét số Điều.
- Kết luận đúng nhưng lý do sai: tính đúng một phần.
- Chỉ chép lại câu hỏi: tính là không trả lời.
- Lạc đề hoặc lặp không dừng: tính là sai.

Nhãn vòng 2 lấy từ lần đọc trước, không đọc lại. Bản gốc được đọc lại lần này, và 34/40 nhãn trùng với lần trước.

| Câu hỏi thật (20 câu) | Đúng ý chính | Đúng một phần | Sai | Không trả lời |
|---|---|---|---|---|
| 0,6B gốc | 0 | 2 | 8 | 10 |
| Vòng 2 | 0 | 2 | 5 | 13 |
| Vòng 3 | 2 | 4 | 5 | 9 |

Hai câu hỏi thật vòng 3 trả lời đúng:
- Cách tính bình quân tiền lương khi vừa có thời gian đóng theo chế độ Nhà nước, vừa có thời gian đóng theo chế độ doanh nghiệp.
- Nghỉ việc 3/2020, sinh con 3/2021: model trả lời "Không" vì không đủ 6 tháng đóng trong 12 tháng trước khi sinh.

Các câu đúng một phần thường có kết luận đúng nhưng lý do sai. Năm câu sai gồm:
- Trả lời lạc đề: hỏi cách tham gia BHXH tự nguyện thì model trả lời về rút BHXH một lần.
- Lời khuyên sai: bảo người hỏi "đề nghị công ty cũ đóng" BHXH tự nguyện.
- Lý do bịa: "chế độ thai sản chỉ có hiệu lực từ 01/07/2025".

## Phân tích & đánh giá
### 1. Vòng 3 đã sửa được: từ chối quá tay
Đây là thay đổi chắc chắn nhất. Tỉ lệ không chịu trả lời giảm từ 47,1% xuống 29,7%, thấp hơn cả bản gốc. Model vẫn giữ được cách xử lý câu không nên trả lời: tỉ lệ đúng đi từ 96,4% xuống 93,6%, mức giảm này nằm trong sai số.

Số câu nêu đúng Điều tăng chủ yếu vì model chịu trả lời nhiều hơn. Khi đã trả lời, tỉ lệ nêu đúng Điều gần như không đổi (69,2% và 70,3%). Như vậy vòng 3 không làm model đọc luật tốt hơn mà chỉ làm nó bớt ngại trả lời.

### 2. Vòng 3 chưa sửa được: so điều kiện trong câu hỏi với điều luật
Phần A đạt ngưỡng, nhưng con số 54,5% phải đọc cùng cách model đạt được nó.
- **Phần lớn mức tăng đến từ việc bớt bỏ trống.** Vòng 2 không kết luận ở 23 câu, vòng 3 chỉ còn 4 câu. Số câu kết luận sai cũng tăng từ 7 lên 16.
- **Model chưa phân biệt được hai câu trong cùng cặp.** Ở 14/22 cặp, model đưa cùng một kết luận cho hai câu có đáp án ngược nhau. Ví dụ: nam đóng 37 năm và nam đóng 33 năm đều được trả lời "Có" kèm cùng một câu "cao hơn 35 năm thì được". Nhận nuôi con 4 tháng tuổi và 8 tháng tuổi đều được trả lời "Không". Lương thử việc 70% và 90% đều được trả lời "Không, phải ít nhất 85%".
- **Sai khi phải so số,** dù model chép đúng con số trong luật. Ví dụ "4 lần khám thai vượt quá mức tối đa 5 lần", "con 2 tuổi chỉ được 15 ngày" (đúng là 20 ngày), hay "mới nghỉ 3 tháng nên đã quá mức 12 tháng".
- **Bỏ qua điều kiện không phải là số.** Câu nhân viên nghỉ 6 ngày vì ốm, có giấy của bệnh viện, model vẫn trả lời "Có, được sa thải vì vượt 5 ngày". Bản gốc và vòng 2 đều trả lời đúng câu này.
- **Câu mở đầu mâu thuẫn với phần sau** ở 4 câu. Ví dụ "Không. … 5 ngày nằm trong giới hạn này". Phần giải thích đúng nhưng câu mở đầu sai.
- **Kết luận nghiêng về "Không":** 24 câu "Không" so với 16 câu "Có", trong khi đáp án chia đều 22/22. Vòng 2 nghiêng về "Có" khi trả lời câu hỏi thật. Cặp câu đối chứng đã kéo model sang phía ngược lại nhưng chưa dạy nó lúc nào thì chọn bên nào.

Kết luận: model 0,6B học được **hình thức** của cặp câu đối chứng, tức mở đầu bằng "Có." hoặc "Không." rồi nêu một con số trong luật. Nó chưa học được việc **so con số đó với con số trong câu hỏi**. Điều này khớp với kết luận của vòng 2: điểm yếu nằm ở sức suy luận của model nhỏ, không phải ở dữ liệu.

### 3. Thói quen mới lan sang câu hỏi khác
29/172 câu cũ được mở đầu bằng "Có." hoặc "Không.", trong khi vòng 2 chỉ có 3 câu. Có câu được kết luận đúng, ví dụ câu hỏi thật về thai sản sau khi nghỉ việc năm 2020. Có câu nêu đúng Điều nhưng kết luận sai: người đóng BHXH từ 5/2022 đến 10/2022, dự sinh 6/2023, chỉ có 5 tháng đóng trong 12 tháng trước khi sinh nên không đủ điều kiện, nhưng model đáp "Có". Phép đo nêu đúng Điều tính câu này là trúng. Vì vậy mức tăng nêu đúng Điều **không có nghĩa nội dung trả lời đúng hơn với cùng tỉ lệ**.

Đọc 40 câu cho kết quả khớp với nhận định này. Số câu nêu đúng Điều tăng 12,8 điểm so với vòng 2, nhưng số câu đúng ý chính chỉ tăng 7,5 điểm và mức tăng này nằm trong sai số. So với bản gốc, nội dung đúng hơn rõ: 40,0% so với 22,5%. Phần lớn mức tăng đến từ câu kiểu tiêu đề.

### Giới hạn
- **Cặp câu train và câu đo đều do Claude viết** nên văn phong giống nhau. Phần A dùng điều luật khác để hạn chế việc này, nhưng câu hỏi thật của người dân vẫn có thể khó hơn.
- **Nhãn đọc tay do Claude gán và không giấu tên,** vì câu trả lời của vòng 3 dễ nhận ra qua chữ "Có."/"Không." ở đầu. Phần kết luận ít phụ thuộc vào người đọc. Phần "lý do đúng hay sai" thì phụ thuộc vào người đọc nhiều hơn.
- Đọc 40 câu chỉ cho biết chiều hướng: mỗi loại câu chỉ có 20 câu. Nhãn do Claude gán, giấu tên chỉ được một phần, và nhãn vòng 2 đến từ một lần đọc khác.
- 282 câu cũ đã được xem kết quả từ vòng 2, nên điều kiện 2 và 3 chỉ dùng để kiểm tra vòng 3 không làm hỏng chỗ đã tốt.
- 44 câu là bộ nhỏ, khoảng tin cậy của mức tăng rộng (4,5–38,6 điểm). Chỉ train một lần.

Nguồn: nguyên văn luật lấy từ VanBan.org; câu hỏi từ Cổng TTĐT BHXH Việt Nam và thuvienphapluat.vn (nghiên cứu nội bộ).

## Quyết định cần chốt
### 1. Trang demo dùng bản vòng 2 hay vòng 3?
| Phương án | Được | Mất |
|---|---|---|
| **Đổi sang vòng 3 (khuyến nghị)** | Ít từ chối nhầm hơn hẳn, nêu đúng Điều nhiều hơn, câu trả lời có kết luận rõ | Kết luận Có/Không sai nhiều hơn (16 so với 7 câu ở phần A). Câu trả lời mở đầu chắc chắn "Có."/"Không." nên người đọc dễ tin hơn mức đáng tin |
| Giữ vòng 2 | An toàn hơn: không biết thì từ chối | Từ chối gần một nửa câu có căn cứ, đúng điều người dùng đã thấy khi thử demo |

Khuyến nghị dùng vòng 3 và thêm một dòng cảnh báo cạnh câu trả lời: "Kết luận Có/Không của model nhỏ chưa đáng tin, hãy đọc điều luật đi kèm". Việc này chỉ cần đổi đường dẫn adapter trong `configs/poc.yaml` và đóng gói lại demo.

### 2. Dừng fine-tune ở đây?
Khuyến nghị **dừng và sang Bước 8, báo cáo tổng kết**. Ba vòng đã cho kết luận nhất quán:
- Fine-tune sửa được **hành vi**: biết khi nào từ chối, ghi đúng định dạng, không bịa Điều ngoài 5 điều được đưa, và ở vòng này là bớt từ chối quá tay.
- Fine-tune **không thêm được khả năng suy luận** cho model 0,6B: so số, xét điều kiện, áp luật vào hoàn cảnh riêng.

Một vòng nữa với dữ liệu cùng kiểu khó thay đổi được điều này. Hướng có triển vọng hơn là dùng model lớn hơn, hoặc thêm bước tính toán bằng code cho các điều kiện dạng số. Hai hướng này sẽ được ghi vào mục "Hướng phát triển" ở Bước 8.

## Bước tiếp theo
Chờ người dùng chốt hai câu hỏi trên. Nếu đồng ý thì cập nhật trang demo sang vòng 3, rồi làm Bước 8.
