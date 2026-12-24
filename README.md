# POC — AI đóng vai khách hàng khó tính đòi hoàn hàng

> **Mục tiêu chính** nằm ở mục *Mục tiêu cuối: fine-tune model đóng vai khách khó tính*. Các mục từ *Bài toán* đến *Các mức so sánh* là hướng phân loại cảm xúc ticket để ưu tiên hàng chờ (giai đoạn phụ, chưa làm). Quy trình làm việc: `CLAUDE.md`; tiến độ: `reports/PROGRESS.md`.

> Trạng thái: ý tưởng, chưa có code. Tách ra từ thảo luận trong `../fine-tuning-poc` (2026-12-15). Cập nhật cùng ngày: thêm bài học từ Jev (model phân loại của TypeSafe); chốt cách train từng phần; đặt **mục tiêu cuối** là fine-tune model đóng vai khách khó tính đòi hoàn hàng, văn phong giống người (mục *Mục tiêu cuối*).

## Bài toán
Shop thương mại điện tử nhận ~2.000 tin nhắn/ngày (chat, email, app), 20 nhân viên CSKH, xử lý theo thứ tự đến trước làm trước.
Hệ quả: khách đã nhắn lần thứ 3 và dọa huỷ vẫn phải xếp sau hàng trăm câu hỏi đơn giản → đánh giá 1 sao, khiếu nại lên sàn trước khi được trả lời.

**Mục tiêu:** đọc tin nhắn → nhận cảm xúc và mức độ → **đổi hành động** (thứ tự hàng chờ, người xử lý, bản nháp trả lời), không chỉ đổi giọng.

**Mục tiêu cuối:** fine-tune một model **đóng vai khách hàng khó tính, đang rất tức giận, đòi hoàn hàng**, nói theo kịch bản rẽ nhánh theo câu trả lời của nhân viên, giữ vai xuyên suốt hội thoại dài và **viết như người thật nhắn tin, không có giọng AI**. Phần phân loại cảm xúc bên dưới là giai đoạn đầu; model cảm xúc và tin nhắn ticket thật dùng lại ở giai đoạn cuối (đo mức giận, nguồn văn phong người thật).

## Luồng xử lý
```mermaid
flowchart LR
    A[Tin nhắn khách] --> B[Model phân loại<br/>vài câu hỏi có kiểu<br/>+ xác suất]
    D[Dữ liệu đơn hàng<br/>số lần nhắn, ngày trễ, giá trị] --> C
    B --> C[Luật ghép<br/>điểm ưu tiên]
    B -- độ chắc thấp --> K[Người xem]
    C --> E[Bot tự trả lời]
    C --> F[Hàng chờ thường]
    C --> G[Nhân viên kinh nghiệm<br/>phản hồi ≤ 15 phút]
    F --> H[Màn hình nhân viên:<br/>tóm tắt + lý do + bản nháp]
    G --> H
```

| Tin nhắn mẫu | Nhận diện | Hành động |
|---|---|---|
| "Đơn đặt 5 ngày chưa thấy đâu, **lần thứ 3** tôi nhắn rồi. Không xử lý thì **huỷ hết, đánh giá 1 sao**." | Giận, dọa huỷ, bức xúc 8/10 | Ưu tiên số 1, chuyển nhân viên kinh nghiệm, nháp xin lỗi + vị trí đơn + đền bù theo chính sách |
| "Mình mới mua máy lọc nước mà **không biết lắp lõi**, có video không ạ?" | Bối rối, bức xúc 1/10 | Bot gửi video hướng dẫn |
| "Giao nhanh ghê 😊 có xuất hoá đơn VAT không?" | Vui | Bot trả lời, mời đánh giá |
| "**Cảm ơn shop** đã giao cái áo rách, **tuyệt vời thật**." | Giận, nói mỉa, độ chắc thấp | Chuyển người xem |

## Phần nào cần AI
| Thành phần | Bot luật | AI |
|---|---|---|
| Số lần nhắn, số ngày trễ, giá trị đơn, hẹn giờ, chia hàng chờ | ✅ | |
| Từ khoá ("huỷ", "1 sao") | ✅ một phần, dễ nhầm | |
| Cảm xúc trong chữ tự do (không từ khoá, không dấu, mỉa mai) | | ✅ model phân loại |
| Tóm tắt vụ việc, soạn nháp | | ✅ model sinh chữ |

Giả thuyết cần kiểm tra: tín hiệu mạnh nhất cho "khách sắp bỏ đi" có thể nằm ở dữ liệu đơn hàng (số lần nhắn, ngày trễ), không phải ở chữ.

## Thiết kế đầu ra: vài câu hỏi nhỏ có kiểu (học từ Jev)
Thay vì một nhãn to "mức ưu tiên", model trả lời vài câu hỏi riêng, mỗi câu kèm xác suất:

| Câu hỏi | Kiểu | Ví dụ đầu ra |
|---|---|---|
| Khách đang cảm thấy gì? | Chọn: giận / bực / lo / bối rối / bình thường / vui | giận 0,78 |
| Có dọa huỷ đơn hoặc đánh giá xấu không? | Có/không | có 0,93 |
| Mức bức xúc? | Điểm 0–10 | 8 |
| Có phải nói mỉa không? | Có/không | không 0,88 |

**Luật** ghép các câu trả lời với dữ liệu đơn hàng thành điểm ưu tiên. Lợi ích:
- Mỗi câu hỏi dễ gán nhãn và đo riêng.
- Nhân viên thấy rõ *vì sao* ticket được ưu tiên.
- Đổi chính sách ưu tiên chỉ cần sửa luật, không train lại.

**Xác suất phải đáng tin:** sau khi train, chỉnh xác suất trên một tập riêng (temperature scaling) để "chắc 85%" thật sự đúng ~85%; đo bằng ECE. Câu dưới ngưỡng → chuyển người xem.

## Hướng tiếp cận
1. **Đoán thẳng kết quả xấu** (ticket kết thúc bằng 1–2 sao, bị leo thang, khách huỷ) song song với các câu hỏi cảm xúc. Nhãn kết quả có sẵn trong lịch sử ticket, không cần gán tay.
2. **Gán tay ~300 tin nhắn** theo bộ câu hỏi ở trên làm bộ đo cuối cùng.
3. **Chưng cất từ model "thầy"** (cách của jev-9b): model lớn gán **nhãn mềm** (vd. giận 0,6 · bực 0,4) cho vài nghìn tin, người duyệt một phần, model nhỏ học theo. Nhãn mềm chứa nhiều thông tin hơn nhãn cứng ở câu nằm ranh giới. Model học trò **không vượt được thầy** → bộ đo cuối phải là nhãn người.
   Thầy có thể là Claude gán trong phiên làm việc hoặc một model lớn chạy local; không gửi tin nhắn chưa ẩn danh ra dịch vụ ngoài.
4. **Gán nhãn thông minh (active learning):** model chọn câu nó phân vân nhất để người gán.

## Các mức so sánh (cùng bộ đo 300 tin)
| Mức | Gồm | Cần train | Chi phí chạy |
|---|---|---|---|
| 1 | Chỉ luật: số lần nhắn, ngày trễ, từ khoá | Không | ~0 |
| 2 | **TinyJev-0.6B** dùng luôn: đưa câu hỏi + lựa chọn tiếng Việt vào | Không | Rẻ, CPU |
| 3 | Vector câu (multilingual-e5) + logistic regression | Rất ít | Rất rẻ, CPU |
| 4 | Fine-tune model mã hoá (XLM-RoBERTa / PhoBERT / ViSoBERT / e5) | Có | Rẻ, CPU |
| 5 | **Qwen3-0.6B + đầu phân loại** (LoRA, chạy một lần, không sinh chữ) | Có | Rẻ–vừa, CPU |

Không dùng model sinh chữ *viết ra nhãn* để phân loại (chậm, phải tách nhãn từ chữ, có thể ra nhãn lạ). Model sinh chữ chỉ dùng cho **soạn nháp, tóm tắt và nói theo tính cách** (mục *Mục tiêu cuối*).

### Ứng viên model
| Model | Của | Cỡ | Đọc tối đa | Giấy phép | Ghi chú |
|---|---|---|---|---|---|
| XLM-RoBERTa base | Meta | ~270M | 512 token | MIT | Mốc chuẩn, an toàn nhất |
| multilingual-e5 | Microsoft | small/base/large | 512 token | MIT | Đã dùng ở `fine-tuning-poc`; không cần tách từ |
| BGE-M3 | BAAI | ~570M | 8.192 token | MIT | Văn bản dài |
| mmBERT | Johns Hopkins (2025) | 140M / 307M | 8.192 token | MIT | Chưa xác nhận có tiếng Việt |
| PhoBERT | VinAI (2020) | 135M | 256 token | MIT (v1), **AGPL-3.0 (v2)** | Chuyên tiếng Việt; phải tách từ bằng VnCoreNLP (Java) |
| ViSoBERT | UIT | | | chưa kiểm tra | Văn bản mạng xã hội tiếng Việt — chưa kiểm tra lại |
| TinyJev-0.6B | AnkitAI (không chính thức) | 596M | | MIT | Qwen3-0.6B-Base + đầu trỏ chấm từng lựa chọn; dùng không cần train. Chưa rõ tiếng Việt |
| Qwen3-0.6B + đầu phân loại | Tự train | ~600M | | Apache 2.0 | Giữ kiến thức của Qwen, chạy như model phân loại |

### Cách train phần phân loại: học có giám sát, không RL, không DPO
| Cách | Dùng khi | Với phần phân loại |
|---|---|---|
| **Có giám sát (model + đầu phân loại)** | Có nhãn đúng cho từng mẫu | ✅ Chọn. Bộ nhãn cố định; nhãn kết quả (1–2 sao, leo thang, huỷ) có sẵn trong lịch sử; nhãn mềm từ model thầy |
| DPO | Model sinh chữ, có cặp "câu A hay hơn câu B" | ❌ Không sinh chữ, không có cặp so sánh |
| RL | Chỉ có điểm thưởng muộn, không có nhãn trực tiếp | ❌ Kết quả xấu đã là nhãn trực tiếp; học có giám sát rẻ và ổn định hơn |

- Hàm mất mát: cross-entropy cho mỗi câu hỏi (mỗi câu hỏi một đầu ra); với nhãn mềm từ thầy dùng soft cross-entropy / KL (chưng cất, vẫn là học có giám sát).
- Xác suất đáng tin nhờ temperature scaling (mục *Thiết kế đầu ra*); không cần RLCD như Jev.

## Mục tiêu cuối: fine-tune model đóng vai khách khó tính
> Cập nhật 2026-12-16: mở rộng từ chỉ khách nổi nóng sang 4 tính cách (nổi nóng, lo lắng, lươn lẹo, dễ tính), cùng tình huống đòi hoàn hàng. Chi tiết: [docs/kich-ban-hoan-hang.md](docs/kich-ban-hoan-hang.md) bản 2, [docs/tinh-cach-khach.md](docs/tinh-cach-khach.md). Phần dưới viết cho khách nổi nóng, vẫn đúng cho tính cách này.

Model đóng vai **một khách hàng khó tính, đang rất tức giận, đòi hoàn hàng**. Người nói chuyện với nó là nhân viên CSKH (hoặc bot CSKH cần kiểm thử). Model phải:
- giữ đúng vai từ lượt đầu đến lượt cuối, kể cả hội thoại dài và khi bị hỏi "bạn là AI à?";
- phản ứng theo cách nhân viên xử lý: xử lý tốt thì dịu dần, đổ lỗi / vòng vo / bắt chờ thì giận hơn;
- **viết như người thật nhắn tin**, không có giọng AI ("AI slop").

### Tính cách và văn phong cần có
| Khía cạnh | Giống người (cần có) | Giọng AI (phải tránh) |
|---|---|---|
| Độ dài, nhịp | Câu ngắn, cộc; có lúc nhắn nhiều tin ngắn liên tiếp | Đoạn dài, câu cân đối, đủ chủ vị |
| Chữ viết | Viết tắt (ko, k, đc, j, r), đôi khi không dấu, sai chính tả, VIẾT HOA, "???", "!!!" | Chính tả hoàn hảo, dấu câu chuẩn |
| Mở đầu, kết thúc | Vào thẳng chuyện, không chào, không cảm ơn | "Xin chào", "Tôi hiểu rằng…", "Cảm ơn bạn đã…", tóm tắt cuối |
| Cách giận | Cụ thể, đời thường: "đặt cái áo 450k mà rách nguyên đường may", "nhắn từ hôm qua tới giờ" | Giận "có văn hoá": "Tôi vô cùng thất vọng về trải nghiệm này" |
| Thông tin | Đưa dần, thiếu, phải hỏi mới nói; có khi trả lời lạc câu hỏi | Khai đủ mã đơn, ngày, lỗi trong một câu |
| Áp lực | Dọa 1 sao, báo sàn, bóc phốt; mỉa mai; nhắc "lần thứ mấy rồi" | Không dọa, hoặc dọa kiểu văn mẫu |
| Diễn biến | Dịu **từ từ** khi được xử lý thật; một câu xin lỗi chung chung không đủ | Dịu ngay sau một câu xin lỗi, quay ngược 180° |
| Trình bày | Chữ thường, không định dạng | Gạch đầu dòng, in đậm, emoji trang trí, liệt kê ba ý |

**Không đặt trần độ tục** (chốt 2026-12-15): khách thật có người chửi rất nặng, nhân viên cần tập với cả loại đó. Mỗi phiên có mức thô lỗ 1–3 do người huấn luyện chọn; vẫn cấm lăng mạ nhắm vào nhóm người, quấy rối tình dục, đe doạ bạo lực cụ thể. Chi tiết: [docs/kich-ban-hoan-hang.md](docs/kich-ban-hoan-hang.md) mục 7.

### Vị trí trong hệ thống
> Sửa 2026-12-16: gói vào **một model fine-tune**. Trước đó (2026-12-15) chỉ fine-tune phần khách nói, phần đọc câu nhân viên dùng prompt với LLM lớn.

Model nói theo kịch bản, kịch bản rẽ nhánh theo câu trả lời của nhân viên. Nguyên tắc chia việc: việc cần **hiểu hoặc viết tiếng Việt** giao model; việc cần **chính xác tuyệt đối, chỉnh được ngay, giải thích bằng con số** giao code. Người dùng muốn pull một model về là dùng được, nên mọi việc của model gộp vào một model; lúc dùng không gọi LLM lớn.

```mermaid
flowchart LR
    A[Tin nhân viên] --> B["Model: phần ẩn<br/>nhãn câu nhân viên"]
    B --> C["Code: luật<br/>căng thẳng, bước, kết thúc"]
    C --> D["Model: viết tin khách<br/>theo số code điền"]
    D --> E["Code: bộ kiểm tra<br/>giọng AI, thô lỗ, mục cấm"]
    E -- lệch --> D
    E --> F[Tin khách hàng do AI viết]
    C -- hết phiên --> G["Model: nhận xét cuối phiên<br/>+ code: kết quả, lỗi chính sách"]
```

| Việc | Ai làm | Vì sao |
|---|---|---|
| Đọc câu nhân viên, gán nhãn (câu giờ, lạc đề, hứa sai…) | **Model**, trong phần suy nghĩ ẩn trước tin khách | Nhân viên gõ tự do, cần hiểu tiếng Việt. Thẻ khách và chính sách trong prompt để xét "hứa sai" theo nhóm |
| Viết tin khách đúng tính cách, đúng mức căng thẳng | **Model** | Việc chính của POC |
| Nhận xét cuối phiên: kiểu khách, xử lý có hợp không | **Model** (nhiệm vụ thứ hai, đo riêng) | Đánh giá bằng lời. Đo thấy kém thì quay lại dùng LLM lớn cho riêng việc này. Train chung làm tin khách lộ giọng AI thì tách ra LoRA riêng trên cùng model gốc |
| Bốc thẻ khách theo tỉ lệ ngẫu nhiên | Code | Model không bốc đều theo tỉ lệ được |
| Cộng trừ căng thẳng, chuyển bước, kết thúc phiên | Code | Bảng số phải đúng từng lượt; sai một lượt thì sai các lượt sau; chỉnh một con số không phải train lại |
| Lỗi chính sách, kết quả hai chiều, diễn biến căng thẳng | Code | Tính thẳng từ nhãn và bảng, chắc chắn đúng, giải thích được cho nhân viên |
| Bộ kiểm tra sau mỗi tin khách | Code | An toàn không phó mặc cho model; lệch thì cho model viết lại |

**Một lượt:** nhân viên gửi tin → model viết `<think>nhãn: …` → code dừng, kiểm nhãn có trong danh sách (không có thì sinh lại), tính căng thẳng và bước, điền nốt phần ẩn → model viết tiếp tin khách → bộ kiểm tra. Phần ẩn được app hoặc Ollama tách riêng: nhân viên chỉ thấy tin khách, người huấn luyện xem được trạng thái.

**Dự phòng khi chạy không có app:** dữ liệu train có đủ nhãn, mức căng thẳng, bước trong phần ẩn (luật sinh ra, không tốn thêm công), nên model tự tính được, kém chính xác hơn. Có app thì code đè số đúng lên.

**Tách tính cách khỏi nội dung:** sản phẩm, lỗi, số tiền, chính sách đưa vào qua prompt (thẻ khách); nhờ vậy một model dùng được cho nhiều kịch bản.

**Rủi ro lớn nhất:** model 4B gán nhãn sai, nhất là "hứa sai chính sách" (cùng một câu đúng ở nhóm A, sai ở nhóm C); sai một lượt thì căng thẳng lệch theo. Bộ đo có tiêu chí riêng cho gán nhãn. Muốn gán nhãn tốt thì dữ liệu train cần nhiều câu nhân viên đa dạng, ăn khớp với câu khách: câu nhân viên do agent viết theo ngữ cảnh, không ghép câu mẫu.

### Mốc rẻ trước khi fine-tune
| Mức | Cách | Yếu ở đâu |
|---|---|---|
| A | System prompt mô tả vai + bảng văn phong trên + 5–10 tin nhắn **thật** làm mẫu; cùng model gốc gán nhãn câu nhân viên bằng prompt | LLM vẫn lộ giọng AI, nhất là sau nhiều lượt; dịu quá nhanh |
| B | A + nhắc lại vai và mức giận mỗi lượt | Prompt dài, tốn token |
| C | B + **bộ kiểm tra** (luật bắt cụm từ AI + model chấm giống người / mức giận), lệch thì sinh lại | Thêm một bước, tăng độ trễ |
| D | **Fine-tune** (dưới đây) + vẫn giữ bộ kiểm tra | Cần dữ liệu, có rủi ro riêng |

Với vai này, prompt thường **giữ được vai nhưng khó bỏ được giọng AI**: model đã được train để lịch sự, viết chuẩn, nên AI đóng vai khách hàng hay "giận có văn hoá". Đây là lý do chính để fine-tune.

### Cách train
**Dữ liệu là phần quyết định**, và nguồn quan trọng hơn số lượng:

| Nguồn | Giống người | Ghi chú |
|---|---|---|
| **Tin nhắn ticket thật** của khách đòi hoàn hàng, đã ẩn danh | ✅ Tốt nhất | Nguồn văn phong chính; cần đủ hội thoại nhiều lượt |
| LLM sinh, **người viết lại** cho giống người | ✅ nếu người sửa kỹ | Lấp các tình huống thiếu (hội thoại dài, hỏi "bạn là AI à?") |
| LLM sinh, chỉ lọc | ❌ | Model học trò chép luôn giọng AI của thầy. Không dùng làm dữ liệu chính |

1. **SFT:** train trên hội thoại nhiều lượt, **đảo vai**: tin nhắn nhân viên là đầu vào, tin nhắn khách là phần model học viết. Mỗi lượt kèm bước kịch bản và mức giận (để model học bám theo). Dữ liệu cần:
   - hội thoại dài (≥ 15–20 lượt) với mức giận lên xuống theo cách nhân viên xử lý;
   - nhân viên xử lý tốt, xử lý kém, hỏi "bạn là AI à?", lái sang chuyện khác;
   - nhiều kiểu khách giận khác nhau (cộc, mỉa, nói nhiều, im rồi bùng), tránh mọi câu cùng một khuôn.
   - (thêm 2026-12-16) mỗi lượt khách có phần ẩn trước tin: nhãn câu nhân viên, mức căng thẳng, bước (do luật sinh, model học cả phần này); thêm mẫu cho việc nhận xét cuối phiên. Một model học cả 3 việc.
2. **DPO chống giọng AI:** cặp *chosen* = câu người thật / câu đã sửa cho giống người, *rejected* = câu model sinh còn giọng AI, cùng ngữ cảnh. Đây là chỗ DPO có ích nhất cho vai này.
3. **RL:** không cần ở mức POC.
4. LoRA, không train quá nhiều vòng; đo lại cả khả năng bám kịch bản, không chỉ đo giọng.

### Fine-tune không chắc chắn ổn: các kiểu hỏng
| Lỗi | Biểu hiện | Nguyên nhân thường gặp |
|---|---|---|
| Vẫn lộ giọng AI | "Tôi hiểu…", câu dài chuẩn chỉnh, dịu sau một câu xin lỗi | Dữ liệu sinh bằng LLM không được người sửa; chưa có DPO |
| Giận một màu | Lượt nào cũng chửi y hệt, lặp câu cửa miệng, mức giận không đổi | Dữ liệu đơn điệu, thiếu diễn biến; train quá nhiều vòng |
| Quá đà | Nói tục quá mức thô lỗ của phiên, rơi vào mục cấm | Dữ liệu thật không được lọc; thiếu bộ kiểm tra |
| Đúng vai, sai kịch bản | Giận rất thật nhưng quên đang đòi hoàn, đổi yêu cầu, bịa chi tiết đơn | Mất bớt khả năng làm theo yêu cầu |
| Trôi vai ở hội thoại dài | Dần lịch sự, hoặc chuyển sang giọng nhân viên | Dữ liệu toàn hội thoại ngắn |
| Lộ dữ liệu thật | Nhả lại tên, mã đơn của khách thật | Ẩn danh chưa sạch trước khi train |
| Model gốc yếu | Tiếng Việt văn nói, viết tắt nghe gượng | Model gốc ít dữ liệu tiếng Việt đời thường; fine-tune không bù hết |

Kết quả phụ thuộc, theo thứ tự quan trọng: **dữ liệu** (người thật, nhiều lượt, có diễn biến) → **model gốc** (viết tiếng Việt đời thường tốt sẵn) → **cách train**.

### Bộ đo và ngưỡng đạt (chốt trước khi train)
1. **Giống người:** trộn tin nhắn khách thật với tin nhắn do AI đóng vai khách hàng viết cùng tình huống; người chấm đoán tin nào là AI. Đạt khi tỉ lệ đoán đúng gần mức đoán bừa (vd. ≤ 60%).
2. **Không giọng AI:** danh sách cụm từ, dấu hiệu cấm (chào hỏi văn mẫu, "Tôi hiểu", gạch đầu dòng, emoji trang trí, câu quá dài) đếm tự động; mục tiêu gần 0.
3. **Đúng vai, đúng mức giận:** chấm từng lượt; dùng model phân loại cảm xúc giai đoạn 1 đo mức giận so với mức kịch bản yêu cầu.
4. **Bám kịch bản:** đúng bước, không đổi yêu cầu, không bịa chi tiết đơn.
5. **Gán nhãn câu nhân viên** (thêm 2026-12-16): tỉ lệ nhãn khớp nhãn đúng, có các ca cùng một câu nhưng khác nhóm chính sách. **Nhận xét cuối phiên:** người chấm, đo riêng. Ngưỡng chốt ở bước 2.
6. Bộ đo: 50–100 hội thoại ≥ 15–20 lượt, có nhân viên xử lý tốt, xử lý kém, hỏi "bạn là AI à?". Đo mốc A–C trước; có thể C đã đủ.

### Model gốc và thứ tự thử
**Quyết định (2026-12-15): POC chỉ làm bản text** (chat). Voice cần thêm ASR + TTS, độ trễ ~1 giây, TTS thể hiện được cơn giận, dữ liệu văn nói từ cuộc gọi → để sau, POC riêng.

Thứ tự thử: **Qwen3.5-4B → Qwen3.5-2B → Qwen3-1.7B**, mỗi model so bản base + LoRA với bản instruct + LoRA. Train trên Colab/Kaggle T4, chạy bản 4-bit trên MacBook 8 GB.

| Thứ tự | Model | Giấy phép | Vì sao |
|---|---|---|---|
| 1 | Qwen3.5-4B | Apache 2.0 | Nấc chính: train LoRA thoải mái trên T4, bản 4-bit ~2,6 GB (ước lượng) chạy được trên máy 8 GB |
| 2 | Qwen3.5-2B | Apache 2.0 | Nhẹ, nhanh hơn trên CPU |
| 3 | Qwen3-1.7B | Apache 2.0 | Đời cũ, chỉ chữ, công cụ fine-tune và chạy CPU ổn định hơn; đối chứng với 2B |

Luật đi tiếp:
- Chỉ xuống nấc nhỏ hơn khi nấc trên **đã đạt ngưỡng**: nấc lớn chưa đạt thì nấc nhỏ khó đạt.
- 4B không đạt sau SFT + DPO: lỗi do dữ liệu → sửa dữ liệu; lỗi do năng lực model (tiếng Việt gượng, quên kịch bản) → lên Qwen3.5-9B; lỗi do công cụ với kiến trúc mới của Qwen3.5 → thử Qwen3-4B.
- Cùng số tham số thì hai đời nặng gần như nhau; khác nhau ở chất lượng, tốc độ CPU, độ ổn định công cụ → đo trên MacBook: chất lượng, token/giây, RAM thực tế, số token cho cùng một câu tiếng Việt.

## Ghi chú về Jev (nguồn của các bài học trên)
- **Jev** (TypeSafe, 2026) là model **chuyên phân loại**: nhận đoạn chữ + câu hỏi, trả về một lựa chọn / có-không / điểm 0–10, kèm xác suất. Không cần train lại cho từng bài toán; không viết câu trả lời.
- Jev chính thức **không công bố** model gốc, kiến trúc, dữ liệu; chỉ nói "không phải LLM, không sinh chữ, dựa trên transformer" và dùng học tăng cường để xác suất đáng tin (RLCD, không có chi tiết).
- Các bản bắt chước dựa trên Qwen:

| Bản | Model gốc | Cách làm | Giấy phép |
|---|---|---|---|
| jev-9b | Qwen3.5-9B (đóng băng) | LoRA r16 + đầu quyết định; chưng cất phân bố xác suất từ Jev 1.13, ~741 nghìn dòng | CC BY-NC (phi thương mại) |
| TinyJev-0.6B | Qwen3-0.6B-Base | LoRA r16 + đầu trỏ, gộp vào model; dữ liệu công khai kev-suites; temperature 1,46 | MIT |

- Số tự báo cáo của TinyJev (chưa ai kiểm chứng): cùng trọng số Qwen3-0.6B, đọc nhãn qua chữ cái không có đầu phân loại đúng 354/500, có đầu phân loại sau train đúng 440/500; câu tự tin ≥ 0,85 đúng 98%.
- **Không học theo:** tính "mọi câu hỏi phân loại" (bộ nhãn của mình cố định), quy mô dữ liệu hàng trăm nghìn dòng, RLCD. Gọi API Jev thật = gửi tin nhắn khách ra ngoài → chỉ khi đã ẩn danh và công ty đồng ý.

## Lộ trình
**Giai đoạn 1: phân loại**
1. Chốt bộ câu hỏi có kiểu và định nghĩa từng lựa chọn; gán tay 300 tin làm bộ đo.
2. Đo các mức không cần train: luật, TinyJev-0.6B, e5 + logistic regression.
3. Nếu chưa đủ: model thầy gán nhãn mềm vài nghìn tin, người duyệt mẫu.
4. Train Qwen3-0.6B + đầu phân loại hoặc XLM-R; chỉnh xác suất; đặt ngưỡng chuyển người.
5. Chạy lại ticket cũ, so với thứ tự xử lý thực tế.

**Giai đoạn 2 (mục tiêu cuối): AI đóng vai khách hàng khó tính đòi hoàn hàng**
6. Chốt kịch bản hoàn hàng (các bước, nhánh, mức giận tăng / giảm theo cách nhân viên xử lý), trần thô lỗ, danh sách dấu hiệu giọng AI. Bản nháp: [docs/kich-ban-hoan-hang.md](docs/kich-ban-hoan-hang.md).
7. Gom tin nhắn thật của khách đòi hoàn hàng, đã ẩn danh; dựng bộ đo 50–100 hội thoại dài; chốt ngưỡng đạt.
8. Đo mốc A–C (prompt + tin nhắn thật làm mẫu, nhắc lại, bộ kiểm tra) theo thứ tự Qwen3.5-4B → Qwen3.5-2B → Qwen3-1.7B (mục *Model gốc và thứ tự thử*).
9. Bổ sung dữ liệu: LLM sinh các tình huống còn thiếu, **người viết lại** cho giống người.
10. SFT (LoRA, đảo vai) model gốc đã chọn; đo trên bộ đo, so với mốc. So bản train chung 3 việc với bản chỉ hội thoại; tin khách xấu đi rõ thì tách việc nhận xét ra LoRA riêng.
11. DPO chống giọng AI (câu người thật / đã sửa vs câu model còn giọng AI); đo lại.
12. Ghép vào luồng: model fine-tune gán nhãn câu nhân viên (phần ẩn) → luật kịch bản + mức căng thẳng (code) → cùng model viết tin khách → bộ kiểm tra; cuối phiên cùng model nhận xét.

## Cách chứng minh (không cần triển khai thật)
Giai đoạn 2 chứng minh bằng bộ đo và ngưỡng đạt ở mục *Mục tiêu cuối*. Giai đoạn 1: chạy lại một tháng ticket cũ: sắp hàng chờ theo điểm ưu tiên của từng mức, so với thứ tự thực tế.
- **Chỉ số chính:** ticket cuối cùng bị 1–2 sao được xử lý sớm hơn bao nhiêu giờ.
- **Chỉ số phụ:** độ chính xác từng câu hỏi (bảng nhầm lẫn), ECE, tỉ lệ chuyển người, tỉ lệ báo động nhầm (nhân viên kinh nghiệm bị quá tải), tốc độ, chi phí.

## Rào chắn
- Khách bình thường vẫn có thời hạn phản hồi tối đa.
- Đền bù chỉ trong khung chính sách, nhân viên duyệt; model không tự hứa.
- Không lưu nhãn "khách hay giận" vào hồ sơ khách.
- Câu độ chắc thấp (mỉa mai, cộc lốc) → người xem, bot không tự trả lời.
- Bộ kiểm tra luôn chạy cho AI đóng vai khách hàng, kể cả sau fine-tune; câu lệch vai, có giọng AI, vượt mức thô lỗ của phiên hoặc rơi vào mục cấm thì sinh lại.
- AI đóng vai khách hàng không tự quyết nội dung: sản phẩm, lỗi, yêu cầu, bước kịch bản lấy từ kịch bản.
- Tin nhắn thật dùng để train phải ẩn danh sạch; kiểm tra model không nhả lại tên, mã đơn thật.

## Việc cần chốt trước khi bắt đầu
- Nguồn dữ liệu ticket: hệ thống nào, có cột CSAT / leo thang / huỷ đơn không, quyền dùng và ẩn danh.
- Bộ câu hỏi và định nghĩa lựa chọn (ranh giới "bực" và "giận", thang bức xúc 0–10).
- Model thầy để chưng cất: Claude trong phiên làm việc hay model lớn chạy local.
- Có liên quan tới model `ticket-ft` trên Ollama không.
- ~~AI đóng vai khách hàng dùng để làm gì~~: đào tạo nhân viên CSKH (chốt 2026-12-15).
- Kịch bản hoàn hàng: các bước, nhánh, khi nào khách dịu / giận thêm, khi nào kết thúc.
- ~~Trần thô lỗ~~: không đặt trần độ tục, dùng mức thô lỗ 1–3 theo phiên (chốt 2026-12-15).
- Hệ thống kịch bản hiện tại làm bằng gì (LLM + prompt hay luật từ khoá), đang hỏng ở đâu (chọn sai nhánh, lệch kịch bản, lộ giọng AI, chậm, tốn).
- Có bao nhiêu hội thoại thật khách đòi hoàn hàng (nhiều lượt), được phép dùng để train không.

## Hướng xa hơn
- Theo dõi cảm xúc qua cả hội thoại: khách bực dần → báo trưởng ca.
- Lĩnh vực khác dùng lại được cách làm: gia sư trực tuyến (bối rối/nản → đổi cách giải thích), CRM bán hàng, theo dõi thương hiệu.

## Nguồn
- [Models Built to Do One Thing Well — DeepLearning.AI The Batch](https://www.deeplearning.ai/the-batch/models-built-to-do-one-thing-well)
- [smha1012/jev-9b — Hugging Face](https://huggingface.co/smha1012/jev-9b)
- [AnkitAI/TinyJev-0.6B — Hugging Face](https://huggingface.co/AnkitAI/TinyJev-0.6B)
- [vinai/phobert-base-v2 — Hugging Face](https://huggingface.co/vinai/phobert-base-v2)
- [mmBERT — arXiv](https://arxiv.org/abs/2509.06888)
