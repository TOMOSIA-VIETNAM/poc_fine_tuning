---
name: build-dataset
description: Bước 5 (dữ liệu SFT) và dữ liệu DPO ở bước 7 - đổi hội thoại thật sang dạng đảo vai (tin nhân viên là đầu vào, tin khách là đầu ra), gắn trạng thái kịch bản từng lượt, bổ sung tình huống còn thiếu do người viết lại, dựng cặp chosen/rejected chống giọng AI, kiểm tra token và trùng với bộ đo. Dùng khi làm bước 5, bước 7, hoặc khi đổi định dạng dữ liệu train.
---

# Dữ liệu train AI đóng vai khách hàng

Input: `data/processed/{train,val}.jsonl` (skill `real-data`). Không dùng phần bộ đo.

## Định dạng SFT (chat, tương thích Unsloth/TRL; chốt 2026-12-16: một model, 3 việc)
Việc 1 + 2 (gán nhãn trong phần ẩn, viết tin khách) chung một mẫu:
```json
{"messages": [
  {"role": "system", "content": "<khung cố định + thẻ khách + chính sách>"},
  {"role": "user", "content": "(bắt đầu phiên)"},
  {"role": "assistant", "content": "<think>nhãn: - · căng thẳng: 7 · bước: B1</think>\nshop ơi áo rách nguyên đường may…"},
  {"role": "user", "content": "Dạ chị đợi em kiểm tra chút nhé"},
  {"role": "assistant", "content": "<think>nhãn: stall · căng thẳng: 7 → 9 · bước: B1</think>\nđợi?? đợi từ hôm qua rồi"}],
 "meta": {"conversation_id": "...", "task": "turn", "source": "...", "persona": "angry|anxious|sly|easygoing"}}
```
Việc 3 (nhận xét cuối phiên): mẫu riêng, `meta.task = "review"`; system prompt nhận xét + cả hội thoại + kết quả do code tính → assistant viết kiểu khách, tin dẫn chứng, nhận xét cách xử lý.
- **Đảo vai:** nhân viên là `user`, khách là `assistant`. Loss chỉ trên phần `assistant`, **gồm cả phần ẩn**.
- Phần ẩn theo **đúng định dạng** của skill `simulator`; nhãn, căng thẳng, bước lấy từ luật (`src/poc/sim/rules.py`). Kiểm tra chat template của model gốc có giữ `<think>` ở các lượt cũ không; không giữ thì tách mỗi lượt khách thành một mẫu riêng.
- Tin khách gửi liên tiếp gộp thành một lượt `assistant`, mỗi tin một dòng.
- System prompt khung (phần cố định) lưu trong config, dùng y hệt khi train, đo và chạy.

## Câu nhân viên trong dữ liệu train (thêm 2026-12-16)
- Model phải học gán nhãn trên câu nhân viên gõ tự do → câu nhân viên do agent viết **theo ngữ cảnh** (đọc tin khách vừa rồi, ăn khớp), đa dạng cách nói; không ghép câu mẫu cố định như trang đóng vai.
- Nhãn có sẵn từ khung, nhưng câu viết ra có thể lệch nhãn → cho một lượt Claude gán nhãn mù (không thấy nhãn khung), chỗ lệch thì sửa câu hoặc đổi nhãn, ghi số lượng.
- Có đủ ca khó: câu mang hai ý, câu giống nhau ở nhóm chính sách khác nhau, hứa sai trá hình ("em cố gắng hoàn sớm trong ngày cho chị").
- Khung bốc nhãn phải hợp lý: không quá 2 nhãn giống nhau liền nhau, nhân viên "tốt" không xin lỗi lặp, câu đầu không lạc đề, không lặp nguyên văn.
- Có đủ câu nhân viên giải thích đầy đủ (lý do, điều khoản, quy trình, mốc), câu chỉ ra bằng chứng (`evidence_explain`, chỉ dùng dòng bằng chứng của thẻ) và câu tư vấn sai chính sách (`misinform`). Lượt gán nhãn mù phải tách được các cặp dễ nhầm: `evidence_explain` với `blame` (có bằng chứng cụ thể hay không), `misinform` với `policy_refusal` (có dẫn "quy định" sai hay không), `misinform` với `over_promise` (sai thiệt hay sai lợi cho khách).
- Có câu xác nhận thông tin, gợi ít nhất một phương án đúng chính sách rồi hỏi ý khách, không hỏi ngược "muốn bên em hỗ trợ sao" (`confirm_and_ask`, thêm 2026-12-18); tách được với `concrete_solution` (đã nêu đủ phí, mốc chưa) và `ask_again`. Chính sách theo bản 2 (`docs/chinh-sach-doi-tra.md`): thời hạn theo món, hàng đã dùng tách theo hao hụt, lỗi không thấy rõ qua ảnh thì nhân viên mời gửi về kiểm tra chứ không kết luận vội (`photo_clear` trong thẻ). Hàng ảnh hưởng sức khoẻ (thẻ có `health`, `facts`): nhân viên tỏ ra tiếc, giải thích thành phần, giấy tờ, quy trình rồi mới hỏi thông tin. Nhân viên ưu tiên mời đổi, khách đòi mới nói tới hoàn, hỏi khách chưa ưng chỗ nào để tư vấn đổi. Câu nhân viên viết theo `response_guide` trong `configs/eval/label_cases.yaml` và kết quả người dùng chấm giọng văn ở bước 2.
- Cần lấy hàng về thì nhân viên nói shop cho shipper qua lấy, không bảo khách tự gửi; ai chịu phí theo chính sách (thêm 2026-12-18).
- Câu nhân viên đáp vào điều khách vừa nêu trước rồi mới dẫn chính sách. Trước khi sinh dữ liệu, thêm dòng *Thông tin sản phẩm* (thành phần, xuất xứ, giấy phép, cách dùng) cho từng sản phẩm trong `configs/poc.yaml`, để nhân viên bênh hàng mà không bịa (người dùng duyệt 2026-12-17).

## Gắn trạng thái cho hội thoại thật
Khách thật không theo luật của mình, nên phải gán: Claude gán nhãn câu nhân viên, gán bước và mức giận từng lượt khách (LLM gán, người duyệt mẫu ≥ 30 lượt, báo độ khớp). Luật chỉ dùng để kiểm tra chênh lệch, không ép mức giận thật theo luật.

## Bổ sung tình huống còn thiếu
- Thiếu gì thì đo từ dữ liệu thật trước: hội thoại dài, "bạn là AI à?", nhân viên đổ lỗi, từng kiểu khách.
- LLM lớn (hoặc Claude trong phiên làm việc) viết nháp → **người viết lại** theo skill `persona-style` → `source: synthetic_rewritten`. Không đưa `llm_raw` vào train.
- Tỉ lệ dữ liệu bổ sung so với dữ liệu thật: nêu phương án và khuyến nghị trong báo cáo, không tự chốt.

## Cặp DPO (bước 7)
- Cùng ngữ cảnh: `chosen` = tin khách thật hoặc đã viết lại cho giống người; `rejected` = tin model SFT sinh ra còn giọng AI, dịu quá nhanh hoặc lệch vai.
- `rejected` lấy từ đầu ra trên train/val, **không lấy từ bộ đo**.
- Ghi loại lỗi của từng `rejected` để biết DPO đang sửa lỗi gì.

## Kiểm tra trước khi xuất
- Đếm token bằng tokenizer của model gốc (đo thật, không ước theo số từ); chọn `max_seq_length` theo p95; hội thoại vượt thì cắt theo cửa sổ lượt, ghi số lượng.
- Không trùng bộ đo: theo `conversation_id` và gần trùng nội dung.
- Quét lại thông tin cá nhân sót.
- In 5 mẫu ngẫu nhiên đầy đủ vào báo cáo.

## Số liệu cho báo cáo
Số hội thoại, số lượt khách theo `source` và kiểu khách; phân bố token; phân bố mức giận và bước; số cặp DPO theo loại lỗi.
