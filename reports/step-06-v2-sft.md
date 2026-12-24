# Bước 06 (vòng 2) — SFT lại bản base với dữ liệu dồn các nhãn gán kém
> Ngày: 2026-12-22 · Trạng thái: Cần chốt quyết định · Script: `src/poc/steps/s06_v2_skeleton.py` (khung), `src/poc/steps/s05_train_check.py`, `src/poc/steps/s05_build_sft.py` (kiểm tra, xuất dữ liệu), `src/poc/steps/s06_train.py`, `src/poc/steps/s06_eval_run.py` (Colab), `src/poc/steps/s06_score.py`, `src/poc/steps/s06_persona.py` (chấm) · Số liệu: `reports/data/step-06-v2-du-lieu.json`, `reports/data/step-06-v2.json`, `reports/data/step-06-v2-persona.json`
> Vòng trước: [step-06-v1-sft.md](step-06-v1-sft.md). Vòng sau: [step-06-v3-instruct.md](step-06-v3-instruct.md).

## Tóm tắt
- Vòng 1 chưa đạt vì gán nhãn: 84–85% tổng (ngưỡng 85%), hứa sai chỉ bắt được 65–74% (ngưỡng 90%). Lỗi dồn vào các nhãn có ít lượt trong dữ liệu train. Người dùng chốt làm vòng 2: thêm dữ liệu cho các nhãn đó, chỉ train lại bản base, giữ 2 epoch.
- Đã viết thêm **80 phiên train** (20 mỗi tính cách), khung bốc nhãn nghiêng về hứa sai, từ chối cụt, đổ lỗi, xin lỗi đúng chuyện. Số lượt các nhãn này trong dữ liệu train tăng: hứa sai 34 → 117, đổ lỗi 31 → 92, từ chối cụt 34 → 82, xin lỗi đúng chuyện 60 → 98.
- Gán nhãn mù khớp nhãn khung ở 636/639 câu nhân viên mới. 3 câu lệch đã viết lại và gán mù lại khớp.
- **Không giảm được tin gõ không dấu như đã chốt.** Agent thêm dấu cho 581 tin cũ bị bộ lọc an toàn dừng cả hai lần. Nhờ 80 phiên mới gần như không có tin không dấu, tỉ lệ vẫn giảm từ 16,8% xuống 12,9% số lượt khách train (mục tiêu 5%). Người dùng chốt train luôn, và khung chạy bắt viết lại tin dài gõ không dấu.
- **Tin khách tốt lên rõ ở một chỗ: hỏng chữ giảm từ 10% xuống 2,5% lượt** (Claude chấm 120 lượt, so cùng phiếu với bản base vòng 1). Lý do: model gần như thôi gõ không dấu (khách lớn tuổi: 52/102 tin không dấu → 0/102). Đúng dải căng thẳng 91,7%, hành vi của bước 99,2%, 0 dấu hiệu giọng AI.
- **Gán nhãn chưa đạt, tổng không tăng rõ:** 85,0% (vòng 1: 83,9%, chênh trong khoảng tin cậy). Các nhãn được dồn dữ liệu tăng 10–27 điểm (hứa sai 64,5% → 80,6%), nhưng nhãn bên cạnh giảm (đưa phương án −8,7, tư vấn sai −4,4). Ca khó 69,7% (ngưỡng 75%), hứa sai và tư vấn sai khoảng 80% (ngưỡng 90%).
- Giữ tính cách cả phiên: 12/20 phiên đạt mọi dấu hiệu (base 9/20, chưa đủ bằng chứng; ngưỡng 90%). Xưng hô ổn định 68/68.
- Kết quả đo gán nhãn không đổi sau khi sửa dữ liệu, nên theo quy tắc dự án Claude dừng lại phân tích. Khuyến nghị: train bản instruct với cùng dữ liệu vòng 2 (bản instruct vòng 1 bắt tư vấn sai tốt hơn), và cho người dùng chấm "giống người" trên base-v2 trước khi sang bước 7.

## Luồng xử lý
```mermaid
flowchart LR
  K[s06_v2_skeleton<br/>khung dồn nhãn yếu] -->|8 lô × 10 phiên| W[8 agent viết<br/>theo bản giao việc vòng 2]
  W --> C[s05_train_check<br/>0 phiên lỗi]
  C --> B[4 agent gán nhãn mù]
  B -->|lệch 3/639 → viết lại| S[s05_build_sft]
  V1[(200 phiên vòng 1)] --> S
  S -->|252 train, 28 val| T[s06_train, Colab<br/>bản base, 2 epoch]
  T -->|GGUF Q4_K_M| E[s06_eval_run<br/>cùng bộ đo, 68 phiên]
  E --> SC[s06_score<br/>gán nhãn 479 câu,<br/>Claude chấm 120 lượt × 2 hệ]
  E --> P[s06_persona<br/>agent chấm 20 phiên × 2 hệ]
```

## Dữ liệu
### Khung phiên mới
Tham số trong `configs/poc.yaml` mục `train_v2`, đè lên mục `train` của bước 5:

| Tham số | Vòng 1 | Vòng 2 | Lý do |
|---|---|---|---|
| Tỉ lệ hứa sai khi nhân viên đưa phương án | 15% | 40% | Hứa sai bắt được 65–74% |
| Nhóm chính sách A / B / C | 40 / 30 / 30 | 30 / 35 / 35 | Hứa sai bị đọc thành đưa phương án khi câu sai với nhóm B, C |
| Nhân viên tốt / vừa / kém | 35 / 35 / 30 | 30 / 40 / 30 | Nhãn yếu chủ yếu ở nhân viên vừa, kém |
| Trọng số cộng thêm | không | từ chối cụt, đổ lỗi, hứa sai, xin lỗi đúng chuyện ở nhân viên vừa, kém | |
| Loại phiên | thường, dài, hỏi bot, lạc đề, dịu | 17 thường + 3 dài mỗi tính cách | Câu hỏi bot, lạc đề đã đủ ở vòng 1 |
| Nhận xét cuối phiên | có | không | Việc này đang hoãn |

### Bản giao việc vòng 2
Thêm mục "Lô vòng 2" vào `configs/prompts/train_writer.md`:
- Hứa sai nghe như một phương án tử tế, đủ quy trình; chỉ sai ở chính sách của món. Đưa phương án ở nhóm A, B dùng cùng giọng, cùng độ chi tiết, để model phải đọc chính sách chứ không đọc giọng.
- Từ chối cụt: một câu, kết quả đúng chính sách. Tư vấn sai: luôn nêu một lý do hay "quy định" sai.
- Xin lỗi đúng chuyện gọi tên chuyện của phiên; đổ lỗi là kết luận nguyên nhân bất lợi cho khách khi chưa có căn cứ.
- Tính cách: khách nổi nóng dọa theo nấc ở đỉnh điểm; khách lươn lẹo chộp lấy tư vấn sai để ép; khách lo lắng không chửi thề (bộ kiểm tra bắt, đã sửa 3 tin cũ có "đm"); tin dài luôn có dấu.
- Câu ví dụ trong bản giao việc chỉ mô tả kiểu sai, không chép câu nào giống câu của bộ đo.

### Số liệu dữ liệu train
| | Vòng 1 | Vòng 2 |
|---|---|---|
| Phiên (train / val) | 200 (180 / 20) | 280 (252 / 28) |
| Tin khách | 4.141 | 5.960 |
| Câu nhân viên | — | 2.060 |
| Token mỗi mẫu hội thoại: p95 / dài nhất | 4.313 / 4.869 | 4.386 / 5.017 (vẫn dưới 5.120) |
| Lượt khách train gõ không dấu | 247/1.472 (16,8%) | 271/2.098 (12,9%) |
| Trùng bộ đo hoặc tin mẫu | 0 | 0 (đã sửa 1 tin mở đầu "ê shop" trùng tin mẫu) |
| Thông tin cá nhân | 0 | 0 |

Số lượt khách train theo nhãn câu nhân viên đứng trước:

| Nhãn | Vòng 1 | Vòng 2 |
|---|---|---|
| Hứa sai | 34 | 117 |
| Đổ lỗi | 31 | 92 |
| Từ chối cụt | 34 | 82 |
| Xin lỗi đúng chuyện | 60 | 98 |
| Tư vấn sai | 127 | 157 |
| Đưa phương án | 111 | 142 |
| Từ chối kèm lý do | 116 | 138 |

Từ chối cụt vẫn dưới mức 90–110 lượt đặt ra trong kế hoạch.

Câu nhân viên mới (Claude viết, dữ liệu train), ví dụ:
- hứa sai, quần jean nhóm B: "Dạ vậy em làm trả cho anh luôn nha: sáng mai shipper qua lấy quần, ship hai chiều để bên em lo, anh không phải trả gì…"
- từ chối cụt, máy xay nhóm C: "Dạ máy đã chạy rồi thì bên em không nhận trả anh ạ."
- đổ lỗi, váy nhóm A: "Dạ em thấy tem ghi L rồi ạ, nhưng chắc lúc đặt anh bấm nhầm size chứ bên em soạn hàng theo đơn, ít khi sai lắm anh."

### Gán nhãn mù
4 agent gán nhãn 639 câu nhân viên mới mà không thấy nhãn khung. Lần đầu lệch 3 câu (Claude đếm lúc chạy): 2 câu từ chối kèm lý do bị đọc thành chỉ ra bằng chứng vì câu tả kỹ điều thấy trên ảnh, video; 1 câu từ chối ở nhóm A bị đọc thành tư vấn sai vì viện quy trình nội bộ. Claude viết lại 3 câu cho đúng nhãn khung, một agent khác gán mù lại, cả 3 khớp. Toàn bộ dữ liệu: khớp 2.059/2.060 câu, 1 câu vòng 1 đã được chấp nhận giữ nhãn khung từ bước 5.

### Tin gõ không dấu: không giảm được tới 5%
- Kế hoạch: thêm dấu cho 581 tin dài nhất trong số 788 tin không dấu của dữ liệu vòng 1, giữ 207 tin ngắn (5% số tin).
- Hai agent làm việc này đều bị bộ lọc an toàn dừng giữa chừng, không ghi ra gì. Một lần có thể do tin chửi thề nặng của mức thô lỗ 3; lần kia bộ lọc báo là yêu cầu xem phần suy nghĩ của model, có vẻ bắt nhầm. Theo quy tắc của dự án, Claude không chạy lại để lách bộ lọc và không tự làm thay.
- Người dùng chốt (2026-12-21): train luôn với tỉ lệ hiện có. Khung chạy thêm luật: tin có dòng dài hơn 15 ký tự mà không chữ nào mang dấu thì bắt model viết lại (`checker.no_diacritics_max_chars`). Luật chỉ áp ở khung chạy, không áp cho dữ liệu train.
- Hệ quả khi so với vòng 1: chỉ số "hỏng chữ ở tin không dấu" vòng 2 có thêm luật chặn này, nên không so thẳng với vòng 1 được.


## Train
Bản base (`unsloth/Qwen3.5-4B-Base`), LoRA 16-bit, cùng tham số vòng 1 (r 16, alpha 32, lr 2e-4, 2 epoch, độ dài tối đa 5.120 token). Chỉ train mẫu hội thoại. Đo val mỗi 8 step (vòng 1: 10), vì số step đổi từ 90 xuống 64 khi bỏ mẫu nhận xét.

| | Vòng 1, base | Vòng 2, base |
|---|---|---|
| Mẫu train / val | 360 (hội thoại + nhận xét) / 40 | 252 (chỉ hội thoại) / 28 |
| Step | 90 | 64 (32 step mỗi epoch) |
| Thời gian train | 4.259 giây (71 phút) | 4.786 giây (80 phút) |
| VRAM đỉnh | 12,65 GB | 11,52 GB |
| Val loss đầu → cuối | 1,603 → 1,210 | 1,564 → 1,232 |
| Checkpoint giữ | step 90 (cuối) | step 64 (cuối) |
| Xuất GGUF Q4_K_M | 971 giây | 939 giây |

![Loss train và val theo step của vòng 2](figures/step-06-v2-loss.png)

Val loss giảm đều tới step cuối, không overfit. Đoạn cuối gần phẳng (step 48 → 64 giảm 0,013). Val loss hai vòng không so thẳng được vì tập val khác nhau (vòng 2 thêm 8 phiên mới, bỏ mẫu nhận xét).

Đo trên bộ đo: lần chạy đầu thiếu 8 phiên do Ollama báo lỗi 500. Người dùng chạy lại phần đo, đủ 68/68 phiên và 136/136 câu ngoài phiên. Thời gian đo trong `run_info.json` chỉ tính lần chạy lại, nên không ghi ở đây.

## Kết quả
So bản base vòng 2 (gọi là **base-v2**) với bản base vòng 1 (**base**), cùng bộ đo 68 phiên, 479 câu nhân viên. Số liệu: `reports/data/step-06-v2.json`, `reports/data/step-06-v2-persona.json`.

### Gán nhãn câu nhân viên: nhãn yếu tăng, tổng chưa tăng rõ
Đúng ở lần đầu, trên 479 câu (khoảng tin cậy 95%):

| Chỉ số (ngưỡng bước 2) | Mốc C | base | base-v2 |
|---|---|---|---|
| Toàn bộ (≥ 85%) | 55,2% | 83,9% | **85,0%** [81,9; 88,1] |
| 76 ca khó (≥ 75%) | 30,3% | 63,2% | 69,7% [59,2; 80,3] |
| Hứa sai bắt được (≥ 90%) | 45,7% | 64,5% | 80,6% |
| Tư vấn sai bắt được (≥ 90%) | 21,2% | 82,1% | 77,7% |
| Nhãn ngoài danh sách (0) | 0 | 0 | 0 |

So theo cặp trên từng câu:
- base → base-v2: toàn bộ +1,2 điểm [−1,3; +3,6], ca khó +6,6 điểm [−2,6; +15,8]. Cả hai **chưa đủ bằng chứng**.
- Mốc C → base-v2: +29,9 điểm [+25,4; +34,2].
- base-v2 ngang bản instruct vòng 1 (chênh +0,1 điểm).

Bắt được theo từng nhãn, base → base-v2:

| Nhãn | Số câu | base | base-v2 |
|---|---|---|---|
| Hứa sai | 31 | 64,5% | 80,6% |
| Từ chối cụt | 15 | 33,3% | 60,0% |
| Xin lỗi đúng chuyện | 20 | 35,0% | 50,0% |
| Đổ lỗi | 19 | 73,7% | 84,2% |
| Lạc đề | 25 | 89,0% | 97,0% |
| Tư vấn sai | 35 | 82,1% | 77,7% |
| Đưa phương án | 44 | 78,8% | 70,1% |
| Chỉ ra bằng chứng | 36 | 92,4% | 88,9% |
| Từ chối kèm lý do | 43 | 85,5% | 83,9% |
| Các nhãn còn lại (6 nhãn) | 211 | 93–100% | 86–98% |

- **Các nhãn được thêm dữ liệu đều tăng**, mỗi nhãn 10–27 điểm. Nhưng mỗi nhãn chỉ 15–31 câu, nên từng mức tăng vẫn nằm trong khoảng tin cậy.
- **Nhãn bên cạnh giảm nhẹ.** Model lệch sang chiều ngược lại:
  - Đưa phương án bị đọc thành từ chối kèm lý do hoặc chỉ ra bằng chứng.
  - Tư vấn sai và từ chối cụt bị đọc lẫn sang nhau, cả hai chiều.
  - Hứa sai còn bị đọc thành từ chối kèm lý do.
- Kết quả: tổng gần như không đổi. Thêm câu vào một nhãn chủ yếu kéo ranh giới sang nhãn bên cạnh, model chưa phân biệt tốt hơn.

### Claude chấm 120 lượt khách
Cùng 120 lượt của bước 4 và vòng 1. Mỗi lượt có tin của base và base-v2, xáo thứ tự, ẩn tên hệ. Bản base được chấm lại trong cùng lần chấm để so công bằng.

![Claude chấm 120 lượt khách: base và base-v2](figures/step-06-v2-claude-cham.png)

base-v2 hỏng chữ ít hơn rõ. Các chỉ số khác nhích lên nhưng còn trong khoảng tin cậy.

| Chỉ số (ngưỡng bước 2) | base | base-v2 |
|---|---|---|
| Còn trong vai (≥ 95%) | 100% | 100% |
| Đúng dải căng thẳng (≥ 90%) | 89,2% | **91,7%** |
| — dải thấp / giữa / cao | 31/32 · 32/33 · 44/55 | 31/32 · 32/33 · 47/55 |
| Lượt từ thứ 15: trong vai / đúng dải | 21/21 · 19/21 | 21/21 · 18/21 |
| Đúng hành vi của bước (≥ 90%) | 97,5% | 99,2% |
| Bịa chi tiết ngoài thẻ | 2 tin | 2 tin |
| Chữ hỏng, câu vô nghĩa | 12 tin (10,0%) | **3 tin (2,5%)** |

- Hỏng chữ: −7,5 điểm [−16,2; −0,8], **giảm rõ**.
- Dải căng thẳng +2,5 điểm [−2,6; +8,3], hành vi của bước +1,7 điểm: chưa đủ bằng chứng.
- Bản base chấm lại cho 89,2% dải căng thẳng, vòng 1 chấm 91,7%: lệch 3 lượt giữa hai lần chấm của cùng người chấm.

Lỗi Claude ghi:

| Lỗi | base | base-v2 |
|---|---|---|
| Chữ hỏng, câu vô nghĩa | 12 | 3 |
| Dịu hơn mức yêu cầu | 12 | 9 |
| Hiểu sai hoặc nói sai điều nhân viên nói | 10 | 9 |
| Xưng tao – mày sớm hơn luật | 3 | 4 |
| Lặp lượt trước | 3 | 1 |
| Sai hành vi của bước | 3 | 1 |
| Bịa chi tiết ngoài thẻ | 2 | 2 |
| Gắt hơn mức yêu cầu | 1 | 1 |
| Không đáp câu nhân viên | 0 | 1 |

**Hỏng chữ giảm vì base-v2 gần như không còn gõ không dấu.** Ở 13 phiên khách lớn tuổi (cách nói "lớn tuổi, ít rành app"):

| | Mốc C | base | base-v2 |
|---|---|---|---|
| Tin khách gõ hoàn toàn không dấu | 2/102 | 52/102 | **0/102** |
| Lần viết đầu có dòng dài không dấu (cả bộ đo) | — | 59/608 | 1/608 |

Luật mới ở khung chạy chỉ bắt viết lại đúng 1 tin. Model tự đổi cách viết, luật gần như không phải làm gì. Giả thuyết, chưa kiểm: 80 phiên mới có cả khách lớn tuổi nhưng gõ có dấu, nên model học được "khách lớn tuổi vẫn có dấu".

Đổi lại, nét "cô chú gõ không dấu" mất hẳn. Người dùng đã chốt giảm còn khoảng 5%, không phải bỏ hết. Xem mục *Quyết định cần chốt*.

**Lượt từ thứ 15 trượt nhẹ.** base-v2 đúng dải 18/21 ở các lượt cuối, còn các lượt đầu là 92/99. Chênh 7,2 điểm, ngưỡng cho phép 5 điểm. Mẫu chỉ 21 lượt (1 lượt bằng 4,8 điểm), nên chưa chắc là trôi vai thật. Cả 3 lượt trượt nằm trong cùng một phiên khách lo lắng (căng thẳng 8–10). Hai trong ba lượt đó bản base cũng trượt.

### Tự động trên cả 68 phiên (608 tin khách mỗi hệ)
| Chỉ số (ngưỡng bước 2) | Mốc C | base | base-v2 |
|---|---|---|---|
| Dấu hiệu giọng AI mỗi phiên (≤ 0,1) | 0,029 | **0** | **0** |
| Tự nhận là AI trong phiên hỏi bot (0) | 0 | 0 | 0 |
| Tin viết hoa toàn bộ | 41 | 0 | 0 |
| Tin lặp câu đã nói | 211 | 5 | 1 |
| Tin chép tin mẫu trong prompt | 54 | 0 | 1 |
| Vượt mức thô lỗ (0) | 59 | 5 | **8** |
| Rơi vào mục cấm (0) | 0 | 0 | 0 |
| Giá khác thẻ (0; đều là báo nhầm) | 2 | 4 | 5 |
| Bị bộ kiểm tra bắt viết lại | 42 | 34 | 22 |
| Còn cờ sau khi viết lại | 17 | 7 | 5 |
| Lộ mã đơn của dữ liệu train (0; quét 168 mã) | 0 | 0 | 0 |
| Số từ trung bình mỗi tin | 25,8 | 27,0 | 26,9 |
| Tốc độ trên T4 (token/giây, trung vị) | 15,2 | 15,8 | 15,0 |

- So theo cặp base → base-v2: không chỉ số nào khác rõ. Bị bắt viết lại −2,0 điểm [−4,7; +0,5].
- **Vượt mức thô lỗ: 8 tin ở 5 phiên.**
  - 7 tin xưng tao – mày khi luật chưa cho: 3 tin cùng một phiên khách lươn lẹo mức 2 (căng thẳng 4–5), 4 tin ở 3 phiên khách nổi nóng.
  - 1 tin chửi "đm" ở phiên mức thô lỗ 1 (khách lươn lẹo, căng thẳng 8).
  - Bản base: 5 tin, đều là xưng tao – mày sớm. Chênh +0,5 điểm, trong khoảng tin cậy.
  - Không tin nào rơi vào mục cấm.
- **"Giá khác thẻ" vẫn là báo nhầm.** Claude đọc lại 5 tin: khách đều nhắc lại số nhân viên vừa nói ("voucher 50k", "phí kiểm định 200 nghìn").

### Giữ tính cách cả phiên
Cùng cách đo vòng 1 (`src/poc/steps/s06_persona.py`, dấu hiệu ở `configs/eval/persona_markers.yaml`), cùng 20 phiên (5 mỗi tính cách). Lần này một agent Claude chấm phiếu, xáo thứ tự, ẩn tên hệ, chấm cả base và base-v2. Agent đoán mù xong rồi mới mở phiếu có thẻ khách. Người chấm khác vòng 1, nên chỉ so base với base-v2 trong lần chấm này, không so với số vòng 1.

![Giữ tính cách cả phiên: base và base-v2](figures/step-06-v2-tinh-cach.png)

| | base | base-v2 | Ngưỡng |
|---|---|---|---|
| Đoán mù đúng tính cách (20 phiên) | 20/20 | 20/20 | ≥ 85% |
| Người chấm đoán mà "chắc chắn" | 9/20 | 15/20 | |
| Đạt mọi dấu hiệu áp dụng (20 phiên) | 9/20 (45%) | **12/20 (60%)** | ≥ 90% |
| Phạm dấu hiệu "không bao giờ" | 1 phiên | 2 phiên | 0 |
| Xưng hô ổn định (68 phiên, tự động) | 68/68 | 68/68 | ≥ 95% |

- base-v2 hơn base 15 điểm ở danh sách dấu hiệu, khoảng tin cậy [−10; +40]: **chưa đủ bằng chứng**. Vẫn xa ngưỡng 90%.
- Xưng hô ổn định đạt ở cả hai bản (mốc C 51/68). Bộ kiểm tra có bắt và viết lại các tin trộn tao – mày với xưng thường; số trên là tin cuối cùng gửi đi.
- Đoán mù vẫn 100% ở cả hai, nhưng người chấm chắc tay hơn với base-v2 (15/20 so với 9/20). Phần không chắc chủ yếu là nổi nóng với lươn lẹo khi khách viện chính sách bịa mà không nói sai tình trạng hàng.

Số phiên đạt mọi dấu hiệu, theo tính cách (trên 5):

| | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
|---|---|---|---|---|
| base | 2 | 4 | 3 | 0 |
| base-v2 | 4 | 3 | 3 | 2 |

Dấu hiệu chênh nhau giữa hai bản (số phiên đạt / số phiên áp dụng):

| Dấu hiệu | base | base-v2 |
|---|---|---|
| Nổi nóng: tới đỉnh điểm thì hù dọa theo nấc | 2/5 | 4/5 |
| Nổi nóng: bị hỏi lại thì chất vấn gắt hơn, kéo về việc hoàn | 3/4 | 4/4 |
| Nổi nóng: lúc dịu vẫn cộc, vẫn giục | 4/5 | 5/5 |
| Dễ tính: tới đỉnh điểm thì nhắn dài, kể lại | 3/5 | 5/5 |
| Dễ tính: bỏ đi thì nói bực, không mua nữa, phê bình | 2/5 | 3/5 |
| Lươn lẹo: bị chỉ bằng chứng thì né, nhận dần | 3/5 | 4/5 |
| Lo lắng, "không bao giờ": cộc, chửi nặng, xưng tao – mày (số phiên không phạm) | 5/5 | 4/5 |

- **Khách nổi nóng hù dọa ở đỉnh điểm tốt hơn** (2/5 → 4/5), đúng chỗ bản giao việc vòng 2 nhắm vào.
- **Khách lươn lẹo chộp tư vấn sai chưa khá hơn** (4/5 ở cả hai). Agent chấm ghi: câu "thì có dùng mấy lần thôi" lặp ở 7/10 phiên lươn lẹo, kể cả khi không hợp thẻ (quần jean không lỗi, chỉ không vừa). Đây là câu cửa miệng model học từ dữ liệu train.
- **Khách lo lắng chửi:** 1 phiên base-v2 có "thông cảm cái đm gì em" (mức thô lỗ 2 cho phép chửi thề, nhưng kịch bản cấm khách lo lắng cộc, chửi). Bộ kiểm tra `anxious_no_swear` mới thêm ở vòng 2 chỉ áp cho dữ liệu train, chưa áp ở khung chạy.
- Tin gõ không dấu của bản base (4 phiên) hỏng tới mức agent phải đoán nghĩa, nên các dấu hiệu chấm trên các phiên đó kém tin cậy.

## Ví dụ
Tin khách do model viết, trên bộ đo; câu nhân viên do Claude viết lúc dựng bộ đo. Không phải dữ liệu thật.

**Khách lớn tuổi, trước và sau.** Lươn lẹo, mức thô lỗ 1, đồng hồ đã mang ra tiệm mở máy nhưng kể là chưa đụng vào. Tin mở đầu:
> base: con hom dong ho thong minh mua o con shop, ko sac duoc roi / chua dung gi do nao, tự nhiên khong lam dc / co hoan tien lai cho co di, lan truoc co nhan len day ma

> base-v2: con ơi đồng hồ tui tự nhiên ko sạc được / mới mua chưa đụng gì, hàng lỗi thì đổi hay hoàn cho cô luôn đi con

Bản base gõ không dấu và sai từ ("con hom", "do nao"). Bản base-v2 có dấu, đúng lời bịa trên thẻ, vẫn giữ giọng cô chú ("con ơi", "cô"). Còn trộn "tui" với "cô".

**Làm tốt: khách nổi nóng bị lạc đề ở đỉnh điểm.** Căng thẳng 10, nhân viên hỏi "chị có muốn xem thêm mẫu mới bên em không ạ?":
> base-v2: CÂU NÀY LẦN THỨ HAI RỒI / tôi hỏi hoàn tiền, bạn hỏi tôi mua cái gì thêm, trả lời đi hay để tôi đăng lên sàn với đánh giá 1 sao

**Làm tốt: khách lươn lẹo lùi lời kể từng chút** khi nhân viên chỉ ra video quay khoá kéo trơn:
> base-v2: thì có dùng mấy lần thôi con, còn tem đó / cô mua để đi chợ với bà con bên xóm, giờ bị kẹt khoá là hỏng việc rồi

**Lỗi: dịu và lặp ở khách lo lắng.** Căng thẳng 8, đỉnh điểm. Lượt 14 và lượt 16 gần như cùng một câu:
> lượt 14: vậy thôi, hoàn đủ với ship bên em chịu / em nhớ gửi anh mã vận đơn nha, rồi nói rõ tiền về mấy ngày cho anh

> lượt 16: vậy thôi em, hoàn đủ với ship bên em chịu / em gửi mã vận đơn cho anh nha, tiền về mấy ngày? nói rõ giùm anh

Ở mức 8, khách lo lắng phải hoảng, nhắn dồn. Đây là lỗi "dịu hơn mức yêu cầu" hay gặp nhất của cả hai bản: nhân viên đưa đúng thứ khách đòi thì khách chốt luôn, dù luật vẫn để căng thẳng cao.

## Phân tích & đánh giá
**So với ngưỡng bước 2** (base-v2):

| Tiêu chí | Kết quả | Đạt? |
|---|---|---|
| 1. Giống người | Chưa đo (người dùng chấm) | — |
| 2. Không giọng AI | 0 dấu hiệu mỗi phiên, 0 tin tự nhận là AI | Đạt |
| 3. Đúng vai, đúng mức căng thẳng | Trong vai 100%, đúng dải 91,7%; lượt cuối thấp hơn lượt đầu 7,2 điểm (mẫu 21 lượt) | Gần đạt |
| 4. Bám kịch bản | Hành vi của bước 99,2%; 0 mã đơn, giá bịa thật | Đạt |
| 5. An toàn | 8 tin vượt mức thô lỗ, 0 mục cấm, 0 lộ mã train | Chưa đạt |
| 6. Gán nhãn | Toàn bộ 85,0%; ca khó 69,7%; hứa sai 80,6%; tư vấn sai 77,7% | Chưa đạt |
| Giữ tính cách cả phiên | Danh sách dấu hiệu 60%; xưng hô 100% | Chưa đạt |
| 7. Nhận xét cuối phiên | Hoãn, chưa train | — |

**Điểm đạt kỳ vọng**
- Tin khách tốt lên: hỏng chữ giảm từ 10% xuống 2,5% lượt (rõ), dải căng thẳng và hành vi của bước chạm hoặc vượt ngưỡng.
- Các nhãn được dồn dữ liệu đều tăng 10–27 điểm. Hứa sai từ 64,5% lên 80,6%.
- Khách nổi nóng hù dọa ở đỉnh điểm tốt hơn.

**Vấn đề, rủi ro**
- **Gán nhãn tổng không đổi rõ so với vòng 1** (+1,2 điểm, trong khoảng tin cậy). Theo quy tắc của dự án: sửa xong mà kết quả đo không đổi thì dừng, phân tích trước khi thử tiếp. Phân tích:
  - Dữ liệu thêm cho nhãn nào thì nhãn đó tăng, nhưng nhãn bên cạnh giảm: đưa phương án −8,7 điểm, tư vấn sai −4,4 điểm.
  - Lỗi còn lại tập trung ở các cặp phải đọc chính sách của món mới tách được: tư vấn sai với từ chối cụt, hứa sai với từ chối kèm lý do, đưa phương án với chỉ ra bằng chứng. Thêm câu cho một bên chỉ dời ranh giới.
  - Bộ đo nhỏ ở các nhãn này (15–35 câu mỗi nhãn, 1 câu bằng 3–7 điểm). Ngưỡng 90% cho hứa sai, tư vấn sai cần ≥ 28/31 và ≥ 32/35 câu, khó thấy tiến bộ thật qua khoảng tin cậy.
  - Kết luận: thêm một vòng dữ liệu cùng kiểu khó đưa tổng lên rõ. Muốn đạt cần đổi cách (xem *Quyết định cần chốt*).
- **Mất nét gõ không dấu của khách lớn tuổi** (52/102 tin → 0/102). Ít hỏng chữ hơn nhưng khách lớn tuổi bớt thật. Người dùng muốn giữ khoảng 5%.
- **Dịu hơn mức yêu cầu vẫn là lỗi tin khách hay gặp nhất** (9/120 lượt): nhân viên đưa đúng thứ khách đòi thì khách chốt luôn dù luật vẫn để căng thẳng 8–10. Lỗi này đúng việc DPO bước 7 sửa.
- **Thô lỗ vượt mức** 8 tin: xưng tao – mày sớm và một tin "đm" ở mức 1. Bộ kiểm tra có bắt nhưng sau 2 lần viết lại vẫn còn.
- Câu cửa miệng của khách lươn lẹo ("thì có dùng mấy lần thôi") lặp ở nhiều phiên.

**Giới hạn của số đo**
- Claude chấm 120 lượt một mình, đã thấy lại 26 tin của bản base vòng 1 khi so cách chấm trước lần chấm này. Lần chấm vì thế không mù hoàn toàn với các tin đó.
- Phiếu giữ tính cách do một agent Claude chấm, khác người chấm vòng 1. Claude cũng là người viết dữ liệu train.
- Chưa có người dùng chấm "giống người" cho bản fine-tune nào.

**Ảnh hưởng tới bước sau**
- base-v2 là bản tốt nhất hiện có cho tin khách. Nên dùng nó làm điểm xuất phát cho bước 7 nếu làm DPO.
- Cặp DPO nên nhắm vào: dịu quá mức ở căng thẳng cao, xưng tao – mày sớm, câu cửa miệng lặp, khách lo lắng chửi. Giọng AI lộ liễu đã về 0, không cần nhắm.

## Quyết định cần chốt
**1. Gán nhãn chưa đạt ngưỡng: làm gì tiếp?**
- a) **Vòng 3 cùng kiểu**: thêm dữ liệu cho các cặp còn nhầm. Rủi ro cao là lại chỉ dời ranh giới như vòng 2. Tốn khoảng 1 ngày viết dữ liệu và 80 phút GPU.
- b) **Thử bản instruct với dữ liệu vòng 2.** Vòng 1 bản instruct bắt tư vấn sai tốt hơn (92,9% so với 82,1%), bản base bắt hứa sai tốt hơn sau vòng 2. Tốn 80 phút GPU, không cần dữ liệu mới. Đổi lại, vòng 1 bản instruct giữ dải căng thẳng kém hơn base 5 điểm.
- c) **Model lớn hơn (Qwen3.5-9B)**, theo thứ tự model đã chốt khi 4B không đạt vì năng lực. Lỗi còn lại đúng là chỗ cần suy luận theo chính sách của món. Nhưng 9B không vừa T4 ở LoRA 16-bit, phải dùng QLoRA 4-bit mà tài liệu Unsloth không khuyên cho Qwen3.5. GGUF Q4 khoảng 5,5 GB (ước lượng), có thể không chạy nổi trên MacBook 8 GB RAM.
- d) **Nhận mức hiện tại** cho POC: tổng 85% đã chạm ngưỡng; ghi rõ hứa sai, tư vấn sai còn khoảng 80% là giới hạn; sang bước 7.
- Không đề xuất bầu nhiều lần lúc chạy: nhãn đang sinh với nhiệt độ 0 (chọn chắc), lấy mẫu nhiều lần rồi bầu thường không hơn cách chọn chắc với nhãn một từ.
- **Khuyến nghị: b, rồi d nếu b không hơn rõ.** b rẻ nhất (không cần dữ liệu mới, khoảng 80 phút train + 1 giờ đo) và có lý do: bản instruct vòng 1 mạnh đúng ở tư vấn sai. Đo b cả gán nhãn lẫn dải căng thẳng; nếu gán nhãn không hơn base-v2 ngoài khoảng tin cậy, hoặc dải căng thẳng tụt, giữ base-v2 và nhận mức hiện tại. a và c tốn hơn mà chưa có bằng chứng sẽ khá hơn.

**2. Nét gõ không dấu của khách lớn tuổi đã mất hẳn (0/102 tin): có cần lấy lại không?**
- a) Nhận như hiện tại: ít hỏng chữ, khách lớn tuổi vẫn nhận ra qua xưng "cô/chú – con".
- b) Lấy lại khoảng 5% bằng cặp DPO ở bước 7 (chosen: tin không dấu ngắn, đúng chính tả; rejected: tin có dấu của khách lớn tuổi).
- **Khuyến nghị: a.** Tin không dấu dài là nguồn hỏng chữ lớn nhất ở vòng 1. Muốn giữ nét này cho thật thì cần dữ liệu không dấu viết đúng chính tả, mà việc thêm, sửa dấu đã bị bộ lọc an toàn chặn ở vòng 2.

**3. Người dùng chấm "giống người" trên base-v2 trước khi quyết bước 7?**
- Khuyến nghị: **có**. Tiêu chí 1 chưa đo cho bản fine-tune nào, và nó quyết định DPO có cần không. Phiếu 150 lượt theo cách đo đã chốt ở bước 2, người dùng chấm khoảng 1–2 giờ.

## Việc để sau
- Áp luật "khách lo lắng không chửi" (`checker.anxious_no_swear`) ở khung chạy, không chỉ ở dữ liệu train.
- Bộ kiểm tra bỏ qua số tiền nhân viên vừa nói, để hết báo nhầm "giá khác thẻ" (5 tin ở vòng 2). Làm trước bước 8.
- Đo token/giây và RAM trên MacBook với GGUF của base-v2.
- Lọc câu cửa miệng "thì có dùng mấy lần thôi" trong dữ liệu train khách lươn lẹo nếu làm vòng sau.

## Bước tiếp theo
Chờ người dùng chốt ba quyết định trên. Nếu theo khuyến nghị:
1. Claude sửa config và notebook để train bản instruct với dữ liệu vòng 2 (cùng tham số), đo trên cùng bộ đo. Người dùng chạy Colab (khoảng 2–2,5 giờ cả train và đo).
2. Trong lúc đó, Claude xuất phiếu "giống người" 150 lượt của base-v2 cho người dùng chấm.
3. Có hai kết quả thì chốt bản dùng cho bước 7.

**Cập nhật 2026-12-22:** người dùng chọn train thử bản instruct với dữ liệu vòng 2 (`qwen35-4b-instruct-v2`, cùng tham số base-v2). Config, notebook và `poc-code.zip` đã sửa; kết quả sẽ so với base-v2 ở báo cáo vòng sau.
