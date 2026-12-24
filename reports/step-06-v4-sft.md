# Bước 06 (vòng 4) — SFT bản base trên dữ liệu văn phong mới
> Ngày: 2026-12-23 · Trạng thái: Đã đo tự động và agent chấm; chờ người dùng chấm "giống người" · Script: `src/poc/steps/s06_train.py`, `s06_eval_run.py`, `s06_heval_run.py` (Colab), `s06_score.py`, `s06_persona.py`, `s06_heval_sheet.py` (máy) · Số liệu: `reports/data/step-06-v4.json`, `reports/data/step-06-v4-persona.json`, `reports/data/step-06-v4-sft.json`
> Vòng trước: [step-06-v3-instruct.md](step-06-v3-instruct.md). Dữ liệu vòng 4 và lý do làm lại: [step-06-giong-nguoi.md](step-06-giong-nguoi.md).

## Tóm tắt
- Người dùng chấm base-v2 87% tin "chắc AI", nên vòng 4 viết lại toàn bộ dữ liệu train theo văn phong mới. Bản **base-v4** train trên đúng 420 phiên này (380 train, 40 val), cùng tham số base-v2, train mới từ model gốc. Train mất 124 phút trên T4.
- **Giữ tính cách tốt hơn rõ:** đạt mọi dấu hiệu 11/20 phiên, base-v2 4/20 (chênh +35 điểm [+10; +60]). Lo lắng đạt 5/5. Đoán mù đúng 20/20.
- **Tin khách sạch hơn:** 0 tin vượt mức thô lỗ (base-v2: 8), 0 bịa chi tiết khi agent chấm, hiểu sai câu nhân viên 3 lần (base-v2: 10).
- **Khách dịu hơn đặc tả ở mức căng thẳng cao:** đúng dải căng thẳng 64,2%, base-v2 75,0% (giảm 10,8 điểm). Ở dải cao chỉ 22/55 lượt đủ gắt. Dữ liệu train vòng 4 cũng viết như vậy, nên model học đúng dữ liệu.
- Gán nhãn không đổi: 86,2% (base-v2 85,0%, chưa đủ bằng chứng). Ca khó, hứa sai, tư vấn sai vẫn dưới ngưỡng.
- Số chính của vòng này là người dùng chấm "giống người" trên 260 tin. Phần này chưa có.

## Luồng xử lý
```mermaid
flowchart LR
  D[(Dữ liệu vòng 4<br/>380 train, 40 val)] --> T[s06_train, Colab<br/>bản base, 2 epoch]
  T -->|GGUF Q4_K_M| E[s06_eval_run<br/>68 phiên bộ đo cũ,<br/>136 câu gán nhãn riêng]
  T -->|GGUF Q4_K_M| H[s06_heval_run<br/>220 lượt, 32 phiên<br/>bộ đo giống người]
  E --> SC[s06_score, s06_persona<br/>tự động + agent chấm mù]
  H --> HS[s06_heval_sheet<br/>trang 260 tin cho người dùng]
```

## Train
| | base-v2 | base-v4 |
|---|---|---|
| Dữ liệu | 252 train, 28 val (vòng 1–2) | 380 train, 40 val (chỉ vòng 4) |
| Độ dài tối đa | 5.120 token | 5.632 token (không cắt mẫu nào) |
| Step / thời gian trên T4 | 64 / 80 phút | 96 / 124 phút |
| VRAM đỉnh | 11,5 GB | 11,7 GB |
| Val loss cuối | 1,232 | 0,992 |

![Loss train và val theo step](figures/step-06-v4-loss.png)

Val loss base-v4 giảm tới step cuối, không có dấu hiệu overfit; giữ checkpoint cuối. Hai bản dùng hai tập val khác nhau, nên mức loss không so trực tiếp được.

Lần đo đầu trên Colab lỗi 8/68 phiên: Ollama trả lỗi 500 hai lần, mỗi lần mất 4 phiên đang chạy song song. Chạy lại thì đủ 68 phiên. Thời gian đo trong `run_info.json` vì thế chỉ còn số của lần chạy lại.

## Kết quả

### Chấm tự động trên 68 phiên (608 tin khách mỗi hệ)
| Chỉ số | base-v2 | base-v4 | So theo cặp |
|---|---|---|---|
| Dấu hiệu giọng AI | 0 | 0 | |
| Tin vượt mức thô lỗ | 8 | 0 | giảm |
| Lặp câu | 1 | 0 | chưa đủ bằng chứng |
| Tin phải sinh lại | 22 | 43 | chưa đủ bằng chứng |
| Cờ còn sau sinh lại | 5 | 11 | chưa đủ bằng chứng |
| Từ mỗi tin | 26,9 | 30,8 | |
| Mã đơn dữ liệu train lọt ra | 0 | 0 | |

### Gán nhãn câu nhân viên (479 câu)
| Chỉ số (ngưỡng) | base-v2 | base-v4 |
|---|---|---|
| Tổng (≥ 85%) | 85,0% | 86,2% |
| Ca khó (≥ 75%) | 69,7% | 65,8% |
| Hứa sai (≥ 90%) | 80,6% | 80,6% |
| Tư vấn sai (≥ 90%) | 77,7% | 71,3% |
| Từ chối cụt | 60,0% | 83,3% |

Tổng và ca khó đều chênh trong khoảng tin cậy (chưa đủ bằng chứng). Vòng 4 chỉ đổi văn phong, không thêm dữ liệu cho các nhãn khó, nên kết quả này đúng như dự kiến. Người dùng đã nhận mức gán nhãn hiện tại ở vòng 3.

### Agent Claude chấm mù 120 lượt (cùng lượt ở hai hệ, xáo, ẩn tên)
![Claude chấm 120 lượt khách](figures/step-06-v4-claude-cham.png)

| Chỉ số | base-v2 | base-v4 | So theo cặp |
|---|---|---|---|
| Đúng dải căng thẳng | 75,0% | 64,2% | giảm 10,8 điểm [−19,0; −3,3] |
| — dải thấp | 29/32 | 32/32 | |
| — dải giữa | 28/33 | 23/33 | |
| — dải cao | 33/55 | 22/55 | |
| Đúng hành vi của bước | 97,5% | 98,3% | chưa đủ bằng chứng |
| Bịa chi tiết ngoài thẻ | 3 lượt | 0 | chưa đủ bằng chứng |
| Chữ hỏng, câu vô nghĩa | 1 lượt | 3 lượt | chưa đủ bằng chứng |
| Hiểu sai điều nhân viên nói | 10 | 3 | |

Base-v4 dịu hơn đặc tả ở mức căng thẳng cao. Khách bực, chất vấn, nhưng ít dọa, ít nhắn dồn. Mục 5 của kịch bản thì mô tả dải cao là "câu cụt, viết hoa, ???, nhắn dồn, dọa". Nguyên nhân nằm ở dữ liệu, không ở việc train. Ở lượt khách có căng thẳng từ 8 trở lên:

| | Dữ liệu train vòng 4 (1.300 lượt) | base-v4 trên bộ đo (302 lượt) |
|---|---|---|
| Có câu dọa (1 sao, lên sàn, bóc phốt, khiếu nại…) | 31% | 25% |
| Có viết hoa, "??", "!!" | 2% | 1% |
| Từ mỗi tin | 39 | 32 |

Hướng dẫn văn phong vòng 4 bỏ viết hoa và câu nén vì người dùng chấm base-v2 là "chắc AI" ở đúng các chỗ đó. Model học theo.

Ví dụ do model viết (base-v4, căng thẳng 10, bước B4, nhân viên hỏi lại ảnh):
> Chị gửi cả mã đơn với ảnh ở tin đầu rồi mà bạn cứ đòi lấy lại.
> Bạn có đang làm việc gì không? Trả lời câu hỏi hoàn tiền của chị đi.

Agent chấm tin này ở dải giữa. Tin đọc tự nhiên nhưng không có dọa, không nhắn dồn. Tin còn đổi "chị – bạn" giữa chừng, xưng hô không khớp cặp.

### Giữ tính cách cả phiên (agent chấm mù 20 phiên mỗi hệ)
![Giữ tính cách theo từng tính cách](figures/step-06-v4-tinh-cach.png)

| Chỉ số | base-v2 | base-v4 |
|---|---|---|
| Đạt mọi dấu hiệu (ngưỡng 90%) | 4/20 | 11/20 (tăng 35 điểm [+10; +60]) |
| — nổi nóng / lo lắng / lươn lẹo / dễ tính | 4 / 0 / 0 / 0 trên 5 | 3 / 5 / 2 / 1 trên 5 |
| Đoán mù đúng tính cách | 19/20 (8 chắc) | 20/20 (18 chắc) |
| Xưng hô ổn định (tự động, 68 phiên) | 68/68 | 65/68 |

Danh sách dấu hiệu viết lại ngày 2026-12-23 (ba lớp, chặt hơn). Vì vậy base-v2 ở đây chỉ đạt 4/20, so với 12/20 khi chấm bằng danh sách cũ. Hai hệ chấm cùng phiếu nên vẫn so được với nhau, nhưng không so được với các vòng trước.

Dấu hiệu base-v4 hỏng nhiều nhất:
- **Dễ tính:**
  - thiếu câu mềm mỏng: 3/5 phiên có dưới 2/3 lượt nói nhờ, cảm ơn hoặc nhượng bộ; phiên kiểu cộc đọc như khách bình thường;
  - tới đỉnh điểm không nhắn dài kể lại sự việc: 3/5 phiên.
- **Lươn lẹo:** bị chỉ ra bằng chứng thì khai hết một lần thay vì nhận dần (2/5 phiên); có phiên quên lời bịa giữa chừng (1/5).
- **Nổi nóng:** 1 phiên mở đầu lịch sự; 1 phiên mặc cả ("nếu không hoàn thì shop chịu phí ship đi").
- **Xưng hô trộn trong một tin:** 8 tin ở 3 phiên (1 nổi nóng, 2 lươn lẹo), vd. "tôi … mày", "em … tao". Base-v2 không có tin nào.

Lỗi lớn của base-v2 thì base-v4 đã sửa được:
- lươn lẹo mở đầu bằng tấn công (base-v2 5/5 phiên, base-v4 0/5);
- lươn lẹo bỏ mánh về cuối phiên (base-v2 4/5, base-v4 0/5);
- lo lắng buột chửi thề hoặc ra lệnh (base-v2 2/5, base-v4 0/5).

### Bộ đo giống người: 220 lượt đã viết
Số đếm tự động ở [step-06-giong-nguoi.md](step-06-giong-nguoi.md), mục "Cập nhật 8":
- 0 tin có cụm từ giọng AI;
- 3 cờ còn lại sau sinh lại;
- không câu nào lặp nguyên văn quá 2 lần.

Trang chấm có 260 tin: 220 tin model và 40 tin Claude viết làm mốc, trộn mù.

## Phân tích & đánh giá
- **Đạt kỳ vọng:**
  - Văn phong mới giúp giữ tính cách rõ (+35 điểm).
  - Model bớt quá đà: 0 tin vượt mức thô lỗ, 0 bịa chi tiết.
  - Model bám câu nhân viên tốt hơn: hiểu sai 10 → 3.
- **Chưa đạt:**
  - Gán nhãn ca khó, hứa sai, tư vấn sai vẫn dưới ngưỡng.
  - Giữ tính cách 55%, ngưỡng 90%.
  - Đúng dải căng thẳng giảm.
- **Rủi ro:** khách ở mức cao dịu đi thì nhân viên luyện tập ít gặp khách thật sự khó, trong khi đó là mục tiêu của POC. Nhưng tin gắt kiểu cũ lại bị người dùng chấm là máy viết. Cần số chấm giống người mới cân được hai bên.
- **Giới hạn:**
  - Chỉ một agent chấm mỗi phần. Lần trước hai lần Claude chấm dải căng thẳng lệch nhau 16 điểm.
  - Mẫu giữ tính cách chỉ 20 phiên mỗi hệ.
- **Ảnh hưởng bước sau:** bước 7 (DPO chống giọng AI) chỉ nên làm khi người dùng chấm base-v4 là đủ giống người. Nếu vẫn "chắc AI" nhiều thì sửa dữ liệu trước.

## Quyết định cần chốt
**Khách dịu hơn đặc tả ở mức căng thẳng cao: sửa đặc tả hay sửa dữ liệu?**
- Phương án 1: giữ văn phong mới, sửa mục 5 kịch bản cho dải cao (gắt bằng nội dung: chất vấn, dọa, đòi hạn chót; không bắt viết hoa, "???"). Không train lại.
- Phương án 2: viết lại các lượt căng thẳng từ 8 trở lên trong dữ liệu train cho gắt hơn (dọa rõ hơn, nhắn dồn), rồi train lại (khoảng 2 giờ T4 cộng thời gian viết lại).
- **Khuyến nghị: chờ người dùng chấm trang giống người rồi mới chọn.** Nếu tin model được chấm giống người, chọn phương án 1, và trong vòng sửa dữ liệu kế tiếp (nếu có) thêm luật bắt dọa ở bước B4. Nếu vẫn bị chấm "chắc AI" nhiều thì làm lại dữ liệu theo ghi chú của người dùng, gộp luôn phần dải cao.

## Việc để sau
- Dữ liệu: dễ tính giữ câu mềm suốt phiên và nhắn dài kể lể ở đỉnh điểm; lươn lẹo nhận dần từng phần khi bị chỉ bằng chứng; xưng hô không trộn trong một tin. Gộp vào lần sửa dữ liệu kế tiếp.
- Bộ kiểm tra: bắt tin trộn "tao/mày" với cách xưng thường để sinh lại (hiện chỉ bắt tao – mày sớm).
- Chạy Ollama trên Colab ít luồng hơn nếu lỗi 500 lặp lại.

## Bước tiếp theo
Người dùng chấm `outputs/finetune/human-v4/phieu-giong-nguoi-v4.html`, xuất `ket-qua-giong-nguoi-v4.json` vào `outputs/finetune/human-v4/`. Claude tổng hợp: tỉ lệ "chắc AI" ở tin model so với base-v2 (47/54) và so với 40 tin Claude viết, rồi chốt quyết định trên.
