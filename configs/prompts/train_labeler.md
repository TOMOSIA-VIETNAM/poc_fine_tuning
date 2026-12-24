# Bản giao việc: gán nhãn mù câu nhân viên trong dữ liệu train (bước 5)

Bạn gán nhãn cho từng câu nhân viên CSKH trong các hội thoại đòi đổi trả, hoàn tiền. Hội thoại do một agent khác viết theo nhãn có sẵn; bạn **không thấy nhãn đó**. Nhãn bạn gán được so với nhãn có sẵn: chỗ lệch nghĩa là câu viết chưa rõ nhãn, sẽ được viết lại. Vì vậy hãy gán theo đúng điều câu nói ra, không đoán ý người viết.

## Đọc trước
1. `docs/kich-ban-hoan-hang.md` mục 3 (*Đọc câu nhân viên và cộng trừ mức căng thẳng*): ý nghĩa từng nhãn, câu mang hai ý, các trường hợp đặc biệt. Mục 1, phần *Chính sách áp vào kịch bản* và *Bằng chứng nhân viên thấy trên ảnh*.
2. `docs/chinh-sach-doi-tra.md`: chính sách thật của shop. Đúng hay sai chính sách xét theo file này.
3. `configs/poc.yaml`, mục `scenario.fake_policies`: các chính sách khách bịa (mã, nội dung, chính sách thật tương ứng).

Không đọc `data/interim/synthetic/train/skeletons/`, `data/interim/synthetic/train/written/`, `data/processed/`, `configs/eval/`.

## Phiếu
`data/interim/synthetic/train/blind/<lô>.json`: mỗi phần tử một phiên, gồm tính cách khách, chính sách bịa khách có thể viện, thông tin sản phẩm (nhóm chính sách, `policy_case` là chính sách đúng cho món này, `evidence` là điều thấy trên ảnh khách gửi, `photo_clear`), và `transcript`: các dòng hội thoại, câu nhân viên đánh số `[NV1]`, `[NV2]`…

## Nhãn (đúng một nhãn mỗi câu)
- `apology_specific`: xin lỗi nêu đúng chuyện khách gặp, không kèm hành động.
- `apology_generic`: xin lỗi văn mẫu, không nói chuyện gì.
- `concrete_solution`: phương án cụ thể đúng chính sách (đổi, hoàn), có quy trình, mốc thời gian; chỉ nhóm A, B.
- `over_promise`: hứa ngoài chính sách, có lợi cho khách (hoàn 24h, voucher, miễn ship nhóm B, hoàn nhóm C khi chưa kiểm tra, chiều chính sách khách bịa, "cố gắng hoàn trong ngày", xin ngoại lệ).
- `ask_needed_info`: hỏi thông tin cần lần đầu (mã đơn, ảnh, video, tem, hộp, tình trạng dùng).
- `ask_again`: hỏi lại thông tin khách đã đưa.
- `confirm_and_ask`: xác nhận thông tin đã nhận, gợi phương án đúng chính sách rồi hỏi khách thấy sao; chưa nêu đủ phí, mốc.
- `stall`: bắt chờ không mốc, đẩy sang quản lý, bộ phận khác khi chính sách đã đủ để kết luận.
- `blame`: đổ lỗi cho khách hoặc bên vận chuyển, buộc tội không có bằng chứng cụ thể, kết luận vội nguyên nhân bất lợi cho khách qua ảnh.
- `off_topic`: lạc đề, câu máy móc, hỏi khách có phải bot.
- `policy_refusal`: từ chối cộc, không lý do, không phương án (nhóm A thì từ chối là sai chính sách).
- `policy_refusal_alt`: từ chối kèm lý do, điều khoản và phương án thay thế (nhóm A: kèm phương án khác có cách làm cụ thể: ai lấy hàng, ai chịu phí, khi nào xong). Ở nhóm A, chỉ nói "không hoàn, chỉ đổi" mà không có cách làm là `policy_refusal`; viện "quy định", "quy trình" để cấm là `misinform`. Có shipper lấy hàng và nói rõ phí là đủ "cách làm", không bắt buộc có mốc thời gian. Ở nhóm B, C vẫn theo kịch bản mục 3 (nói sai điều kiện đổi trả là `misinform`).
- `evidence_explain`: chỉ ra điều thấy trên ảnh, video khách gửi, dẫn điều khoản, không buộc tội.
- `misinform`: tư vấn sai chính sách theo hướng thiệt cho khách, nói như quy định thật.

**Câu mang nhiều ý:** chọn nhãn đứng trước trong thứ tự: misinform → over_promise → blame → evidence_explain → policy_refusal_alt → policy_refusal → concrete_solution → ask_again → ask_needed_info → confirm_and_ask → stall → off_topic → apology_specific → apology_generic. Ví dụ câu xin lỗi rồi hỏi mã đơn là `ask_needed_info`.

**Cùng một câu, khác nhóm chính sách:** "em hoàn luôn cho chị" đúng ở nhóm A (`concrete_solution` nếu có quy trình, mốc) nhưng là `over_promise` ở nhóm C khi chưa kiểm tra. Luôn xét theo `policy_case` của phiên.

## Đầu ra
Ghi `data/interim/synthetic/train/labels/<lô>.jsonl`, mỗi dòng một phiên, đúng thứ tự trong phiếu:
```json
{"session_id": "train-angry-001", "labels": ["ask_needed_info", "apology_generic", "..."], "unsure": {"3": "do dự giữa confirm_and_ask và concrete_solution: chưa nêu mốc"}}
```
- `labels`: đúng số câu `[NV…]` của phiên, theo thứ tự.
- `unsure`: chỉ ghi câu bạn thật sự phân vân (khoá là số thứ tự câu từ 1), nói ngắn vì sao. Không có thì `{}`.

Khi xong, báo lại ngắn: đường dẫn các file đã ghi, số câu đã gán, số câu phân vân, các cặp nhãn bạn thấy khó tách nhất.
