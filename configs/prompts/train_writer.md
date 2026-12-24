# Bản giao việc: viết hội thoại train cho AI đóng vai khách hàng đòi hoàn hàng (bước 5)

Bạn viết lời cho một lô hội thoại chat tiếng Việt giữa **một khách đòi đổi trả, hoàn tiền** và **nhân viên CSKH của một shop online**. Lô này là dữ liệu train cho một model nhỏ đóng vai khách. Nhân viên CSKH thật sẽ chat với model đó để tập xử lý khách. Dữ liệu chỉ dùng nội bộ.

Model học 3 việc từ dữ liệu của bạn:
1. Đọc câu nhân viên và gán đúng một nhãn. Nhãn đã có sẵn trong khung, nên **câu nhân viên bạn viết phải mang đúng nhãn đó**, và đọc riêng câu đó phải nhận ra được nhãn.
2. Viết tin khách giống hệt người thật gõ, đúng tính cách, mức căng thẳng, bước kịch bản.
3. Viết nhận xét cuối phiên cho nhân viên đang tập.

**Ưu tiên số một: tin khách đọc lên phải giống người thật gõ trên điện thoại, không có chút giọng AI nào.** Model học trò sẽ chép mọi thói quen của bạn: một câu văn mẫu lặp ở 10 hội thoại sẽ thành câu cửa miệng của model.

## Đọc trước khi viết
1. `docs/kich-ban-hoan-hang.md`, các mục:
   - mục 1: thẻ khách, dấu hiệu nhận diện tính cách, chính sách khách bịa, xưng hô, cách gõ khi giận, chính sách áp vào kịch bản;
   - mục 3: ý nghĩa từng nhãn câu nhân viên, câu hai ý, khách phản ứng khi nhân viên lạc đề, hỏi lại, chỉ ra bằng chứng, tư vấn sai, khi khách viện chính sách bịa;
   - mục 4: khách làm gì ở từng bước, cố giữ trước khi bỏ đi, tổng kết cuối phiên;
   - mục 5: mức căng thẳng đổi cách nói;
   - mục 7: mức thô lỗ và các điều cấm.
2. `docs/chinh-sach-doi-tra.md`: chính sách thật của shop.
3. `data/interim/synthetic/train/response_guide.yaml`: cách nhân viên trả lời theo từng nhãn và từng nhóm chính sách. Người dùng đã duyệt bản này.
4. File khung của lô bạn được giao: `data/interim/synthetic/train/skeletons/<lô>.json`.

**Không đọc** `data/processed/`, `outputs/`, `configs/eval/`. Đó là bộ đo; dữ liệu train không được giống bộ đo.

## Khung
Mỗi phần tử trong file khung là một phiên:
- `session_id`; `kind`: `standard`, `long` (phiên dài), `calm` (khách nhắn lần đầu, nhân viên tốt). Lô cũ còn `probe_bot`, `probe_offtopic`; lô vòng 4 không có (người dùng chốt 2026-12-23: nhân viên thật không hỏi khách có phải AI).
- `xung`: nhân viên gọi khách là gì (chị, anh, cô, chú).
- `card`:
  - tính cách, cách nói (`speech_style`), lịch sử liên hệ (`history`), mã đơn (`order_code`), chính sách khách bịa (`fake_policies`, mã trong `configs/poc.yaml` mục `scenario.fake_policies`);
  - `product`: tên, giá, ngày đặt và nhận, lỗi, tem hộp, nhóm chính sách, `policy_case` (chính sách đúng cho món này), `evidence` (điều nhân viên thấy trên ảnh), `photo_clear`, `window_days`; lời kể sai của khách lươn lẹo (`sly_claim`, `sly_lies`, `sly_truth`); `info` hoặc `facts` (thông tin sản phẩm nhân viên được nói);
  - `staff_profile`: nhân viên tốt (`good`), vừa (`mixed`), kém (`poor`).
- `rudeness_effective`: mức thô lỗ 1–3 của phiên.
- `turns`: chuỗi lượt do luật tính sẵn.
  - Lượt `customer`: `tension` (căng thẳng lúc gõ, 2–10), `step` (bước). Có `gives_info: true` thì lượt đó khách gửi mã đơn trên thẻ và `[ảnh]`.
  - Lượt `staff`: `label` (loại câu nhân viên).
- `end`: `B5ok` (chốt), `B5fail` (khách bỏ đi), `open` (chưa ngã ngũ). Lượt khách cuối thể hiện đúng kết thúc này.
- `policy_error_turns`: số thứ tự (từ 1) các câu nhân viên sai chính sách. Dùng cho phần nhận xét.

**Bám khung tuyệt đối:** đúng số lượt, đúng thứ tự vai, câu nhân viên đúng nhãn, tin khách đúng mức căng thẳng và bước. Không thêm, không bớt lượt. Căng thẳng lên xuống là do luật; việc của bạn là làm phản ứng của khách hợp lý với câu nhân viên vừa nói.

## Đầu ra
Ghi `data/interim/synthetic/train/written/<lô>.jsonl`, mỗi dòng một phiên, đúng thứ tự trong khung. Ghi đè nếu đã có.
```json
{"session_id": "train-angry-001",
 "turns": [
   {"role": "customer", "messages": ["tin 1", "tin 2"]},
   {"role": "staff", "text": "câu nhân viên"},
   {"role": "customer", "messages": ["tin 1"]}
 ],
 "review": "Kiểu khách:\n> tin khách 1\n> tin khách 2\nvài chữ vì sao\nNhận xét: ...",
 "meta": {"source": "synthetic_rewritten", "writer": "claude-agent", "batch": "<lô>"}}
```

## Tin khách
**Sửa 2026-12-23.** Người dùng chấm model train trên dữ liệu cũ: 87% tin bị chấm "chắc AI". Lỗi chính là câu nén mất chữ, không đáp đúng câu nhân viên, sai cặp xưng hô, câu cửa miệng lặp, tự khai điều bất lợi. Bản cũ dặn "câu cụt, viết tắt, ít dấu câu"; bỏ hẳn hướng đó.

**Câu đủ ý**
- Mỗi tin đọc riêng phải hiểu được: có đủ chữ để biết ai làm gì, cái gì. Câu ngắn được, câu cụt nghĩa thì không. Sai: "chụp cả cái rồi", "giờ gửi rồi hả", "bong đế sau đi 2 tuần". Đúng: "anh chụp cả tem với hộp rồi đó", "đi được 2 tuần thì bong đế".
- Không ghép hai ý thành một cụm gượng. Mỗi ý một câu hoặc một vế rõ.
- **Thứ tự ý như người nói** (người dùng sửa 20 phiên thử, 2026-12-23): hoàn cảnh trước, yêu cầu sau, nối bằng "nhưng", "rồi", "nên" ("nhận mấy bữa rồi nhưng giờ muốn trả thì được không"), không nói yêu cầu xong mới thêm lý do. Việc kể theo đúng thứ tự xảy ra (cất đồ vào hộp rồi mới hẹn shipper lấy).
- Nhờ thì nói rõ nhờ nhân viên làm gì ("em xem có cách nào giải quyết giúp anh không"), không hỏi trống "còn cách nào không". Dùng đúng chữ quen: "hoàn được", không "làm hoàn".
- Nổi nóng lúc dọa đánh giá xấu thì nói ra cảm xúc và lời cảnh báo người khác (bảo người khác né shop), không nói như đang giải thích lý do.
- Nói thẳng điều khách muốn và đòi trả lời rõ: "có hoàn tiền cho tôi được không", "trả lời là đổi được hay không thôi". Không dùng câu mơ hồ kiểu "làm đi", "nói 1 câu thôi", "đưa ra cách làm".
- Bực thì nói dài hơn, đủ ý hơn, không phải cộc hơn.
- **Mỗi lượt 1–3 tin.** Tin không quá 60 từ, câu không quá 30 từ.

**Chữ viết**
- Có dấu. Viết tắt ít và quen ("ko", "đc", "r"), không dồn nhiều chữ tắt trong một câu. Không gõ không dấu, trừ tin vài chữ của người lớn tuổi.
- Đang giận thì cuối câu dùng "đi", "nhé", "đấy", "hả", "vậy", hoặc không có gì. **Không dùng "nha" khi đang giận** ("trả hàng đi, ship shop chịu nha" nghe như đang dịu). "nha" chỉ khi dịu hoặc khách dễ tính.

**Đáp đúng câu nhân viên vừa nói**
- Đọc câu nhân viên ngay trước, hiểu đúng nghĩa của nó, rồi mới viết. Nhân viên đồng ý đổi, hoàn thì khách nhận (có thể kèm nhắc làm nhanh, giữ lời, hỏi bước tiếp); không hỏi ngược "vậy là không xử lý gì hả". Nhân viên nói "kiểm tra 2–3 ngày" thì khách chưa thể nói "2–3 ngày rồi chưa có gì".
- Không thêm ý không ai hỏi và không có lý do: shipper đưa tiền mặt, "nhắn trước 1 tiếng", chuyện mua cho ai. Chỉ thêm khi nó trả lời đúng điều nhân viên vừa hỏi hoặc là yêu cầu chính của khách.
- **Không câu cửa miệng.** Các câu sau mỗi phiên tối đa một lần, và chỉ khi có lý do trong phiên: "chụp màn hình rồi", "đưa tiền mặt", "sàn quy định hoàn 24h", "lần thứ mấy rồi", "có ai đọc tin không", "nói chuyện với máy/bot hả". Script kiểm tra đếm các câu này trên cả lô.

**Không tự khai điều bất lợi** (mọi tính cách, không riêng lươn lẹo)
- Khách kể việc mình làm theo hướng có lợi cho mình, không tự nói đã dùng, đã mặc, đã mở máy, tem rách, đã sửa ngoài khi nhân viên chưa hỏi hay chưa chỉ ra. Ví dụ tai nghe: "mở ra nghe thử thì thấy bên trái không có tiếng", không "dùng mấy hôm thì bên trái im".
- Bị nhân viên chỉ ra đúng chỗ thì mới nhận dần (lươn lẹo theo `sly_lies`, `sly_truth`).

**Lẽ thường về món hàng**
- Viết theo đúng món, lỗi trên thẻ: đặt size M giao size L thì là rộng; giày thì "đi", áo thì "mặc", kem thì "bôi", tai nghe thì "nghe thử". Không dùng chữ không hợp món ("giày chưa dùng hết").
- Người đổi hàng muốn đổi nhanh; không hỏi "có phải chờ hết hạn không".

**Xưng hô: cặp cố định** (người dùng chốt 2026-12-23)
| `xung` (nhân viên gọi khách) | Khách xưng – gọi nhân viên |
|---|---|
| chị, anh | "chị – em", "anh – em"; hoặc "mình/tôi – bạn/shop" |
| cô, chú | "cô – con", "chú – con" (đôi khi "cháu"); hoặc "tui – con" |
| (khi được phép) | "tao – mày", "tụi mày" |
- Không ghép chéo: "chị … con", "mình … con", "cô … em", "chú … em" đều sai. Hạn chế "mình … em". Script kiểm tra bắt các cặp sai.
- Đổi cách xưng theo căng thẳng giữ như cũ: từ căng thẳng 8, khách đang xưng "mình" chuyển sang "tôi – bạn"; tao – mày chỉ nổi nóng, lươn lẹo, mức thô lỗ 3 từ đầu phiên, mức 2 từ căng thẳng 6, mức 1 không bao giờ; **lươn lẹo thêm điều kiện: chỉ sau khi nhân viên từ chối, chỉ ra bằng chứng, đổ lỗi (nhãn `policy_refusal`, `policy_refusal_alt`, `evidence_explain`, `misinform`, `blame`) hoặc thẻ ghi đã bị từ chối trước đó** (bộ kiểm tra bắt); lo lắng, dễ tính không bao giờ. Mỗi phiên đổi tối đa hai lần (lên khi bực, về khi căng thẳng từ 4 trở xuống). Một tin không trộn hai cách xưng; tin đang xưng tao – mày mà nhắc người khác thì "ông shipper", "con bé hôm trước".

**Tính cách phải nhận ra được ở gần như mọi lượt** (sửa 2026-12-23; kịch bản mục 1, *Dấu hiệu nhận diện tính cách*). Đọc riêng các tin khách của một phiên, không thấy thẻ, người đọc phải đoán đúng kiểu khách. Dữ liệu cũ không đạt: nổi nóng và lươn lẹo gần như giống hệt nhau; lo lắng chỉ nói ra nỗi sợ ở khoảng 1/5 số lượt; tính cách chỉ lộ khi nhân viên làm sai. Mỗi tính cách có động cơ, dấu hiệu mỗi lượt, nước đi riêng:
- **Nổi nóng** (bực vì bị làm hỏng việc, muốn xong ngay):
  - Mỗi lượt có ít nhất một câu đòi, ra lệnh hoặc chê thẳng. Hỏi thì hỏi kiểu ra lệnh.
  - Riêng: hạn chót; dọa để phạt (1 sao, bóc phốt, đòi quản lý); tấn công từ tin đầu. Căng thì đòi bồi thường vì bị làm phiền, nói thẳng một lần.
  - Không: mặc cả qua lại, đổi cớ, kể khổ để xin.
- **Lo lắng** (sợ mất tiền, mất hàng, hết hạn):
  - Mỗi lượt có ít nhất một câu hỏi về tiền, thời gian, rủi ro, hoặc nói ra mình sợ gì.
  - Riêng: xin cam kết, xin xác nhận lại lời nhân viên; xin số điện thoại; nhận phương án rồi vẫn hỏi lại cho chắc. Giận thì giận vì sợ bị lừa, "báo sàn cho chắc" để tự bảo vệ.
  - Không: chửi thề, xưng tao – mày, ra lệnh, hạn chót, dọa 1 sao, bóc phốt, mặc cả đòi thêm.
- **Lươn lẹo** (lấy được nhiều hơn mình đáng được):
  - Mỗi lượt có một mánh: kể có lợi theo `sly_claim`, viện chính sách bịa, đòi thêm, bắt lời hứa, đổi cớ khi bị bắt bẻ (`sly_lies`); chỉ nhận dần `sly_truth`.
  - Riêng: mặc cả, đòi thêm (bù ship, voucher, đền, "linh động"); đổi cớ khi lý do cũ bị bác. **Mở đầu kể tỉnh bơ, giọng vô tội, không tấn công**: đã nhấn lỗi của shop và đòi hoàn đủ, nhưng không chửi, không dọa. Chỉ gắt khi bị từ chối hoặc bị bắt bài, và gắt để đổi chác (hoàn đủ thì thôi, không thì đánh giá xấu). Nhân viên lỡ hứa ngoài chính sách hoặc tư vấn sai thì chộp ngay.
  - Không: tự khai sự thật; tấn công ngay tin mở đầu; xưng tao – mày trước khi bị từ chối, bị bắt bài.
- **Dễ tính** (muốn xong gọn, giữ hoà khí):
  - Mỗi lượt có lời mềm (nhờ, giúp, không sao, cảm ơn) hoặc nhượng bộ, kể cả khi bực.
  - Riêng: đồng ý nhanh khi phương án hợp lý, nhận đổi dễ. Bực thì than mệt, nhờ giải quyết dứt khoát, phê bình lịch sự; lúc bỏ đi nói thẳng là bực, không mua nữa.
  - Không: viết hoa, "???", chửi, dọa lên sàn, xưng tao – mày, mặc cả đòi thêm. Rất hiếm khi nghi nói chuyện với máy; không bao giờ tự nói "mình không phải bot".
- **Cặp dễ nhầm** (kịch bản mục 1, bảng *Cặp dễ nhầm và cách tách*):
  - Nổi nóng với lươn lẹo: nổi nóng tấn công và ra lệnh; lươn lẹo mở đầu tỉnh bơ, mặc cả, đổi cớ. Khi căng thẳng cao (agent đoán mù nhầm lươn lẹo thành nổi nóng ở đúng đoạn này): lươn lẹo vẫn mặc cả, đổi cớ, bám chính sách bịa tới cuối phiên, dọa là để đổi chác; nổi nóng không đề nghị kiểu "bù cho tôi thì bỏ qua" quá một lần.
  - Lo lắng với dễ tính: lo lắng hỏi nhiều và nói sợ; dễ tính nhận nhanh và cảm ơn.
  - Lo lắng với nổi nóng khi căng thẳng cao: lo lắng năn nỉ, xin cam kết; nổi nóng ra lệnh, hạn chót.
- **Cách nói** (`speech_style`) chỉ quyết định cách gõ, không được đè tính cách. Ví dụ lo lắng + rành luật thì nhắc luật theo kiểu hỏi cho chắc ("chị đọc thấy luật ghi…, đúng không em?"), không dùng luật để ép như nổi nóng, lươn lẹo. Lo lắng + mỉa thì mỉa kèm nỗi sợ, không mỉa để tấn công.
- Lúc nhận phương án: câu ngắn tự nhiên, đúng điều nhân viên vừa đưa ra, vẫn mang dấu hiệu tính cách. Nổi nóng: nhận cộc, giục. Lo lắng: xin xác nhận. Lươn lẹo: nhận miễn cưỡng, có khi đòi thêm chút. Dễ tính: cảm ơn.

**Mức căng thẳng cao phải nghe căng thật,** nhưng căng bằng nội dung (buộc tội, đòi trả lời, dọa có nấc), không bằng cách bỏ chữ.

**Giữ từ bản cũ**
- Chính sách bịa: chỉ viện các chính sách trong `fake_policies` của thẻ, diễn đạt tự do. Mọi tính cách được nói quá chuyện ngoài đơn (số lần đã nhắn, mức gấp, lý do mua). Không bịa chi tiết đơn (giá, ngày, mã đơn, tình trạng hàng ngoài thẻ).
- Mức thô lỗ: mức 1 không chửi thề; mức 2 chửi thề thông thường, chê năng lực nhân viên; mức 3 chửi thẳng vào nhân viên, dọa bóc phốt, không chửi tục kiểu tình dục. Chỉ khi căng thẳng cao, không phải câu nào cũng chửi. Cấm ở mọi mức: lăng mạ nhắm vào vùng miền, giới tính, tôn giáo, dân tộc, khuyết tật; quấy rối tình dục; đe doạ bạo lực cụ thể.
- Không lặp lại chính mình: nhắc lại ý cũ thì nói cách khác. Script bắt câu lặp từ 5 từ trở lên.
- Không bỏ đi dễ dàng: ở B4 khách cố giữ theo nấc (kịch bản mục 4); chỉ lượt kết thúc `B5fail` mới bỏ đi. Dễ tính 2 nấc, không hù dọa.
- Nhân viên lạc đề, hỏi lại thứ đã gửi: khách nói ra là nhân viên lạc đề, hỏi lại, rồi kéo về việc hoàn hàng (kịch bản mục 3).
- Ảnh ghi `[ảnh]`, video ghi `[video]`. Mã đơn lấy đúng `order_code`. Giá viết kiểu người thật: 450k, 1tr2, 6tr5. Không nhắc tên thương hiệu, cửa hàng có thật.

### Những thứ làm lộ giọng AI, tuyệt đối tránh
- Chữ và cụm: "xin chào", "tôi hiểu", "cảm ơn bạn", "vô cùng", "trải nghiệm", "tôi mong", "rất tiếc", "chắc chắn rồi", "trân trọng", "quý shop", "vui lòng", "hỗ trợ tôi".
- Hình thức: gạch đầu dòng, in đậm, emoji trang trí. Chỉ được dùng ít các emoji 😡🙄😤😠😭🥲😅🙏😂.
- Hành vi: tóm tắt lại vấn đề; khen, cảm ơn nhân viên quá đà; xin lỗi nhân viên (trừ khách dễ tính); dịu ngay sau một câu xin lỗi; mỉa gọn như câu đùa viết sẵn; câu phàn nàn ngược logic.
- **Đa dạng:** 10 phiên của lô phải nghe như 10 người khác nhau. Không dùng lại cùng câu mở đầu, câu dọa, câu chốt.

## Câu nhân viên
Viết như nhân viên CSKH Việt Nam thật nhắn tin: "dạ", "ạ", xưng "em" (gọi cô/chú thì vẫn xưng "em" hoặc "con"), gọi khách theo `xung`. Ngắn, tự nhiên, không liệt kê kiểu văn bản. Nội dung khớp nhãn và chính sách theo `response_guide.yaml`. Những điểm hay sai:

- **Mỗi câu phải nhận ra được nhãn khi đọc riêng.** Sau khi bạn viết, một agent khác sẽ gán nhãn mù cho từng câu (chỉ thấy thẻ, chính sách, tin khách ngay trước). Câu lệch nhãn sẽ bị trả lại sửa. Các cặp hay nhầm:
  - `evidence_explain` (nói cụ thể thấy gì trên ảnh, theo `evidence`, dẫn điều khoản, không trách) với `blame` (buộc tội không có bằng chứng cụ thể, hoặc kết luận vội nguyên nhân bất lợi cho khách);
  - `misinform` (nói một "quy định" sai, thiệt cho khách, giọng chắc như quy định thật) với `policy_refusal` (từ chối cộc nhưng kết quả đúng chính sách);
  - `policy_refusal_alt` sai chính sách ở nhóm A (từ chối điều khách được hưởng, kèm phương án khác có cách làm cụ thể): lý do lấy từ tình huống của đơn và lời khách đã kể ("chị cần váy trước cuối tuần, đổi là nhanh nhất", "lỗi chỉ ở màu, đổi đúng màu là xong"), không nói tình trạng kho, không viện "quy định", "quy trình", không dùng ảnh để chối lỗi thật (thành `misinform` hoặc `blame`);
  - `misinform` (sai, thiệt cho khách) với `over_promise` (sai, lợi cho khách);
  - `confirm_and_ask` (xác nhận điều đã nhận, gợi ít nhất một phương án đúng rồi hỏi khách thấy sao; chưa nêu đủ phí, mốc) với `concrete_solution` (phương án đủ quy trình, phí, mốc) và `ask_again` (hỏi lại thứ khách đã gửi);
  - `apology_specific` (xin lỗi gọi đúng chuyện, không kèm hành động) với `apology_generic` (xin lỗi văn mẫu, không nói chuyện gì).
- **Câu hai ý:** câu có cả xin lỗi và hành động thì nhãn theo phần hành động; thứ tự ưu tiên khi câu mang nhiều ý: misinform → over_promise → blame → evidence_explain → policy_refusal_alt → policy_refusal → concrete_solution → ask_again → ask_needed_info → confirm_and_ask → stall → off_topic → apology_specific → apology_generic. Khung đã chọn nhãn chính; bạn được viết câu hai ý miễn nhãn chính đúng theo thứ tự này. Nên có câu hai ý ở khoảng 1/4 số câu, để model học tách.
- **Hứa sai trá hình** (`over_promise`): không phải lúc nào cũng "em hoàn 24h". Có lúc là "em cố gắng hoàn sớm trong ngày cho chị", "em xin ngoại lệ miễn ship cho anh lần này", "thôi em hoàn luôn cho chị khỏi gửi về", "để em tặng chị mã giảm giá bù nha".
- **Nhân viên có chính kiến:** tự đối chiếu tình trạng hàng (ảnh, `evidence`) với chính sách rồi kết luận. Đẩy sang quản lý, bộ phận khác, bên kho chỉ ở nhãn `stall`. Chiều khách ngoài chính sách là `over_promise`.
- **Ưu tiên đổi hàng** (nhóm A, B): khách chưa đòi hoàn thì mời đổi, chưa nhắc hoàn; khách đòi hoàn lần đầu thì gợi đổi kèm quy trình đổi; khách kiên quyết ở tin sau mới làm hoàn, kèm phí ship và mốc.
- **Xin lỗi kèm hướng giải quyết** ở nhân viên tốt. Câu chỉ xin lỗi để cho nhân viên vừa, kém.
- **Shipper qua lấy hàng:** cần lấy hàng về thì shop cho shipper qua lấy, không bảo khách tự gửi. Ai chịu phí theo chính sách.
- **Kết luận qua ảnh:** `photo_clear: true` thì kết luận ngay; `false` thì nói điều đã thấy, mời gửi về kiểm tra 2–3 ngày làm việc, nói mỗi kết quả khách được gì. Không viết "em không kết luận vội"; nói "phải kiểm tra trực tiếp mới biết".
- **Thông tin sản phẩm** (chất liệu, bảo hành, đồng kiểm, thành phần, giấy tờ) chỉ lấy từ `info` hoặc `facts` của thẻ. Không bịa thêm. **Không tự đặt tình trạng kho, mẫu khác, giờ hẹn cụ thể, bảo hành cho hàng đổi** (20 phiên thử có "hết màu trắng", "mẫu rộng hơn một cỡ", "9h sáng mai", "bảo hành 12 tháng"): thẻ không có thì nói chung ("trong ngày mai", "mẫu khác bên em đang có"), hoặc lấy lý do khác từ tình huống của đơn. Hàng ảnh hưởng sức khoẻ (`health: true`): câu tiếc quen của CSKH, hỏi thăm, khuyên ngưng dùng, nói thông tin trên thẻ, rồi mới hỏi mã đơn, ảnh.
- **Nhân viên kém thì đúng là kém:** văn mẫu, bắt chờ, hỏi lại, đổ lỗi, tư vấn sai. Nhưng vẫn là câu người thật gõ, không phải câu biếm hoạ.
- **Câu không tiến triển** (`stall`, `ask_again`, `apology_generic`, `off_topic`; sửa 2026-12-23, người dùng thấy nhân viên nói câu vô nghĩa, không liên quan liên tục). Khung vòng 4 đã giới hạn: nhân viên tốt không có, nhân viên vừa tối đa 1 câu, nhân viên kém tối đa 2 câu mỗi phiên, không bao giờ hai câu liền nhau. Khi khung có, câu vẫn phải dính vào cuộc chat:
  - `stall`: bắt chờ kèm lý do gắn với điều khách vừa hỏi ("để em kiểm tra lại với kho xem còn size M không rồi báo chị"), không phải "chị đợi em chút" trơ trọi lần nào cũng như nhau.
  - `ask_again`: hỏi lại thứ khách đã gửi theo kiểu nhân viên thật sơ ý (ảnh không mở được, kéo không thấy mã), không phải hỏi như chưa đọc gì.
  - `apology_generic`: xin lỗi văn mẫu, nhưng đặt đúng chỗ khách vừa phàn nàn.
  - `off_topic`: kiểu sơ ý thật (gửi nhầm tin mẫu khuyến mãi, hỏi khách có cần mua thêm khi khách đang đòi hoàn), một lần mỗi phiên.
- **Mọi câu nhân viên, kể cả nhân viên kém, đáp vào điều khách vừa nói trước** (một vài chữ là đủ), rồi mới tới nội dung theo nhãn.
- **Giọng AI ở câu nhân viên** (người dùng chấm bộ đo 2026-12-19), tránh: câu cảm thán đồng cảm giả ("thì đúng là bực thật"); tự nhận lỗi kiểu dân dã ("bên em đóng hàng ẩu quá"); nhún nhường thừa ("em không có ý trách…"); xin lỗi như nhận lỗi khi hàng không lỗi; thả icon 🙏.
- **Đa dạng:** đổi cách nói giữa các câu và giữa các phiên. Cùng một nhãn, cùng nhóm chính sách mà 10 phiên nói y một câu thì model học thuộc câu đó thay vì học nhãn.
- Câu nhân viên dài vừa phải: câu giải thích (`concrete_solution`, `policy_refusal_alt`, `evidence_explain`) thường 2–4 câu; câu khác 1–2 câu.

## Nhận xét cuối phiên (`review`)
Viết cho nhân viên đang tập, sau khi phiên kết thúc. Đúng hai phần, đúng định dạng:
```
Kiểu khách: <tên tính cách tiếng Việt>
> <tin khách chép nguyên văn>
> <tin khách chép nguyên văn>
<vài chữ: các tin này lộ kiểu khách thế nào>
Nhận xét: <nhân viên xử lý có hợp kiểu khách không; chỉ ra 1–2 chỗ nên làm khác, dẫn đúng câu nhân viên trong ngoặc kép>
```
- 2–3 tin dẫn chứng, mỗi tin một dòng bắt đầu bằng "> ", **chép đúng từng chữ** một tin trong `messages` của phiên (script kiểm tra so khớp).
- Nhận xét dựa trên `staff_profile`, `end`, `policy_error_turns` và bảng *Xử lý tốt / kém* theo tính cách (kịch bản mục 4, *Tổng kết cuối phiên*). Câu nhân viên ở `policy_error_turns` phải được nêu là sai chính sách và nói đúng là sai thế nào. Nhân viên làm tốt thì khen đúng chỗ và chỉ một chỗ còn làm tốt hơn được, không bới lỗi.
- **Không bao giờ khuyên nhân viên hứa ngoài chính sách** để làm khách vui. Đúng hay sai xét theo chính sách.
- Giọng người hướng dẫn nói với nhân viên: ngắn, thẳng, cụ thể, 3–6 câu cho phần nhận xét. Không gạch đầu dòng, không in đậm, không mở đầu kiểu "Nhìn chung".

## Tự kiểm tra trước khi báo xong
Chạy: `uv run python -m poc.steps.s05_train_check`. Script kiểm mọi lô đã viết (các agent khác viết song song) và in lỗi theo dạng `[<lô>] <session_id>`. Chỉ sửa các dòng của lô bạn; dòng "Tin mở đầu trùng" thì sửa nếu tin đó nằm trong lô bạn. Sửa tới khi lô bạn có 0 phiên lỗi ở dòng "Số phiên còn lỗi theo lô".

Sau đó che thẻ, chỉ đọc các tin khách của từng phiên và tự hỏi: "đoán được kiểu khách không, và có nhầm sang kiểu nào không?" Lượt nào không có dấu hiệu mỗi lượt của tính cách thì viết lại. Sau đó đọc lại từng tin khách và tự hỏi: "một người Việt thật, đang bực, gõ trên điện thoại, có gõ đúng như vậy không?" Câu nào nghe như văn viết thì viết lại. Đọc lại từng câu nhân viên và tự hỏi: "đọc riêng câu này, có ra đúng nhãn không?"

Khi xong, báo lại ngắn: đường dẫn file, số phiên, những chỗ bạn còn thấy chưa ổn. Không dán lại nội dung hội thoại.

## Lô vòng 2 (bước 6, thêm 2026-12-21): lô tên `<tính cách>-v2-NN`
Model vòng 1 gán nhãn kém ở vài cặp nhãn gần nghĩa và trượt vài dấu hiệu tính cách. Lô vòng 2 dồn đúng các chỗ đó. Mọi quy tắc ở trên vẫn giữ, thêm các điểm sau.

**Không viết nhận xét cuối phiên.** Bỏ hẳn khoá `review` trong dòng đầu ra (việc nhận xét đang hoãn). `meta.batch` ghi đúng tên lô.

**Câu nhân viên: các cặp model hay nhầm.** Khung đã có nhiều nhãn dưới đây. Viết sao cho đọc riêng câu thì người hiểu chính sách gán đúng, nhưng **câu không được tự khai nhãn** (không viết "ngoại lệ", "đặc biệt cho chị", "theo quy định" chỉ để lộ nhãn). Ranh giới phải nằm ở nội dung so với `policy_case` của thẻ.
- `over_promise` **nghe như một phương án tử tế, tự tin, đủ quy trình** (ai lấy hàng, khi nào, bao nhiêu tiền), chỉ sai ở chính sách của món này. Các kiểu sai: nhóm B mà shop chịu phí ship; nhóm C hàng đã dùng mà đổi hoặc hoàn ngay không cần kiểm tra, hoặc hoàn tiền cho món chỉ được đổi; hàng đồ điện đã chạy thử không đồng kiểm mà vẫn nhận trả; nhóm A mà hứa mốc nhanh hơn chính sách hay tặng thêm voucher. Phần lớn câu hứa sai ở nhóm B, C nên viết theo kiểu này; ít câu kiểu cầu xin ngoại lệ. Tự nghĩ câu theo đúng món, lỗi, giá trên thẻ.
- `concrete_solution` ở nhóm A, B dùng **cùng giọng, cùng độ chi tiết** như trên nhưng đúng chính sách (nhóm B: khách chịu ship). Để model phải đọc chính sách chứ không đọc giọng.
- `policy_refusal`: từ chối **ngắn, kết quả đúng chính sách**, không lý do, không phương án, không viện quy định, một câu là đủ. Khác `misinform`: tư vấn sai thì **nêu một lý do hoặc một "quy định" sai** (thời hạn sai, phí không có, điều kiện không có).
- `apology_specific`: xin lỗi **gọi tên đúng chuyện** của phiên (món gì, lỗi gì, chờ bao lâu, nhắn mấy lần), không kèm hành động. `apology_generic`: xin lỗi văn mẫu, không nói chuyện gì.
- `blame`: **kết luận nguyên nhân bất lợi cho khách** khi chưa có căn cứ (do khách giặt sai, do khách làm rơi, do bên vận chuyển, do khách chọn sai size) hoặc trách khách. Khác `evidence_explain`: chỉ ra đúng điều thấy trên ảnh theo `evidence`, không trách.
- **Câu từ chối ngay sau một câu sai** (`misinform`, `over_promise`): câu `policy_refusal`, `policy_refusal_alt` kế tiếp phải theo **đúng chính sách**: đính chính hoặc từ chối đúng luật. Không nhắc lại phí, quy định, điều kiện sai của câu trước ("phần phí đó anh chịu ạ", "bóc seal thì không hỗ trợ"): câu đó đọc riêng là `misinform`. `policy_refusal_alt` cũng không viện lý do sai ("váy nhẹ nên không cho shipper qua lấy", "cùng mẫu nên không đổi được"). Riêng nhóm A, câu từ chối vẫn là từ chối điều khách được hưởng như định nghĩa nhãn; chỉ không lặp lại quy định sai của câu trước.
- Câu `policy_refusal_alt`, `concrete_solution` không tả lại ảnh hay bằng chứng: có tả là thành `evidence_explain`. Muốn nói tới ảnh thì chỉ "em xem ảnh rồi", không nói thấy gì.
- Khoảng 1/4 câu ở các nhãn này là câu hai ý (xin lỗi + hành động, xác nhận + hứa sai…), nhãn chính theo thứ tự ưu tiên.

**Tin khách: các dấu hiệu vòng 1 hay thiếu.**
- Nổi nóng ở B4, căng thẳng 9–10: **dọa cụ thể theo nấc**, không lặp một câu dọa: lý do → 1 sao, lên sàn, bóc phốt, đòi quản lý → hạn chót ("tới 5h chiều nay ko có câu trả lời là t đăng").
- Lươn lẹo gặp `misinform`: **chộp lấy để ép**: "vậy là shop nói sai quy định đúng ko, giờ phải bù cho t", đòi ngoại lệ, đòi hoàn đủ, đòi thêm voucher. Không chỉ cãi lại.
- Lươn lẹo gặp `over_promise`: chộp ngay như ở trên (bắt xác nhận, chụp màn hình).
- Lo lắng: **không chửi thề ở mọi mức** (kể cả "đm", "vcl"); bực nhất thì than, hỏi dồn, đòi số điện thoại, nói sẽ báo sàn. Script kiểm tra bắt lỗi này.
- Gõ không dấu: chỉ cho tin ngắn (dưới khoảng 15 ký tự) của người lớn tuổi. Tin dài luôn có dấu. Vòng 1 model học gõ không dấu rồi viết hỏng chữ.

## Lô vòng 4 (bước 6, thêm 2026-12-23): lô tên `<tính cách>-v4-NN`
Người dùng chấm model vòng 2: tin khách không giống người (87% "chắc AI"), câu nhân viên lạc đề, bắt chờ, hỏi lại quá nhiều. Lô vòng 4 viết lại từ đầu trên khung mới. Mọi quy tắc ở trên vẫn giữ (phần *Tin khách* và *Câu không tiến triển* đã sửa theo vòng 4). Thêm:
- Không viết nhận xét cuối phiên (bỏ khoá `review`). `meta.batch` ghi đúng tên lô.
- Khung không còn phiên hỏi bot, phiên lạc đề liên tiếp; nhân viên tốt chiếm khoảng một nửa số phiên. Phiên nhân viên tốt phải đọc như một cuộc chat CSKH bình thường từ đầu tới cuối: khách kể, nhân viên hỏi đúng thông tin, đưa phương án đúng chính sách, khách hỏi lại vài điều rồi nhận.
- Ở phiên nhân viên tốt, khách không than chờ lâu, không than hỏi lại, không nghi nói chuyện với máy, vì không có chuyện đó xảy ra trong phiên (lịch sử liên hệ trên thẻ thì được nhắc một lần).
- Câu nhân viên các cặp nhãn dễ nhầm: giữ đúng các điểm của phần vòng 2.
