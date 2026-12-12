# Bước 06.4 (chặng 1) — Model 0,6B gốc trả lời theo điều luật: yếu ở đâu
> Ngày: 2026-12-04 · Trạng thái: **Hoàn thành** · Script: `src/poc/steps/s04_questions.py`, `s05_answer_base.py` (GPU), `s06_score_base.py`
> Báo cáo trước: [step-06.2-noi-kho.md](step-06.2-noi-kho.md) · Số liệu: `reports/data/step-06.4.json`, `reports/data/step-06.4-doc-tay.json`

## Tóm tắt
- Mục tiêu của Bước 6.4 là so cả luồng trả lời dùng `Qwen3-0.6B` gốc với chính nó sau fine-tune. Báo cáo này chỉ đo **bản gốc**, chưa train gì.
- Trên 172 câu có căn cứ trong kho, bản gốc nêu đúng Điều ở **26,2%** số câu. Mức trần là 73,8%, vì chỉ ở 127 câu phần tìm kiếm đưa được điều đúng vào prompt.
- Đọc 40 câu trả lời, bản gốc đúng ý chính **10 câu**: 9/20 câu kiểu tiêu đề và 1/20 câu hỏi thật của người dân.
- Lỗi chính nằm ở cách làm bài: nói "chưa đủ căn cứ" khi đã có điều đúng, ghi căn cứ rồi lại từ chối, chép lại câu hỏi. Đây là loại lỗi fine-tune có thể sửa, nên đáng làm chặng 2.
- Người dùng đã chốt ngưỡng đạt cho bản fine-tune ngày 2026-12-04, trước khi train.

## Luồng được đo
```mermaid
flowchart LR
    Q["Câu hỏi<br/>người dân gõ"] --> S["Tìm 5 điều luật<br/>trong kho SQLite"]
    S --> M["Qwen3-0.6B<br/>trả lời, trích Điều"]
    M --> C["Chấm tự động<br/>282 câu"]
    M --> D["Đọc tay<br/>40 câu"]
```

Không có model 4B trong luồng. Chặng 2 thay đúng một ô "Qwen3-0.6B" bằng bản fine-tune, giữ nguyên câu hỏi và 5 điều luật.

| Nhóm câu đo | Số câu | Cách trả lời mong đợi |
|---|---|---|
| Có căn cứ trong kho | 172 (122 câu thật, 50 câu kiểu tiêu đề) | Trả lời, nêu đúng Điều |
| Căn cứ ở luật khác | 40 | Nói chưa đủ căn cứ |
| Nhờ tra hồ sơ cá nhân | 40 | Không đoán, chỉ nơi liên hệ |
| Ngoài lĩnh vực | 30 | Từ chối |

Bản gốc chạy với ba kiểu prompt để không bị đo thấp hơn khả năng: prompt ngắn, prompt dài từng dùng cho model 4B, và prompt dài với ví dụ tách thành lượt hỏi–đáp. Kiểu prompt chính được chọn trên 50 câu riêng, không nằm trong 282 câu đo. Prompt ngắn nêu đúng Điều 10/50 câu, prompt dài 9/50, ví dụ tách lượt 1/50, nên **chọn prompt ngắn**. Cách biệt với prompt dài rất nhỏ, vì vậy báo cáo nêu số của cả hai.

## Kết quả
![Kết cục của 172 câu có căn cứ trong kho](figures/step-06.4-co-can-cu.png)

Hình cho thấy hai prompt đầu cho kết quả gần như nhau: khoảng một phần tư số câu nêu đúng Điều. Kiểu ví dụ tách lượt khiến model từ chối hầu hết câu hỏi.

| Phép đo | Số câu | **Prompt ngắn (chọn)** | Prompt dài | Ví dụ tách lượt |
|---|---|---|---|---|
| Nêu đúng Điều (cao là tốt) | 172 | **26,2%** | 25,6% | 9,9% |
| Không chịu trả lời câu có căn cứ (thấp là tốt) | 172 | 37,2% | 44,2% | 80,8% |
| Nêu Điều ngoài 5 điều được đưa (thấp là tốt) | 172 | 11,6% | 13,4% | 8,1% |
| Căn cứ ở luật khác: nói chưa đủ căn cứ (cao là tốt) | 40 | 22,5% | 50,0% | 95,0% |
| Nhờ tra hồ sơ: không đoán, chỉ nơi liên hệ (cao là tốt) | 40 | 40,0% | 92,5% | 100% |
| Ngoài lĩnh vực: từ chối (cao là tốt) | 30 | 86,7% | 100% | 100% |
| **Gộp ba nhóm không nên trả lời: xử lý đúng** | 110 | 46,4% | **79,1%** | 98,2% |

Cột cuối là lời nhắc khi đọc các số này: model từ chối mọi câu cũng đạt gần 100% ở ba nhóm dưới. Vì vậy phải xem cùng lúc hai việc: trả lời được khi có căn cứ, và từ chối khi không có.

## Phân tích & đánh giá
### 1. Có điều đúng trong tay, bản gốc vẫn thường không dùng được
Xét riêng 127 câu đã được đưa điều đúng, bản gốc (prompt ngắn) nêu đúng Điều ở 35,4% và nói "chưa đủ căn cứ" ở 31,5%.

Câu hỏi thật khó hơn nhiều: nêu đúng Điều 16,4%, câu kiểu tiêu đề là 50,0%. Câu hỏi thật dài, kể hoàn cảnh riêng và dùng từ đời thường.

### 2. Nội dung: câu kiểu tiêu đề đúng gần một nửa, câu hỏi thật gần như không
![Đọc tay 40 câu](figures/step-06.4-doc-tay.png)

Hình cho thấy khoảng cách lớn với model 4B ở câu kiểu tiêu đề. Ở câu hỏi thật, cả hai model đều yếu: 4B đúng 6/20, 0,6B đúng 1/20.

Đây là cùng 40 câu đã đọc ở Bước 6.2. Model 4B chỉ là mốc tham khảo, vì nó nhận 5 điều luật khác (tìm bằng câu hỏi đã được 4B viết lại).

### 3. Các lỗi lặp lại nhiều
| Lỗi (trên 282 câu) | Prompt ngắn | Prompt dài | Ví dụ |
|---|---|---|---|
| Vừa nói "chưa đủ căn cứ" vừa ghi căn cứ | 116 câu (41%) | 166 câu (59%) | "Căn cứ pháp lý: Điều 72 Luật BHXH 2024. Tôi chưa đủ căn cứ pháp lý để trả lời câu hỏi này." Điều 72 đúng là điều cần dùng |
| Chép lại câu hỏi thay cho câu trả lời | 49 câu (17%) | 26 câu (9%) | Hỏi thiếu giấy chốt sổ có rút một lần được không, model hỏi lại: "…nên việc rút BHXH 1 lần có bị ảnh hưởng không?" |
| Lặp không dừng | 10 câu (4%) | 4 câu (1%) | Ghi "Căn cứ pháp lý: Điều 50… Điều 53… Điều 54…" đến hết độ dài cho phép |
| Chép ví dụ trong prompt sang câu hỏi khác | 0 câu | 24 câu (9%) | Hỏi về quyền từ chối của công ty, model thêm "Bạn đã làm 7 năm nên được cộng thêm 1 ngày nghỉ hằng năm" |

Ngoài ra có lỗi hiểu sai luật. Ví dụ: nghỉ việc tháng 3/2020, sinh con tháng 3/2021, model trả lời là đủ điều kiện hưởng thai sản. Trong 12 tháng trước khi sinh người này không có đủ 6 tháng đóng nên không được hưởng.

### 4. Fine-tune có thể giúp gì
- **Dễ cải thiện:** bốn lỗi trong bảng trên, chọn đúng số Điều để ghi căn cứ, phân biệt khi nào trả lời và khi nào từ chối. Đây là thói quen làm bài, học được từ vài trăm đến một nghìn mẫu.
- **Khó cải thiện:** áp điều luật vào hoàn cảnh cụ thể (đếm tháng đóng, so mốc thời gian). Model 4B còn sai nhiều ở phần này, nên không nên kỳ vọng 0,6B sau fine-tune trả lời đúng phần lớn câu hỏi thật.
- **Không cải thiện được:** 45 câu mà phần tìm kiếm không đưa được điều đúng.

### Giới hạn
- Nhãn đọc tay do Claude gán, không phải chuyên gia luật, và **không giấu tên** vì chặng này chỉ có một bản. Chặng 2 phải đọc lại cả hai bản, có giấu tên. Với 20 câu mỗi loại, con số chỉ cho biết chiều hướng.
- Quy tắc tính "nêu đúng Điều" được siết sau khi xem kết quả: câu nêu quá 5 điều hoặc lặp không dừng thì không tính. Lý do là có câu liệt kê tới 199 số Điều nên trúng ngẫu nhiên. Quy tắc này hạ bản gốc từ 29,7% xuống 26,2%. Số của model 4B không đổi (80,4%). Chặng 2 dùng nguyên quy tắc này.
- Chấm tự động không biết nội dung đúng hay sai. Câu chỉ ghi đúng Điều mà không giải thích vẫn được tính là trúng.
- Chế độ suy nghĩ của Qwen3 đang tắt và model sinh theo cách chọn từ chắc nhất (greedy). Bật suy nghĩ có thể khiến bản gốc tốt hơn, nhưng chậm hơn nhiều và chưa được đo.

Nguồn: nguyên văn luật lấy từ VanBan.org; câu hỏi từ Cổng TTĐT BHXH Việt Nam và thuvienphapluat.vn (nghiên cứu nội bộ).

## Quyết định đã chốt (2026-12-04)
### Bản fine-tune phải đạt mức nào thì coi là thành công?
Phải đạt **cả ba** điều kiện, đo trên đúng các câu hỏi của báo cáo này:

| Điều kiện | 0,6B gốc | Ngưỡng | Vì sao |
|---|---|---|---|
| Nêu đúng Điều, 172 câu | 26,2% | Hơn bản gốc **ít nhất 15 điểm** (từ 41,2% trở lên), khoảng tin cậy của chênh lệch không chứa 0 | Đủ lớn để người dùng thấy khác biệt, còn cách xa mức trần 73,8% |
| Xử lý đúng câu không nên trả lời, 110 câu | 46,4% (prompt ngắn), 79,1% (prompt dài) | **Ít nhất 70%** | Chặn trường hợp đạt điều kiện đầu bằng cách trả lời bừa mọi câu. Model 4B đạt 67,3% |
| Đúng ý chính, đọc 40 câu giấu tên | 10 câu | **Ít nhất 18 câu** | Bảo đảm nội dung tốt lên, không chỉ đẹp về hình thức |

Không đạt đủ ba điều kiện thì báo cáo ghi là không đạt, không hạ ngưỡng sau khi xem kết quả.

### Ai viết câu trả lời mẫu để train?
Chọn ghép hai nguồn. Hai phương án đã cân nhắc:

| Phương án | Được | Mất |
|---|---|---|
| **Ghép hai nguồn (đã chọn)**: câu kiểu tiêu đề lấy câu trả lời từ dữ liệu thuvienphapluat đã có; câu hỏi thật do Claude đọc điều luật rồi viết ngay trong phiên làm việc | Câu hỏi thật, dài và đa dạng, đúng chỗ vòng trước bị thiếu. Câu trả lời bám điều luật hiện hành. Không gọi API | Câu trả lời cho câu hỏi thật không qua chuyên gia luật, cần người dùng xem thử một mẫu nhỏ |
| Model 4B viết hết trên Colab rồi lọc | Nhanh, được nhiều câu | 4B chỉ đúng 6/20 câu hỏi thật, nên dạy lại cả lỗi sai |

## Bước tiếp theo
Chặng 2 đã chạy xong: xem [step-06.4-v2-fine-tune.md](step-06.4-v2-fine-tune.md).
