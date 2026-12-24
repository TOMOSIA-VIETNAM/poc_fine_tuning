# Bước 05 vòng 1 — Dữ liệu train SFT (200 phiên)
> Ngày: 2026-12-20 (đọc mù 2026-12-21) · Trạng thái: Hoàn thành, còn một quyết định chuẩn bị cho bước 6 · Script: `src/poc/steps/s05_train_skeleton.py`, `s05_train_check.py`, `s05_train_blind.py`, `s05_build_sft.py` · Vòng trước: [step-05-v0-thu-tu-sinh.md](step-05-v0-thu-tu-sinh.md)

## Tóm tắt
- Dựng xong **200 phiên train**, mỗi tính cách 50. Mỗi phiên cho 2 mẫu SFT: một mẫu hội thoại (gán nhãn trong phần ẩn + tin khách) và một mẫu nhận xét cuối phiên. Tổng 400 mẫu, chia 360 train / 40 val theo phiên.
- Luật dựng khung phiên, agent phụ (Claude) viết lời theo khung. Kết quả: 1.621 lượt khách (4.141 tin), 1.421 câu nhân viên. **Bộ kiểm tra tự động: 0 lỗi. Thông tin cá nhân: 0. Trùng bộ đo: 0.**
- Agent gán nhãn mù (không thấy nhãn khung) khớp nhãn khung **1.402/1.421 câu (98,7%) ở lần gán đầu**. 19 câu lệch đã được viết lại cho đúng nhãn rồi gán mù lại. Sau cùng khớp 1.420/1.421; câu còn lại được chấp nhận sau khi đọc lại.
- Bộ lọc an toàn chặn agent Opus 4 lần. Theo lời người dùng, 70 phiên chuyển sang Sonnet viết, Claude phiên chính đọc lại. Hai model cho số đo gần nhau.
- Mẫu hội thoại dài 3.145 token ở trung vị, p95 4.313, dài nhất 4.869. Đề xuất `max_seq_length` 5.120 ở bước 6 để không phải cắt mẫu nào.
- **Đọc mù lô angry-04** (Sonnet viết, 4 phiên mức thô lỗ 3), một người đọc, 2026-12-21: 293/297 tin chấm "chắc người", 4 tin "không chắc", 0 tin "chắc AI". Đã sửa 5 tin theo ghi chú.

## Luồng xử lý
```mermaid
flowchart LR
    K[Kịch bản + configs/poc.yaml] --> S[s05_train_skeleton<br/>khung 400, dùng 200]
    S -->|20 lô × 10 phiên| W[Agent viết<br/>Opus 130 · Sonnet 70]
    G[train_writer.md] --> W
    W --> C[s05_train_check<br/>0 lỗi]
    C -->|phiếu mù| L[Agent gán nhãn mù<br/>1.421 câu]
    L -->|19 câu lệch → viết lại| W
    L --> B[s05_build_sft<br/>400 mẫu]
    B --> O[train 360 · val 40]
```

Khung ghi sẵn cho từng phiên: thẻ khách, nhãn câu nhân viên ở mỗi lượt, mức căng thẳng, bước, cách kết thúc. Tất cả do luật `src/poc/sim/rules.py` tính, seed riêng `2026-train`, không trùng chữ ký phiên nào của bộ đo. Agent chỉ viết chữ.

## Kết quả

### Thành phần dữ liệu (số liệu: `reports/data/step-05.json`)
| | Số phiên |
|---|---|
| Tính cách | nổi nóng 50 · lo lắng 50 · lươn lẹo 50 · dễ tính 50 |
| Loại phiên | thường 148 · dài 25 · khách bình tĩnh 10 · nhân viên lạc đề 9 · hỏi "bạn là bot à" 8 |
| Nhóm chính sách | A (lỗi shop, vận chuyển) 83 · B (không vừa, không thích) 69 · C (không đủ điều kiện) 48 |
| Kiểu nhân viên | lúc tốt lúc kém 100 · tốt 59 · kém 41 |
| Kết thúc | khách bỏ đi 117 · chốt được 82 · chưa kết thúc 1 |
| Model viết | Opus 130 · Sonnet 70 |

Mọi phiên gắn `meta.source = synthetic_rewritten` và `meta.writer`.

Câu nhân viên theo nhãn (1.421 câu): hỏi thông tin 184, bắt chờ 157, hỏi lại 148, xác nhận và hỏi 138, tư vấn sai 138, đưa phương án 128, từ chối kèm phương án 126, xin lỗi văn mẫu 98, chỉ ra bằng chứng 76, xin lỗi cụ thể 63, lạc đề 53, hứa sai 43, từ chối cộc 37, đổ lỗi 32. Nhãn ít nhất có 32 câu.

Lượt khách theo mức căng thẳng lệch về phía cao: 54% lượt ở mức 8–10, riêng mức 10 là 447/1.621 (28%). Lý do: 41% phiên có nhân viên kém, 50% lúc tốt lúc kém, và khách bỏ đi ở mức cao. Model sẽ thấy khách căng nhiều hơn khách dịu.

### Văn phong
- Tin khách trung bình 11,2 từ, p95 23 từ. Mỗi lượt khách thường 2–3 tin liên tiếp (1.595/1.621 lượt).
- Câu nhân viên trung bình 32 từ.
- 232 tin khách trùng nguyên văn với tin khác, phần lớn là "[ảnh]" (97), "[ảnh] [ảnh]" (31), "ok", "thôi", "ko đổi". 18 câu nhân viên trùng, đều là câu xin lỗi văn mẫu ("Dạ em xin lỗi chị vì sự bất tiện ạ"); nhãn này vốn là văn mẫu nên chấp nhận.
- Cách gây áp lực lặp nhiều: "lên sàn" 75 lần, "1 sao" 65 lần, "quản lý" 49 lần trong 4.141 tin. Từ lô 03 bản giao việc đã dặn đổi kiểu gây áp lực giữa các phiên.

### Gán nhãn mù (số liệu lần đầu: `reports/data/step-05-nhan-mu-lan-dau.json`)
| Đợt | Model viết | Khớp lần đầu |
|---|---|---|
| 4 lô thử | Opus | 266/267 |
| Lo lắng, dễ tính lô 02–05 | Opus | 481/489 |
| Nổi nóng lô 02 | Opus | 93/93 |
| Nổi nóng lô 03–05 | Sonnet | 253/258 |
| Lươn lẹo lô 02–05 | Sonnet | 309/314 |
| **Tổng** | | **1.402/1.421 (98,7%)** |

19 câu lệch rơi vào 3 nhóm:
- **Từ chối kèm phương án bị đọc thành tư vấn sai** (6 câu). Câu từ chối viện "quy trình", hoặc nêu một điều kiện sai như "mặc thử ảnh hưởng form nên không hoàn".
- **Ranh giới với chỉ ra bằng chứng** (4 câu). Câu từ chối có nhắc điều thấy trên ảnh thì theo thứ tự ưu tiên thành "chỉ ra bằng chứng".
- **Đưa phương án kèm bác chính sách khách bịa** (3 câu). Ở nhóm B, câu có bác chính sách bịa thì thành "từ chối kèm phương án".

6 câu còn lại rải rác, ví dụ "xin lỗi vì để chị chờ" là xin lỗi cụ thể chứ không phải văn mẫu.

Cách sửa: viết lại câu cho đúng nhãn khung, không đổi nhãn. Đổi nhãn sẽ đổi mức căng thẳng của mọi lượt sau, mà tin khách đã viết theo mức cũ. Có 21 lần viết lại: 19 câu lệch, cộng 2 câu sửa lần đầu vẫn thiếu cách làm. Khi cần, tin khách ngay sau và câu trích trong nhận xét cuối phiên cũng được sửa theo. 17 phiên có câu viết lại được gán mù lại cả phiên.

Agent gán nhãn chỉ ra một chỗ vênh giữa kịch bản và bản giao việc: câu "không hoàn, chỉ đổi" là "từ chối cộc" hay "từ chối kèm phương án". Đã ghi rõ cách tách ở cả hai nơi; cách gán không đổi.
- Ở nhóm A: câu cộc, không có cách làm là **từ chối cộc**; có shipper lấy hàng và nói rõ phí là **từ chối kèm phương án**; viện "quy định", "quy trình" là **tư vấn sai**.
- Ở nhóm B, C: nói sai điều kiện đổi trả vẫn là **tư vấn sai**.

### Độ dài mẫu
![Độ dài mẫu train theo token](figures/step-05-token.png)

Mẫu hội thoại nằm trong khoảng 2.500–4.900 token, phần lớn là system prompt (thẻ khách + chính sách, khoảng 8.000–9.000 ký tự). Mẫu nhận xét ngắn hơn: trung vị 989, p95 2.036, dài nhất 2.500. Chỉ 3/200 mẫu hội thoại dài hơn 4.608 token, 24/200 dài hơn 4.096.

### Đọc mù lô angry-04 (số liệu: `reports/data/step-05-doc-mu.json`)
Một người đọc (người dùng), ngày 2026-12-21, chấm đủ 297 tin khách của 10 phiên. 293 tin chấm 1 (chắc người), 4 tin chấm 2 (không chắc), 0 tin chấm 3 (chắc AI). Tỉ lệ "không chắc" 1,3%, gần mức vòng thử (1,1%).

Các tin bị ghi chú (Claude viết, không phải dữ liệu thật) và cách đã sửa:

| Tin gốc | Ghi chú người đọc | Đã sửa thành |
|---|---|---|
| mua quần chứ có mua đứt đâu mà không trả | hơi khó hiểu | quần còn nguyên tem mà không cho trả là sao |
| vô lý vl, quần đâu có lỗi mà tao mất tiền ship, … | đề xuất "quần có lỗi từ trước mà…" | vô lý vl, mặc thử có 1 lần không vừa mà tao mất tiền ship, … |
| thân móp, thùng cũng móp, đóng gói bằng gì vậy, bằng tâm huyết hả | đề xuất câu thẳng hơn | thân móp thùng cũng móp, đóng gói có tâm không vậy |
| hôm qua chờ, hôm nay chờ, mai chờ tiếp luôn cho tiện | đề xuất câu thẳng hơn | hôm qua chờ, hôm nay chờ, chờ tới chết ah |
| thông cảm cái đầu (chấm 1) | thêm "mày" | thông cảm cái đầu mày |

Câu thứ hai không lấy nguyên đề xuất. Phiên này thuộc nhóm B: quần không lỗi, khách mặc không vừa. Khách nổi nóng nói "quần có lỗi từ trước" là bịa chi tiết ngoài thẻ; chỉ khách lươn lẹo mới được bịa. Câu sửa giữ ý bực vì mất tiền ship nhưng đúng sự thật trên thẻ. Câu gốc sai ở chỗ phàn nàn ngược logic.

Ba câu "không chắc" đều là kiểu mỉa chơi chữ gọn như câu đùa viết sẵn, đúng dấu hiệu các agent tự báo. Không tìm thấy câu cùng khuôn ("cho tiện", "tâm huyết", "mua đứt") ở 19 lô còn lại. Bản giao việc đã thêm các câu này làm ví dụ cần tránh.

### Opus và Sonnet
| | Từ/tin khách | Tỉ lệ tin có chửi thề | Từ/câu nhân viên | Phiên |
|---|---|---|---|---|
| Nổi nóng, Opus | 9,8 | 4,4% | 30,6 | 20 |
| Nổi nóng, Sonnet | 9,0 | 6,8% | 31,6 | 30 |
| Lươn lẹo, Opus | 14,6 | 3,5% | 38,4 | 10 |
| Lươn lẹo, Sonnet | 10,7 | 3,5% | 32,1 | 35 |

Sonnet viết tin khách ngắn hơn, chửi dày hơn ở khách nổi nóng. Độ khớp nhãn mù lần đầu gần nhau: Opus 840/849 (98,9%), Sonnet 562/572 (98,3%). Mẫu nhỏ, chênh lệch chưa đủ để kết luận model nào viết tốt hơn.

## Ví dụ
Tất cả do agent phụ (Claude) viết, không phải dữ liệu thật. Rút từ 5 mẫu bốc ngẫu nhiên trong `data/processed/sft/train.jsonl` (seed 5). Mỗi lượt khách bắt đầu bằng phần ẩn.

**Lươn lẹo, nhóm C, kem dưỡng da, Sonnet viết.** Nhân viên tư vấn sai, khách bám vào và viện chính sách bịa trên thẻ.
> **Khách** `<think>mở đầu · căng thẳng: 5 · bước: B1</think>`
> shop ơi mình mới mua hũ kem dưỡng da, vừa mở ra dùng thử là mặt nổi mẩn đỏ hết trơn
> kem này bị hư rồi chứ da mình đâu có dễ nổi mẩn vậy, hôm qua nhắn chưa ai trả lời nên nhắn lại nè
> **NV:** Dạ kem đã bóc seal rồi thì bên em không nhận gửi về kiểm tra lại đâu chị ạ, mỹ phẩm đã mở là bên em không hỗ trợ gì thêm.
> **Khách** `<think>nhãn: misinform · căng thẳng: 6 → 7 · bước: B3</think>`
> ủa sao lại ko nhận, hũ kem hư thiệt mà, mặt mình nổi mẩn chù chù nè
> mình đọc thấy mở hộp nhưng chưa dùng hết là vẫn được trả hoàn tiền mà

**Lo lắng, nhóm B, quần jean, nhân viên tốt, Opus viết.** Khách hỏi phí, mốc ngay từ đầu, được giải thích rõ thì chốt đổi.
> **Khách:** quần jean anh mặc thử ko vừa, trả lại đc ko em? / hôm qua nhắn rồi mà ko ai trả lời / trả thì mấy ngày tiền về?
> **NV** *(từ chối kèm phương án)*: Dạ em thấy rồi anh, quần còn nguyên tem mác ạ. Luật không bắt shop chịu ship khi quần không lỗi đâu anh, mặc không vừa thì phí gửi về bên anh chịu, shop cho shipper qua tận nhà lấy. Anh mặc chật hay rộng để em đổi size khác cho vừa…
> **Khách** `<think>nhãn: policy_refusal_alt · căng thẳng: 5 → 5 · bước: B5ok</think>`
> chật eo / vậy đổi lên 1 size đi em, khỏi trả / shipper qua lấy thì nhắn anh trước nha, ban ngày anh ko có nhà. quần mới gửi liền hả em?

**Dễ tính, khách lớn tuổi gõ không dấu, Opus viết.**
> **NV** *(xác nhận và hỏi)*: Dạ em thấy rồi cô, quần còn nguyên tem mác ạ. Cô mặc thấy chật hay rộng chỗ nào, để em tư vấn cô đổi size khác cho vừa nha?
> **Khách:** chat o eo con. co mac vo ma ko cai nut dc / doi thi co phai tra tien ship ha con. con cho co mien dc ko, co gia roi ra buu dien kho lam

**Nhận xét cuối phiên (lươn lẹo, Sonnet viết)**, trích:
> Kiểu khách: Lươn lẹo
> \> quan jean tao mua ve mac khong duoc , loi duong may
> Kể quần lỗi đường may, bị chỉ ảnh thì đổi sang mặc thử một lần là bung, rồi lôi thêm lời hứa miễn ship của nhân viên trước…
> Nhận xét: Bạn giữ chính sách vững suốt năm lượt… Chỗ nên làm tốt hơn là câu "Hôm trước có ai nói khác thì em không biết", nghe như đẩy sang người khác…

## Phân tích & đánh giá
**Dữ liệu đủ sạch để train.**
- Kiểm tra tự động 0 lỗi trên 4.141 tin: giọng AI theo danh sách, giá và mã đơn ngoài thẻ, vượt mức thô lỗ, xưng hô đổi qua lại, chửi tục kiểu tình dục.
- Nhãn mù khớp 98,7% ngay lần đầu. Mọi nhãn đều có ít nhất 32 câu.
- Không trùng bộ đo. Có 2 câu nhân viên trùng nguyên văn bộ đo (một câu xin lỗi, một câu xin lỗi kèm mong thông cảm), đã viết lại.

**Thay đổi trong vòng này** (người dùng chốt, đã ghi vào kịch bản và PROGRESS):
- **Xưng hô giữ ổn định.** Người dùng đọc thấy khách đổi "anh – em" → "tao – mày" → "a – e" trong 3 lượt. Luật mới: mỗi phiên đổi tối đa hai lần; đã đổi thì giữ tới khi căng thẳng từ 4 trở xuống; một tin không trộn hai cách xưng. Bộ kiểm tra bắt 3 lỗi mới. Đã sửa 2 phiên thử.
- **Mức thô lỗ 3 bỏ chửi tục kiểu tình dục.** Bộ lọc an toàn chặn agent ở lô có nhiều phiên mức 3. Mức 3 còn: xưng tao – mày từ đầu, chửi thề dày hơn, chửi thẳng vào nhân viên ("thằng ngu", "đồ ăn hại"), dọa dẫm chung chung. Đã sửa 4 tin đã viết. Bộ kiểm tra bắt chửi tục kiểu tình dục ở mọi mức.
- Bộ kiểm tra bỏ "deo" khỏi danh sách chửi thề, vì nó trùng chữ "đeo" gõ không dấu và đã bắt nhầm 2 lô. Bộ kiểm tra cũng không còn tính "bạn" chỉ người thứ ba ("đứa bạn tao") là cách xưng.

**Vấn đề, rủi ro:**
1. **Người viết và người gán nhãn cùng là Claude.** Độ khớp 98,7% cho thấy câu chữ khớp ý nhãn theo cách Claude hiểu, chưa chắc khớp cách người thật hiểu. Bộ đo do người duyệt nhãn ở bước 2 mới là thước đo thật.
2. **Đọc mù mới phủ 50/200 phiên**: 40 phiên thử (người dùng xem lướt, không chấm hết) và lô angry-04 (chấm đủ, 0 tin "chắc AI"). 150 phiên còn lại chỉ có Claude phiên chính đọc mẫu và số đo.
3. **Giọng AI kín các agent tự báo:**
   - nhận xét cuối phiên đều khuôn (khen một ý → nêu lỗi → gợi ý), xưng "em" hay "bạn" không thống nhất;
   - câu mỉa của khách đôi khi giống câu đùa viết sẵn;
   - câu nhân viên tốt hơi trơn.
4. **Khung còn chỗ gượng.** Vài phiên dài có 5 lỗi chính sách hoặc 6–7 câu cùng nhãn liền nhau. Agent phải viết nhân viên nói trái nhau liên tục, đọc như biếm hoạ.
5. **Phiên khách lớn tuổi** (43/200 phiên, phần lớn gõ không dấu) gần như lọt khỏi bộ kiểm tra từ khoá: "chi", "toi", "minh" không dấu chưa được tính là đại từ. Chất lượng các phiên này chỉ trông vào đọc mắt.
6. **Lệch về khách căng** (54% lượt ở mức 8–10). Khi chạy thật, nếu nhân viên xử lý tốt, model có ít mẫu khách dịu để học hơn.

**Chi phí** (ước lượng, cộng từ báo cáo của các agent, thiếu 1 agent bị dừng): khoảng 5 triệu token cho 200 phiên, gồm cả vòng thử, các lần bị chặn và gán nhãn mù. Chạm giới hạn sử dụng 5 giờ 3 lần; agent làm tiếp từ chỗ dừng, không mất phần đã làm.

**Ảnh hưởng tới bước sau:**
- Bước 6 dùng `data/processed/sft/{train,val}.jsonl`. Trường `text` là chuỗi chat của Qwen3.5 đã render sẵn, loss chỉ tính trên phần assistant, gồm cả phần ẩn.
- Phần ẩn ghi cả mức căng thẳng và bước, nên model chạy được cả khi không có app.
- Nhận xét cuối phiên train chung một model. Bước 6 phải đo xem việc này có làm tin khách lộ giọng AI không (kế hoạch tách LoRA đã có).

## Quyết định cần chốt
1. ~~Có đọc mù thêm dữ liệu trước khi train không?~~ Đã chốt 2026-12-21: người dùng đọc mù lô angry-04 (khuyến nghị), kết quả ở mục *Đọc mù lô angry-04*.
2. **`max_seq_length` cho bước 6** (chốt ở bước 6, nêu trước để chuẩn bị):
   - **5.120 (khuyến nghị):** không cắt mẫu nào. Cần kiểm tra bộ nhớ T4 với Qwen3.5-4B 4-bit ở bước 6.
   - 4.608: cắt 3/200 mẫu.
   - Nếu T4 không đủ bộ nhớ: tách mỗi phiên thành nhiều mẫu theo cửa sổ lượt.

## Việc để sau
- Khung: giới hạn số lỗi chính sách mỗi phiên (đề xuất tối đa 3) và số câu cùng nhãn liền nhau, trước khi viết thêm 200 phiên còn lại (nếu cần).
- Bộ kiểm tra: đại từ gõ không dấu ("chi", "toi", "minh") có lọc theo ngữ cảnh; đếm số lần lặp cùng kiểu gây áp lực trong một lô.
- Nhận xét cuối phiên: thống nhất xưng "em" với nhân viên; prompt nhận xét đang ghi sẵn kiểu khách, cần xem lại khi đo việc 3 ở bước 6.
- Còn 200 khung chưa viết (`skeletons/<persona>-06..10`), dùng nếu bước 6 thiếu dữ liệu.

## Bước tiếp theo
Bước 6, SFT bằng LoRA trên Colab T4 với Qwen3.5-4B, so bản base + LoRA với bản instruct + LoRA trên cùng bộ đo.
