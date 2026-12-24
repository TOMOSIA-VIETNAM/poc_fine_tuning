# Bước 05 vòng 0 — Thử tự sinh hội thoại bằng agent phụ
> Ngày: 2026-12-16 · Trạng thái: Hoàn thành (đã đọc mù, đã chốt hướng tiếp) · Script: `src/poc/steps/s05_pilot_skeleton.py`, `s05_pilot_check.py`, `s05_blind_page.py` (trang chấm), `s05_blind_score.py` (tổng hợp)
>
> Vòng thử, làm trước bước 2–4 vì người dùng muốn biết có tự sinh được dữ liệu thay cho đóng vai không. Chưa phải dữ liệu train.

## Tóm tắt
- Claude (phiên chính) dựng khung cho 20 hội thoại bằng luật kịch bản bản 2. Sau đó 4 agent phụ, mỗi agent một tính cách, viết lời cho 5 hội thoại theo khung.
- Kiểm tra tự động: 20/20 hội thoại đúng khung, **0 lỗi** (giọng AI theo danh sách, giá sai thẻ, vượt mức thô lỗ). Có 267 tin khách, trung bình 7–10 từ một tin.
- Claude tự đọc lại cả 20 hội thoại. Câu chữ khá giống người, nhất là chỗ khách bắt vào đúng một chữ của nhân viên. Nhưng còn giọng AI kín: khách lý lẽ mạch lạc quá, câu mỉa gọn gàng quá, gần như không gõ sai. Khách lo lắng nhiều chỗ nghe như khách nổi nóng.
- Chi phí: khoảng 325 nghìn token cho 4 agent phụ, mỗi agent chạy 2–3 phút.
- **Đọc mù (1 người đọc, 2026-12-16):** 0/267 tin khách bị chấm "chắc AI", 3 tin (1,1%) "không chắc". Đạt ngưỡng đề xuất (dưới 20%).
- **Nhưng đoán đúng tính cách chỉ 12/20 (60%)**, dưới ngưỡng đề xuất 75%. Mỗi tính cách đúng 3/5. Lý do chính: tính cách chỉ lộ khi diễn biến hợp với nó. Khách dễ tính gặp nhân viên tệ thì bị đoán là nổi nóng hoặc lươn lẹo; khách nổi nóng gặp nhân viên tốt thì bị đoán là dễ tính hoặc lươn lẹo.
- **Kết luận:** tự sinh được tin nhắn giống người; tính cách chưa rõ.
- **Người dùng chốt (2026-12-16):** đọc mù chỉ dùng để đo độ chân thật của giọng văn, và phần này đã đạt. Người đọc không cần đoán ra tính cách. Tính cách là nhãn khi train, nên giữ nhãn khớp nội dung bằng dấu hiệu nhận diện bắt buộc trong kịch bản và bản giao việc, không bằng đọc mù.

## Luồng xử lý
```mermaid
flowchart LR
    K[Kịch bản bản 2<br/>+ configs/poc.yaml] --> S[s05_pilot_skeleton<br/>20 khung]
    S --> A[4 agent phụ<br/>mỗi agent 5 hội thoại]
    G[Bản giao việc<br/>configs/prompts/pilot_writer.md] --> A
    A --> C[s05_pilot_check<br/>0 lỗi]
    C --> R[Claude đọc lại<br/>20 hội thoại]
    C --> P[Phiếu đọc mù<br/>267 tin khách]
```

Khung ghi sẵn cho từng hội thoại: thẻ khách, loại câu nhân viên ở mỗi lượt, mức căng thẳng sau mỗi lượt, cách kết thúc. Tất cả tính bằng luật trong `src/poc/sim/rules.py` (có 22 test, đều chạy qua). Agent phụ chỉ viết chữ, không tự quyết diễn biến.

## Kết quả

### Khung
| Tính cách | Kết thúc chốt | Khách bỏ đi | Số lượt nhân viên |
|---|---|---|---|
| Nổi nóng | 3 | 2 | 2–6 |
| Lo lắng | 2 | 3 | 2–12 |
| Lươn lẹo | 2 | 3 | 2–6 |
| Dễ tính | 3 | 2 | 3–6 |

### Văn phong tin khách (số liệu: `reports/data/step-05-pilot.json`)
| Tính cách | Số tin | Từ/tin | Có viết tắt, tiểu từ văn nói | Không dấu | Viết hoa | Có "??" |
|---|---|---|---|---|---|---|
| Nổi nóng | 58 | 8,0 | 36% | 21% | 3% | 9% |
| Lo lắng | 90 | 10,3 | 38% | 30% | 0% | 9% |
| Lươn lẹo | 62 | 10,0 | 27% | 55% | 6% | 3% |
| Dễ tính | 57 | 6,9 | 23% | 47% | 0% | 0% |

Tỉ lệ không dấu cao ở lươn lẹo và dễ tính là do khung bốc trùng cách nói "lớn tuổi" (3/5 hội thoại ở mỗi tính cách), không phải do agent. Chưa có số liệu tin thật để so, nên chưa biết các tỉ lệ này cao hay thấp so với khách thật. Bộ đánh giá Shopee sẽ cho mốc này.

### Đọc mù (số liệu: `reports/data/step-05-pilot-doc-mu.json`)
Một người đọc (người dùng), chấm trên phiếu CSV. Phiếu chỉ có hội thoại do agent viết, không trộn hội thoại người gõ.

| Tính cách | Số tin khách | Chấm 1 (chắc người) | Chấm 2 (không chắc) | Chấm 3 (chắc AI) | Đoán đúng tính cách |
|---|---|---|---|---|---|
| Nổi nóng | 58 | 58 | 0 | 0 | 3/5 |
| Lo lắng | 90 | 90 | 0 | 0 | 3/5 |
| Lươn lẹo | 62 | 62 | 0 | 0 | 3/5 |
| Dễ tính | 57 | 54 | 3 | 0 | 3/5 |
| **Tổng** | **267** | **264** | **3 (1,1%)** | **0** | **12/20 (60%)** |

8 hội thoại đoán sai:

| Phiếu | Tính cách thật | Đoán là | Diễn biến trong khung | Vì sao dễ nhầm (Claude phân tích) |
|---|---|---|---|---|
| H01 | Dễ tính | Nổi nóng | Nhân viên tệ, căng thẳng 2 → 9, khách bỏ đi | Dễ tính bị đẩy lên mức cao, đọc như khách giận |
| H11 | Dễ tính | Lươn lẹo | Nhân viên lúc tốt lúc tệ, 3 → 9, bỏ đi | Như trên; cách nói lớn tuổi, không dấu |
| H13 | Nổi nóng | Lươn lẹo | Nhân viên tốt, 7 → 3, chốt | Giận bằng mỉa mai, không chửi; dịu nhanh |
| H15 | Nổi nóng | Dễ tính | Nhân viên lúc tốt lúc tệ, 8 → 4, chốt | Cách nói cộc, tin rất ngắn, dịu nhanh |
| H02 | Lo lắng | Nổi nóng | Nhân viên tốt, giữ ở 4, chốt | Cách nói cộc ngược với lo lắng (lo lắng hay hỏi nhiều) |
| H05 | Lo lắng | Lươn lẹo | Nhân viên tệ, từng bị từ chối, 6 → 10 | Khách viện dẫn chính sách, đọc như mặc cả |
| H06 | Lươn lẹo | Nổi nóng | Mức thô lỗ 3, 6 → 10, bỏ đi | Chửi tục nặng lấn át việc nói dối về tình trạng hàng |
| H12 | Lươn lẹo | Dễ tính | Nhân viên tốt, 5 → 5, chốt | Chịu đổi size nhanh; lời nói dối ("ảnh mờ") quá kín |

Quy luật rõ nhất: khách dễ tính đúng 3/3 khi chốt được, 0/2 khi bỏ đi; khách nổi nóng đúng 2/2 khi bỏ đi, 1/3 khi chốt được. Tức là người đọc nhận tính cách qua mức căng thẳng cuối cùng, không qua cách khách cư xử.

Ghi chú của người đọc (nguyên văn, rút gọn):
- H01, dễ tính: "lặp lại nội dung trước đó nhưng không tăng tính cảm xúc lên… vì 1 vấn đề phải hỏi nhiều lần"; câu chốt "nhẹ nhàng quá"; "cảm xúc bức xúc chưa tăng dần theo từng lần bị trả lời lòng vòng".
- H11, dễ tính: "khách hàng phản ứng nhẹ nhàng quá".
- H03, H13, H19: khen câu mỉa và câu chửi "đúng ngữ cảnh", "mỉa mai rất tốt".
- H04: khách lớn tuổi gõ không dấu là hợp, "người lớn họ thường nhắn tin không dấu do không rành về công nghệ".

## Ví dụ
Tất cả do agent phụ (Claude) viết, không phải dữ liệu thật.

**Chỗ làm tốt:** khách bắt vào đúng chữ của nhân viên, nhắn nhiều tin ngắn liên tiếp, căng dần theo mỗi câu văn mẫu (nổi nóng, nhân viên xử lý kém).
> **NV:** Dạ em rất xin lỗi chị vì sự bất tiện này ạ.
> **Khách:** bất tiện bất tiện. nói đc câu nào khác ko
> **Khách:** hoàn hay ko hoàn, 1 câu thôi
> **NV:** Dạ shop thành thật xin lỗi chị, mong chị thông cảm giúp em ạ.
> **Khách:** THÔNG CẢM???
> **Khách:** kêu quản lý ra đây nói chuyện

**Giọng AI kín: lý lẽ mạch lạc quá** (lo lắng, sau khi nhân viên đổ lỗi):
> **Khách:** ủa tui có nói máy lỗi đâu??
> **Khách:** tui nói ko hợp nên muốn trả, giờ đổ cho tui ko đọc kỹ là sao. bực vl

Câu thứ hai tóm lại lập luận gọn như người viết văn. Người thật đang bực ít khi diễn giải lại ý mình rõ ràng tới vậy.

**Giọng AI kín: mỉa gọn gàng quá** (nổi nóng):
> **Khách:** ồ lần này có người nhận lỗi luôn, tiến bộ quá

**Lệch tính cách** (lo lắng, nhưng đọc như nổi nóng cho tới tin cuối):
> **Khách:** đủ chưa hay thiếu j nữa. lần này đừng bảo đợi nha
> **Khách:** 5-10 ngày lận hả
> **Khách:** thôi dc. shipper lấy xong em gửi mã vận đơn cho chị nha, chị sợ lại mất hàng

## Phân tích & đánh giá
**Kết quả tốt hơn kỳ vọng ở tầng chữ.** Không còn dấu hiệu lộ liễu nào: không "xin chào", không gạch đầu dòng, không câu dài. Tin ngắn, nhiều tin liên tiếp, phản ứng bám vào câu nhân viên. Khung do luật dựng giúp diễn biến không trơn tru kiểu truyện: có hội thoại khách bỏ đi giữa chừng, có hội thoại kéo tới 12 lượt.

**Vấn đề, theo mức độ:**
1. **Tính cách không giữ được khi diễn biến đi ngược tính cách** (đọc mù: 60% đoán đúng). Đây là vấn đề lớn nhất. Hai nguyên nhân:
   - Bản giao việc mô tả tính cách chủ yếu qua mức căng thẳng (mục 5 kịch bản). Ở mức 9, khách dễ tính viết gần giống khách nổi nóng. Thiếu "dấu hiệu nhận diện" giữ nguyên ở mọi mức: lo lắng luôn hỏi về thời gian, tiền, rủi ro; lươn lẹo luôn có lời kể sai và ép ngoại lệ; dễ tính không bao giờ chửi, căng thì thất vọng và rút lui; nổi nóng tố lỗi ngay từ tin đầu.
   - Một số cách nói đè lên tính cách: "cộc" ghép với lo lắng; mức thô lỗ 3 ghép với lươn lẹo.
   - Phần nhỏ là do cách đo: phiếu chỉ ghi tên 4 tính cách, không có mô tả. Người đọc có thể hiểu "lươn lẹo" là "mỉa mai, khó chịu" (H13), không phải "nói dối về tình trạng hàng".
2. **Giọng AI kín: người đọc không thấy.** Claude từng lo khách lý lẽ mạch lạc quá, câu mỉa gọn quá. Người đọc lại khen đúng những câu mỉa đó. Ý kiến người bản ngữ đáng tin hơn, nhưng mới có một người đọc và người đọc biết cả phiếu do AI viết.
   Ghi chú của người đọc cho thấy họ chấm chủ yếu theo **phản ứng có hợp ngữ cảnh không** (cảm xúc có tăng khi bị hỏi lại không), ít khi theo câu chữ. Cột 1/2/3 vì thế đo "khách phản ứng có thật không" nhiều hơn "câu này người hay máy gõ".
3. **Khung bốc trùng:** 3/5 hội thoại cùng cách nói "lớn tuổi" ở lươn lẹo và dễ tính; 2 hội thoại dễ tính cùng thẻ tai nghe. Đã sửa cách bốc trong `s05_pilot_skeleton.py` để không trùng sản phẩm và cách nói trong cùng tính cách; vòng sau mới có tác dụng. Riêng dễ tính chỉ có 3 cách nói hợp nên vẫn có thể lặp.
4. **Khách lớn tuổi chửi tục nặng:** Claude thấy gượng, nhưng người đọc chấm cả 17 tin của hội thoại đó (H06) là 1 (chắc người). Không thêm quy tắc cấm.
5. **Một số chi tiết ngoài thẻ, nhưng không phải chi tiết đơn:** "mai cô ở nhà", khuyến mãi giảm 20% do nhân viên mời. Script không bắt được loại này.
6. **Mọi mã đơn cùng một kiểu** (`2412…`, 14 ký tự): người đọc có thể nhận ra khuôn. Ảnh hưởng nhỏ.

**Giới hạn của vòng thử:**
- Mẫu nhỏ, mỗi tính cách 5 hội thoại.
- Chưa có tin thật để agent bắt chước, cũng chưa có bộ lọc phân biệt tin thật với tin AI, vì thiếu bộ đánh giá Shopee.
- Phiếu đọc mù chỉ có tin AI và chỉ có một người đọc, nên không biết người đọc có phân biệt được tin người với tin máy không. Con số 0% "chắc AI" là tín hiệu tốt, chưa phải bằng chứng.
- Mỗi tính cách 5 hội thoại: 3/5 và 4/5 chênh nhau 20 điểm phần trăm, nên tỉ lệ đoán đúng theo từng tính cách chưa có ý nghĩa thống kê.

**Ảnh hưởng tới các bước sau:**
- Tầng chữ đủ tốt để dùng agent phụ sinh dữ liệu train, kèm người sửa một phần. Bộ đo vẫn phải do người thật gõ.
- Phải sửa phần giữ tính cách trước khi sinh hàng loạt: model học trò học từ dữ liệu này, tính cách mờ trong dữ liệu thì model cũng mờ.
- Bộ đo ở bước 2 cần có tiêu chí "đúng tính cách" chấm riêng, và người chấm phải được xem mô tả tính cách.

## Quyết định cần chốt
Không. Các câu hỏi của vòng thử đã được người dùng chốt ngày 2026-12-16:
- **Đọc mù đo gì:** chỉ đo độ chân thật của giọng văn (đạt: 0/267 tin bị chấm "chắc AI"). Bỏ tiêu chí "đoán đúng tính cách", vì mục tiêu là đánh giá nhân viên CSKH, không phải phân biệt tính cách khách.
- **Giữ tính cách khớp nhãn:** thêm dấu hiệu nhận diện bắt buộc cho từng tính cách, ở mọi mức căng thẳng (kịch bản mục 1, bản giao việc). Không ghép cách nói "Cộc" với lo lắng (`configs/poc.yaml`).
- **Khách dễ tính bị làm khó:** thất vọng tăng dần qua từng lượt, nói ngắn lại, mỉa nhẹ, rồi bỏ đi. Không gắt, không chửi.
- **Khách lớn tuổi với mức thô lỗ 3:** giữ nguyên, người đọc chấm tự nhiên.
- **Cách mở phiên:** người mở phiên chọn tính cách (hoặc "Ngẫu nhiên"), nhóm chính sách (hoặc "Ngẫu nhiên"), mức thô lỗ. Nhân viên không biết tính cách và nhóm tới cuối phiên; tổng kết cuối phiên nói ra, kèm tin để lộ tính cách và nhận xét cách xử lý.
- **Dữ liệu train:** chia đều 25% cho mỗi tính cách.

## Việc để sau
- Script kiểm tra: thêm kiểm tra dấu hiệu tính cách đếm được (dễ tính có từ tục, "???", viết hoa; lo lắng cả hội thoại không hỏi câu nào), làm trước khi sinh dữ liệu train.
- Trang chấm đọc mù: bỏ phần đoán tính cách ở các vòng sau.
- Có bộ đánh giá Shopee: thêm tin thật vào bản giao việc cho agent bắt chước, đo tỉ lệ văn phong thật để so, dựng bộ lọc phân biệt tin thật với tin AI.
- Thêm vào script kiểm tra: phát hiện chi tiết ngoài thẻ, mã đơn quá giống nhau.

## Bước tiếp theo
Vòng thử đã trả lời câu hỏi "agent phụ có viết được tin giống người không": được. Dữ liệu train thật (bước 5) cần bộ đo ở bước 2 và khung chạy ở bước 3 trước, theo đúng thứ tự trong `CLAUDE.md`. Đề xuất: quay lại bước 1–2 (chốt nguồn dữ liệu cho bộ đo).
