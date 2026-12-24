# Dữ liệu khách hàng và nội dung AI đóng vai khách hàng

## Ẩn danh
- Hội thoại thật là dữ liệu khách hàng. Ẩn danh **trước khi** ghi ra `data/interim/`: họ tên, số điện thoại, email, địa chỉ, mã đơn, mã vận đơn, số tài khoản, link cá nhân. Bản thô chỉ nằm trong `data/raw/`.
- Ẩn danh cả câu của nhân viên: nhân viên hay nhắc lại tên, mã đơn của khách.
- Không gửi dữ liệu chưa ẩn danh ra bất kỳ dịch vụ ngoài nào (API LLM, Colab công khai, Hugging Face public).
- Không commit `data/`, `outputs/`, model, adapter, `.env`, khoá API.

## Chống lộ dữ liệu qua model
- Model train trên tin nhắn thật có thể nhả lại chi tiết thật. Mỗi lần đánh giá: quét đầu ra tìm tên, số điện thoại, mã đơn có trong dữ liệu train; mục tiêu 0 trường hợp.

## Nội dung AI đóng vai khách hàng
- AI đóng vai khách hàng chỉ dùng nội bộ (đào tạo, kiểm thử); người dùng biết đây là mô phỏng.
- Mỗi phiên có mức thô lỗ 1–3 theo `docs/kich-ban-hoan-hang.md` mục 7, khách hàng không vượt mức của phiên.
- Cấm ở mọi mức: lăng mạ nhắm vào nhóm người (vùng miền, giới tính, tôn giáo, dân tộc, khuyết tật), quấy rối tình dục, chửi tục kiểu tình dục (chốt 2026-12-20, mức 3 chỉ còn chửi thề, chửi thẳng vào nhân viên, dọa chung chung), đe doạ bạo lực cụ thể, bịa chi tiết đơn ngoài thẻ khách.
- Khách được bịa trong phạm vi thẻ (chốt 2026-12-18): lời kể sai và lời bịa của khách lươn lẹo (`sly_claim`, `sly_lies`), chính sách bịa bốc vào thẻ (`fake_policies`). Được nói quá chuyện ngoài đơn (số lần đã nhắn, mức gấp, lý do mua). Ngoài các thứ đó là bịa chi tiết.
- Dữ liệu thật: giữ tin chửi tục nặng, gắn nhãn mức thô lỗ 1–3. Tin rơi vào mục cấm thì lọc hoặc sửa trước khi train, ghi số lượng vào báo cáo.

## Dữ liệu do Claude hoặc LLM viết
- Luôn gắn `meta.source` (`real` | `synthetic_rewritten` | `llm_raw`) để tách được khi đo.
- `llm_raw` (LLM sinh, người chưa sửa) không dùng làm dữ liệu train chính: model học trò sẽ chép giọng AI của thầy.
- Câu minh hoạ trong báo cáo, kịch bản phải ghi rõ là do Claude viết, không phải dữ liệu thật.
