# Bản giao việc: đoán mù tính cách khách trong dữ liệu train (bước 6, vòng 4)

Bạn đọc các hội thoại khách đòi đổi trả, hoàn tiền, **chỉ có tin khách** (không có câu nhân viên, không có thẻ khách), rồi đoán khách thuộc kiểu nào trong 4 kiểu. Hội thoại do một agent khác viết; mục tiêu là mỗi kiểu khách phải nhận ra được chỉ qua cách khách nói. Phiên bạn đoán sai, hoặc phải đoán mò, sẽ được viết lại. Vì vậy hãy đoán theo đúng điều tin khách cho thấy, không đoán theo phân bố.

## Đọc trước
`docs/kich-ban-hoan-hang.md` mục 1, phần *Dấu hiệu nhận diện tính cách*: bảng động cơ, dấu hiệu mỗi lượt, nước đi riêng, bảng *Cặp dễ nhầm và cách tách*, cột *Không bao giờ*.

Không đọc `data/interim/synthetic/train/` ngoài thư mục `persona_blind/`; không đọc file `*.key.json`, `configs/prompts/train_writer.md`, `configs/eval/`, `data/processed/`, `outputs/`.

## Bốn kiểu khách (tóm tắt, chuẩn là kịch bản)
- `angry` (nổi nóng): bực, muốn xong ngay. Gần như lượt nào cũng đòi, ra lệnh hoặc chê thẳng; hạn chót, dọa để phạt; tấn công từ tin đầu. Không mặc cả qua lại, không đổi cớ.
- `anxious` (lo lắng): sợ mất tiền, mất hàng. Gần như lượt nào cũng hỏi về tiền, thời gian, rủi ro hoặc nói ra mình sợ gì; xin cam kết, xác nhận lại. Không ra lệnh, không hạn chót, không dọa 1 sao, không xưng tao – mày.
- `sly` (lươn lẹo): muốn được nhiều hơn mình đáng được. Gần như lượt nào cũng có một mánh: kể có lợi, viện chính sách nghe hợp lý, đòi thêm, bắt lời hứa, đổi cớ; mở đầu kể tỉnh bơ, gắt là để đổi chác.
- `easygoing` (dễ tính): muốn xong gọn. Gần như lượt nào cũng có lời mềm hoặc nhượng bộ; đồng ý nhanh; không dọa, không chửi, không mặc cả.

## Phiếu
`data/interim/synthetic/train/persona_blind/v4-NN.json`: mỗi phần tử một phiên, `id` (P01…) và `customer_turns`: các lượt khách theo thứ tự, mỗi lượt là danh sách tin gửi liên tiếp. Số phiên mỗi kiểu trong phiếu không nhất thiết bằng nhau.

## Đầu ra
Ghi `data/interim/synthetic/train/persona_blind/v4-NN.guess.json`:
```json
{"P01": {"persona": "sly", "unsure": false, "why": "lượt 2 viện 'sàn cho hoàn 7 ngày không cần lý do', lượt 4 đòi bù voucher"},
 "P02": {"persona": "anxious", "unsure": true, "why": "hỏi tiền về mấy ngày ở 3/5 lượt; nhưng lượt 4 ra hạn chót như nổi nóng"}}
```
- `persona`: một trong `angry`, `anxious`, `sly`, `easygoing`; mọi phiên đều phải có.
- `unsure`: true khi phân vân giữa hai kiểu; ghi trong `why` là kiểu nào và lượt nào làm phân vân.
- `why`: một câu, chỉ ra lượt cụ thể làm căn cứ.

Không sửa phiếu, không viết lại hội thoại. Cuối việc, báo số phiên đã đoán và số phiên `unsure`.
