# Kế hoạch thu thập dữ liệu cho 4 tính cách

> Trạng thái: đề xuất 2026-12-16, **chờ người dùng duyệt**. Mọi con số về số phiên, số giờ đều là **ước lượng**, chỉnh lại sau buổi làm thử.
> Bốn tính cách: nổi nóng, lo lắng, lươn lẹo, dễ tính ([`tinh-cach-khach.md`](tinh-cach-khach.md)). Tình huống: đòi hoàn hàng ([`kich-ban-hoan-hang.md`](kich-ban-hoan-hang.md)).

## Vì sao phải tự tạo
Không có dataset công khai nào chứa hội thoại tiếng Việt giữa khách đòi hoàn hàng và nhân viên ([`step-01-tim-nguon-du-lieu.md`](../reports/step-01-tim-nguon-du-lieu.md)). Vì vậy dữ liệu chính phải tự tạo.

Có ba nguồn công khai giúp giảm một phần việc, nhưng không thay được dữ liệu đóng vai:
- **Đánh giá Shopee giữ nguyên cách gõ:** làm mốc văn phong thật cho bộ đo.
- **TWCS (tiếng Anh, hội thoại thật):** tham khảo cách khách leo thang để chỉnh luật và soạn tình huống cho người đóng vai.
- **CSConDa:** mốc cách khách Việt gõ tin nhắn.

## Ba nguồn, theo thứ tự ưu tiên
| Nguồn | Ghi nguồn (`meta.source`) | Dùng cho | Ghi chú |
|---|---|---|---|
| Chat thật của shop, nếu có | `real` | Bộ đo trước; còn dư thì train (nhiều thì chia, ít thì chỉ test) | Phải ẩn danh trước khi xử lý. Chủ yếu cho nổi nóng, lo lắng, dễ tính. Lươn lẹo gần như không gắn nhãn được |
| Nhân viên đóng vai | `roleplay` | **Bộ đo** và một phần dữ liệu train | Nguồn chính, và là nguồn duy nhất cho lươn lẹo |
| Claude viết nháp, nhân viên sửa | `synthetic_rewritten` | Dữ liệu train, chỉ cho tính cách chưa đạt ở mốc chưa fine-tune | Không bao giờ dùng cho bộ đo |

`roleplay` là giá trị mới của `meta.source`. Lý do thêm: dữ liệu này do người thật gõ nhưng không phải khách thật, nên cần tách riêng khi đo.

## Nguồn 1: nhân viên đóng vai

### Chuẩn bị
- **Thẻ khách in sẵn cho người đóng khách:** sản phẩm, lỗi, nhóm chính sách, lịch sử liên hệ, tính cách, cách nói, mức thô lỗ. Riêng tính cách lươn lẹo có thêm dòng **"sự thật khách giấu"**, ví dụ "giày đã đi 2 tuần, bong đế vì đi mưa".
- **Một trang hướng dẫn cho mỗi tính cách, viết bằng lời thường:** khách muốn gì, khi nào căng lên, khi nào dịu xuống, khi nào bỏ đi. Không dùng mã nhãn hay số mục của kịch bản.
- **Thông tin cho người đóng nhân viên:** chỉ những gì nhân viên thật được thấy, tức thông tin đơn hàng và chính sách. Người này không xem thẻ khách, nhất là dòng "sự thật khách giấu".
- **Trang chat hai người do Claude dựng**, tự ghi log ra JSONL theo định dạng chung. Mất khoảng nửa ngày làm việc (ước lượng). Không dùng Zalo hay Messenger: xuất dữ liệu khó, và dễ lẫn thông tin cá nhân.

### Một phiên
1. Hai người ghép cặp: một đóng khách, một đóng nhân viên. Phiên sau đổi vai.
2. Gõ trên điện thoại nếu được, vì gõ trên điện thoại mới có viết tắt, sai chính tả, nhắn nhiều tin ngắn như khách thật.
3. Chat tới khi khách chốt, khách bỏ đi, hoặc nhân viên chuyển lên cấp trên.
4. **Ngay sau phiên**, người đóng khách xem lại từng tin của mình và chấm mức căng thẳng 2–10. Đây là nhãn thật của người trong vai, dùng để kiểm tra luật và chấm model.
5. Người đóng nhân viên tự đánh dấu chỗ mình nghĩ đã làm sai chính sách. Sau đó đối chiếu với nhãn của phần đọc câu nhân viên để đo độ chính xác của phần này.

### Quy tắc
- Không dùng tên thật, số điện thoại thật, mã đơn thật. Mọi chi tiết lấy từ thẻ khách.
- **Mức thô lỗ do người đóng tự chọn.** Không ai bị ép phải gõ chửi tục nặng; ai thoải mái thì nhận mức 3.
- Báo trước cho nhân viên rằng tin họ gõ sẽ dùng để đo và train model nội bộ, và họ được rút phiên của mình ra.
- **Người đã viết cho bộ đo không viết cho tập train**, để model không học thuộc giọng của người trong bộ đo.

### Số lượng (ước lượng)
| Phần | Số phiên | Thời gian |
|---|---|---|
| Làm thử | 5 phiên | 1 buổi, để sửa thẻ, hướng dẫn và trang chat |
| Bộ đo | 25 phiên mỗi tính cách, tổng 100 phiên | Khoảng 15 phút mỗi phiên × 2 người, tổng **khoảng 50 giờ-người** |
| Train từ đóng vai (nếu còn thời gian) | Càng nhiều càng tốt | Đây là dữ liệu train tốt nhất, vì do người thật gõ từ đầu |

Ví dụ: 5 nhân viên, mỗi người khoảng 10 giờ là xong bộ đo.

## Nguồn 2: Claude viết nháp, nhân viên sửa
Chỉ làm sau khi đã đo mốc chưa fine-tune (bước 4), và chỉ cho tính cách nào chưa đạt ngưỡng.

1. Claude viết nháp hội thoại theo thẻ khách, tính cách và luật kịch bản. Mỗi lượt có sẵn nhãn câu nhân viên và mức căng thẳng, vì nháp sinh ra theo đúng luật.
2. Nhân viên sửa **tin của khách** cho giống người thật gõ: cắt ngắn, viết tắt, bỏ chữ kiểu văn viết, sửa chỗ phản ứng sai tính cách. Tin của nhân viên chỉ sửa khi sai chính sách.
3. Kiểm tra tự động dấu hiệu giọng AI sau khi sửa; còn dấu hiệu thì trả lại để sửa tiếp.
4. **Dùng thêm cho DPO ở bước 7:** bản nháp của Claude là câu "bị loại", bản nhân viên sửa là câu "được chọn". Đây đúng là cặp dữ liệu cần để dạy model tránh giọng AI, không tốn thêm công.

Số lượng (ước lượng): 100–200 hội thoại cho mỗi tính cách chưa đạt. Sửa khoảng 5 phút mỗi hội thoại, nên một tính cách cần khoảng 8–17 giờ-người.

## Nguồn 3: chat thật của shop
Nếu có, xử lý theo skill `real-data`: ẩn danh trước, lọc hội thoại về đổi trả, gắn tính cách, mức căng thẳng và mức thô lỗ cho từng hội thoại. Nguồn này ưu tiên cho bộ đo, vì là khách thật.

## Thứ tự làm
```mermaid
flowchart LR
    A[Sửa kịch bản<br/>cho 4 tính cách] --> B[Thẻ khách, hướng dẫn,<br/>trang chat]
    B --> C[Làm thử 5 phiên]
    C --> D[Bộ đo:<br/>khoảng 100 phiên đóng vai]
    D --> E[Đo mốc chưa fine-tune]
    E -->|tính cách chưa đạt| F[Claude nháp,<br/>nhân viên sửa]
    F --> G[SFT, rồi DPO<br/>từ cặp nháp và bản sửa]
```

## Cần người dùng trả lời
- Shop có lịch sử chat thật về đổi trả không?
- Bao nhiêu nhân viên tham gia, mỗi người được bao nhiêu giờ?
- Nhân viên ngồi cùng một chỗ hay làm từ xa? Câu trả lời quyết định trang chat chạy trong mạng nội bộ hay phải đưa lên mạng.
