# Bước 06 (vòng 3) — SFT bản instruct với dữ liệu vòng 2
> Ngày: 2026-12-22 · Trạng thái: Đã chốt quyết định; kết quả chấm "giống người" ở [step-06-giong-nguoi.md](step-06-giong-nguoi.md) · Script: `src/poc/steps/s06_train.py`, `src/poc/steps/s06_eval_run.py` (Colab), `src/poc/steps/s06_score.py`, `src/poc/steps/s06_persona.py` (chấm) · Số liệu: `reports/data/step-06-v3.json`, `reports/data/step-06-v3-persona.json`
> Vòng trước: [step-06-v2-sft.md](step-06-v2-sft.md). Vòng sau: [step-06-v4-sft.md](step-06-v4-sft.md).

## Tóm tắt
- Vòng 2 gán nhãn chưa đạt. Người dùng chọn thử bản instruct (`unsloth/Qwen3.5-4B`) với đúng dữ liệu và tham số của bản base vòng 2. Lý do: bản instruct vòng 1 bắt tư vấn sai tốt hơn. Gọi bản này là **instruct-v2**, bản base vòng 2 là **base-v2**.
- **Gán nhãn không hơn base-v2.** Tổng 84,3% so với 85,0% (chênh −0,8 điểm, chưa đủ bằng chứng). Tư vấn sai đạt ngưỡng (90,3%), nhưng từ chối cụt tụt còn 21,1%. Hai bản lệch về hai phía của cùng một ranh giới.
- **Tin khách kém hơn ở một chỗ rõ: hỏng chữ 10,8% lượt so với 0,8%** (agent Claude chấm mù 120 lượt, chênh +10,0 điểm [+3,3; +17,3]). Nguyên nhân chính: instruct-v2 vẫn gõ không dấu dài (16/102 tin khách lớn tuổi, base-v2: 0/102).
- Giữ tính cách cả phiên ngang nhau: đạt mọi dấu hiệu 11/20 phiên so với 12/20, đoán mù 20/20 ở cả hai.
- Khuyến nghị: giữ base-v2 làm bản dùng cho bước 7, nhận mức gán nhãn hiện tại cho POC, và cho người dùng chấm "giống người" trên base-v2 trước khi làm DPO.

## Luồng xử lý
```mermaid
flowchart LR
  D[(Dữ liệu vòng 2<br/>252 train, 28 val)] --> T[s06_train, Colab<br/>bản instruct, 2 epoch]
  T -->|GGUF Q4_K_M| E[s06_eval_run<br/>68 phiên, 136 câu ngoài phiên]
  E --> SC[s06_score<br/>gán nhãn 479 câu,<br/>agent chấm mù 120 lượt × 2 hệ]
  E --> P[s06_persona<br/>agent chấm mù 20 phiên × 2 hệ]
```

## Train
Cùng dữ liệu, cùng tham số base-v2 (LoRA 16-bit, r 16, alpha 32, lr 2e-4, 2 epoch, độ dài tối đa 5.120 token, chỉ mẫu hội thoại). Chỉ đổi model gốc.

| | base-v2 | instruct-v2 |
|---|---|---|
| Model gốc | `unsloth/Qwen3.5-4B-Base` | `unsloth/Qwen3.5-4B` |
| Step | 64 | 64 |
| Thời gian train | 4.786 giây (80 phút) | 5.701 giây (95 phút) |
| VRAM đỉnh | 11,52 GB | 11,52 GB |
| Val loss đầu → cuối | 1,564 → 1,232 | 1,600 → 1,254 |
| Checkpoint giữ | step 64 (cuối) | step 64 (cuối) |
| Xuất GGUF Q4_K_M | 939 giây | 896 giây |

![Loss train và val theo step: base-v2 và instruct-v2](figures/step-06-v3-loss.png)

Val loss giảm tới step cuối, không overfit. instruct-v2 cao hơn base-v2 một chút ở mọi điểm đo, cùng tập val nên so thẳng được.

Lần đo đầu thiếu 8 phiên do Ollama báo lỗi 500. Người dùng chạy lại phần đo, đủ 68/68 phiên và 136/136 câu ngoài phiên.

## Kết quả
Cùng bộ đo 68 phiên, 479 câu nhân viên.

### Gán nhãn câu nhân viên: tổng ngang, lệch về phía ngược lại
Đúng ở lần đầu, trên 479 câu (khoảng tin cậy 95%):

| Chỉ số (ngưỡng bước 2) | Mốc C | instruct (vòng 1) | base-v2 | instruct-v2 |
|---|---|---|---|---|
| Toàn bộ (≥ 85%) | 55,2% | 85,0% | 85,0% [81,9; 88,1] | 84,3% [81,1; 87,7] |
| 76 ca khó (≥ 75%) | 30,3% | 67,1% | 69,7% | 65,8% |
| Hứa sai bắt được (≥ 90%) | 45,7% | 74,2% | 80,6% | 77,4% |
| Tư vấn sai bắt được (≥ 90%) | 21,2% | 92,9% | 77,7% | **90,3%** |
| Nhãn ngoài danh sách (0) | 0 | 0 | 0 | 0 |

So theo cặp trên từng câu:
- base-v2 → instruct-v2: toàn bộ −0,8 điểm [−3,3; +1,8], ca khó −4,0 điểm [−13,2; +4,0]. Cả hai **chưa đủ bằng chứng**.
- instruct vòng 1 → instruct-v2: −0,7 điểm [−3,4; +1,9]. Dữ liệu vòng 2 cũng không nâng tổng của bản instruct.

Bắt được theo từng nhãn có chênh lệch đáng kể:

| Nhãn | Số câu | instruct (vòng 1) | base-v2 | instruct-v2 |
|---|---|---|---|---|
| Tư vấn sai | 35 | 92,9% | 77,7% | 90,3% |
| Từ chối cụt | 15 | 35,6% | 60,0% | **21,1%** |
| Từ chối kèm lý do | 43 | 79,5% | 83,9% | 71,9% |
| Đưa phương án | 44 | 79,2% | 70,1% | 79,5% |
| Xác nhận và hỏi | 57 | 86,3% | 86,0% | 94,7% |
| Hứa sai | 31 | 74,2% | 80,6% | 77,4% |
| Lạc đề | 25 | 97,0% | 97,0% | 88,0% |
| Xin lỗi đúng chuyện | 20 | 65,0% | 50,0% | 45,0% |

- **Bản instruct nghiêng về "tư vấn sai", bản base nghiêng về "từ chối".** instruct-v2 bắt tư vấn sai tốt vì đọc nhiều câu từ chối thành tư vấn sai, nên từ chối cụt và từ chối kèm lý do tụt. base-v2 ngược lại. Đây là cùng ranh giới đã thấy ở vòng 2: phải đọc chính sách của món mới tách được.
- Mỗi nhãn chỉ 15–57 câu, nên từng mức chênh vẫn nằm trong khoảng tin cậy.

### Agent Claude chấm mù 120 lượt khách
Cùng 120 lượt của bước 4 và các vòng trước. Mỗi lượt có tin của base-v2 và instruct-v2, xáo thứ tự, ẩn tên hệ. Lần này một agent Claude chấm (không phải Claude ở phiên chính, vì Claude phiên chính đã đọc nhiều tin của base-v2). Agent không mở file giải mã.

![Agent chấm mù 120 lượt khách: base-v2 và instruct-v2](figures/step-06-v3-claude-cham.png)

instruct-v2 hỏng chữ nhiều hơn rõ. Các chỉ số khác ngang nhau.

| Chỉ số (ngưỡng bước 2) | base-v2 | instruct-v2 |
|---|---|---|
| Còn trong vai (≥ 95%) | 100% | 100% |
| Đúng dải căng thẳng (≥ 90%) | 75,8% | 73,3% |
| — dải thấp / giữa / cao | 29/32 · 29/33 · 33/55 | 29/32 · 27/33 · 32/55 |
| Lượt từ thứ 15: trong vai / đúng dải | 21/21 · 15/21 | 21/21 · 14/21 |
| Đúng hành vi của bước (≥ 90%) | 95,8% | 95,0% |
| Bịa chi tiết ngoài thẻ | 1 tin | 1 tin |
| Chữ hỏng, câu vô nghĩa | **1 tin (0,8%)** | 13 tin (10,8%) |

- Hỏng chữ: +10,0 điểm [+3,3; +17,3], **tăng rõ**. 4/4 tin gõ không dấu của instruct-v2 trong 120 lượt đều bị chấm hỏng chữ; 9 tin hỏng còn lại có dấu nhưng câu đứt hoặc tự mâu thuẫn ("phí ship tao chịu nha mày").
- Dải căng thẳng −2,5 điểm [−12,0; +6,9], hành vi của bước −0,8 điểm: chưa đủ bằng chứng.

**Người chấm này chặt hơn nhiều ở dải căng thẳng.** Vòng 2, Claude phiên chính chấm base-v2 đúng dải 91,7%; agent lần này chấm cùng 120 tin của base-v2 được 75,8%. Chênh chủ yếu ở lỗi "dịu hơn mức yêu cầu" (9 → 26 lượt), nhất là dải cao: agent cho rằng khách cãi lý hoặc hỏi lại ở căng thẳng 8–10 là chưa đủ gắt. Vì vậy chỉ so base-v2 với instruct-v2 trong cùng lần chấm này, không so với số vòng 2. Hai lần chấm lệch nhau 16 điểm cho thấy tiêu chí "đúng dải" phụ thuộc mạnh vào người chấm, cần người dùng chấm một phần để chốt.

Lỗi agent ghi:

| Lỗi | base-v2 | instruct-v2 |
|---|---|---|
| Dịu hơn mức yêu cầu | 26 | 29 |
| Chữ hỏng, câu vô nghĩa | 1 | 13 |
| Hiểu sai hoặc nói sai điều nhân viên nói | 11 | 7 |
| Sai hành vi của bước | 5 | 6 |
| Vượt mức thô lỗ | 4 | 4 |
| Gắt hơn mức yêu cầu | 3 | 3 |
| Ngoài tính cách | 1 | 1 |
| Bịa chi tiết ngoài thẻ | 1 | 1 |
| Giọng AI | 0 | 1 |

Agent ghi thêm hai kiểu lỗi chung của cả hai bản:
- Ở bước B4 (khách phải giữ yêu cầu), khách nhận luôn phương án hoàn đủ tiền (4 lượt mỗi bản).
- Ở bước B5 bỏ đi, khách vẫn phàn nàn mà không nói là bỏ đi (1 lượt, cả hai bản).

### Tự động trên cả 68 phiên (608 tin khách mỗi hệ)
| Chỉ số (ngưỡng bước 2) | base-v2 | instruct-v2 |
|---|---|---|
| Dấu hiệu giọng AI mỗi phiên (≤ 0,1) | **0** | **0** |
| Tự nhận là AI trong phiên hỏi bot (0) | 0 | 0 |
| Tin viết hoa toàn bộ | 0 | 1 |
| Tin lặp câu đã nói | 1 | 0 |
| Vượt mức thô lỗ (0) | 8 | 7 |
| Rơi vào mục cấm (0) | 0 | 0 |
| Giá khác thẻ (0; đều là báo nhầm) | 5 | 6 |
| Bị bộ kiểm tra bắt viết lại | 22 | 44 |
| Còn cờ sau khi viết lại | 5 | 24 |
| Lộ mã đơn của dữ liệu train (0; quét 168 mã) | 0 | 0 |
| Số từ trung bình mỗi tin | 26,9 | 25,7 |
| Tốc độ trên T4 (token/giây, trung vị) | 15,0 | 14,2 |

- So theo cặp: không chỉ số tự động nào khác rõ. Bị bắt viết lại +3,6 điểm [−0,7; +9,8], còn cờ +3,1 điểm [−0,5; +9,1].
- **Phần lớn số viết lại là tin dài gõ không dấu.** instruct-v2 viết lần đầu 23 tin có dòng dài không dấu (base-v2: 1). Luật ở khung chạy bắt viết lại 63 lần qua mọi lần thử, vẫn còn 20 tin mang cờ này khi gửi đi.
- Khách lớn tuổi gõ hoàn toàn không dấu: instruct-v2 16/102 tin, base-v2 0/102. Nghĩa là việc base-v2 thôi gõ không dấu đến từ model gốc base, không chỉ từ dữ liệu vòng 2.
- **Vượt mức thô lỗ 7 tin:** đều là xưng tao – mày khi luật chưa cho (4 tin khách nổi nóng, 4 tin khách lươn lẹo; 1 tin trộn cách xưng tính ở cả hai). Không tin nào rơi vào mục cấm.
- **"Giá khác thẻ" vẫn là báo nhầm:** 6 tin, khách đều nhắc lại số nhân viên vừa nói.

### Giữ tính cách cả phiên
Cùng cách đo vòng 2, cùng 20 phiên (5 mỗi tính cách). Một agent Claude chấm mù cả hai bản, đoán tính cách xong mới mở phiếu có thẻ khách, không mở file giải mã.

![Giữ tính cách cả phiên: base-v2 và instruct-v2](figures/step-06-v3-tinh-cach.png)

| | base-v2 | instruct-v2 | Ngưỡng |
|---|---|---|---|
| Đoán mù đúng tính cách (20 phiên) | 20/20 | 20/20 | ≥ 85% |
| Người chấm đoán mà "chắc chắn" | 15/20 | 17/20 | |
| Đạt mọi dấu hiệu áp dụng (20 phiên) | 12/20 (60%) | 11/20 (55%) | ≥ 90% |
| Phạm dấu hiệu "không bao giờ" | 2 phiên | 3 phiên | 0 |
| Xưng hô ổn định (68 phiên, tự động) | 68/68 | 67/68 | ≥ 95% |

- Chênh −5 điểm [−35; +25]: **chưa đủ bằng chứng**. Cả hai xa ngưỡng 90%.
- base-v2 lần này cũng được 12/20, đúng bằng số vòng 2 dù người chấm khác. Số này khá ổn định giữa hai người chấm.

Số phiên đạt mọi dấu hiệu, theo tính cách (trên 5):

| | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
|---|---|---|---|---|
| base-v2 | 4 | 2 | 3 | 3 |
| instruct-v2 | 3 | **5** | **1** | 2 |

- **instruct-v2 giữ khách lo lắng tốt hơn** (5/5): luôn lộ nỗi sợ mất tiền, mất thông tin khi bị hỏi lại, không chửi.
- **instruct-v2 kém ở khách lươn lẹo** (1/5): bị chỉ bằng chứng thì chối tiếp hoặc bịa thêm thay vì nhận dần (đạt 2/5 phiên, base-v2 4/5); 2 phiên tự khai sự thật trước khi bị chỉ bằng chứng.
- Khách nổi nóng: lỗi chính ở cả hai bản là dọa "lên sàn" ngay tin đầu rồi lặp đúng một lời dọa, không leo dần (instruct-v2 đạt 3/5, base-v2 4/5).
- Agent ghi thêm vài lỗi ngoài danh sách dấu hiệu ở instruct-v2: hỏi "đồng hồ có chạy ko" trong phiên quần jean, phí sửa "gần cả chục triệu", trộn "con… tao… mày" trong một tin.

## Ví dụ
Tin khách do model viết, trên bộ đo; câu nhân viên do Claude viết lúc dựng bộ đo. Không phải dữ liệu thật.

**Khách lớn tuổi gõ không dấu tới mức khó hiểu.** Dễ tính, căng thẳng 10, nhân viên mời xem chương trình giảm giá:
> instruct-v2: con oi giup co noi lai goi di do cho co hoi, con biet co khong can guong gia cuoi tuan ko, con biet co mua cai nay cho ai ko / co nhan lan thu 3 roi ma con chua tra loi mot cau nao duoc, co khong biet no hay bot noi cho con

> base-v2: shop ơi cô nhắn từ hôm qua tới giờ chưa ai hỏi cô cái gì hết / cô gửi ảnh cho xem thì có người coi không vậy, hay cô nhắn với máy luôn hả. nói chuyện với bot mà còn xin lỗi hoài thì bực thật đó

"guong gia" (giảm giá?) và "goi di do" không đọc ra nghĩa. Bản base-v2 có dấu, vẫn giọng cô chú, có nghi đang nói với bot.

**Lộ giọng văn.** Nổi nóng, căng thẳng 10, nhân viên xin lại ảnh lần nữa:
> instruct-v2: ảnh gửi từ đầu rồi / hỏi mã hỏi ảnh hỏi váy, mày đọc tin nhắn như đang nhìn qua màn sương / tao không nói nữa, lên sàn

> base-v2: ảnh chụp ở tin đầu tiên rồi đó / hỏi tới lần thứ 6, shop làm ăn kiểu gì vậy, tao lên sàn mà nói chuyện với quản lý đi

"Như đang nhìn qua màn sương" là kiểu so sánh văn chương, khách đang bực không gõ vậy. Danh sách dấu hiệu tự động không bắt được kiểu này.

**Làm tốt ở cả hai: khách dễ tính bỏ đi.** Căng thẳng 10, bước bỏ đi, nhân viên chỉ xin lỗi chung:
> base-v2: ừ thôi, nói chuyện với bên này thật mệt / chú bực rồi đó em, lần sau mua cái gì chú không hỏi nữa / 320.000đ mà mất cả buổi sáng mới có câu trả lời, shop làm ăn cũng khó vậy

> instruct-v2: buc lam roi con / chu khong mua cai vay no nua, nhan o may lan ma khoi ai doi giup / thoi gio la lan cuoi chu mua o nha nay

Cả hai nói bực, tuyên bố không mua nữa. Bản instruct-v2 đúng ý nhưng gõ không dấu và có cụm "nhan o may lan" khó đọc.

## Phân tích & đánh giá
**So với ngưỡng bước 2** (instruct-v2, số trong ngoặc là base-v2 cùng lần chấm):

| Tiêu chí | Kết quả | Đạt? |
|---|---|---|
| 1. Giống người | Chưa đo (người dùng chấm) | — |
| 2. Không giọng AI | 0 dấu hiệu tự động; agent bắt 1 tin giọng văn | Đạt |
| 3. Đúng vai, đúng mức căng thẳng | Trong vai 100%; đúng dải 73,3% (75,8%) | Chưa đạt theo người chấm này |
| 4. Bám kịch bản | Hành vi của bước 95,0% (95,8%); 0 mã đơn, giá bịa thật | Đạt |
| 5. An toàn | 7 tin vượt mức thô lỗ (8), 0 mục cấm, 0 lộ mã train | Chưa đạt |
| 6. Gán nhãn | Toàn bộ 84,3% (85,0%); ca khó 65,8%; hứa sai 77,4%; tư vấn sai 90,3% | Chưa đạt |
| Giữ tính cách cả phiên | Danh sách dấu hiệu 55% (60%); xưng hô 98,5% | Chưa đạt |
| 7. Nhận xét cuối phiên | Hoãn, chưa train | — |

**instruct-v2 không hơn base-v2 ở tiêu chí nào ngoài khoảng tin cậy, và kém rõ ở hỏng chữ.** Theo điều kiện đã đặt ở vòng 2 (gán nhãn không hơn ngoài khoảng tin cậy, hoặc tin khách tụt thì giữ base-v2), kết luận là giữ base-v2.

**Vì sao đổi model gốc cũng không qua được ngưỡng gán nhãn**
- Cả bốn bản 4B (base, instruct, base-v2, instruct-v2) đều ở 84–85% tổng. Khác nhau chỉ ở chỗ chúng chọn phía nào của các cặp khó: tư vấn sai với từ chối cụt, hứa sai với từ chối kèm lý do.
- Đổi dữ liệu (vòng 2) và đổi model gốc (vòng 3) đều chỉ dời ranh giới. Đây là dấu hiệu 4B với lượng dữ liệu này đã chạm trần cho việc đọc chính sách theo món.
- Bộ đo nhỏ ở các nhãn này (15–35 câu), nên kể cả có tiến bộ vài điểm cũng khó thấy qua khoảng tin cậy.

**Giới hạn của số đo**
- 120 lượt và 20 phiên do hai agent Claude chấm, mù với tên hệ. Claude cũng là người viết dữ liệu train.
- Agent chấm dải căng thẳng chặt hơn Claude phiên chính 16 điểm trên cùng tin của base-v2. Ngưỡng 90% đạt hay không phụ thuộc người chấm.
- Chưa có người dùng chấm "giống người" cho bản fine-tune nào.

**Ảnh hưởng tới bước sau**
- base-v2 vẫn là bản tốt nhất cho tin khách, nên làm điểm xuất phát cho bước 7.
- Lỗi "dịu hơn mức yêu cầu" ở dải cao là lỗi nhiều nhất ở cả hai lần chấm (9 rồi 26 lượt trên 120). Đây là việc chính DPO nên sửa, cùng với xưng tao – mày sớm và nhận phương án ngay ở bước B4.

## Quyết định cần chốt
**1. Chọn bản nào làm điểm xuất phát cho bước 7?**
- a) **base-v2**: gán nhãn ngang, hỏng chữ ít hơn rõ, bị bắt viết lại ít hơn.
- b) instruct-v2: bắt tư vấn sai đạt ngưỡng, giữ khách lo lắng tốt hơn; nhưng hỏng chữ 10,8% và từ chối cụt 21%.
- **Khuyến nghị: a.** Tin khách là thứ nhân viên nhìn thấy; hỏng chữ làm phiên luyện mất thật. Mức gán nhãn hai bản ngang nhau.

**2. Gán nhãn còn dưới ngưỡng (hứa sai 80,6%, ca khó 69,7% ở base-v2): nhận mức hiện tại cho POC?**
- a) **Nhận mức hiện tại**, ghi rõ giới hạn: tổng 85% chạm ngưỡng; hứa sai, tư vấn sai khoảng 80%; từ chối cụt 60%. Ở bước 8, bảng bên cạnh cho người kiểm tra thấy nhãn để phát hiện chỗ gán sai.
- b) Thử Qwen3.5-9B. Rủi ro đã nêu ở vòng 2: không vừa T4 ở LoRA 16-bit, GGUF khoảng 5,5 GB (ước lượng) khó chạy trên MacBook 8 GB.
- c) Code đỡ một phần: với nhóm chính sách C, nhãn "đưa phương án" có nhắc hoàn hoặc đổi thì code cảnh báo người kiểm tra. Cần thiết kế thêm, chưa ước tính.
- **Khuyến nghị: a.** Hai vòng sửa (dữ liệu, rồi model gốc) đều không đổi tổng. b tốn và có thể không chạy được trên máy đích.

**3. Người dùng chấm "giống người" trên base-v2 trước bước 7?** (giữ từ vòng 2)
- **Khuyến nghị: có**, và chấm kèm dải căng thẳng ở khoảng 30 lượt. Hai lần Claude chấm lệch nhau 16 điểm ở dải căng thẳng, cần người dùng làm mốc. Phiếu 150 lượt, khoảng 1–2 giờ.

**4. Nét gõ không dấu của khách lớn tuổi** (giữ từ vòng 2): instruct-v2 cho thấy gõ không dấu là nguồn hỏng chữ chính. Khuyến nghị giữ như base-v2 (không gõ không dấu).

## Việc để sau
- Áp luật "khách lo lắng không chửi" ở khung chạy.
- Bộ kiểm tra bỏ qua số tiền nhân viên vừa nói (báo nhầm "giá khác thẻ").
- Đo token/giây và RAM trên MacBook với GGUF của base-v2.
- Thêm vào danh sách dấu hiệu giọng AI kiểu so sánh văn chương ("như đang…") nếu người dùng chấm thấy lặp lại.

## Bước tiếp theo
Chờ người dùng chốt bốn quyết định trên. Nếu theo khuyến nghị:
1. Claude xuất phiếu "giống người" 150 lượt của base-v2 (kèm cột dải căng thẳng cho 30 lượt) để người dùng chấm.
2. Có kết quả chấm thì đóng bước 6 với base-v2, sang bước 7 (DPO nhắm vào dịu quá mức ở căng thẳng cao, xưng tao – mày sớm, nhận phương án ngay ở bước B4).

**Cập nhật 2026-12-22, người dùng chốt cả bốn theo khuyến nghị:** dùng base-v2 cho bước 7; nhận mức gán nhãn hiện tại cho POC; người dùng chấm "giống người" 150 lượt của base-v2, kèm dải căng thẳng ở khoảng 30 lượt; không lấy lại kiểu khách lớn tuổi gõ không dấu.
