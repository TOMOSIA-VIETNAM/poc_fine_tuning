# POC Fine-tuning LLM — Trợ lý hỏi đáp luật Lao động & BHXH

## Mục tiêu
Chứng minh fine-tune **Qwen3-4B-Instruct-2507** giúp trả lời câu hỏi pháp luật tiếng Việt về **Lao động – Tiền lương** và **Bảo hiểm xã hội** tốt hơn rõ rệt so với chính model gốc. So sánh chỉ gồm 2 hệ thống: **model gốc vs model sau fine-tune** — không dùng API model lớn, không dùng LLM-as-judge.

Model nhận câu hỏi đời thường → trả lời đúng ý, ngắn gọn, có trích căn cứ pháp luật, đúng giọng tư vấn, biết từ chối/chỉ đường khi không đủ căn cứ.

## Phạm vi (đã chốt)
- **Bước 0–6: chỉ fine-tuning, không RAG.** Fine-tune dạy *hành vi/kỹ năng* (hiểu câu hỏi, cấu trúc trả lời, trích dẫn, từ chối).
- **Từ Bước 6.1 (người dùng chốt 2026-12-03): thêm RAG.** Lý do: trích dẫn điều luật là phần bắt buộc, mà ba vòng fine-tune và prompt chi tiết đều không làm model nhớ đúng Điều. Giữ đơn giản: kho là **một file SQLite** (`data/processed/laws.db`, mỗi dòng một Điều), không dựng máy chủ hay vector database. Chỉ nối vào model khi điều đúng nằm trong 5 kết quả đầu ở ≥ 70% câu. Khi nối, so *model gốc + prompt chi tiết + kho* với *`sft_v3` + kho*.
- Câu trả lời phản ánh luật tại thời điểm dữ liệu train → luôn kèm câu miễn trừ, và **đo tỉ lệ bịa** ở mọi lần đánh giá.

## Dữ liệu (đã chốt)
| Tập | Nguồn | Ghi chú |
|---|---|---|
| Train / Val / Test 1 | HF `tmquan/thuvienphapluat-vn-hdpl` (config `documents`), lĩnh vực `Lao động - Tiền lương` + `Bảo hiểm` | Chia **theo thời gian** (train ≤ 2024, val/test 2025–2026), loại gần trùng giữa các tập. License "other" — nội dung © thuvienphapluat.vn, chỉ dùng nghiên cứu nội bộ |
| Test 2 (thực tế) | Cổng hỏi đáp BHXH VN `baohiemxahoi.gov.vn/hoidap` | Câu hỏi thật của người dân, đã ẩn danh. 590 câu (2019–4/2025): 264 chính sách = Test 2 chính, 326 tra hồ sơ/chuyển nơi khác = tập phụ chỉ đường. Tải ≤ 1 request/giây. Đáp án theo luật trước 7/2025. Ghi nguồn khi dùng lại |
| Câu hỏi thật thêm cho train + tập thử (từ vòng 3) | Cổng BHXH, 1.471 câu **khác** 590 câu test (`bhxh_extra.parquet`) | Đã ẩn danh, loại gần trùng Test 2. Đáp án dựa vào luật cũ không dùng để train. Tập thử `eval_dev` (360 câu) dùng để chọn model; test chỉ chạy khi tập thử đạt ngưỡng |
| Kho điều luật (từ Bước 6.1) | Trang văn bản công khai của `vanban.org` | Chỉ lấy nguyên văn luật, nghị định, thông tư cấp trung ương **đang có hiệu lực**; không lấy tóm tắt/chú giải của trang, không gọi `/api/`. Tối đa 1 trang / 2 giây. Trang là của công ty tư nhân và có chỗ chưa cập nhật (vd. Điều 139 Bộ luật Lao động) → **đối chiếu sửa đổi từng văn bản**, sửa tay ghi trong config. Ghi nguồn VanBan.org |
| Danh mục văn bản luật (để kiểm tra trích dẫn) | HF `th1nhng0/vietnamese-legal-documents` (config `metadata`) | Chỉ dùng để **kiểm tra** trích dẫn có thật, không đưa vào prompt |

Đã biết về dữ liệu (khảo sát 2026-11-30): hdpl nhiều bài SEO, nhãn lĩnh vực có bài lạc đề, ~89% bài có đuôi rác ("hình từ internet", footer), câu trả lời trung vị ~1.000 từ; cổng BHXH ~32.500 câu đã trả lời (2016 → 5/2025), câu trả lời trích Luật BHXH 2014, ~25% là tra hồ sơ cá nhân.

## Quy trình — làm TỪNG BƯỚC, dừng sau mỗi bước
| Bước | Nội dung | Skill |
|---|---|---|
| 0 | Thiết lập môi trường, cấu trúc thư mục, config | `poc-step` |
| 1 | Tải & làm sạch hdpl, chia train/val/test theo thời gian | `data-hdpl` |
| 1.1 | Cân bằng train: bỏ luật đã bị thay thế, 50/50 LĐ–BH, lấy mẫu theo √ chủ đề, ≤ 15 cặp/điều luật → 3.000 cặp | `data-hdpl` |
| 2 | Thu thập & ẩn danh tập test thực tế từ cổng BHXH | `data-bhxh-test` |
| 3 | Dựng dataset SFT (format chat, cắt gọn câu trả lời, mẫu từ chối) | `build-sft-dataset` |
| 4 | Baseline: model gốc trên Test 1 & 2 (chỉ số tự động + phiếu chấm người) | `evaluate` |
| 5 | Fine-tune LoRA/QLoRA (5b: DPO chống bịa — tùy chọn) | `train-lora` |
| 6 | Đánh giá sau fine-tune, so sánh, phân tích lỗi & tỉ lệ bịa | `evaluate` |
| 6.1 | Kho điều luật SQLite, đo riêng phần tìm kiếm | `poc-step` |
| 6.2 | Nối kho vào model, so model gốc và `sft_v3` (khi 6.1 đạt ngưỡng) | `evaluate` |
| 6.3 | Fine-tune model nhỏ `Qwen/Qwen3-0.6B` viết lại câu hỏi để tìm luật (người dùng chốt 2026-12-03). So chính: 0,6B gốc với 0,6B fine-tune trên cùng câu hỏi; model 4B chỉ viết mẫu và làm mốc tham khảo. Vòng 2 (vòng cuối): câu mẫu do Claude viết ngay trong phiên làm việc, không gọi API, người dùng đã đồng ý | `poc-step` |
| 6.4 | **So cả luồng 0,6B gốc với 0,6B fine-tune** (người dùng chốt 2026-12-04): câu hỏi gốc → tìm 5 điều luật trong kho → model 0,6B trả lời, có trích Điều. Không có model 4B trong luồng, 4B chỉ làm mốc tham khảo. Chặng 1: đo bản gốc. Chặng 2: chốt ngưỡng rồi mới fine-tune và so. Câu đo không dùng để train | `poc-step` |
| 7 | Trang demo hỏi thử | `demo-app` |
| 8 | Báo cáo tổng kết | `step-report` |

Quy tắc bắt buộc:
- **Mỗi lượt chỉ làm một bước.** Kết thúc bước = có báo cáo `reports/step-XX-*.md` + cập nhật `reports/PROGRESS.md`, rồi **dừng lại hỏi người dùng** trước khi sang bước sau.
- Trước khi làm bước nào: đọc `reports/PROGRESS.md` và báo cáo của bước trước; nạp skill `poc-step` và skill của bước đó.
- Mọi lựa chọn có đánh đổi (ngưỡng lọc, cách cắt câu trả lời, model gốc…) → nêu phương án + khuyến nghị trong báo cáo, không tự chốt âm thầm.

## Quy ước code
- **YAGNI — chỉ viết cái bước hiện tại cần.** Đây là POC, không phải sản phẩm:
  - Không dựng trước cho bước sau (hàm, tham số config, lớp trừu tượng, plugin/registry) khi bước này chưa dùng tới.
  - Không thêm tuỳ chọn, cờ CLI, nhánh xử lý "phòng khi cần" — ngoài `--limit` bắt buộc. Logic chỉ dùng một chỗ thì để tại chỗ; chỉ tách vào `src/poc/common/` khi bước thứ hai thực sự cần.
  - Ưu tiên hàm thuần + dict/dataclass đơn giản hơn class phân cấp; ưu tiên thư viện có sẵn hơn tự viết.
  - Thấy cần mở rộng → ghi vào mục "Hướng phát triển" / "Việc để sau" trong báo cáo, không code luôn.
- Python 3.12 qua `uv` (máy có Python 3.14 — quá mới cho nhiều thư viện ML). Chạy: `uv run python -m poc.steps.sXX_<tên>`.
- Mỗi bước = một script trong `src/poc/steps/`, đọc tham số từ `configs/poc.yaml`, chạy lại được (idempotent), có `--limit` để chạy thử nhỏ.
- **Comment:** tiếng Việt, ngắn. Docstring đầu file nói bước này làm gì, input → output. **Mỗi hàm (kể cả hàm lồng) có docstring một dòng nói hàm làm gì**; nếu có điểm cần chú ý (bẫy dữ liệu, tác dụng phụ, giả định) thì thêm 1–2 dòng `Lưu ý: …` ngắn gọn. Comment trong thân hàm chỉ giải thích *vì sao* / quyết định / bẫy dữ liệu — không diễn giải lại điều code đã thể hiện. Tên biến, hàm bằng tiếng Anh.
- Script sinh **số liệu + biểu đồ** (`reports/data/step-XX.json`, `reports/figures/step-XX-*.png`); phần **phân tích, đánh giá** do Claude viết vào báo cáo dựa trên số liệu đó.
- Biểu đồ: matplotlib, nạp skill `dataviz` trước khi vẽ. **Mỗi biểu đồ chỉ một đơn vị đo** — khác đơn vị thì quy đổi, tách biểu đồ, hoặc viết bằng chữ nếu chỉ vài con số (chi tiết trong skill `step-report`). Sơ đồ luồng: Mermaid trong markdown.

## Môi trường & phần cứng
- Máy local: MacBook Intel i5, 8 GB RAM, **không có GPU** → chỉ chạy xử lý dữ liệu, chấm điểm, vẽ báo cáo.
- Train và sinh câu trả lời của model nhỏ: **Google Colab / Kaggle (GPU T4)** qua notebook trong `notebooks/`. Notebook chỉ chứa phần cần GPU, gọi lại code trong `src/poc/`.
- Model gốc (đã chốt): `Qwen/Qwen3-4B-Instruct-2507` — Apache-2.0, không gated, tiếng Việt nằm trong danh sách ngôn ngữ Qwen3 hỗ trợ. Chọn thay Llama 3.2 3B vì model gốc đã khá tiếng Việt → mức cải thiện đo được phản ánh kỹ năng trả lời luật, không lẫn với việc học tiếng Việt.
- **Không dùng API bên ngoài** (Anthropic, OpenAI…). Đánh giá bằng chỉ số tự động + chấm tay mù (blind) một mẫu nhỏ.

## Cấu trúc thư mục
```
configs/poc.yaml          # tham số dùng chung (đường dẫn, ngưỡng lọc, seed, model)
src/poc/common/           # io, config, ẩn danh, chuẩn hoá văn bản, style biểu đồ
src/poc/steps/            # s01_prepare_hdpl.py, s02_collect_bhxh.py, ...
notebooks/                # chỉ phần chạy GPU (train, generate)
data/{raw,interim,processed,reference}/   # KHÔNG commit
outputs/{predictions,scores,adapters}/    # KHÔNG commit model/adapter
reports/PROGRESS.md       # trạng thái từng bước
reports/step-XX-*.md, reports/figures/, reports/data/
```

## Dữ liệu cá nhân & bản quyền
- Ẩn danh trước khi lưu ra `data/interim`: họ tên, email, số điện thoại, mã số BHXH (10 số), CCCD (12 số), số hồ sơ. Không lưu bản thô có thông tin cá nhân ngoài `data/raw/`.
- Không gửi dữ liệu chưa ẩn danh lên API bên ngoài.
- Ghi nguồn "Cổng TTĐT BHXH Việt Nam" và "thuvienphapluat.vn" trong báo cáo và trang demo.
