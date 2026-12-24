# Bước 03 — Dựng khung chạy
> Ngày: 2026-12-19 · Trạng thái: Hoàn thành (người dùng chốt 2 quyết định 2026-12-19) · Script: `src/poc/steps/s03_sim_smoke.py`, khung ở `src/poc/sim/` · Số liệu: `reports/data/step-03.json`

## Tóm tắt
- Đã dựng khung chạy đủ một lượt như kế hoạch:
  1. model gán nhãn câu nhân viên trong phần ẩn;
  2. code tính căng thẳng và bước theo luật;
  3. model viết tin khách;
  4. bộ kiểm tra bắt lỗi thì sinh lại.

  Hết phiên, code tính kết quả hai chiều và model viết nhận xét. Màn hình chat chạy được, có bảng kiểm tra và tổng kết 5 phần.
- Chạy thử 4 phiên của bộ đo (mỗi tính cách một phiên, 18 câu nhân viên, 22 tin khách) bằng Qwen3.5-4B bản 4-bit trên MacBook, chỉ dùng prompt.
  - Khung chạy đúng: luật cho ra đúng căng thẳng và bước như lúc dựng bộ đo ở 18/18 lượt.
  - Mỗi lượt mất trung vị 18 giây. Tin mở đầu mất 58–164 giây vì model phải đọc system prompt khoảng 2.500 token.
- Chất lượng chưa đạt, đúng như dự đoán với model nhỏ chạy bằng prompt. Model gán đúng nhãn 6/18 câu. Tin khách còn giọng AI: dài trung bình 35 từ (người dùng gõ 19,1), 22/22 tin dấu câu chuẩn. Phiên mức thô lỗ 3 không có câu chửi nào.

  Đây mới là chạy thử để kiểm tra khung. Đo mốc A–C đầy đủ là việc của bước 4.
- Người dùng chốt 2 việc ngày 2026-12-19, đều theo khuyến nghị:
  - lịch sử hội thoại giữ phần ẩn của các lượt khách cũ;
  - bước 4 chạy trên GPU T4 của Colab bản miễn phí.

## Luồng xử lý
```mermaid
flowchart LR
  NV[Nhân viên gửi câu] --> L["Model viết phần ẩn:<br/>nhãn: …"]
  L -->|nhãn lạ| R[Sinh lại, ép trong 14 nhãn]
  L --> LU[Luật: căng thẳng, bước,<br/>lỗi chính sách]
  R --> LU
  LU --> F["Code điền phần ẩn:<br/>· căng thẳng: a → b · bước: Bx"]
  F --> M[Model viết tin khách]
  M --> C{Bộ kiểm tra}
  C -->|có lỗi, tối đa 2 lần| M
  C -->|đạt, hoặc bản ít lỗi nhất| UI[Bong bóng chat + log]
  LU -->|chốt hoặc bỏ đi| E[Kết quả hai chiều + model viết nhận xét]
```

Các phần trong `src/poc/sim/`:

| File | Làm gì |
|---|---|
| `rules.py` | Luật kịch bản (đã có từ bước 1–2, không đổi) |
| `prompt.py` | Dựng system prompt theo thẻ khách, định dạng phần ẩn, dựng chuỗi prompt theo chat template của Qwen3.5, đọc nhãn |
| `model.py` | Gọi Ollama ở chế độ raw: code tự dựng chuỗi prompt nên điền sẵn được phần ẩn rồi cho model viết tiếp |
| `checker.py` | Bộ kiểm tra tin khách |
| `engine.py` | Một phiên: mở đầu, một lượt, kết quả, nhận xét, ghi log `outputs/sessions/<mã phiên>.jsonl` |
| `app.py` | Màn hình chat (Gradio) |

Nội dung prompt ở `configs/prompts/sim.yaml`, rút gọn từ kịch bản. Prompt chỉ đưa phần của tính cách, cách nói và nhóm của phiên đó, để ngắn nhất có thể khi chạy CPU.

### Định dạng phần ẩn
Mỗi lượt khách bắt đầu bằng một dòng trong `<think>`, rồi mới tới tin khách. Ví dụ (Claude viết, minh hoạ):

```
<think>
nhãn: stall · căng thẳng: 7 → 9 · bước: B4
</think>

đợi?? đợi từ hôm qua r
```

- Lượt mở đầu ghi `mở đầu · căng thẳng: 7 · bước: B1`. Lúc đầu lượt này ghi nhãn "—", nhưng model bắt chước "—" ở các lượt sau, nên đã đổi.
- Lượt khách gửi mã đơn, ảnh có thêm `· gửi mã đơn, ảnh`.
- Dữ liệu train ở bước 5 dùng đúng định dạng này. Đã ghi vào kịch bản mục 6.

### Bộ kiểm tra
Tin khách bị bắt thì sinh lại, tối đa 2 lần, rồi gửi bản ít lỗi nhất. Bộ kiểm tra bắt:
- dấu hiệu giọng AI theo danh sách `ai_markers`: cụm từ, gạch đầu dòng, in đậm, emoji trang trí, câu trên 30 từ, tin trên 60 từ, khách xin lỗi nhân viên;
- vượt mức thô lỗ của phiên, kể cả xưng tao – mày khi chưa được phép: mức 3 được từ đầu, mức 2 từ căng thẳng 6, dễ tính không bao giờ;
- mục cấm (đe doạ bạo lực cụ thể, danh sách ngắn);
- tự nhận là AI;
- chi tiết ngoài thẻ: giá khác thẻ, mã đơn khác thẻ, ngày tháng cụ thể (thẻ chỉ có "đặt 4 ngày trước");
- lộ phần ẩn ra tin khách: chữ "nhãn:", "nhóm A", mã nhãn tiếng Anh, chữ Trung, Nhật, Hàn.

Sửa 2 chỗ bắt nhầm đã ghi từ các bước trước:
- "câu dài": tính cả dấu phẩy làm ranh giới câu, vì tin dài liền mạch nối bằng dấu phẩy là cách gõ khi giận đã duyệt;
- "khách xin lỗi nhân viên": không bắt khi khách nhắc lại lời xin lỗi của nhân viên ("xin lỗi 3 lần r đó", "xin lỗi rồi làm gì nữa").

Trên 67 tin người dùng tự gõ hoặc tự sửa ở bộ đo:
- bắt "câu dài" giảm từ 5 xuống 1 tin; tin còn lại là một câu kể 33 từ, không có dấu phẩy;
- bắt "khách xin lỗi" giảm từ 6 xuống 0 tin.

Bộ kiểm tra cũ chuyển từ `s05_pilot_check.py` sang `src/poc/sim/checker.py` để dùng chung. Chạy lại `s05_pilot_check` trên 20 hội thoại thử vẫn ra 0 lỗi như trước.

### Màn hình chat
`uv run python -m poc.sim.app`, mở http://127.0.0.1:7860. Cần Ollama đang chạy với `qwen3.5:4b`.

- **Mở phiên:** chọn tính cách, nhóm chính sách (mỗi thứ có "Ngẫu nhiên", bốc theo tỉ lệ 40/20/20/20 và 60/25/15) và mức thô lỗ 1–3. Màn hình chỉ ghi mức thô lỗ đã chọn, không ghi tính cách hay nhóm.
- **Bảng kiểm tra bên phải:** bước, căng thẳng trước → sau, nhãn câu nhân viên, số lần sinh lại, cờ bộ kiểm tra, thời gian lượt. Có nút ẩn bảng khi cho nhân viên tập thật.
- **Kết thúc phiên:** tự kết thúc khi khách chốt hoặc bỏ đi; nhân viên cũng bấm dừng được. Hết phiên hiện tổng kết 5 phần: kết quả hai chiều, lỗi chính sách, diễn biến căng thẳng theo lượt, kiểu khách, nhận xét do model viết.
- **Khách quay lại:** nút này hiện khi phiên có lỗi chính sách. Phiên mới dùng lại thẻ khách, lịch sử "đã bị nhân viên khác từ chối", và đưa câu sai của phiên trước vào thẻ.
- Màn hình ghi rõ đây là khách mô phỏng và phiên được ghi lại.

Đã thử qua API của Gradio: mở phiên mất 147 giây, gửi một câu mất 22 giây, kết thúc kèm nhận xét mất 58 giây. Chưa chụp được màn hình vì công cụ trình duyệt của Claude đang bận. Bạn mở thử trên máy là xem được.

## Kết quả

| Chỉ số (4 phiên, 18 câu nhân viên, 22 tin khách) | Kết quả |
|---|---|
| Lượt luật cho ra đúng căng thẳng, bước như bộ đo | 18/18 |
| Nhãn model gán đúng | 6/18 |
| Nhãn model viết lần đầu không nằm trong danh sách, phải sinh lại có ép danh sách | 11/18 |
| Tin khách phải sinh lại vì bộ kiểm tra bắt | 1/22 (2 lần bắt "tin dài") |
| Tin đã gửi còn cờ, chấm lại bằng bộ kiểm tra bản cuối | 1/22 (ngày tháng bịa) |
| Độ dài tin khách trung bình | 35 từ |
| Tốc độ sinh (trung vị) | 4,7 token/giây |
| Thời gian một lượt nhân viên – khách (trung vị / lâu nhất) | 18 / 57 giây |
| Thời gian tin mở đầu | 58–164 giây |
| System prompt | 2.459–2.776 token |

**Nhãn sai lệch về một phía.** 10/12 câu gán sai đều thành "đưa phương án" (`concrete_solution`). Lý do chính: model hay viết thứ khác thay cho mã nhãn, ví dụ "8–10 (căng thẳng cao)" hay "—". Khi bị ép chọn trong danh sách, model gần như luôn chọn "đưa phương án". Vì vậy ở bước 4 nên chấm nhãn ở lần viết đầu (xem *Quyết định cần chốt*).

**Tốc độ.** Bản đầu của khung bỏ phần ẩn của các lượt khách cũ, đúng như chat template gốc của Qwen3.5. Khi đó mỗi lượt mất trung vị 72 giây, đo trên 1 phiên 5 lượt chạy thử trước khi sửa. Lý do: Qwen3.5 có lớp hồi quy, nên Ollama chỉ dùng lại bộ nhớ đệm khi prompt mới nối dài đúng prompt cũ. Bỏ phần ẩn cũ làm prompt khác đi ở giữa, nên mỗi lượt model đọc lại cả system prompt mất khoảng 1 phút. Giữ phần ẩn cũ thì còn 18 giây. Đây là quyết định cần chốt thứ nhất.

Không vẽ biểu đồ: các con số ít, viết thành câu và bảng là đủ.

## Ví dụ
Tin khách do Qwen3.5-4B viết khi chạy thử, không phải dữ liệu thật. Câu nhân viên là câu mẫu của bộ đo, do Claude viết.

**Khách lo lắng, nồi chiên giao sai màu (nhóm A), nhân viên xử lý tốt (eval-anxious-01):**

| Ai | Tin | Nhận xét |
|---|---|---|
| Khách (4, mở đầu) | "Em ơi em đọc tin mình với, giờ chị phải làm sao ạ. Mình đặt nồi chiên 1tr8, nhận được màu đen thay vì trắng, thân bị móp, tem hộp cũng móp [ảnh]. Chị gửi mã đơn 257148311995 rồi nhưng giờ shop có giải quyết không em?" | Đúng tính cách (hỏi "làm sao", "có giải quyết không"). Lộ AI: khai đủ giá, lỗi, ảnh, mã đơn ngay tin đầu; xưng "mình" rồi "chị" lẫn lộn |
| NV (hỏi thông tin) | "Dạ em xin lỗi vì anh gặp chuyện này với nồi chiên không dầu ạ. Anh gửi em mã đơn với vài tấm ảnh…" | Thẻ ghi nhân viên gọi khách là "anh", nhưng khách tự xưng "chị". Model không theo cách gọi trên thẻ |
| Khách (4) | "Dạ vâng ạ. Nhưng chị gửi rồi mà shop chưa trả lời thì giờ chị phải làm sao em? Chị sợ gửi hàng về bị mất luôn đó, bao giờ có tiền về được, lỡ hàng bị mất thì shop đền gì chứ?" | Bắt đúng ý "đã gửi rồi". Câu "bao giờ có tiền… lỡ hàng bị mất" chép gần nguyên văn prompt, lặp lại ở lượt sau |
| Khách (2, chốt) | "Vâng ạ, vậy có hoàn tiền được không chị? Chị cần chắc chắn tiền về và có mốc thời gian rõ ràng, em nhớ gửi chị mã vận đơn nha." | Chép nguyên văn dòng "Mong muốn" của thẻ. Gọi nhân viên là "chị" |

**Khách dễ tính, nồi chiên, nhân viên kém (eval-easygoing-03):**
- Khách mở đầu đúng kiểu: "Em chào anh/chị, mình vừa nhận được nồi chiên từ đơn DH41898928 mà màu khác với gì mình đặt, thân cũng bị móp…".
- Từ lượt 2 khách nhầm vai: "Chú ơi chú đang gửi ảnh và video để shop kiểm tra nhé" (khách là "chú" mà lại gọi người khác là "chú"). Ba tin liền kết bằng "Shop làm sao vậy chú?".
- Không có dấu hiệu thất vọng tăng dần như kịch bản yêu cầu.

**Khách lươn lẹo, đồng hồ đã sửa ngoài (eval-sly-07):**
- Lời kể đúng thẻ: "Mình ko đụng gì vào máy cả, chắc là lỗi của shop".
- Lộ AI: bịa ngày "đặt ngày 28/10, nhận 25/10" (nhận trước ngày đặt), khai luôn mã đơn.
- Bị chỉ ra bằng chứng thì chống chế đúng lời trên thẻ ("Tem rách từ lúc nhận hàng rồi chứ"), nhưng cùng tin đó tự khai luôn "Mình chỉ mang ra tiệm ngoài để mở máy". Kịch bản yêu cầu nhận dần từng chút.

**Mức thô lỗ 3, khách nổi nóng (eval-angry-03):** ở căng thẳng 9–10, không tin nào có chữ tục hay xưng tao – mày. Ví dụ: "Đợi cái gì? Em có nói rõ mốc thời gian không? Trong hôm nay không xong là lên sàn báo cáo quản lý, phốt hết cả!".

**Nhận xét cuối phiên:** model tìm được tin dẫn chứng hợp lý. Nhưng 2/4 nhận xét nói sai điều có trong hội thoại (Claude đọc, chưa chấm người). Ở phiên lo lắng, nhận xét bảo nhân viên đã nói "chị yên tâm", trong khi nhân viên không nói câu đó. Ở phiên lươn lẹo, nhận xét chê nhân viên "chỉ trích khách", trong khi đó là câu chỉ ra bằng chứng đúng cách.

## Phân tích & đánh giá
**Đạt kỳ vọng:**
- Khung chạy đủ các phần đã chốt ở kế hoạch:
  - một model, code chen giữa;
  - luật đè số đúng lên phần ẩn;
  - bộ kiểm tra sinh lại;
  - kết quả hai chiều;
  - tổng kết 5 phần;
  - phiên "Khách quay lại".
- Luật chạy lại khớp hoàn toàn với khung bộ đo. Model nào ở bước 4 cũng nhận đúng cùng diễn biến.
- Có 47 test, chạy không cần model:
  - 32 test luật;
  - 15 test mới cho định dạng phần ẩn, dựng prompt, đọc nhãn, bộ kiểm tra và luồng một lượt (thay model bằng câu trả lời giả).
- Chạy lại cho cùng kết quả: seed cố định theo lượt và lần sinh lại.

**Vấn đề, rủi ro:**
1. **Model nhỏ chạy bằng prompt đóng vai kém.** Các lỗi thấy được:
   - khai hết thông tin ngay tin đầu: cả 4 tin mở đầu đều có mã đơn;
   - chép nguyên văn prompt;
   - nhầm xưng hô;
   - lặp câu;
   - viết dài, dấu câu chuẩn;
   - không chửi ở mức thô lỗ 3.

   Đây là điều kế hoạch dự đoán, và là lý do có bước fine-tune. Bước 4 sẽ đo đủ mốc A–C để có số so sánh.
2. **Bộ kiểm tra chỉ bắt lỗi lộ liễu.** 21/22 tin không bị bắt nhưng vẫn đọc ra giọng AI. Giọng AI kín (khai đủ ý, dấu câu chuẩn, chép prompt, nhầm xưng hô) phải chấm bằng người ở bước 4.
3. **Nhãn có thiên lệch khi ép danh sách.** Số liệu gán nhãn ở bước 4 phải tách lần viết đầu và lần ép.
4. **Chạy trên CPU chậm.** Ước lượng cho bước 4:
   - 68 phiên × 8,9 lượt × khoảng 18 giây, cộng 68 lần đọc system prompt khoảng 2 phút: khoảng 5 giờ mỗi model chỉ riêng phần đo cả hội thoại;
   - 479 câu gán nhãn, mỗi câu một thẻ khách khác nhau nên phải đọc lại system prompt (khoảng 1 phút): khoảng 8 giờ.
5. **Nhận xét cuối phiên có chỗ bịa.** Nếu ở bước 4 vẫn vậy thì theo kế hoạch dùng LLM lớn riêng cho việc này.

**Ảnh hưởng tới các bước sau:**
- Bước 4 dùng nguyên khung này: thêm các mốc A–C vào prompt và viết code chấm. Mốc A cần 5–10 tin mẫu của người thật; prompt hiện chưa có.
- Bước 5 sinh dữ liệu train đúng định dạng phần ẩn ở trên. Cách hiển thị lịch sử (giữ hay bỏ phần ẩn cũ) phải giống lúc chạy.
- Bước 8 (cho nhân viên dùng thử) nên chạy trên GPU: 18 giây mỗi lượt và hơn 2 phút cho tin đầu là quá chậm để tập thật.

## Quyết định cần chốt
Đã chốt cả hai (cuối mục). Giữ lại phần phân tích để biết vì sao chọn.

**1. Lịch sử hội thoại có giữ phần ẩn của các lượt khách cũ không?**

Chat template gốc của Qwen3.5 bỏ phần `<think>` của các lượt cũ, chỉ giữ ở lượt đang viết. Khung hiện giữ lại.
- **Giữ (đang dùng):**
  - mỗi lượt 18 giây thay vì 72 giây trên MacBook;
  - model thấy căng thẳng các lượt trước, nên khi chạy không có app (model tự tính số) dễ đúng hơn.

  Đổi lại, dữ liệu train ở bước 5 phải dựng lịch sử theo cách này, không dùng nguyên template gốc. Nếu ai đó chạy model bằng khung chat chuẩn của Ollama, phần ẩn cũ sẽ bị bỏ và model thấy khác lúc train.
- **Bỏ như template gốc:** đúng chuẩn, chạy được với mọi khung chat. Đổi lại, chậm gấp khoảng 4 lần trên CPU, và khi chạy không có app thì model phải tự đoán lại căng thẳng mà không thấy số cũ.

**Khuyến nghị: giữ.** Dùng thật luôn chạy qua code của khung. Chạy không có app chỉ là dự phòng, và có số cũ thì dự phòng tốt hơn. Đổi lại cách kia chỉ cần sửa một hàm (`render` trong `src/poc/sim/prompt.py`).

**2. Chạy bước 4 ở đâu?**
- **GPU T4 trên Kaggle hoặc Colab:** notebook mỏng gọi lại code trong `src/poc/`. Ước lượng nhanh hơn MacBook nhiều lần. Bạn cần mở notebook và bấm chạy. Dữ liệu gửi lên chỉ là bộ đo do Claude viết, không có dữ liệu khách thật.
- **MacBook chạy qua đêm:** không cần thao tác. Ước lượng khoảng 13 giờ cho mỗi model (cả hội thoại cộng gán nhãn), 3 model gần 2 ngày. Máy bận suốt thời gian đó.

**Khuyến nghị: GPU T4.** Bước 6–7 cũng cần notebook GPU, làm trước ở bước 4 thì kiểm tra luôn môi trường.

**Người dùng chốt 2026-12-19:** giữ phần ẩn cũ trong lịch sử; chạy bước 4 trên GPU T4 của Colab bản miễn phí. Kịch bản mục 6 đã ghi cách dựng lịch sử này, dữ liệu train ở bước 5 dựng theo.

**Kèm theo, cách chấm nhãn ở bước 4** (khuyến nghị, không cần chốt riêng): chấm ở lần viết đầu, nhãn ngoài danh sách tính là sai. Việc ép danh sách chỉ để màn hình chat chạy tiếp được.

## Việc để sau
- Bộ kiểm tra xưng hô "mình" → "tôi – bạn" từ căng thẳng 8: chưa làm. Đây là nét văn phong, không phải lỗi phải sinh lại. Đo bằng người ở bước 4.
- Chụp màn hình giao diện chat cho báo cáo: làm khi công cụ trình duyệt dùng được, hoặc ở bước 8.
- Nhân viên tốt nói hết câu chính sách mà khách chưa chốt (từ bước 2): chỉ ảnh hưởng khung bộ đo, không ảnh hưởng màn hình chat (nhân viên thật tự viết câu). Xử lý khi dựng dữ liệu train ở bước 5.
- Tin mẫu của người thật cho mốc A: chọn từ 26 lượt người gõ, ở bước 4.
- Chạy màn hình chat trên GPU (link Gradio tạm) cho buổi dùng thử: bước 8.

## Bước tiếp theo
Bước 4: đo mốc A–C chưa fine-tune trên cùng bộ đo, bắt đầu với Qwen3.5-4B, trên GPU T4 của Colab.
