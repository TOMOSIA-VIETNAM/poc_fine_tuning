# Bước 06.1 — Kho điều luật và phần tìm kiếm
> Ngày: 2026-12-03 · Trạng thái: **Hoàn thành** · Script: `src/poc/steps/s03_laws.py` (phần viết lại câu hỏi bằng model 4B đã gỡ khi dọn code)
> Báo cáo tổng kết: [step-08-tong-ket.md](step-08-tong-ket.md) (gồm tóm tắt các hướng đã bỏ) · Số liệu: `reports/data/step-06.1.json`, `reports/data/step-06.1-nhan-cau-that.json`

## Tóm tắt
Trích dẫn điều luật là phần bắt buộc, mà fine-tune và prompt chi tiết đều không làm model nhớ đúng Điều. Bước này dựng kho luật để model **đọc** thay vì nhớ, và đo riêng phần tìm kiếm trước khi nối vào model.

- Kho là một file SQLite 3,6 MB, gồm 359 điều của Luật Bảo hiểm xã hội 2024 và Bộ luật Lao động 2019.
- **Câu kiểu tiêu đề: đạt.** 92% câu có điều đúng trong 5 kết quả đầu.
- **Câu hỏi thật của người dân: chưa đạt.** 63%, ngưỡng đặt ra là 70%. Đã tăng từ 52% khi chỉ tìm theo từ khóa.
- Câu "nghỉ việc 1 năm, đóng BHXH 30 tháng có được rút một lần không", từng bị cả ba bản trích sai điều, nay ra Điều 70 Luật BHXH 2024 ở vị trí đầu tiên.
- Nguồn vanban.org còn sót một sửa đổi quan trọng về nghỉ thai sản, nên mỗi văn bản đưa vào kho đều phải đối chiếu sửa đổi.

## Luồng xử lý
```mermaid
flowchart LR
    W["vanban.org<br/>2 văn bản"] --> P["Tách từng Điều,<br/>bỏ chữ thừa của trang"]
    P --> F["Sửa tay 1 điều,<br/>bỏ 2 điều"]
    F --> DB[("laws.db<br/>359 điều")]
    Q["Câu hỏi"] --> K["Tìm theo từ khóa"]
    Q --> N["Tìm theo nghĩa"]
    DB --- K
    DB --- N
    K --> M["Ghép hai bảng<br/>xếp hạng"]
    N --> M
    M --> T["5 điều đầu"]
```

- **Theo từ khóa:** dùng FTS5 có sẵn trong SQLite, kèm danh sách nhỏ đổi cách nói đời thường sang từ của luật (ví dụ "rút BHXH" thành "hưởng bảo hiểm xã hội một lần").
- **Theo nghĩa:** model nhỏ `multilingual-e5-small` đổi câu hỏi và từng khoản luật thành vector rồi so độ gần. Chạy trên CPU, mỗi câu hỏi dưới 0,1 giây.
- Cách tìm và cách ghép được chọn trên 493 câu của tập train. Tập thử chỉ dùng để đo.

## Kết quả
![Tỉ lệ tìm thấy điều đúng](figures/step-06.1-tim-kiem.png)

Hình cho thấy câu kiểu tiêu đề vượt ngưỡng xa, còn câu hỏi thật phải lấy tới 10 kết quả mới qua 70%.

Tỉ lệ câu có điều đúng trong **5 kết quả đầu**:

| Tập câu hỏi | Số câu | Chỉ từ khóa | Chỉ nghĩa | **Ghép hai cách** | Khoảng tin cậy 95% của cách ghép |
|---|---|---|---|---|---|
| Câu train (để chọn cách tìm) | 493 | 80,7% | 77,9% | **85,0%** | 81,7–88,2% |
| Tập thử: câu kiểu tiêu đề | 50 | 88,0% | 94,0% | **92,0%** | 84,0–98,0% |
| Tập thử: câu hỏi thật | 52 | 51,9% | 69,2% | **63,5%** | 50,0–76,9% |

## Phân tích & đánh giá
### 1. Câu hỏi thật khó hơn hẳn câu kiểu tiêu đề
Câu tiêu đề dùng gần đúng từ của luật. Người dân thì kể hoàn cảnh, viết tắt, gõ không dấu, và điều họ muốn hỏi chỉ nằm ở một câu ngắn. Trong 19 câu thật bị trượt:

| Điều người dân muốn hỏi | Số câu trượt | Vì sao trượt |
|---|---|---|
| Rút BHXH một lần (Điều 70) | 5 | "nhận được tiền BHXH", gõ sai "rurt", gõ không dấu "huong bhxh 1lan" |
| Đăng ký đóng tiếp BHXH tự nguyện (Điều 27, 28) | 4 | Kết quả bám vào "nghỉ việc", "thủ tục" trong lời kể |
| Nhờ người khác nhận thay (Điều 10, 93) | 2 | Người hỏi không dùng từ "ủy quyền" |
| Việc khác | 8 | Câu dài, gộp nhiều ý |

Năm trong 19 câu này có điều đúng ở vị trí 6–10, 14 câu còn lại nằm ngoài 10 kết quả đầu. Đưa thêm kết quả cho model vì vậy chỉ giúp được một phần.

### 2. Tìm theo nghĩa giúp nhiều nhất ở câu hỏi thật
Với câu thật, chỉ dùng nghĩa đạt 69,2%, cao hơn cách ghép (63,5%). Mình **không** đổi sang cách đó, vì như vậy là chọn cách tìm theo chính tập dùng để chấm. Trên tập train, cách ghép tốt hơn. Chênh lệch là 3 câu, quá ít để kết luận. Muốn chọn lại cho đúng thì cần thêm câu hỏi thật ngoài tập thử.

### 3. Nguồn luật phải đối chiếu, không tin hẳn
- **Sót sửa đổi.** Luật Dân số 113/2025/QH15 cho lao động nữ sinh con thứ hai nghỉ thai sản 7 tháng từ 01/7/2026. Trang Bộ luật Lao động của vanban.org vẫn ghi bản cũ. Mình đã sửa khoản 1 Điều 139 theo nguyên văn khoản 1 Điều 29 của Luật Dân số.
- **Luật cũ nằm trong luật mới.** Điều 219 Bộ luật Lao động chép lại các điều sửa Luật BHXH 2014 đã hết hiệu lực. Đã bỏ khỏi kho, cùng với Điều 139 Luật BHXH 2024, điều này chỉ sửa câu chữ luật khác.
- **Chữ thừa của trang** như "14 bản án áp dụng" đã được loại. Script dừng ngay nếu thiếu điều hoặc câu cần sửa không còn trên trang.
- **Sắp có thay đổi.** Theo báo chí, Quốc hội đã thông qua luật sửa Luật BHXH ngày 21/11/2026, hiệu lực 01/3/2027. Kho phải cập nhật trước ngày đó.

### 4. Ảnh hưởng tới bước nối vào model
- Với câu hỏi thật, 5 điều đầu dài trung vị khoảng 2.400 từ, dài nhất khoảng 4.000 từ. Prompt sẽ dài hơn nhiều so với hiện tại, nên sinh chậm hơn và phải giảm số câu chạy cùng lúc trên T4.
- Tìm kiếm **luôn** trả về 5 điều, kể cả câu ngoài phạm vi như "thủ tục sang tên sổ đỏ". Việc nói "không đủ căn cứ" vẫn là của model và prompt.

### Giới hạn
- 52 câu hỏi thật do Claude gán điều đúng trước khi viết phần tìm kiếm, không phải chuyên gia luật. Trúng **một** trong các điều liệt kê là đạt. Chỉ để tham khảo. Danh sách từ đời thường được viết sau khi đã đọc các câu này, nên kết quả từ khóa có thể hơi đẹp.
- Chỉ đo các câu có điều đúng nằm trong hai luật. Câu về BHYT, thất nghiệp, tai nạn lao động chưa có trong kho, nên con số này **không phải** tỉ lệ trả lời được trên toàn bộ câu hỏi.
- Đã kiểm tra đủ số điều và các sửa đổi tìm thấy, nhưng chưa so từng chữ với bản gốc trên Công báo.

Nguồn: nguyên văn luật lấy từ VanBan.org; câu hỏi từ Cổng TTĐT BHXH Việt Nam và thuvienphapluat.vn (nghiên cứu nội bộ).

## Quyết định
**Tìm kiếm chưa đạt ngưỡng 70% ở câu hỏi thật. Làm gì tiếp?** Người dùng đã chốt ngày 2026-12-03: cho model viết lại câu hỏi trước khi tìm.

| Phương án | Làm gì | Được | Mất |
|---|---|---|---|
| **Cho model viết lại câu hỏi trước khi tìm (đã chọn)** | Model gốc rút lời kể thành một câu hỏi ngắn bằng từ của luật, rồi tìm bằng câu đó. Gán nhãn thêm khoảng 50 câu hỏi thật ngoài tập thử để chọn cách tìm | Nhắm đúng nguyên nhân trượt, không thêm model mới | Một lần chạy Colab ngắn; khi dùng thật, mỗi câu hỏi thêm một lượt sinh |
| Nối vào model luôn | Chấp nhận 63%, so ngay model gốc và `sft_v3` khi có kho | Thấy sớm câu trả lời cuối | Khoảng 1/3 câu hỏi thật nhận sai điều luật, khó phân biệt lỗi tìm kiếm với lỗi model |
| Thêm văn bản trước | Đưa luật việc làm, BHYT, nghị định vào kho | Phủ nhiều câu hơn | Kho lớn hơn thì tìm càng khó, trong khi tìm kiếm chưa tốt |

## Bước tiếp theo
Viết lại câu hỏi là bước chung nằm trước phần tìm kiếm. Model gốc viết lại, câu viết lại chỉ dùng để tìm. Ở Bước 6.2, model gốc và `sft_v3` cùng nhận đúng các điều luật đó và cùng đọc câu hỏi gốc.

Đã chuẩn bị:
- 50 câu hỏi thật mới, nằm ngoài tập thử và ngoài Test 2, gán nhãn theo cùng quy tắc. Các câu này dùng để **chọn** cách tìm, 52 câu cũ chỉ để **đo**. Với cách tìm hiện tại, 50 câu mới đạt 74%, cao hơn 52 câu cũ (63,5%). Chênh lệch này nằm trong sai số của mẫu nhỏ.
- Prompt viết lại câu hỏi, với ba ví dụ tự viết không lấy từ tập thử.
- Notebook và gói `outputs/kaggle/poc-search-bundle.zip` cho 645 câu hỏi.

Đã chạy xong, câu hỏi thật đạt 86,5%. Báo cáo chi tiết của lần này đã gỡ khi dọn dự án. Luồng cuối không viết lại câu hỏi mà tìm bằng đúng câu người dân gõ, xem [step-08-tong-ket.md](step-08-tong-ket.md).
