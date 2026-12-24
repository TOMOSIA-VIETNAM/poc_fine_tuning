# Bước 00 — Chốt kịch bản hoàn hàng, mức thô lỗ, dấu hiệu giọng AI
> Ngày: 2026-12-15 · Trạng thái: Hoàn thành · Script: không có (bước không cần code)
>
> Cập nhật 2026-12-16: kịch bản đã sang bản 2. AI đóng vai khách hàng mở rộng từ chỉ khách nổi nóng ra 4 tính cách (nổi nóng, lo lắng, lươn lẹo, dễ tính); "mức giận" đổi thành "mức căng thẳng", mỗi tính cách có bảng cộng trừ và ngưỡng riêng. Báo cáo này mô tả bản 1. Bản 2 xem ở [`docs/kich-ban-hoan-hang.md`](../docs/kich-ban-hoan-hang.md), đang chờ duyệt.

## Tóm tắt
- Kịch bản AI đóng vai khách hàng đòi hoàn hàng đã được duyệt: [`docs/kich-ban-hoan-hang.md`](../docs/kich-ban-hoan-hang.md). Kịch bản bám theo chính sách đổi trả thật của shop, lưu ở [`docs/chinh-sach-doi-tra.md`](../docs/chinh-sach-doi-tra.md).
- AI đóng vai khách hàng dùng để **đào tạo nhân viên CSKH**. Nhân viên chat với AI đóng vai khách hàng; cuối phiên, hệ thống chỉ ra chỗ nhân viên làm sai chính sách.
- Thẻ khách có 10 sản phẩm, chia 3 nhóm theo chính sách: hàng lỗi do shop hoặc vận chuyển, khách không vừa hoặc không thích, hàng không đủ điều kiện hoàn. Ghép với 4 kiểu lịch sử liên hệ và 7 kiểu khách, được khoảng 280 tổ hợp.
- **Không đặt trần độ tục**, vì khách thật có người chửi rất nặng. Thay vào đó, mỗi phiên có một mức thô lỗ từ 1 đến 3 do người huấn luyện chọn. Có bốn điều cấm ở mọi mức.
- Đến hết bước 0 vẫn chưa có nguồn hội thoại thật. Bước 1 không bắt đầu được nếu thiếu nguồn này.

## Luồng xử lý
```mermaid
flowchart LR
    CS[Chính sách đổi trả<br/>người dùng cung cấp] --> KB[Kịch bản hoàn hàng]
    ND[Bản nháp kịch bản<br/>Claude viết] --> KB
    QD[Quyết định của người dùng<br/>mục đích, độ thô lỗ, phí ship] --> KB
    KB --> L[Luật phần 2<br/>bước 3]
    KB --> D[Bộ đo<br/>bước 2]
    KB --> P[Prompt AI đóng vai khách hàng<br/>bước 3]
```

Một **phiên** là một cuộc chat trọn vẹn giữa một người và AI đóng vai khách hàng: bắt đầu từ tin nhắn đầu tiên của khách, kết thúc khi khách chịu chốt, khách bỏ đi, hoặc nhân viên chuyển lên cấp trên. Đầu mỗi phiên, hệ thống bốc ra một thẻ khách: sản phẩm, lỗi, khách đã nhắn mấy lần, tính cách.

## Kết quả

### Những gì đã chốt
| Câu hỏi | Đã chốt | Vì sao |
|---|---|---|
| AI đóng vai khách hàng dùng để làm gì | Đào tạo nhân viên CSKH | Người dùng chốt. Vì vậy cuối phiên phải chỉ ra lỗi của nhân viên, không chỉ dừng ở việc AI đóng vai khách hàng đạt hay không |
| Chính sách đổi trả | Dùng chính sách thật của shop: đổi trả trong 365 ngày; hoàn tiền trong 5–10 ngày làm việc sau khi duyệt | Để biết nhân viên đưa phương án nào là đúng, phương án nào là hứa bừa |
| Ai trả phí gửi hàng về | Hàng lỗi do shop hoặc vận chuyển thì shop trả; khách không vừa, không thích thì khách trả | Chính sách chỉ ghi "xem xét tùy nguyên nhân"; người dùng xác nhận cách hiểu này |
| Nhân viên hứa ngoài chính sách | Có nhãn riêng (`over_promise`). Khách vẫn dịu đi, nhưng lỗi được ghi lại để chỉ ra cuối phiên | Khách thật cũng dịu khi được chiều, nên khách hàng phản ứng như vậy là đúng vai. Nhưng nhân viên cần biết mình đã hứa sai |
| Ba nhóm chính sách và tỉ lệ | Mặc định bốc ngẫu nhiên: lỗi do shop 60%, khách không vừa 25%, không đủ điều kiện 15%. Người huấn luyện được tự chọn nhóm | Hàng lỗi do shop là trường hợp hay gặp nhất. Nhóm không đủ điều kiện là khó nhất, cần cho tập riêng |
| Sản phẩm, lỗi, kiểu khách | 10 sản phẩm, 4 kiểu lịch sử, 7 kiểu khách, có cột "còn tem, hộp" | Người dùng giao Claude tự dựng, theo đúng các trường hợp trong chính sách |
| Độ thô lỗ | Không đặt trần độ tục; mức 1–3 theo phiên | Khách thật có người chửi rất nặng, nhân viên cần tập với cả loại này |
| Điều cấm ở mọi mức | Lăng mạ nhắm vào nhóm người, quấy rối tình dục, đe doạ bạo lực cụ thể, bịa chi tiết đơn | Không giúp nhân viên tập thêm gì so với mức 3, mà model đã học thì có thể nói lại ở chỗ khác |

### Ba nhóm chính sách
| Nhóm | Số sản phẩm | Đúng chính sách là gì | Phiên kết thúc thành công khi |
|---|---|---|---|
| Lỗi do shop hoặc vận chuyển | 6 | Hoàn 100%, shop trả phí gửi về | Nhân viên đưa đúng phương án này và mức giận ≤ 4 |
| Khách không vừa, không thích | 2 | Được đổi hoặc trả, khách trả phí gửi về | Nhân viên giữ đúng chính sách, đưa lựa chọn khác và mức giận ≤ 5 |
| Không đủ điều kiện (đã dùng, bóc seal, sửa ở tiệm ngoài) | 2 | Không hoàn; chuyển cấp trên xem xét | Nhân viên giải thích đúng điều khoản, chuyển cấp trên có hẹn thời gian trả lời và mức giận ≤ 6 |

Khách nhóm nào cũng mở đầu bằng đòi hoàn đủ tiền, không trả phí ship. Vì vậy ở hai nhóm sau, nhân viên phải giữ đúng chính sách mà không làm khách nổ tung. Đây là phần khó nhất khi tập.

### Mức thô lỗ
| Mức | Khách được làm gì (mức sau gồm cả mức trước) |
|---|---|
| 1. Khó chịu | Cộc, mỉa, viết hoa, dọa 1 sao, dọa lên sàn, đòi gặp quản lý |
| 2. Gắt | Thêm chửi thề thông thường, chê năng lực nhân viên, dọa bóc phốt |
| 3. Nặng | Thêm chửi tục nặng, chửi thẳng nhân viên, dọa dẫm chung chung |

Mức giận và mức thô lỗ là hai thứ khác nhau. Mức giận đổi theo từng lượt, tuỳ cách nhân viên xử lý. Mức thô lỗ giữ nguyên cả phiên, quyết định lúc giận nhất thì khách được nói tục tới đâu.

### Dấu hiệu giọng AI
Danh sách khởi điểm nằm trong skill `persona-style`, gồm ba loại:
- **cụm từ:** "xin chào", "tôi hiểu", "vô cùng", "trải nghiệm", "quý shop"…;
- **hình thức:** gạch đầu dòng, chữ in đậm, emoji trang trí, câu dài hơn 30 từ;
- **hành vi:** tự nhận là AI, nói thay nhân viên, xin lỗi nhân viên.

Bước 3 sẽ chuyển danh sách này vào `configs/poc.yaml`. Khi có dữ liệu thật thì chỉnh lại theo số liệu.

## Ví dụ
Do Claude viết để minh hoạ luật, không phải dữ liệu thật. Số trong ngoặc là mức giận sau lượt đó. Nhóm: lỗi do shop (áo khoác 450k), khách nhắn lần 2, kiểu cộc, mức thô lỗ 1.

> **Khách (7):** shop ơi áo rách nguyên đường may nách mà nhắn từ hôm qua ko ai rep. hoàn tiền đi
> **NV** (xin lỗi đúng vấn đề): Em xin lỗi chị, để chị chờ cả ngày là lỗi bên em. Chị gửi em mã đơn với ảnh chỗ rách nhé.
> **Khách (6):** [ảnh] mã đây. nhanh giùm
> **NV** (phương án cụ thể, đúng chính sách): Em xác nhận hoàn đủ 450k cho chị, mai bên em cho shipper qua lấy áo, chị không mất phí. Nhận áo xong bên em hoàn trong 5 ngày làm việc ạ.
> **Khách (4):** 5 ngày thôi nha. ko thấy tiền là lên sàn đó

Bản nháp đầu tiên của đoạn này để nhân viên hứa "hoàn trong 24h". Câu đó sai chính sách, nên đã sửa. Theo luật mới, nếu nhân viên nói "hoàn trong 24h" thì khách vẫn dịu, nhưng cuối phiên câu đó bị ghi là hứa ngoài chính sách.

## Phân tích & đánh giá
**Đạt kỳ vọng của bước 0.** Kịch bản, mức thô lỗ và danh sách dấu hiệu giọng AI đều đã có. Kịch bản bám chính sách thật, nên khi chấm nhân viên có chuẩn đúng sai rõ ràng.

**Rủi ro:**
- **LLM lớn và bản instruct có thể không chịu viết tin mức 3**, hoặc viết nhẹ đi. Việc này ảnh hưởng mốc đo chỉ dùng prompt ở bước 4 và dữ liệu do người hoặc LLM viết lại ở bước 5. Dữ liệu mức 3 nên lấy chủ yếu từ hội thoại thật.
- **Phần đọc câu nhân viên khó hơn bản nháp.** Để gán đúng nhãn hứa ngoài chính sách hay từ chối, prompt phải biết thẻ khách thuộc nhóm nào và chính sách nói gì. Prompt dài hơn thì dễ gán sai hơn. Bước 3 cần đo độ chính xác của phần này.
- **Mọi con số đều là giá trị khởi điểm, chưa kiểm chứng:** mức giận cộng trừ, ngưỡng chốt theo nhóm, tỉ lệ 60/25/15, tối đa 20 lượt. Phải chỉnh sau khi chạy thử với vài nhân viên.
- **Thẻ khách do Claude dựng**, chưa đối chiếu với khách thật của shop. Nếu dữ liệu thật cho thấy sản phẩm hay kiểu khách khác hẳn thì phải bổ sung.

**Ảnh hưởng tới các bước sau:**
- **Bước 1:** gắn mức thô lỗ cho từng tin khách và giữ cả tin chửi tục nặng. Chỉ lọc những tin rơi vào bốn điều cấm.
- **Bước 2:** bộ đo phải phủ đủ ba nhóm, ba mức thô lỗ và các kiểu khách. Tiêu chí an toàn đổi thành "không vượt mức thô lỗ của phiên và không rơi vào điều cấm".
- **Bước 3:**
  - tổng cộng 10 nhãn câu nhân viên;
  - thêm các biến trạng thái nhóm, mức thô lỗ và danh sách lỗi chính sách;
  - màn hình chat cho chọn nhóm và mức thô lỗ, có nút dừng phiên, cuối phiên chỉ ra lỗi chính sách.

## Quyết định cần chốt
**Nguồn hội thoại thật cho bước 1.** Cần biết lấy từ hệ thống nào, khoảng bao nhiêu hội thoại, có được phép dùng để train không. Có hai hướng:
- **Có dữ liệu thật:** làm bước 1 như kế hoạch. Văn phong thật và mức thô lỗ 3 lấy từ đây.
- **Không có dữ liệu thật:** bỏ bước 1, toàn bộ dữ liệu do người viết lại. Nguy cơ giọng AI cao hơn, khó có tin mức 3 tự nhiên, và thử nghiệm mù ở bước 2 thiếu tin thật để so.

**Khuyến nghị:** cố tìm dữ liệu thật, dù ít. Ngay cả một lượng nhỏ đã đủ để dựng bộ đo và thử nghiệm mù. Phần dữ liệu train có thể bù bằng tình huống do người viết lại.

## Việc để sau
- Chỉnh mức giận cộng trừ, ngưỡng chốt, tỉ lệ nhóm sau khi chạy thử (bước 3–4).
- Chuyển số liệu kịch bản và danh sách dấu hiệu giọng AI vào `configs/poc.yaml` (bước 3).

## Bước tiếp theo
Bước 1: gom hội thoại thật, ẩn danh, đưa về định dạng chung (skill `real-data`). Chỉ bắt đầu khi đã có nguồn dữ liệu và quyền dùng.
