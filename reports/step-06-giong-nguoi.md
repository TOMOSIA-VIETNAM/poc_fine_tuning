# Bước 06 — Người dùng chấm "giống người" trên base-v2
> Ngày: 2026-12-23 · Trạng thái: Cần chốt quyết định (xem mục *Cập nhật* cuối file) · Script: `src/poc/steps/s06_human_sheet.py` (phiếu), `src/poc/steps/s06_human_score.py` (tính), `src/poc/steps/s06_v4_skeleton.py` (khung vòng 4) · Số liệu: `reports/data/step-06-giong-nguoi.json`
> Thuộc vòng 3: [step-06-v3-instruct.md](step-06-v3-instruct.md), nơi đã chốt dùng base-v2 cho bước 7.

## Tóm tắt
- Người dùng chấm phiếu "giống người" (tiêu chí 1 của bước 2) trên base-v2, bản fine-tune tốt nhất hiện có. Đây là lần đầu người chấm tin của bản fine-tune.
- **Không đạt, xa ngưỡng.**
  - So cặp với tin Claude viết cho cùng ngữ cảnh: tin model được chọn 10/99 cặp (10,1%, khoảng tin cậy [5,1; 15,4]). Ngưỡng là ≥ 40%.
  - Chấm từng tin: 47/54 tin "chắc AI" (87%, [78; 95]). Ngưỡng là ≤ 5%.
- Người dùng nhận xét: câu vô nghĩa, không bám câu nhân viên vừa nói, hụt chữ, sai chữ, sai ngữ cảnh.
- Lỗi nằm cả ở dữ liệu train, không riêng model. Người dùng cũng chê nhiều tin Claude viết, và 51 cặp ghi "cả hai đều ổn" hoặc "cả hai đều dở". Model học từ dữ liệu Claude viết rồi khuếch đại lỗi lên.
- Người dùng đã viết lại khoảng 60 tin trong ghi chú. Đây là nguồn chính để sửa hướng dẫn văn phong. Bộ đo không được dùng để train, nên các câu này chỉ dùng để rút ra quy tắc, không chép vào dữ liệu train.

## Luồng xử lý
```mermaid
flowchart LR
  L[(Log base-v2<br/>68 phiên)] -->|150 lượt| S[s06_human_sheet]
  T[2 agent Claude<br/>viết tin đối chứng] -->|150 tin, rút về độ dài dữ liệu train| S
  S --> P[Trang chấm<br/>so cặp + từng tin]
  P -->|người dùng chấm một phần| R[s06_human_score]
  R --> D[(step-06-giong-nguoi.json)]
```

## Phiếu chấm
- 150 lượt khách của base-v2: 120 lượt Claude đã chấm ở vòng 2, vòng 3, cộng 30 lượt bốc thêm, chia đều tính cách và dải căng thẳng.
- **Phần 1, so cặp:** tin model với tin do agent Claude viết cho cùng ngữ cảnh, xáo thứ tự. Agent không thấy tin model. Bản đầu agent viết dài hơn tin model (37 so với 28 từ), nên đã cho rút về độ dài của dữ liệu train ở từng dải căng thẳng. Còn chênh số dòng: 54% tin Claude có 3 dòng, tin model 25%.
- **Phần 2, từng tin:** chấm tin model "chắc người / không chắc / chắc AI"; 30 mục hỏi thêm dải căng thẳng.
- Mỗi mục có món hàng, tin khách trước, câu nhân viên vừa gửi. Sau góp ý của người dùng, thêm nút xem cả đoạn chat trước.

## Kết quả
Người dùng đi hết 150 cặp và 58/150 tin của phần 2 rồi dừng lại góp ý.

| Chỉ số (ngưỡng bước 2) | Kết quả | Đạt? |
|---|---|---|
| Tin model được chọn "giống người hơn" (≥ 40%) | 10/99 cặp có chọn = 10,1% [5,1; 15,4] | Không |
| Cặp không chọn, ghi "cả hai đều ổn / tạm / dở" | 51 cặp | |
| Tin model "chắc AI" (≤ 5%) | 47/54 = 87,0% [78,0; 94,8] | Không |
| Tin model "không chắc" / "chắc người" | 5 / 2 | |
| Dải căng thẳng: người dùng khớp luật / khớp Claude chấm | 4/11 · 5/11 | Quá ít để kết luận |

Khoảng tin cậy bootstrap theo phiên. Hai chỉ số chính đều nằm xa ngưỡng, kể cả ở đầu tốt của khoảng tin cậy. Chấm thêm cũng khó đổi kết luận.

### Người dùng chê gì
159 ghi chú. Claude đếm theo từ khoá, chỉ là ước lượng; một ghi chú có thể thuộc nhiều nhóm.

| Nhóm | Số ghi chú |
|---|---|
| Câu khó hiểu, vô nghĩa, thiếu chữ, gượng | 38 |
| Xưng hô sai | 23 |
| Giống AI (nói thẳng) | 17 |
| Không bám câu nhân viên, sai ngữ cảnh, tự khai bất lợi | 14 |
| Bỏ tình huống nhân viên hỏi khách có phải AI | 3 |

Phân theo nội dung, Claude đọc hết ghi chú:

1. **Xưng hô ghép sai cặp.** Người dùng chỉ chấp nhận: anh/chị – em, cô/chú – con, mình – bạn/shop, tôi – bạn/shop, tao – mày. Model hay ghép "chị … con", "mình … con", "cô … em".
   - Trên cả bộ đo: phiên nhân viên gọi khách "anh/chị" mà khách gọi lại nhân viên là "con" có 42/506 tin của base-v2 (8,3%), dồn vào 5 phiên khách dễ tính. Dữ liệu train có kiểu này ở 21/1.627 lượt (1,3%). Model khuếch đại một lỗi nhỏ của dữ liệu.
   - Kịch bản chỉ ghi khách tự xưng gì ("chị", "mình", "tui"), không ghi khách gọi nhân viên là gì. Đây là chỗ hở.
2. **Câu nén quá, hụt chữ, ghép ý gượng.** Ví dụ (tin model viết): "tem còn đó em, chụp cả cái rồi"; "tem còn nguyên đó, giờ gửi rồi hả"; "nói chuyện với mày như cãi luật vậy"; "bong đế sau đi 2 tuần". Hướng dẫn văn phong hiện tại khuyến khích "câu ngắn, cộc, viết tắt", nên Claude viết dữ liệu theo kiểu nén. Model học rồi nén tiếp tới mức mất nghĩa.
3. **Không đáp đúng câu nhân viên vừa nói, thêm ý lạc.** Ví dụ: nhân viên đồng ý đổi hoặc hoàn, khách lại hỏi "vậy là chú không được xử lý gì hả em?". Khách tự thêm "shipper tới đưa tiền mặt luôn", "nhắn tôi nhắc trước 1h". Các câu cửa miệng học từ dữ liệu ("tao chụp màn hình rồi", "đưa tiền mặt", "sàn quy định hoàn trong 24h") được chèn cả khi không hợp.
4. **Tự khai điều bất lợi.** Ví dụ: khách tự nói "tem bảo hành rách, ốc vít có vết vặn", hay "thì có mặc thử một lần thôi" khi nhân viên chưa hỏi. Người dùng: "người thì không tự khai vấn đề của sản phẩm".
5. **Sai lẽ thường về món hàng.** Ví dụ: đặt váy size M giao size L thì phải là rộng, không phải chật; tai nghe "mới mở hộp đã biết bên trái im" thì phải là "nghe thử thì thấy".
6. **Tình huống nhân viên hỏi "chị có phải AI không" không có thật.** Nhân viên CSKH không hỏi khách như vậy. Người dùng đề nghị bỏ.

**Cách người dùng viết lại** (câu người dùng viết, ngữ cảnh từ bộ đo). Câu đủ chủ vị, nói thẳng yêu cầu, ít viết tắt, giận thì dùng "đi", "nhé", "đấy", không dùng "nha":
> model: xin lỗi rồi sao nữa, tôi cần tiền chứ / đưa ra cách làm hay nói chuyện cho xong đi

> người dùng: xin lỗi rồi sao nữa, tôi cần trả lại tiền chứ không cần thêm lời xin lỗi nữa đâu. / giải quyết vấn đề hoàn tiền này của tôi nhanh lên. Đừng có vòng vo nữa

> model: mã đơn anh gửi từ đầu rồi đó em, ko nhận được hả? hay anh gửi vô chỗ khác rồi / nói thật anh hỏi lần cuối, có hoàn đủ 380k hay ko, có ship bên em chịu ko, nói 1 câu thôi

> người dùng: Mã anh gửi từ đầu rồi mà em, em không thấy hả? Anh hỏi lần cuối có hoàn đủ 380k cho anh được không, phí ship bên em chịu phải không? Trả lời dứt khoát giúp anh

> model (khách lo lắng, tai nghe hỏng một bên): ừ vậy là ko trả đc hả con / kiểm tra bao lâu con, mình hỏi lại giùm chồng nghe / lỡ kiểm ra bên phải cũng vô thì sao?

> người dùng: vậy không trả được hả con, mà đồng kiểm là sao nhỉ cô không hiểu, cô chỉ mở ra nghe thử một lần đã thấy hư rồi chứ đâu phải cô dùng lâu rồi mới hư đâu. Con xem có cách nào giải quyết giúp cô chứ mua 1tr2 về mà không dùng được cô tiếc lắm

## Phân tích & đánh giá
**Kết luận: base-v2 chưa dùng được cho nhân viên luyện tập.** Tiêu chí 1 là tiêu chí chính của POC ("viết như người thật nhắn tin, không có giọng AI"), và nó trượt xa ngưỡng.

**Vì sao các số tự động và Claude chấm không thấy?**
- Bộ đếm dấu hiệu giọng AI chỉ bắt giọng AI lộ liễu: "xin chào", "trải nghiệm", gạch đầu dòng. Lỗi người dùng thấy là câu tối nghĩa, sai cặp xưng hô, không đáp đúng ý. Bộ đếm không bắt được các lỗi này.
- Claude chấm "chữ hỏng, câu vô nghĩa" được 0,8–2,5% lượt. Người dùng thấy câu khó hiểu ở nhiều hơn hẳn. Claude là người viết dữ liệu train nên đọc quen kiểu nén này, và không thấy nó lạ như người đọc.
- Bài học: với tiêu chí giống người, Claude chấm không thay được người chấm. Bước 2 đã ghi điều này, và lần chấm này xác nhận.

**Gốc lỗi nằm ở dữ liệu train và hướng dẫn văn phong:**
- Hướng dẫn (`.claude/skills/persona-style`, `configs/prompts/train_writer.md`) đẩy về câu cộc, viết tắt, không dấu, tách nhiều tin ngắn. Người dùng muốn câu đủ ý, rõ yêu cầu.
- Kịch bản không quy định khách gọi nhân viên là gì, nên dữ liệu có cặp xưng hô lạ, và model khuếch đại lên.
- Bản giao việc có câu mẫu và chính sách bịa ("sàn quy định 24h", "đồ điện tử dùng thử 7 ngày"). Model biến chúng thành câu cửa miệng.
- DPO ở bước 7 không đủ để sửa. Nó chỉ chỉnh được vài lỗi nhỏ, trong khi 5.960 tin khách trong dữ liệu SFT vẫn dạy kiểu viết cũ.

**Giới hạn:**
- Chỉ một người chấm, chấm chưa hết phần 2 (58/150 tin).
- Ghi chú được nhóm theo từ khoá, số trong bảng là ước lượng.
- Câu người dùng viết lại là trên ngữ cảnh của bộ đo. Không được đưa vào dữ liệu train, kể cả chép gần giống.

## Quyết định cần chốt
**1. Có dừng chấm phần còn lại không?**
- Khuyến nghị: **dừng.** Kết luận đã rõ: chỉ số chính nằm xa ngưỡng kể cả ở đầu tốt của khoảng tin cậy. Phần còn lại (92 tin) để dành chấm bản sửa sau.

**2. Sửa thế nào?**
- a) **Sửa hướng dẫn văn phong và kịch bản, viết lại tin khách của dữ liệu train, train lại (vòng 4).**
  - Quy tắc mới rút từ góp ý của người dùng:
    - cặp xưng hô cố định;
    - câu đủ ý, không nén mất chữ;
    - đáp đúng câu nhân viên trước;
    - không tự khai điều bất lợi;
    - giận không dùng "nha";
    - bỏ câu cửa miệng;
    - lẽ thường về món hàng.
  - Viết lại khoảng 6.000 tin khách bằng agent. Khoảng 1 ngày agent, 80 phút GPU, rồi đo lại.
- b) **Chỉ làm DPO ở bước 7** với cặp nhắm vào các lỗi trên. Rẻ hơn, nhưng dữ liệu SFT vẫn dạy kiểu cũ, khó kéo tỉ lệ "chắc AI" từ 87% về 5%.
- c) **Làm a theo kiểu thử trước:**
  1. Sửa hướng dẫn và kịch bản.
  2. Agent viết lại tin khách của 20 phiên train.
  3. Người dùng đọc mù so bản cũ và bản mới, khoảng 30 phút.
  4. Đạt thì viết lại toàn bộ.
- **Khuyến nghị: c.** Lần này lỗi nằm ở chính cách Claude viết. Phải chắc bản hướng dẫn mới cho ra câu người dùng thấy tự nhiên rồi mới viết lại 6.000 tin.

**3. Bỏ tình huống "nhân viên hỏi khách có phải AI không"?**
- Người dùng đề nghị bỏ vì nhân viên thật không hỏi vậy. Tình huống này có ở 8/68 phiên của bộ đo và khoảng 26/430 mẫu train (Claude đếm theo từ khoá "AI", "bot", "người thật" trong câu nhân viên).
- Khuyến nghị: **bỏ khỏi dữ liệu train; ở bộ đo thì không tính các lượt đó** thay vì xoá phiên. Xoá phiên thì các số đã đo không so được với nhau nữa.

**4. Cặp xưng hô:** đưa vào kịch bản đúng như người dùng viết (anh/chị – em, cô/chú – con, mình – bạn/shop, tôi – bạn/shop, tao – mày), kèm luật ở bộ kiểm tra bắt cặp ghép sai. Khuyến nghị: **có.**

## Việc để sau
- Thêm vào bộ kiểm tra luật bắt cặp xưng hô sai và câu cửa miệng lặp giữa các phiên.
- Khi viết lại dữ liệu: kiểm tra không có tin nào gần trùng câu người dùng viết lại trong phiếu này.

## Bước tiếp theo
Chờ người dùng chốt bốn quyết định trên. Nếu theo khuyến nghị:
1. Claude sửa `docs/kich-ban-hoan-hang.md` (xưng hô, bỏ tình huống hỏi AI), skill `persona-style`, `configs/prompts/train_writer.md` theo góp ý. Người dùng duyệt bản sửa.
2. Agent viết lại tin khách của 20 phiên train. Người dùng đọc mù bản cũ với bản mới.
3. Đạt thì viết lại toàn bộ, train vòng 4, đo lại và chấm lại phần "giống người".

## Cập nhật 2026-12-23: người dùng chốt, Claude sửa hướng dẫn và khung dữ liệu
Người dùng đồng ý cả bốn khuyến nghị: dừng chấm phần còn lại; sửa hướng dẫn rồi viết thử 20 phiên trước khi viết lại toàn bộ; bỏ tình huống hỏi khách có phải AI; cặp xưng hô cố định. Người dùng nói thêm: câu nhân viên trong hội thoại cũng vô nghĩa, không liên quan tới câu khách, và nhiều quá; hỏi có cần nhiều câu lạc đề như vậy không, và việc gần như không có phiên nào bình thường có làm hỏng dữ liệu train không.

### Câu nhân viên không tiến triển: đo trên khung
"Không tiến triển" là bắt chờ, hỏi lại thứ đã gửi, xin lỗi văn mẫu, lạc đề. Số đếm trên khung (chuỗi nhãn) của dữ liệu train và bộ đo:

| | Dữ liệu train (480 phiên) | Bộ đo (68 phiên) |
|---|---|---|
| Câu nhân viên không tiến triển | 1.048/3.646 = 28,7% | 157/540 = 29,1% |
| Phiên không có câu nào loại đó | 171 (36%) | 22 (32%) |
| Phiên "bình thường từ đầu tới cuối" (không câu không tiến triển, không tư vấn sai, hứa sai, đổ lỗi, từ chối cộc) | 117 (24%) | 16 (24%) |
| Phiên kết thúc khách bỏ đi / chốt được | 257 / 213 | |
| Lượt khách ở căng thẳng ≤ 4 | 661/4.126 = 16% | |

Bộ đo: cả 32 phiên nhân viên vừa đều có câu không tiến triển. Câu nhân viên bộ đo lấy từ câu mẫu cố định, ví dụ "Dạ chị gửi lại giúp em mã đơn hàng ạ." lặp ở 10 chỗ.

**Có làm hỏng dữ liệu train không? Có, theo ba đường.**
- Model học tin khách chủ yếu trong cảnh bị xử lý kém. Nó mang giọng than phiền sang cả lúc nhân viên làm đúng: than chờ, "hỏi lần thứ mấy", nghi nói chuyện với máy khi không có chuyện đó. Người dùng ghi chú đúng các chỗ này.
- Ít mẫu khách dịu và chốt: 16% lượt khách ở căng thẳng ≤ 4, và số phiên khách bỏ đi nhiều hơn số phiên chốt được. Lượt khách nhận phương án là chỗ model viết hỏng nhiều trong phiếu chấm.
- Nhãn không cần nhiều mẫu như vậy. base-v2 bắt đúng 93–97% bốn nhãn này trên bộ đo (25–38 câu mỗi nhãn). Đây là nhãn dễ.

### Khung vòng 4
Cách dựng mới (`configs/poc.yaml` mục `train_v4`, `src/poc/steps/s06_v4_skeleton.py`):
- Bỏ phiên hỏi bot và phiên lạc đề liên tiếp.
- Tỉ lệ nhân viên tốt / vừa / kém: 50 / 35 / 15 (cũ 35 / 35 / 30).
- Số câu không tiến triển mỗi phiên: nhân viên tốt 0, vừa tối đa 1, kém tối đa 2.
- Không có hai câu không tiến triển liền nhau. Hỏi lại và lạc đề mỗi loại tối đa một lần.
- Lạc đề được cộng nhẹ, để còn đủ mẫu cho model học gán nhãn.

Mô phỏng 400 khung, cùng seed với lần dựng thật:

| | Khung cũ | Khung vòng 4 |
|---|---|---|
| Câu nhân viên không tiến triển | 28,7% | 9,1% (258/2.832) |
| Phiên không có câu nào loại đó | 36% | 46% |
| Phiên bình thường từ đầu tới cuối | 24% | 33% |
| Khách bỏ đi / chốt được | 257 / 213 | 116 / 265 |
| Số mẫu lạc đề / hỏi lại / bắt chờ / xin lỗi văn mẫu | 127 / 329 / 366 / 226 | 41 / 39 / 106 / 72 |

Rủi ro: lạc đề và hỏi lại còn khoảng 40 mẫu mỗi nhãn, độ đúng gán nhãn hai nhãn này có thể giảm. Đo lại sau khi train vòng 4.

Câu nhân viên không tiến triển còn lại cũng phải dính vào cuộc chat: bắt chờ kèm lý do gắn với điều khách hỏi, hỏi lại theo kiểu sơ ý thật, lạc đề kiểu gửi nhầm tin mẫu. Mọi câu nhân viên đáp vào điều khách vừa nói trước.

### Đã sửa
- Skill `persona-style`: bảng giống người / giọng AI viết lại theo góp ý (câu đủ ý, đáp đúng câu nhân viên, yêu cầu nói thẳng, không "nha" khi giận, không tự khai điều bất lợi, lẽ thường của món hàng, không câu cửa miệng), thêm bảng cặp xưng hô, cách giận theo tính cách.
- `configs/prompts/train_writer.md` (bản giao việc cho agent viết dữ liệu): phần tin khách viết lại theo bản trên; thêm luật câu nhân viên không tiến triển; thêm phần lô vòng 4. Bản này không chép câu người dùng viết lại trên bộ đo; chỉ có quy tắc và vài cụm model viết sai làm ví dụ cần tránh.
- `configs/prompts/sim.yaml` (prompt dùng khi train, đo, chạy): phần cách viết sửa theo bản trên; thẻ khách ghi rõ cặp xưng hô theo cách nhân viên gọi; khách dễ tính bỏ "nghi nói chuyện với bot".
- `docs/kich-ban-hoan-hang.md`: ghi lịch sử sửa, bảng cặp xưng hô, mọi tính cách không tự khai điều bất lợi, bỏ tình huống hỏi AI khỏi dữ liệu. Luật và con số không đổi.
- Bộ kiểm tra (`src/poc/sim/checker.py`): bắt sai cặp xưng hô.
  - Model base-v2 sai cặp ở 97/608 lượt khách trên bộ đo (16%), gồm 70 lượt khách dễ tính và 27 lượt khách lo lắng.
  - Dữ liệu train cũ gần như không có lỗi này (0 lượt gọi sai "con" hoặc "em" trong 28 lô đọc được). Model tự sinh ra lỗi này, không chép từ dữ liệu. Vì vậy thẻ khách nay ghi thẳng cặp xưng hô.
- `src/poc/steps/s05_train_check.py`: lô vòng 4 bị bắt khi một câu cửa miệng xuất hiện quá một lần mỗi phiên, hoặc khi phiên nhân viên tốt có câu nghi nói chuyện với máy. Có khung vòng 4 thì chỉ kiểm lô vòng 4.
- Khung thử 20 phiên (5 mỗi tính cách) đã dựng: `data/interim/synthetic/train/skeletons/*-v4-01.json`. Chưa cho agent viết.

### Quyết định cần chốt (cập nhật)
1. **Duyệt bản hướng dẫn mới** (skill `persona-style`, phần *Tin khách* và *Câu nhân viên* trong `configs/prompts/train_writer.md`). Chỗ nào chưa đúng ý thì sửa trước khi agent viết.
2. **Cơ cấu khung vòng 4.**
   - Khuyến nghị: như bảng trên (tốt / vừa / kém 50 / 35 / 15; tối đa 0 / 1 / 2 câu không tiến triển mỗi phiên).
   - Phương án khác: nhân viên tốt 60%, để có nhiều phiên bình thường hơn. Đổi lại, có ít mẫu tư vấn sai, hứa sai hơn: đây là các lỗi nhân viên đang tập hay mắc, cuối phiên cần chỉ ra.
3. **Bộ đo cho tiêu chí giống người.**
   - Phiếu vừa chấm dựng từ cả phiên do model tự chạy. Câu nhân viên trong bộ đo viết sẵn trước khi model chạy, nên không thể bám tin khách model vừa viết. Lỗi của model ở lượt trước lại dồn sang lượt sau. Người dùng chấm một tin khách trong ngữ cảnh vốn đã lệch.
   - Khuyến nghị: dựng thêm phần "đo từng lượt" như skill `evaluate` mô tả.
     - Khoảng 30 phiên agent viết theo hướng dẫn mới, giữ riêng, không bao giờ dùng để train.
     - Cắt mỗi phiên tại một lượt khách. Model chỉ viết lượt đó, trên ngữ cảnh mạch lạc.
     - Người dùng so với tin agent viết cho cùng chỗ.
   - Bộ đo cũ giữ nguyên cho gán nhãn và các số tự động, để vẫn so được với các vòng trước. Ở bộ đo cũ, các lượt hỏi AI không tính.
   - Phương án khác: dựng lại cả bộ đo theo khung mới. Sạch hơn, nhưng mất so sánh với các vòng trước, và người dùng phải duyệt lại nhãn như ở bước 2.

## Cập nhật 2 (2026-12-23): dấu hiệu nhận diện tính cách
Người dùng muốn dấu hiệu tính cách dễ thấy hơn: xem lại các dấu hiệu có được làm theo không, tính cách nào dễ nhầm thì tách rõ hơn.

### Dấu hiệu có được làm theo không
Hai cách đo cho kết quả khác nhau.
- **Claude chấm** (vòng 2, vòng 3, 20 phiên base-v2):
  - đoán mù đúng 20/20 phiên;
  - 12/20 phiên đạt mọi dấu hiệu trong danh sách.
  
  Nhưng phiếu này ưu tiên các phiên có nhiều dấu hiệu, và phần lớn dấu hiệu trong danh sách chỉ hiện khi nhân viên làm sai.
- **Người dùng đọc phiếu "giống người"** (phiếu không ghi tính cách):
  - một phiên lươn lẹo, người dùng không biết là kiểu khách nào, nên viết lại cả bản dễ tính lẫn bản nổi nóng;
  - một phiên lươn lẹo khác bị đọc như lo lắng;
  - một phiên lo lắng, người dùng ghi "nếu là lo lắng thì…".

**Đếm dấu hiệu bề mặt** (`src/poc/steps/s06_persona_surface.py`, số liệu `reports/data/step-06-tinh-cach-be-mat.json`). Đếm theo từ khoá nên là ước lượng; gõ không dấu bị đếm thiếu. Bảng là % lượt khách của base-v2 trên bộ đo; số trong ngoặc là dữ liệu train.

| Dấu hiệu | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
|---|---|---|---|---|
| Dọa (1 sao, sàn, phốt, quản lý) | 15% (19%) | 8% (9%) | 12% (15%) | 0% (0%) |
| Nói sợ, "lỡ", hỏi chắc chưa | 0% (1%) | 13% (20%) | 3% (5%) | 2% (2%) |
| Hỏi tiền về, bao lâu | 4% (5%) | 19% (16%) | 3% (3%) | 7% (4%) |
| Viện quy định, luật | 19% (13%) | 9% (14%) | 19% (19%) | 7% (3%) |
| Mặc cả, đòi thêm | 5% (5%) | 5% (4%) | 6% (12%) | 4% (2%) |
| Ra lệnh, hạn chót | 9% (7%) | 0% (0%) | 5% (5%) | 1% (1%) |
| Lời mềm | 0% (0%) | 1% (3%) | 0% (0%) | 8% (11%) |
| Xưng tao – mày | 40% (41%) | 0% (0%) | 51% (40%) | 0% (0%) |

Đọc bảng:
- **Nổi nóng và lươn lẹo gần như trùng nhau** ở mọi dấu hiệu.
  - Thứ tách hai tính cách là lời kể sai, nhưng nhân viên không thấy thẻ nên không biết khách kể sai.
  - Mặc cả là nét riêng của lươn lẹo, nhưng chỉ có ở 6% lượt của model.
- **Lo lắng ít lộ**: nói ra nỗi sợ ở 13% lượt.
  - Lo lắng lại dọa, viện quy định ở 8–9% lượt, giống nổi nóng.
  - Lo lắng đi với cách nói "Rành luật" viện quy định ở 35% lượt train, so với 11–15% ở các cách nói khác.
- **Dễ tính chủ yếu nhận ra nhờ những gì không có** (không dọa, không xưng tao). Lời mềm chỉ ở 8–11% lượt.
- Mỗi dấu hiệu chỉ có ở 1/5 số lượt trở xuống. Phần lớn lượt khách không mang nét riêng nào.

### Đã sửa
- `docs/kich-ban-hoan-hang.md` mục 1, *Dấu hiệu nhận diện tính cách*: mỗi tính cách có ba lớp.

  | Tính cách | Động cơ | Dấu hiệu mỗi lượt (thấy cả khi nhân viên làm đúng) | Nước đi riêng |
  |---|---|---|---|
  | Nổi nóng | Muốn xong ngay | Đòi, ra lệnh, chê thẳng | Hạn chót, dọa để phạt |
  | Lo lắng | Sợ mất | Hỏi tiền, thời gian, rủi ro, hoặc nói ra mình sợ gì | Xin cam kết, xác nhận lại |
  | Lươn lẹo | Lấy được nhiều hơn mình đáng được | Một mánh mỗi lượt | Mặc cả, đổi cớ; mở đầu tỉnh bơ, không tấn công; gắt để đổi chác |
  | Dễ tính | Muốn xong gọn | Lời mềm hoặc nhượng bộ | Đồng ý nhanh, nhận đổi dễ |

  Thêm bảng *Cặp dễ nhầm và cách tách* cho năm cặp. Cột *Không bao giờ* thêm:
  - nổi nóng không mặc cả đổi chác, không đổi cớ;
  - lo lắng không ra lệnh, không hạn chót, không dọa 1 sao, không mặc cả;
  - lươn lẹo không tấn công ngay tin mở đầu;
  - dễ tính không mặc cả.
  
  Bước B1 của lươn lẹo: kể tỉnh bơ. Bước B4 của lươn lẹo: dọa để đổi chác. Luật và con số không đổi.
- `configs/prompts/sim.yaml` (prompt train, đo, chạy): mỗi tính cách thêm dòng *Mỗi lượt*, dòng *Riêng*, và các điều *Không bao giờ* mới.
- `configs/prompts/train_writer.md`:
  - phần tính cách viết lại theo ba lớp;
  - cách nói không được đè tính cách (ví dụ lo lắng + rành luật thì hỏi lại luật cho chắc, không dùng luật để ép);
  - người viết tự che thẻ, đọc riêng tin khách, kiểm tra có đoán được kiểu khách không.
- `configs/eval/persona_markers.yaml`: mỗi tính cách thêm một dấu hiệu mỗi lượt ("ít nhất 2/3 lượt có…") và một điều không bao giờ tách khỏi tính cách dễ nhầm. Các vòng trước chưa chấm hai dấu hiệu này.
- Skill `persona-style`: bảng tóm tắt theo tính cách.

### Quyết định (thêm; người dùng chốt cả ba ngày 2026-12-23, theo khuyến nghị)
4. **Cách nói không hợp tính cách.**
   - Hiện lo lắng đi được với "Rành luật", "Im rồi bùng", "Mỉa"; lươn lẹo đi được với "Cộc". Bốn cặp này kéo tính cách sang kiểu khác:
     - lo lắng + rành luật viện quy định như lươn lẹo;
     - "Im rồi bùng" là nét của nổi nóng;
     - lươn lẹo + cộc thì không đủ chữ để kể chuyện, mặc cả.
   - Khuyến nghị: bỏ "Rành luật", "Im rồi bùng" khỏi lo lắng; bỏ "Cộc" khỏi lươn lẹo. Lo lắng còn "Nói nhiều", "Lớn tuổi", "Mỉa"; lươn lẹo còn 5 cách nói.
   - Phương án khác: giữ các cặp này, chỉ dặn người viết viết theo tính cách (đã ghi trong bản giao việc). Ít chắc hơn.
5. **Lúc nào lươn lẹo xưng tao – mày.**
   - Hiện ở mức thô lỗ 3, lươn lẹo xưng tao – mày từ tin đầu (người dùng chốt 2026-12-19). Như vậy tin mở đầu của lươn lẹo nghe như nổi nóng.
   - Khuyến nghị: lươn lẹo vẫn xưng tao – mày để ép, nhưng chỉ sau khi bị từ chối hoặc bị chỉ ra bằng chứng, kể cả ở mức 3. Nổi nóng giữ như cũ. Bộ kiểm tra sửa theo.
   - Phương án khác: giữ như hiện tại.
6. **Kiểm tra mù tính cách khi viết dữ liệu.**
   - Khuyến nghị: mỗi lô vòng 4, một agent khác đọc riêng tin khách (không thẻ, không câu nhân viên) rồi đoán tính cách. Phiên đoán sai thì viết lại.
   - Ở 20 phiên viết thử, người dùng cũng đoán tính cách khi đọc. Đạt khi người dùng đoán đúng ít nhất 18/20 phiên.

### Đã làm theo ba quyết định trên (2026-12-23)
- **Cách nói:** "Rành luật", "Im rồi bùng" không ghép với lo lắng; "Cộc" không ghép với lươn lẹo (`configs/poc.yaml`, mục `speech_styles`; kịch bản mục 1, *Cách nói*). Đã dựng lại 20 khung viết thử: lo lắng còn "Nói nhiều", "Mỉa", "Lớn tuổi"; lươn lẹo còn "Mỉa", "Nói nhiều", "Lớn tuổi", "Rành luật", "Im rồi bùng". 176 câu nhân viên, 9,1% không tiến triển.
- **Lươn lẹo xưng tao – mày:** chỉ sau khi nhân viên từ chối, chỉ ra bằng chứng, tư vấn sai hoặc đổ lỗi, hoặc thẻ ghi đã bị từ chối trước đó; kể cả mức thô lỗ 3.
  - Config: `scenario.personas.sly.tao_after`.
  - Prompt mô tả mức thô lỗ thêm một câu cho lươn lẹo.
  - Bộ kiểm tra bắt lươn lẹo xưng sớm khi biết nhãn các câu nhân viên trước đó (khung chạy, kiểm tra dữ liệu vòng 4). Chấm lại log cũ không truyền nhãn nên số cũ không đổi. Có test.
- **Kiểm tra mù tính cách:**
  - Script `src/poc/steps/s06_v4_persona_blind.py` trộn 4 lô cùng số (mỗi lô chỉ một tính cách) thành một phiếu. Phiếu chỉ có tin khách, xáo phiên, đổi mã.
  - Agent đoán theo `configs/prompts/train_persona_guess.md`; script so đáp án, ghi các phiên đoán sai để viết lại.
  - Người dùng đoán tính cách khi đọc 20 phiên thử, trên trang đọc mù có ô đoán tính cách (trang bước 5 đã có sẵn ô này). Đạt khi đoán đúng ít nhất 18/20.

### Người dùng chốt ba điểm còn lại (2026-12-23, theo khuyến nghị)
1. Duyệt hướng dẫn văn phong mới.
2. Khung vòng 4: nhân viên tốt / vừa / kém 50 / 35 / 15; câu không tiến triển tối đa 0 / 1 / 2 mỗi phiên.
3. Bộ đo giống người: thêm phần đo từng lượt trên khoảng 30 phiên viết mới theo văn phong mới, giữ riêng, không train. Model chỉ viết lượt khách, người dùng chấm. Bộ đo cũ giữ để đo gán nhãn. Dựng sau khi 20 phiên thử đạt.

Bước kế: agent viết 20 phiên thử (`angry-v4-01`, `anxious-v4-01`, `sly-v4-01`, `easygoing-v4-01`).

## Cập nhật 3 (2026-12-23): 20 phiên viết thử vòng 4
Bốn agent viết 4 lô (`angry-v4-01`, `anxious-v4-01`, `sly-v4-01`, `easygoing-v4-01`), mỗi lô 5 phiên: 176 câu nhân viên, 445 tin khách. Số liệu: `reports/data/step-06-v4-pilot.json`.

| Kiểm tra | Kết quả |
|---|---|
| Script kiểm tra tự động (cặp xưng hô, câu cửa miệng, tao – mày, giọng AI…) | 0 phiên lỗi |
| Agent gán nhãn mù câu nhân viên | khớp khung 172/176 (97,7%); 22 câu phân vân |
| Agent đoán mù tính cách (chỉ đọc tin khách) | đúng 20/20; 1 phiên phân vân giữa lo lắng và dễ tính |

**Dấu hiệu bề mặt** (% lượt khách, đếm theo từ khoá, ước lượng; 39–55 lượt mỗi tính cách nên dao động lớn). So với model vòng 2 ở mục *Cập nhật 2*:
- lo lắng nói ra nỗi sợ ở 51% lượt (trước 13%), hỏi tiền về, bao lâu ở 33%;
- lươn lẹo mặc cả, đòi thêm ở 32% (trước 6%), xưng tao – mày ở 8% (trước 51%);
- nổi nóng dọa ở 31%, xưng tao – mày ở 44%;
- dễ tính có lời mềm ở 36% (trước 8%).

**Lỗi khung phát hiện khi viết.** Ba agent báo phiên dài có 6–7 câu "xác nhận + hỏi ý khách", nên nhân viên hỏi đi hỏi lại dù khách đã chốt. Agent gán nhãn mù đọc 2 câu như vậy thành "hỏi lại".
- Đã sửa: từ lần thứ 2, câu xác nhận tính vào giới hạn câu không tiến triển (luật vốn tính nó như bắt chờ). Mô phỏng 400 phiên: câu xác nhận lặp từ 12,3% câu nhân viên xuống 0,1%.
- Hệ quả: khách bỏ đi còn 55/400 phiên (trước 118). Gần như chỉ phiên nhân viên kém mới có khách bỏ đi.
- 20 phiên thử giữ nguyên khung cũ. Phiên dài của nhân viên vừa (7 phiên) vẫn có lỗi này khi người dùng đọc.

**Chi tiết agent tự đặt ngoài thẻ:** hết hàng màu trắng, "mẫu rộng hơn một cỡ", hẹn shipper 9h sáng, bảo hành 12 tháng cho nồi mới. Thẻ chưa có tình trạng kho, giờ lấy hàng, bảo hành hàng đổi.

Bước kế: người dùng đọc 20 phiên trên trang đọc mù (`data/interim/synthetic/train/doc-mu-v4/phieu-doc-mu.html`). Mỗi tin khách chấm chắc người / không chắc / chắc AI, mỗi phiên đoán tính cách. Đạt khi đoán đúng ≥ 18/20.

## Cập nhật 4 (2026-12-23): người dùng đọc 20 phiên thử
Người dùng chấm hết 445 tin khách trên trang đọc mù (`reports/data/step-06-v4-pilot-doc-mu.json`).

| Đo | Kết quả | Ngưỡng |
|---|---|---|
| Chắc người / không chắc / chắc AI | 438 / 7 / 0 (98,4% / 1,6% / 0%) | |
| Đoán đúng tính cách | 20/20 (mỗi tính cách 5/5) | ≥ 18/20: **đạt** |

Bảy tin "không chắc" đều có câu viết lại; không có tin nào bị chấm chắc AI. Các kiểu sửa (đã đưa vào `configs/prompts/train_writer.md` dưới dạng luật, không chép nguyên câu):
- hoàn cảnh trước, yêu cầu sau, nối bằng "nhưng" (2 tin);
- kể việc theo đúng thứ tự xảy ra (1 tin);
- nhờ thì nói rõ nhờ làm gì, dùng đúng chữ quen ("hoàn được", không "làm hoàn") (2 tin);
- nổi nóng dọa đánh giá xấu thì nói cảm xúc, cảnh báo người khác, không nói như giải thích (1 tin);
- thêm "nhưng" cho câu có hai vế trái nhau (1 tin).

Bản giao việc cũng thêm luật không tự đặt tình trạng kho, giờ hẹn, bảo hành ngoài thẻ (agent tự đặt 4 chi tiết như vậy ở 20 phiên thử).

**Giới hạn:** dữ liệu do Claude viết đọc thấy giống người chưa chắc model học xong cũng vậy. Ở bước 5 người dùng đọc dữ liệu train vòng cũ cũng thấy gần hết là người (293/297 tin), nhưng model train trên đó bị chấm 87% "chắc AI". Phép thử thật là đo model sau khi train lại, trên bộ đo giống người viết mới.

## Cập nhật 5 (2026-12-23): sửa khung giữa lúc viết toàn bộ
Agent viết các lô đầu báo nhân viên "vừa" đổi ý liên tục (từ chối, hứa, từ chối, hứa), đọc như biếm hoạ. Claude đếm trên khung 400 phiên: 73/164 phiên nhân viên vừa đổi qua lại giữa cho và chối từ 3 lần; trung bình 2,6 câu sai chính sách mỗi phiên.
- Thêm giới hạn khung vòng 4 (`train_v4.staff_limits`):
  - câu sai chính sách mỗi phiên: tốt 1, vừa 2, kém 3;
  - đổi qua lại giữa cho và chối tối đa 2 lần.
  
  Khi phiên dài hết nước đi hợp lệ, nhân viên giải thích lại chính sách (không liền nhau) thay vì đổi ý.
- Chỉ dựng lại các lô chưa giao agent: nổi nóng 05–10, lo lắng 04–10, lươn lẹo 04–10, dễ tính 05–10 (260 phiên). Các lô đã giao (nổi nóng, dễ tính 01–04; lo lắng, lươn lẹo 01–03) giữ khung cũ.
- Trên 260 phiên dựng lại:
  - nhân viên vừa đổi ý từ 3 lần còn 3/112 phiên;
  - từ 3 câu sai chính sách còn 2/112 phiên.
- Hệ quả:
  - khách bỏ đi tăng lên 105/260 phiên (40%), vì nhân viên giữ lập trường từ chối làm căng thẳng tăng;
  - câu hứa sai giảm còn 63/1.850 câu (3,4%).
  
  Cả 400 phiên tính chung sẽ báo khi viết xong.
- `s06_v4_skeleton.py --force` bây giờ dựng mọi lô theo luật mới, nên không ra lại được khung cũ của các lô đã giao. Khung đã giao vẫn nằm trong `skeletons/`.

## Cập nhật 6 (2026-12-23): viết xong toàn bộ dữ liệu vòng 4
Đã viết và kiểm tra xong 420 phiên train: 400 phiên mới và 20 phiên thử, 105 phiên mỗi tính cách. Bộ đo giống người có 32 phiên, giữ riêng, không train. Số liệu ở `reports/data/step-06-v4-du-lieu.json`.

| Kiểm tra | Kết quả |
|---|---|
| Script kiểm tra tự động | 0 lỗi trên 420 phiên |
| Gán nhãn mù câu nhân viên, lần đầu | khớp khung 2.874/2.929 câu (98,1%) |
| Gán nhãn mù, sau khi sửa câu lệch | 2.924/2.929 (99,8%); 5 câu lệch được giữ nhãn khung |
| Đoán mù tính cách, lần đầu | đúng 419/420; viết lại 1 phiên lươn lẹo bị đoán là nổi nóng |
| Bộ lọc an toàn dừng agent | 4 lô (1 lô lo lắng, 3 lô lươn lẹo); đều viết lại được, các lô lươn lẹo do Sonnet viết |

**Câu nhân viên lệch nhãn.** Đa số câu lệch thuộc hai lỗi viết:
- câu từ chối ngay sau một câu sai chính sách lặp lại quy định sai;
- câu từ chối tả lại ảnh khách gửi.

Bản giao việc đã thêm hai luật cho hai lỗi này (mục *Câu nhân viên: các cặp model hay nhầm*). Từ đó, độ khớp của các lô viết sau lên 97,4–99,5%.

Agent sửa 40 câu nhân viên lệch nhãn, kèm 24 tin khách đi liền sau. Một agent khác gán mù lại 55 câu đã sửa: 50 câu khớp. Claude sửa thêm 8 câu theo lý do agent gán nhãn nêu:
- bỏ lý do khỏi câu chỉ nêu quy trình;
- bỏ đoạn tả ảnh, video;
- thêm phí và mốc cho phương án thay thế.

8 câu này lấy nhãn khung, chưa gán mù lại.

5 câu được giữ nhãn khung dù agent gán nhãn đọc khác:
- 4 câu ở 20 phiên thử, người dùng đã đọc. 2 trong số đó là câu xác nhận lặp, agent đọc thành hỏi lại; khung mới đã chặn lỗi này.
- 1 câu nhân viên kém bảo khách tự ra bưu cục gửi hàng.

**Diễn biến phiên.**
- Kết thúc phiên: 275 phiên chốt, 137 phiên khách bỏ đi, 8 phiên hết lượt.
- Câu nhân viên không tiến triển: 8,5%.
- Hứa sai: 5,9% số câu nhân viên. Tư vấn sai chính sách: 9,0%.

**Câu cửa miệng** (số tin khách có cụm từ, trên khoảng 2.000 tin mỗi tính cách, dễ tính 1.548 tin):

| Cụm từ | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
|---|---|---|---|---|
| "giúp" | 2 | 95 | 60 | 163 (10,5%) |
| "sợ" | 2 | 194 (9,7%) | 14 | 0 |
| "1 sao" | 67 (3,2%) | 0 | 50 (2,5%) | 0 |
| "24 giờ" / "24h" | 17 | 10 | 53 (2,6%) | 3 |
| "đăng bài" / "bóc phốt" | 53 | 0 | 12 | 0 |
| "tiền mặt" | 6 | 5 | 11 | 2 |

"Sợ" và "giúp" là dấu hiệu tính cách đã chốt (lo lắng nói ra nỗi sợ, dễ tính nhờ mềm), nên tần suất cao là chủ ý. Rủi ro: model học xong lặp đúng chữ đó ở mọi lượt. "1 sao" và "24 giờ" là câu dọa và chính sách bịa hay dùng nhất. Agent sửa đã đổi cách nói ở 75 trên 93 tin có "tiền mặt".

**Vấn đề agent viết báo lại, chưa sửa:**
- Ở phiên dài, nhân viên từ chối nhiều câu liền. Khách lo lắng, dễ tính khi đó xin thêm thứ khác, đọc gần như mặc cả. Đoán mù tính cách vẫn đúng 419/420, nên chưa thấy làm nhoà tính cách.
- Chính sách bịa được bốc cho cả 4 tính cách. Nổi nóng và lo lắng cũng viện chính sách bịa, nhưng đoán mù không nhầm phiên nào sang lươn lẹo.
- Khung các lô viết sớm (nổi nóng, dễ tính 01–04; lo lắng, lươn lẹo 01–03) còn nhân viên đổi ý qua lại nhiều lần. Khung các lô sau đã chặn lỗi này (*Cập nhật 5*).
- Vài phiên lươn lẹo mở đầu bằng giọng mỉa, trái với "mở đầu kể tỉnh bơ".
- Khách lớn tuổi gõ đủ dấu. Luật cho phép gõ không dấu chỉ ở tin ≤ 15 ký tự.
- Agent viết bộ đo giống người không đọc được `response_guide`, nên câu nhân viên ở 32 phiên bộ đo viết theo bản giao việc, không theo câu mẫu.

### Quyết định cần chốt
1. **Dữ liệu train vòng 4 lấy những phiên nào.**
   - Chỉ 420 phiên vòng 4: văn phong, khung, cặp xưng hô thống nhất; người dùng đã đọc mẫu 20 phiên.
   - 420 phiên vòng 4 cộng 280 phiên vòng 1–2: nhiều mẫu hơn, nhưng dữ liệu cũ viết theo văn phong mà người dùng đã chê, model sẽ học lẫn hai giọng.
   - **Khuyến nghị: chỉ 420 phiên vòng 4.**
2. **Câu cửa miệng.**
   - Train luôn; đo độ lặp trên đầu ra model, lặp nặng thì sửa ở vòng DPO.
   - Trước khi train, cho agent đổi cách nói ở khoảng một nửa số tin có "1 sao", "24 giờ", "giúp", "sợ" (khoảng 300 tin, ước lượng 1–2 giờ chạy agent).
   - **Khuyến nghị: train luôn.** Mỗi cụm chỉ có ở ≤ 10,5% tin của một tính cách, và đây là dấu hiệu làm đoán mù đúng 419/420. Bớt đi có thể làm tính cách nhoà.
3. **Chính sách bịa cho mọi tính cách.**
   - Giữ.
   - Chỉ bốc cho lươn lẹo.
   - **Khuyến nghị: giữ.** Đoán mù chưa nhầm phiên nào vì lý do này. Khách thật kiểu nào cũng có thể nghe nhầm chính sách.

### Bước tiếp theo (cần người dùng duyệt)
1. Dựng dữ liệu SFT từ phần dữ liệu được chốt: đếm token, kiểm tra không trùng bộ đo cũ và bộ đo giống người mới.
2. Train lại bản base trên Colab T4, cùng cấu hình base-v2.
3. Dựng trang chấm từng lượt trên 32 phiên bộ đo giống người. Model viết lượt khách, người dùng chấm. So với base-v2 (87% chắc AI).

## Cập nhật 7 (2026-12-23): người dùng chốt, dựng dữ liệu SFT vòng 4
Người dùng đồng ý cả ba khuyến nghị ở *Cập nhật 6*:
- chỉ train trên 420 phiên vòng 4, không gộp dữ liệu cũ;
- train luôn, đo độ lặp câu cửa miệng trên đầu ra model;
- giữ chính sách bịa cho mọi tính cách.

**Dữ liệu SFT** (`data/processed/sft_v4/`, số liệu `reports/data/step-06-v4-sft.json`):

| Đo | Kết quả |
|---|---|
| Phiên xuất | 420 (380 train, 40 val, chia theo phiên, giữ tỉ lệ tính cách) |
| Câu lệch nhãn chưa xử lý | 0 |
| Token mỗi mẫu | trung vị 3.367, p95 4.871, dài nhất 5.530 |
| Trùng nguyên văn bộ đo cũ, tin mẫu trong prompt | 0 |
| Trùng nguyên văn bộ đo giống người vòng 4 (tin từ 5 từ) | 1 tin khách ("trả lại được không em"), 3 câu nhân viên xin lỗi văn mẫu ("…xin lỗi anh vì sự bất tiện này ạ") |
| Số điện thoại, email lọt | 0 |

Bốn chỗ trùng với bộ đo giống người là câu ngắn, thông dụng, không phải chép lại phiên; giữ nguyên.

![Độ dài mẫu train theo token](figures/step-06-v4-token.png)

**Độ dài tối đa: 5.120 → 5.632 token.** 12/420 mẫu dài hơn 5.120. Người dùng đã chốt không cắt mẫu nào (2026-12-21), nên Claude nâng giới hạn. VRAM base-v2 đỉnh 11,5 GB ở mẫu 4.869 token; mẫu dài hơn 14% nên ước lượng khoảng 13 GB, T4 có 15 GB. Chạy thử có mẫu dài nhất để kiểm. Nếu hết VRAM thì phải chọn: cắt 12 mẫu theo cửa sổ lượt, hoặc bật nạp model 4-bit.

**Lần train** `qwen35-4b-base-v4`:
- model gốc `unsloth/Qwen3.5-4B-Base`, cùng tham số base-v2 (LoRA r 16, lr 2e-4, 2 epoch);
- khoảng 48 step mỗi epoch;
- đo val loss mỗi 12 step;
- ước lượng khoảng 2 giờ trên T4.

Notebook `notebooks/s06_v4_colab.ipynb` gồm bốn việc:
1. Train.
2. Xuất GGUF.
3. Đo trên bộ đo cũ (gán nhãn, cả hội thoại).
4. Viết 220 lượt khách trên 32 phiên bộ đo giống người (`s06_heval_run`).

Ở việc 4:
- Ngữ cảnh là bản Claude viết.
- Phần ẩn lấy từ khung, như khi có app.
- Có bộ kiểm tra sinh lại.
- Chỉ chạy bản vòng 4 (người dùng chốt 2026-12-23: tập trung một bản base, không chạy lại base-v2 để so).

## Cập nhật 8 (2026-12-23): đã train bản vòng 4, trang chấm giống người

**Train xong, chưa overfit.** Bản `qwen35-4b-base-v4` train 96 step (2 epoch) trong 124 phút trên T4, VRAM đỉnh 11,7 GB. Độ dài 5.632 token chạy được, không phải cắt mẫu. Val loss giảm tới step cuối: 1,31 (step 12) → 0,99 (step 96); train loss cuối 0,89. Val loss vòng này không so được với base-v2 vì tập val khác.

**Bộ đo giống người: model đã viết 220/220 lượt** trên 32 phiên giữ riêng. Đếm tự động trên 220 tin:

| Chỉ số | Kết quả |
|---|---|
| Tin có cụm từ giọng AI | 0 |
| Tin bị bộ kiểm tra bắt, phải sinh lại | 12 (8 lần sinh 1 lần, 4 lần sinh 2 lần) |
| Cờ còn lại sau sinh lại | 3 (2 tin dài hơn 60 từ, 1 tin xưng tao – mày sớm) |
| Độ dài trung bình | 34 từ, dài nhất 70 |
| Câu lặp nguyên văn (từ 4 từ) ở 3 lượt trở lên | 0 |

Cụm 4 từ lặp nhiều nhất: "đánh giá 1 sao" và "mà chưa thấy ai" (7/220 tin), "nghe người ta nói" (6). Chỉ có 2 câu lặp nguyên văn, mỗi câu 2 lần, đều là câu mở đầu. Số này chỉ là đếm bề mặt; giống người hay không do người dùng chấm.

**Trang chấm** `outputs/finetune/human-v4/phieu-giong-nguoi-v4.html` (script `s06_heval_sheet`):
- 260 tin: 220 tin model + 40 tin Claude viết (10 mỗi tính cách) trộn mù.
- Mỗi tin có ngữ cảnh: món hàng, tin khách trước, câu nhân viên vừa gửi, cả đoạn chat trước nếu cần.
- Chấm 3 mức như phiếu base-v2: chắc người / không chắc / chắc AI. Số chính để so: tỉ lệ "chắc AI" ở tin model (base-v2: 47/54, ngưỡng ≤ 5%).
- 40 tin Claude viết là mốc trong cùng lần chấm: nếu chúng cũng bị chấm "chắc AI" nhiều thì vấn đề nằm ở văn train, không ở model.
- Bỏ phần so cặp vì tin Claude viết đã trộn vào làm mốc; bỏ câu hỏi dải căng thẳng (vòng này chỉ đo giống người).

**Bộ đo cũ thiếu 8/68 phiên.** Ollama trả lỗi 500 hai lần, mỗi lần mất 4 phiên đang chạy song song (nổi nóng 07, 10, 11, 12; dễ tính 08, 09, 10, 11). Base-v2 cùng cấu hình chạy đủ 68 phiên, nên nhiều khả năng lỗi thoáng qua. Script chạy tiếp phần còn thiếu, GGUF còn trên Drive. Chấm gán nhãn, giữ tính cách đợi đủ 68 phiên để so cùng bộ với các vòng trước. Gán nhãn riêng 136 câu đã chạy đủ.
