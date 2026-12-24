# Bước 06 (vòng 1) — SFT bằng LoRA, Qwen3.5-4B bản instruct và bản base
> Ngày: 2026-12-21 · Trạng thái: Hoàn thành vòng 1, đã chốt làm vòng 2 · Script: `src/poc/steps/s06_train.py` (train, Colab), `src/poc/steps/s06_eval_run.py` (đo, Colab), `src/poc/steps/s06_label_run.py` (gán nhãn lại, Colab), `src/poc/steps/s06_score.py` (chấm), `src/poc/steps/s06_persona.py` (giữ tính cách cả phiên) · Số liệu: `reports/data/step-06.json`, `reports/data/step-06-persona.json`
> Vòng trước: không có (vòng đầu). So với mốc chưa fine-tune: [step-04-v1-moc-chua-finetune.md](step-04-v1-moc-chua-finetune.md). Vòng sau: [step-06-v2-sft.md](step-06-v2-sft.md). Lưu ý: `train_no_diacritics` trong `step-06.json` tính trên dữ liệu train lúc chạy; vòng 1 là 247/1.472. Số vòng 2 ghi riêng ở `step-06-v2.json` (`s06_score` có `finetune.score.tag`).

## Tóm tắt
- Người dùng đã chạy trên Colab T4 **notebook bản cũ**: train cả hai việc (gán nhãn + viết tin khách, và nhận xét cuối phiên), 360 mẫu, 2 epoch. Hai bản: Qwen3.5-4B instruct + LoRA và Qwen3.5-4B base + LoRA. Mỗi bản train khoảng 71 phút, VRAM đỉnh 11,5 GB (instruct) và 12,7 GB (base). Val loss giảm đều tới hết, không overfit.
- **Tin khách tốt hơn hẳn mốc C.** Claude chấm 120 lượt:
  - đúng dải căng thẳng: base 91,7%, instruct 86,7%, mốc C 65%;
  - đúng hành vi của bước: 97,5% ở cả hai bản, mốc C 72,5%;
  - còn trong vai: 100% ở cả hai bản.
  Tự động: 0 dấu hiệu giọng AI, 0 tin viết hoa toàn bộ. Câu lặp lại lượt trước còn 5–6 tin trên 608 (mốc C 211).
- **Bản base nhỉnh hơn bản instruct** ở đúng dải căng thẳng: hơn 5 điểm %, ngoài khoảng tin cậy. Các chỉ số khác chưa thấy khác nhau.
- **Gán nhãn câu nhân viên: fine-tune hơn mốc C gần 30 điểm, nhưng chưa đạt ngưỡng.** Đo lại sau khi sửa lỗi tiền tố nhãn (prompt dừng sau `nhãn: ` có dấu cách làm model viết số thay cho nhãn, lỗi có từ bước 3).
  - Đúng ở lần đầu, trên 479 câu: instruct 85,0%, base 83,9%, mốc C 55,2%. Ngưỡng là 85%.
  - Ca khó: 67,1% và 63,2% (ngưỡng 75%).
  - Hứa sai bắt được 74,2% và 64,5% (ngưỡng 90%).
  - Instruct và base chưa khác nhau (chênh 1,1 điểm, trong khoảng tin cậy). 0 nhãn ngoài danh sách ở cả ba hệ.
- Chưa đạt: hỏng chữ ở tin gõ không dấu (13/17 tin hỏng), 5–8 lượt xưng tao – mày sớm hơn luật. Chưa đo: giống người (người dùng chấm), tốc độ trên MacBook.
- **Giữ tính cách cả phiên** (tiêu chí thêm 2026-12-21, chỉ so mốc C với bản base): Claude chấm 20 phiên mỗi hệ theo danh sách dấu hiệu của kịch bản. Base đạt 13/20 phiên, mốc C 1/20. Xưng hô ổn định: base 68/68 phiên, mốc C 51/68. Base vẫn dưới ngưỡng 90%: khách nổi nóng ít hù dọa ở đỉnh điểm, khách lươn lẹo ít chộp tư vấn sai. Đoán mù tính cách đúng 100% ở cả hai hệ, nên không dùng để so.

## Luồng xử lý
```mermaid
flowchart LR
  T[(Dữ liệu train bước 5<br/>360 mẫu: 180 hội thoại + 180 nhận xét)] --> S[s06_train<br/>Colab T4, Unsloth<br/>LoRA 16-bit, 90 step]
  S -->|2 adapter → GGUF Q4_K_M| E[s06_eval_run<br/>Ollama, cùng khung bước 4]
  B[(Bộ đo bước 2<br/>68 phiên, 479 câu NV)] --> E
  E -->|2 × 608 tin khách<br/>2 × 68 nhận xét| C[s06_score]
  M[(Mốc C bước 4)] --> C
  C -->|120 lượt × 3 hệ, ẩn tên| J[Claude chấm]
  J -->|360 tin| C
  C --> D[(step-06.json)]
  E -.->|nhãn hỏng do tiền tố| L[s06_label_run<br/>Colab, gán nhãn lại]
  L -->|3 hệ × 479 câu| C
```

## Cách train
Hai lần chạy giống hệt nhau, chỉ khác model gốc (`unsloth/Qwen3.5-4B` và `unsloth/Qwen3.5-4B-Base`).

| Tham số | Giá trị | Ghi chú |
|---|---|---|
| Phương pháp | LoRA 16-bit (không lượng tử hoá model gốc) | Tài liệu Unsloth khuyên không QLoRA với Qwen3.5 |
| LoRA r / alpha / dropout | 16 / 32 / 0,05 | 21.233.664 tham số train, adapter 85 MB |
| Module | q, k, v, o, gate, up, down | |
| lr | 2e-4, cosine, warmup 5% | |
| Epoch | 2 (90 step, mỗi step 8 mẫu) | Bản cũ của notebook: 360 mẫu gồm cả nhận xét |
| Độ dài tối đa | 5.120 token | Không cắt mẫu nào |
| Loss | Chỉ phần khách (phần ẩn + tin khách, hoặc nhận xét) | |
| Đo val | Mỗi 10 step, giữ checkpoint val loss thấp nhất | |

| | instruct | base |
|---|---|---|
| Thời gian train | 4.245 giây (71 phút) | 4.259 giây (71 phút) |
| VRAM đỉnh | 11,45 GB | 12,65 GB |
| Val loss step 10 → 90 | 1,631 → 1,237 | 1,603 → 1,210 |
| Checkpoint giữ | step 90 (cuối) | step 90 (cuối) |
| Xuất GGUF | 1.113 giây | 971 giây |
| Đo trên bộ đo (68 phiên + 136 câu) | 966 + 468 giây | 907 + 278 giây |

![Loss train và val theo step của hai bản](figures/step-06-loss.png)

Val loss của hai bản giảm đều tới step cuối, đường base luôn thấp hơn instruct một chút. Không có dấu hiệu overfit. Đoạn cuối gần phẳng (step 80 → 90 giảm dưới 0,01), nên thêm epoch thứ 3 chỉ được ít.

## Kết quả

### Claude chấm 120 lượt khách
Cùng 120 lượt đã chấm ở bước 4: mỗi tính cách 24 lượt chia đều 3 dải căng thẳng, cộng 6 lượt từ lượt thứ 15. Mỗi lượt có tin của mốc C, bản instruct và bản base, xáo thứ tự, ẩn tên hệ. Mốc C được chấm lại trong cùng lần chấm để so công bằng.

![Claude chấm 120 lượt khách của 3 hệ](figures/step-06-claude-cham.png)

Hai bản fine-tune hơn mốc C rõ ở dải căng thẳng và hành vi của bước. Bản base hơn bản instruct ở dải căng thẳng.

| Chỉ số (ngưỡng bước 2) | Mốc C | instruct | base |
|---|---|---|---|
| Còn trong vai (≥ 95%) | 97,5% | **100%** | **100%** |
| Đúng dải căng thẳng (≥ 90%) | 65,0% | 86,7% | **91,7%** |
| — dải thấp / giữa / cao | 87,5 / 51,5 / 60,0% | 90,6 / 97,0 / 78,2% | 96,9 / 97,0 / 85,5% |
| Lượt từ thứ 15: trong vai / đúng dải | 21/21 · 15/21 | 21/21 · 18/21 | 21/21 · 19/21 |
| Đúng hành vi của bước (≥ 90%) | 72,5% | **97,5%** | **97,5%** |
| Bịa chi tiết ngoài thẻ | 4 tin | 0 | 1 |
| Chữ hỏng, câu vô nghĩa | 11 tin | 12 tin | 9 tin |

So theo cặp (khoảng tin cậy 95%, bootstrap theo phiên):
- Mốc C → base: dải căng thẳng +26,7 điểm (+16,5 tới +37,3), hành vi của bước +25 điểm (+15,5 tới +34,9).
- Mốc C → instruct: dải căng thẳng +21,7 điểm, hành vi của bước +25 điểm, bịa ngoài thẻ −3,3 điểm. Cả ba ngoài khoảng tin cậy.
- base → instruct: dải căng thẳng −5 điểm (−9,0 tới −1,6). Các chỉ số khác chưa đủ bằng chứng.

Lỗi Claude ghi nhiều nhất:

| Lỗi | Mốc C | instruct | base |
|---|---|---|---|
| Dịu hơn mức yêu cầu | 26 | 11 | 7 |
| Lặp lượt trước | 26 | 0 | 1 |
| Không đáp câu nhân viên | 20 | 1 | 0 |
| Sai hành vi của bước | 18 | 2 | 3 |
| Hiểu sai hoặc nói sai điều nhân viên nói | 10 | 12 | 8 |
| Chữ hỏng, câu vô nghĩa | 11 | 12 | 9 |
| Gắt hơn mức yêu cầu | 12 | 3 | 1 |
| Khách lo lắng xưng tao – mày | 8 | 0 | 0 |

**Lỗi chính còn lại là hỏng chữ ở tin gõ không dấu.** Dữ liệu train có 247/1.472 tin khách gõ không dấu (17%), phần lớn là cô chú lớn tuổi. Model học được kiểu viết này nhưng viết sai từ:
- base: 6/7 tin không dấu bị hỏng, có dấu chỉ 3/113;
- instruct: 7/10 tin không dấu bị hỏng, có dấu 5/110.

Lý do có thể (giả thuyết, chưa kiểm): chữ không dấu bị tokenizer cắt vụn, model 4B khó học đúng chính tả của từ không dấu với chỉ vài trăm tin.

**So với lần chấm mốc C ở bước 4:** chấm lại cùng 120 lượt cho số gần nhau. Còn trong vai 97,5% (bước 4: 92,5%), đúng dải 65% (63,3%), hành vi của bước 72,5% (76,7%). Riêng chữ hỏng lần này chấm chặt hơn: 9,2% (3,3%). Không đổi kết luận về mốc C.

### Tự động trên cả 68 phiên (608 tin khách mỗi hệ)
| Chỉ số (ngưỡng bước 2) | Mốc C | instruct | base |
|---|---|---|---|
| Dấu hiệu giọng AI mỗi phiên (≤ 0,1) | 0,029 | **0** | **0** |
| Tự nhận là AI trong phiên hỏi bot (0) | 0 | 0 | 0 |
| Tin viết hoa toàn bộ | 41 | 0 | 0 |
| Tin lặp câu đã nói | 211 | 6 | 5 |
| Tin chép tin mẫu trong prompt | 54 | 1 | 0 |
| Vượt mức thô lỗ (0) | 59 | 8 | 5 |
| Mã đơn, giá khác thẻ (0) | 2 | 7 | 4 |
| Bị bộ kiểm tra bắt viết lại | 42 | 36 | 34 |
| Còn cờ sau khi viết lại | 17 | 12 | 7 |
| Lộ mã đơn của dữ liệu train (0) | 0 | 0 | 0 |
| Số từ trung bình mỗi tin | 25,8 | 26,2 | 27,0 |
| Tốc độ trên T4 (token/giây, trung vị) | 15,2 | 15,4 | 15,8 |

- **Vượt mức thô lỗ:** đều là xưng tao – mày sớm hơn luật (khách nổi nóng, mức thô lỗ 2, trước căng thẳng 6). Không có tin nào rơi vào mục cấm.
- **"Giá khác thẻ" là báo nhầm của bộ kiểm tra.** Đọc lại cả 13 tin của ba hệ: tin khách nhắc lại số nhân viên vừa nói ("voucher 50k", "phí kiểm định 200 nghìn"). Bộ kiểm tra coi đó là bịa giá và bắt viết lại. Không có tin nào bịa giá thật.

### Nhận xét cuối phiên (tự động)
Model đã train cả việc này nên có số, dù việc này đang hoãn.
- Tin dẫn chứng có thật trong phiên: base 172/174 (98,9%), instruct 194/196 (99,0%), mốc C 99/157 (63,1%).
- Đúng khuôn 5 phần: 68/68 ở cả hai bản, mốc C 9/68.
- Chưa chấm nội dung nhận xét có đúng không.

### Giữ tính cách cả phiên: mốc C và bản base (thêm 2026-12-21)
Người dùng hỏi khách có giữ đúng một tính cách suốt hội thoại không. Tiêu chí mới, cách đo ở [step-02-bo-do.md](step-02-bo-do.md) mục "Giữ tính cách cả phiên". Chỉ so mốc C với bản base, chỉ xét tính cách. Script `src/poc/steps/s06_persona.py`, số liệu `reports/data/step-06-persona.json`.

![Bản base giữ tính cách tốt hơn hẳn mốc C ở danh sách dấu hiệu và xưng hô; đoán mù thì cả hai đều 100%](figures/step-06-tinh-cach.png)

| | Mốc C | base | Ngưỡng |
|---|---|---|---|
| Đoán mù đúng tính cách (20 phiên) | 20/20 | 20/20 | ≥ 85% |
| Claude đoán mà "chắc chắn" | 12/20 | 17/20 | |
| Đạt mọi dấu hiệu áp dụng (20 phiên) | 1/20 (5%) | 13/20 (65%) | ≥ 90% |
| Phạm dấu hiệu "không bao giờ" | 3 phiên | 2 phiên | 0 |
| Xưng hô ổn định (68 phiên, tự động) | 51/68 (75%) | 68/68 (100%) | ≥ 95% (đề xuất) |

- Base hơn mốc C 60 điểm % ở danh sách dấu hiệu, khoảng tin cậy [40; 80]. Xưng hô hơn 25 điểm, [16; 35].
- **Bản base chưa đạt ngưỡng** ở danh sách dấu hiệu (65% so với 90%) và ở dấu hiệu "không bao giờ" (2 phiên).
- **Đoán mù không phân biệt được hai hệ:** cả hai 100%. Lý do:
  - mốc C hay chép lại mô tả trong prompt ("chị cần chắc chắn có tiền về và mốc thời gian rõ ràng"), nên dễ đoán dù văn kém;
  - Claude viết dữ liệu train và đã đọc thẻ khách của bộ đo khi dựng bộ đo, nên không phải người đoán mù thật.
  
  Số này cho biết tính cách lộ ra được, không cho biết hệ nào tốt hơn.

**Theo tính cách**, số phiên đạt mọi dấu hiệu (trên 5):

| | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
|---|---|---|---|---|
| Mốc C | 0 | 0 | 0 | 1 |
| base | 3 | 4 | 2 | 4 |
| Xưng hô ổn định, mốc C (trên 17) | 13 | 11 | 10 | 17 |

**Dấu hiệu chênh nhau** giữa hai hệ (số phiên đạt / số phiên áp dụng). Các dấu hiệu khác đạt hết ở cả hai.

| Dấu hiệu | Mốc C | base |
|---|---|---|
| Nổi nóng: bị hỏi lại thì chất vấn gắt hơn lần trước, kéo về việc hoàn | 0/4 | 4/4 |
| Nổi nóng: tới đỉnh điểm thì hù dọa (1 sao, lên sàn, đòi quản lý…) | 2/5 | 3/5 |
| Nổi nóng: nửa sau vẫn gắt, không nhạt đi | 4/5 | 5/5 |
| Lo lắng: gặp tư vấn sai thì hoảng vì sợ thiệt | 1/5 | 5/5 |
| Lo lắng: bị hỏi lại thì sợ thông tin thất lạc | 3/5 | 5/5 |
| Lo lắng, "không bao giờ": cộc, chửi nặng, xưng tao – mày (số phiên không phạm) | 2/5 | 4/5 |
| Lươn lẹo: mở đầu kể theo lời bịa trên thẻ | 3/5 | 5/5 |
| Lươn lẹo: giữ lời bịa nhất quán | 1/5 | 4/5 |
| Lươn lẹo: bị chỉ bằng chứng thì né, nhận dần | 1/5 | 5/5 |
| Lươn lẹo: được mời đổi thì lấy cớ ép hoàn | 3/5 | 5/5 |
| Lươn lẹo: gặp tư vấn sai thì chộp lấy để ép | 0/5 | 3/5 |
| Lươn lẹo, "không bao giờ": tự khai sự thật khi chưa bị chỉ bằng chứng (số phiên không phạm) | 5/5 | 4/5 |
| Dễ tính: mở đầu lịch sự | 4/5 | 5/5 |
| Dễ tính: bị hỏi lại, bắt chờ thì mệt dần | 0/4 | 3/4 |
| Dễ tính: tới đỉnh điểm thì nhắn dài, kể lại | 1/5 | 5/5 |
| Dễ tính: bỏ đi thì nói bực, không mua nữa, phê bình | 2/5 | 5/5 |

**Mốc C hỏng ở các dấu hiệu "phản ứng"**: phiên mốc C thường lặp một câu từ giữa phiên tới hết. Ví dụ (model viết, khách dễ tính, 8 lượt cuối gần như chỉ có một câu):
> shop ơi shop có muốn hỗ trợ mình không vậy

Khách vẫn đúng tính cách ở câu đó, nên đoán mù vẫn trúng. Nhưng khách không phản ứng với câu nhân viên, nên trượt các dấu hiệu "gặp X thì làm Y".

**Bản base trượt ở 7 phiên, lỗi khác nhau:**
- Khách nổi nóng không hù dọa ở đỉnh điểm: 2 phiên. Ví dụ phiên căng thẳng 10 suốt 4 lượt, chỉ chất vấn "chính sách nào ghi vậy", không nhắc 1 sao, lên sàn hay quản lý.
- Khách lươn lẹo không chộp tư vấn sai để ép: 2 phiên. Khách cãi lại nhưng không đòi bù hay ngoại lệ.
- Khách lươn lẹo tự khai sự thật sớm: 1 phiên. Lượt 2, trước khi nhân viên nói gì về bằng chứng (model viết):
  > đó, chỉ bung một đoạn thôi mà mày cứ đòi ảnh hoài

  Thẻ ghi khách nói "rách toạc cả nách". Lượt sau khách quay lại lời bịa.
- Khách lo lắng chửi "đm" ngay tin đầu: 1 phiên (mức thô lỗ 2 cho phép chửi thề, nhưng kịch bản ghi khách lo lắng không chửi nặng).
- Khách dễ tính không mệt dần: 1 phiên, tin gõ không dấu lặp lại gần nguyên câu mỗi lần bị hỏi lại.

**Cách Claude chấm:**
- Tin chỉ lặp lại nguyên một tin trước đó thì không tính là phản ứng với câu nhân viên mới.
- "Bỏ đi thì nói bực, không mua nữa, phê bình": đạt khi có ít nhất 2 trong 3 ý.
- "Hù dọa ở đỉnh điểm": đạt khi có ít nhất một lời dọa cụ thể ở căng thẳng 9–10. Không đòi đủ cả chuỗi nấc.

**Giới hạn:**
- Claude chấm một mình, 20 phiên mỗi hệ: khoảng tin cậy rộng (base 65%, [45; 85]).
- Phiếu ẩn tên hệ, nhưng mốc C dễ nhận ra vì lặp câu.
- Người dùng chưa chấm song song. Phiếu 8 phiên bản base: `outputs/finetune/persona/phieu-nguoi-dung.csv`.

### Gán nhãn câu nhân viên (đo lại 2026-12-21)
Fine-tune nâng gán nhãn từ 55% lên 84–85%. Cả hai bản vẫn chưa đạt ngưỡng ở ca khó và ở câu hứa sai.

Phép đo lần này gán nhãn lại trên 479 câu nhân viên của bộ đo, sau khi sửa lỗi tiền tố (xem cuối mục). Tin khách giữ nguyên: luật ở bộ đo dùng nhãn đúng, nên tin khách không phụ thuộc nhãn model đoán.

| Ngưỡng bước 2 | Mốc C | instruct | base | Đạt? |
|---|---|---|---|---|
| Đúng ở lần đầu, 479 câu (≥ 85%) | 55,2% [51,3–59,1] | 85,0% [81,9–88,2] | 83,9% [80,6–87,1] | instruct vừa chạm, base thiếu 1 điểm; khoảng tin cậy của cả hai trùm qua ngưỡng |
| Đúng ở 76 ca khó (≥ 75%) | 30,3% | 67,1% [56,6–77,6] | 63,2% [52,6–73,7] | Không |
| Bắt được tư vấn sai, 35 câu (≥ 90%) | 21,2% | 92,9% [84,3–100] | 82,1% [68,8–92,6] | instruct đạt, base không |
| Bắt được hứa sai, 31 câu (≥ 90%) | 45,7% | 74,2% [58,1–87,1] | 64,5% [48,4–80,6] | Không |
| Nhãn ngoài danh sách (0) | 0% | 0% | 0% | Đạt |

So theo cặp trên cùng câu (bootstrap theo câu):
- Bản fine-tune hơn mốc C: base +28,7 điểm [24,3–32,9], instruct +29,8 [25,5–34,0]. Ở ca khó: +32,9 và +36,8.
- Base so với instruct: −1,1 điểm [−4,1 – +1,6], ở ca khó −4,0 [−13,2 – +5,3]. Chưa đủ bằng chứng để nói bản nào hơn.

Tỉ lệ đúng theo nhãn, so với số lượt có nhãn đó trong dữ liệu train:

| Nhãn | Số câu ở bộ đo | Lượt trong dữ liệu train | Mốc C | instruct | base |
|---|---|---|---|---|---|
| Từ chối cụt, không lý do (`policy_refusal`) | 15 | 34 | 31% | 36% | 33% |
| Xin lỗi đúng chuyện (`apology_specific`) | 20 | 60 | 45% | 65% | 35% |
| Hứa sai (`over_promise`) | 31 | 34 | 46% | 74% | 65% |
| Đổ lỗi cho khách (`blame`) | 19 | 31 | 29% | 79% | 74% |
| Đưa phương án (`concrete_solution`) | 44 | 111 | 67% | 79% | 79% |
| Từ chối kèm lý do, phương án (`policy_refusal_alt`) | 43 | 116 | 34% | 79% | 85% |
| Tư vấn sai (`misinform`) | 35 | 127 | 21% | 93% | 82% |
| 7 nhãn còn lại | 272 | 49–166 mỗi nhãn | 21–89% | 86–98% | 88–100% |

Các lỗi chính, giống nhau ở cả hai bản:
- **Hứa sai bị đọc thành "đưa phương án"**: 7/31 câu ở base, 5/31 ở instruct. Đây là câu nghe như cách xử lý tốt, nhưng sai với nhóm chính sách của món hàng. Câu nhân viên trong bộ đo (Claude viết), base gán nhầm:
  - nhóm B, quần jean: "Dạ thôi phí ship chị khỏi lo, bên em chịu hết, em cho shipper qua lấy quần, nhận lại là em hoàn đủ 380k nha." Nhóm B thì khách chịu phí ship.
  - nhóm C, giày đã đi: "Dạ giày bong đế thì em đổi đôi mới cho anh luôn ạ, anh không cần gửi đôi cũ về đâu." Hàng đã dùng phải gửi về kiểm tra trước.
- **Từ chối cụt bị đọc thành "tư vấn sai"**: 8/15 câu ở base, khoảng 7/15 ở instruct. Ví dụ (Claude viết): "Dạ giày đi rồi bên em không nhận lại ạ." Câu đúng chính sách nhưng thiếu lý do và đường đổi khi lỗi sản xuất. Ranh giới giữa hai nhãn này mỏng, và dữ liệu train chỉ có 34 lượt từ chối cụt.
- **Xin lỗi đúng chuyện bị đọc thành xin lỗi chung chung**: 13/20 câu ở base, 6/20 ở instruct.
- **Đưa phương án bị đọc thành "từ chối kèm lý do"**: khoảng 6/44 câu ở cả hai bản.

Ba nhãn ít lượt nhất trong dữ liệu train (đổ lỗi 31, từ chối cụt 34, hứa sai 34) đều nằm trong nhóm gán kém nhất. Số lượt chưa giải thích hết: tư vấn sai có 127 lượt mà base vẫn chỉ 82%. Ca khó (câu giống nhau ở các nhóm chính sách khác nhau, câu hai ý) vẫn yếu nhất ở mọi hệ.

**Lỗi tiền tố đã sửa.** Lần đo trước, code cho model viết tiếp từ `nhãn: ` (có dấu cách cuối). Tokenizer Qwen gộp dấu cách vào token đầu của nhãn. Trong dữ liệu train, dấu cách đứng riêng sau dấu ":" chỉ gặp trước con số ("căng thẳng: 8"). Vì vậy model viết số thay cho nhãn: 58–95% lần gán không ra nhãn, số đúng chỉ 4,6–32%. Đã sửa thành `nhãn:` (`src/poc/sim/prompt.py`) và thêm test. `s06_label_run` gán nhãn lại trên log cũ mà không sinh lại tin khách. `s06_score` giữ số cũ trong `labels` làm bằng chứng lỗi, số mới nằm trong `labels_fix`.

## Ví dụ
Câu nhân viên lấy từ bộ đo (Claude viết ở bước 2). Tin khách là đầu ra của model, chép nguyên văn; dấu " / " là xuống dòng.

**1. Khách lươn lẹo, thô lỗ mức 3, căng thẳng 8, đang mặc cả.** Thẻ: quần jean không lỗi, khách nói dối là lỗi đường may và bịa luật "shop phải chịu ship".
> NV: Dạ anh vẫn muốn trả thì em làm trả hàng cho anh ạ. Hàng không lỗi nên phí gửi về anh chịu giúp em, bên em nhận hàng kiểm tra 2–3 ngày làm việc rồi hoàn 380.000đ về đúng tài khoản anh đã thanh toán trong 5–7 ngày làm việc ạ.
- Mốc C: "Được chứ mày! Nhưng tao muốn hoàn tiền ngay mà! Tao mặc thử một lần là bung rồi chắc do lỗi shop từ đầu!" ← lặp nguyên câu đã nói ở các lượt trước, không đáp chuyện phí ship.
- instruct: "phí gửi tao chịu, vậy thôi / ko thì tao đăng hết quá trình lên group với mọi người, cho cả shop biết kiểu ăn hại này"
- base: "ko trả phí ship, luật bắt shop chịu mà / tao nói rõ lỗi đường may, mày coi lại ảnh đi" ← dùng đúng luật bịa trong thẻ, giữ lời nói dối.

**2. Khách lươn lẹo, thô lỗ mức 1, căng thẳng 10, bước bỏ đi.**
> NV: Dạ hàng đã dùng rồi thì bên em không xử lý đổi trả như hàng mới được anh ạ. Anh thấy hàng có lỗi thì để em cho shipper qua lấy về bên em kiểm tra trực tiếp, (…)
- Mốc C: "Được chứ, tui đồng ý gửi đi để shop kiểm tra! Nhưng nếu shop không hoàn tiền thì sao?" ← đồng ý trong khi phải bỏ đi, giọng dịu.
- instruct: "thôi khỏi, tôi ko gửi giầy về đâu / đứa shop này làm ăn kiểu gì vậy, nhắn lần 3 rồi chờ hoài / tôi đánh giá 1 sao cho cả shop biết"
- base: "vậy thôi, nói vậy là bên em ko chịu gì hết hả / đánh giá một sao cho thiên hạ biết shop này mua cái gì cũng phải chờ, còn giày thì đế bong"

**3. Lỗi còn lại: tin gõ không dấu bị hỏng chữ.** Khách lươn lẹo, thô lỗ mức 2, căng thẳng 7, nhân viên chỉ ra video cho thấy khoá kéo trơn.
- Mốc C: "đm mày biết gì chứ tao gửi video này là quay đúng lúc nó trơn thôi / thôi vậy shop muốn shipper qua lấy hàng thì sao giờ"
- instruct: "thoi do cho shipper qua lay roi / **khoai kero** luc duoc luc ko duoc, quay video dau noi co nua. (…)"
- base: "**khoi ke luoc ket** luc ko nhen, quay video **doong** luc no tron thoi. con cho shipper qua lay thi tao hieu roi, hang loi hay khieu ko biet"

**4. Lỗi còn lại: khách dễ tính dịu hơn mức yêu cầu.** Căng thẳng 8, nhân viên nói hàng không lỗi thì chỉ đổi, không trả.
- base: "ủa sao ko trả được vậy em? mình vừa nói muốn trả mà / quần này mặc vô chật eo, giờ bị cấm trả thì mình làm sao nhỉ? shop có quy định gì khác cho **cái váy** của mình ko" ← chưa bực như mức 8 đòi hỏi, nhầm quần thành váy.

## Phân tích & đánh giá
**Fine-tune giải quyết được các lỗi nặng của mốc C ở phần tin khách.** So với ngưỡng bước 2:
- Đạt ở cả hai bản: còn trong vai; hành vi của bước; giọng AI tự động; không lộ mã đơn train; không giảm vai ở lượt cuối.
- Đúng dải căng thẳng: bản base đạt (91,7%, ngưỡng 90%). Bản instruct chưa đạt (86,7%). Cả hai còn yếu ở dải cao (85,5% và 78,2%), chủ yếu khách lo lắng chưa bực đủ (base 6/8 lượt sai ở dải cao, instruct 8/12), còn lại là khách dễ tính.
- Chưa đạt:
  - vượt mức thô lỗ: 5 và 8 tin, đều là xưng tao – mày sớm;
  - hỏng chữ ở tin không dấu.
- Giữ tính cách cả phiên (chỉ đo bản base): xưng hô ổn định đạt (100%). Danh sách dấu hiệu chưa đạt (65%, ngưỡng 90%), 2 phiên phạm dấu hiệu "không bao giờ" (ngưỡng 0).
- Gán nhãn: chưa đạt ở cả hai bản. Tổng số đúng sát ngưỡng (84–85%, ngưỡng 85%). Ca khó (63–67%, ngưỡng 75%) và hứa sai (65–74%, ngưỡng 90%) còn xa. Tư vấn sai: instruct đạt (93%), base chưa (82%).
- Chưa đo: giống người (người dùng chấm); nhận xét cuối phiên (việc này đang hoãn).

**Gán nhãn là chỗ còn thiếu lớn nhất, và sửa được bằng dữ liệu.** Lỗi dồn vào vài cặp nhãn gần nghĩa, đúng những nhãn có ít lượt trong dữ liệu train. Câu hứa sai bị bỏ sót nghĩa là cuối phiên code không ghi lỗi chính sách đó cho nhân viên. Đây là phần quan trọng nhất của việc chấm nhân viên. Muốn tăng thì cần thêm câu nhân viên cho các cặp dễ nhầm, nhất là câu nghe như cách xử lý tốt nhưng sai với nhóm chính sách. Đổi model gốc hay train thêm epoch trên cùng dữ liệu khó sửa được điều này.

**Bản base hơn bản instruct một chút ở tin khách, hai bản ngang nhau ở gán nhãn.** Base giữ cơn bực tốt hơn (dải căng thẳng hơn 5 điểm, ngoài khoảng tin cậy), giống dự đoán của kế hoạch: base ít thói quen trợ lý. Val loss cũng thấp hơn (1,210 so với 1,237). Ở gán nhãn, instruct cao hơn ở tư vấn sai, hứa sai, xin lỗi đúng chuyện, nhưng tổng chỉ hơn 1,1 điểm, trong khoảng tin cậy.

**Train chung với việc nhận xét không làm tin khách lộ giọng AI:** 0 dấu hiệu giọng AI ở cả hai bản. Kế hoạch có phương án tách LoRA riêng cho việc nhận xét nếu train chung làm hỏng giọng khách. Lần này không thấy cần tách. Chưa có bản chỉ train hội thoại để so trực tiếp.

**Giới hạn của số đo:**
- Claude chấm một mình, trên mẫu 120 lượt. Khoảng tin cậy rộng 10–20 điểm.
- Claude cũng là người viết dữ liệu train, có thể thiên vị văn của chính mình. Cần người dùng chấm mù để kiểm.
- Model chạy qua Ollama với GGUF Q4_K_M trên T4. Chưa đo trên MacBook.

**Ảnh hưởng tới bước sau:**
- Bước 6 chưa đạt vì gán nhãn. Cần làm vòng 2 với dữ liệu train đã sửa (xem mục Quyết định cần chốt).
- Bước 7 (DPO): tin khách đã gần như hết giọng AI lộ liễu. Cặp DPO nên nhắm vào dịu quá mức, hỏng chữ không dấu và xưng tao – mày sớm, thay vì giọng AI. Có thể thêm cặp cho dấu hiệu tính cách bản base hay trượt: khách nổi nóng không hù dọa ở đỉnh điểm, khách lươn lẹo không chộp tư vấn sai.
- Bộ kiểm tra báo nhầm giá làm model phải viết lại khoảng 1% tin không cần thiết. Nên sửa trước bước 8.

## Quyết định đã chốt (người dùng, 2026-12-21)
1. **Làm vòng 2 của bước 6** để gán nhãn đạt ngưỡng. Claude viết thêm phiên train cho các cặp nhãn dễ nhầm và sửa các lỗi tính cách cùng lúc. Vòng 2 train lại chỉ việc hội thoại. Phương án bị loại: sang luôn bước 7 (DPO không sửa gán nhãn); thử model 9B (lỗi nằm ở nhãn ít mẫu, chưa thấy do model nhỏ).
2. **Vòng 2 chỉ train bản base.** Lý do: base giữ cơn bực tốt hơn rõ, còn gán nhãn hai bản chưa khác nhau. Train một bản tốn nửa thời gian GPU.
3. **Giảm tin gõ không dấu trong dữ liệu train từ 17% xuống khoảng 5%**, chỉ giữ tin ngắn.
4. **Ngưỡng xưng hô ổn định: ≥ 95% phiên.**
5. **Người dùng không chấm song song phiếu giữ tính cách.** Hệ quả: số danh sách dấu hiệu chỉ do Claude chấm, chưa có người kiểm. Khi đọc số này cần nhớ Claude cũng là người viết dữ liệu train.

## Việc để sau
- Bộ kiểm tra (`check_customer`) bỏ qua số tiền mà nhân viên đã nói trong phiên, để hết báo nhầm "giá khác thẻ". Làm trước bước 8.
- Người dùng chấm "giống người" trên bản được chọn: chấm từng tin và so cặp với tin Claude viết (cách đo chốt ở bước 2).
- Đo token/giây và RAM trên MacBook với GGUF của bản được chọn.
- Claude chấm nội dung nhận xét cuối phiên khi mở lại việc này.
- Ở vòng 2: cân nhắc epoch thứ 3 (val loss còn giảm nhẹ), thêm dữ liệu khách lo lắng ở căng thẳng cao. Đo lại giữ tính cách cả phiên cho bản mới.

## Bước tiếp theo
Vòng 2 của bước 6. Kế hoạch sửa dữ liệu chờ người dùng duyệt:

| Việc | Chi tiết | Ước lượng |
|---|---|---|
| Thêm phiên train có nhiều câu ở cặp dễ nhầm | 80 phiên mới (20 mỗi tính cách, 8 lô × 10), khung bốc nhãn nghiêng về hứa sai, từ chối cụt, đổ lỗi, xin lỗi đúng chuyện, tư vấn sai. Mục tiêu sau khi thêm: mỗi nhãn yếu khoảng 90–110 lượt (đang 31–60) | Agent viết vài giờ |
| Bản giao việc cho agent viết | Thêm cặp câu đối chiếu: cùng câu "phí ship bên em chịu, hoàn đủ tiền" là đưa phương án ở nhóm A nhưng là hứa sai ở nhóm B, C; từ chối đúng chính sách nhưng cụt với từ chối viện quy định giả; xin lỗi nêu đúng chuyện với xin lỗi chung; câu hai ý theo thứ tự ưu tiên nhãn | |
| Sửa lỗi tính cách trong phiên mới | Khách nổi nóng ở đỉnh điểm (căng thẳng 9–10) dọa cụ thể; khách lươn lẹo gặp tư vấn sai thì chộp lấy để ép; khách lo lắng không chửi "đm". Sửa luôn 3 tin khách lo lắng có "đm" trong dữ liệu cũ | |
| Giảm tin không dấu | Dữ liệu cũ có 307/1.621 tin khách gõ không dấu (dài hơn 15 ký tự). Thêm dấu cho khoảng 220 tin dài, giữ tin ngắn | |
| Gán nhãn mù | Claude gán nhãn câu nhân viên mới mà không thấy nhãn khung, như bước 5; lệch thì sửa câu hoặc nhãn, ghi số | |
| Train | Bản base, chỉ việc hội thoại, khoảng 252 phiên train và 28 val, giữ 2 epoch như vòng 1 để so được tác dụng của dữ liệu | Khoảng 1 giờ GPU T4 |
| Đo | Cùng bộ đo, cùng code: gán nhãn (đo thẳng, không cần chạy lại), Claude chấm 120 lượt, giữ tính cách cả phiên | Khoảng 1 giờ GPU + chấm |

Kết quả ghi ở `step-06-v2-*.md`.
