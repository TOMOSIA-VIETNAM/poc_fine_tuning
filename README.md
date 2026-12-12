# POC: fine-tune Qwen3 cho hỏi đáp luật Lao động & BHXH

POC này kiểm tra xem fine-tune một model nhỏ có giúp trả lời câu hỏi pháp luật tiếng Việt về **Lao động – Tiền lương** và **Bảo hiểm xã hội** tốt hơn rõ rệt so với chính model gốc hay không. Bản dùng cho demo là **Qwen3-0,6B + kho điều luật (RAG) + adapter LoRA vòng 3**.

Kết quả tổng kết: [reports/step-08-tong-ket.md](reports/step-08-tong-ket.md). Tiến độ từng bước: [reports/PROGRESS.md](reports/PROGRESS.md).

## Kết quả chính

So model 0,6B gốc với bản fine-tune, cùng kho luật, cùng 5 điều luật tìm được, cùng câu hỏi:

| Phép đo | Kết quả |
|---|---|
| Nêu đúng Điều luật (172 câu có căn cứ trong kho) | 26% (gốc) → 49% (vòng 3) |
| Không chịu trả lời dù có căn cứ (172 câu) | 47% (vòng 2) → 30% (vòng 3) |
| Kết luận Có/Không đúng (44 câu, điều luật chưa dạy) | 32% (vòng 2) → 55% (vòng 3) |
| Cặp câu đối chứng đúng cả hai câu (22 cặp) | 5/22, gần mức đoán bừa |
| Câu hỏi thật của người dân đúng ý chính (đọc 20 câu) | 0 (gốc) → 2 (vòng 3) |

Fine-tune dạy tốt **hành vi**: cách trình bày, chọn và trích Điều trong số được đưa, biết từ chối. Kiến thức luật đến từ kho tra cứu, không nằm trong model. Phần cần suy luận (so điều kiện, áp luật vào hoàn cảnh cụ thể) gần như không cải thiện.

## Kiến trúc

```
Câu hỏi
  → Retriever: BM25 + model nhúng e5-small, tìm 5 điều trong data/processed/laws.db
  → Ghép prompt: lời dặn + 5 điều + câu hỏi (rag_messages, tắt chế độ suy nghĩ)
  → Qwen3-0,6B + adapter LoRA vòng 3 (khi triển khai: gộp sẵn, GGUF Q8_0, chạy bằng Ollama)
  → Kiểm tra trích dẫn: Điều được nêu phải nằm trong 5 điều được đưa
```

Kho `laws.db` là một file SQLite: 359 Điều của Bộ luật Lao động 2019 và Luật BHXH 2024, kèm vector từng khoản.

## Cấu trúc thư mục

```
configs/poc.yaml          tham số dùng chung (đường dẫn, ngưỡng, seed, model, lời dặn system)
src/poc/common/           đọc ghi dữ liệu, config, chuẩn hoá văn bản, biểu đồ, nhận diện trích dẫn (legal.py),
                          ghép prompt (prompt.py), nạp model / sinh / fine-tune LoRA (llm.py, chỉ chạy trên GPU)
src/poc/steps/            mỗi bước một script, đánh số theo thứ tự chạy: s00_check_env.py … s11_summary.py (bảng dưới)
src/poc/demo/app.py       trang demo Gradio (Bước 7)
src/poc/deploy/           API cho Hugging Face Space và script đóng gói
deploy/space/             Dockerfile, requirements, README của Space
notebooks/                phần cần GPU (sinh câu trả lời, train), chạy trên Colab
data/, outputs/           dữ liệu, kết quả, adapter, model GGUF (không commit)
reports/                  báo cáo từng bước, số liệu, biểu đồ
```

## Chạy

Cần Python 3.12 qua [uv](https://docs.astral.sh/uv/). Máy local chỉ xử lý dữ liệu, chấm điểm và vẽ báo cáo; phần train và sinh câu trả lời chạy trên GPU T4 của Colab hoặc Kaggle.

```bash
uv sync
uv run python -m poc.steps.s00_check_env                 # kiểm tra môi trường
uv run python -m poc.steps.s01_prepare_hdpl --limit 50   # mỗi bước: chạy thử nhỏ với --limit, rồi chạy đủ
uv run --with markdown-it-py python -m poc.export_reports  # xuất báo cáo ra PDF
```

Luồng từ dữ liệu tới kết quả vòng 3 (chạy theo thứ tự, mỗi script đọc tham số trong `configs/poc.yaml`):

| Script | Việc | Chạy ở đâu |
|---|---|---|
| `s00_check_env` | Kiểm tra môi trường, quyền tải dataset và model | máy local |
| `s01_prepare_hdpl` | Tải, làm sạch hỏi đáp thuvienphapluat, chia train/val/test theo thời gian | máy local |
| `s02_collect_bhxh`, `s02_1_collect_extra` | Tải và ẩn danh câu hỏi thật từ cổng BHXH | máy local |
| `s03_laws` | Dựng kho `laws.db` (mỗi dòng một Điều), đo phần tìm kiếm | máy local |
| `s04_questions` | Chọn câu đo theo bốn nhóm (có căn cứ trong kho, luật khác, tra hồ sơ, ngoài lĩnh vực), thêm câu hỏi thật có nhãn, tìm sẵn 5 điều luật cho từng câu | máy local |
| `s05_answer_base` | Model 0,6B gốc trả lời câu đo | `notebooks/05_answer_base_colab.ipynb` |
| `s06_score_base` | Chấm bản gốc | máy local |
| `s07_train_data` | Dựng dữ liệu train (`answer.round`: 2 hoặc 3) | máy local |
| `s08_train` | Fine-tune LoRA rồi trả lời câu đo | vòng 2: `notebooks/08_train_v2_colab.ipynb`, vòng 3: `notebooks/08_train_v3_colab.ipynb` |
| `s09_score_v2`, `s10_score_v3` | Chấm vòng 2, vòng 3 so với bản gốc | máy local |
| `s11_summary` | Số liệu cho báo cáo tổng kết (đúng khuôn, nêu đúng Điều khi đã có điều đúng) | máy local |

Vòng 3 cần kết quả vòng 2: `s08_train` dùng adapter vòng 2 để trả lời câu đo Có/Không, `s10_score_v3` so vòng 3 với vòng 2. Tên file báo cáo vẫn theo số bước cũ (`reports/step-06.4-*`); `s03`–`s10` ứng với Bước 6.1, 6.2 và 6.4 trong `reports/PROGRESS.md`; `s11` ứng với Bước 8.

Một số file trong `data/processed/` do các thử nghiệm trước đó tạo ra và nay giữ cố định, không còn script dựng lại: `sft_train.jsonl` (câu kiểu tiêu đề và câu từ chối, nguồn của dữ liệu train), `eval_dev.jsonl` (tập thử để chọn câu đo), `small_questions.jsonl`, `small_questions_v2.jsonl` (câu hỏi thật đã gán điều luật đúng). Câu trả lời của model 4B (`outputs/predictions/base_rag__dev.jsonl`) cũng vậy, chỉ dùng làm mốc tham khảo khi chấm.

| Việc khác | Chạy ở đâu |
|---|---|
| Trang demo | `notebooks/demo_colab.ipynb`; trên máy: `PYTHONPATH=src python -m poc.demo.app` (cần cài thêm torch, transformers, peft, gradio; không có GPU thì chạy được nhưng chậm) |

## Triển khai (Hugging Face Docker Space)

Toàn bộ phần AI chạy trong **một Docker Space**, chung một container. Docker Space nay cần tài khoản PRO: tài khoản miễn phí bị từ chối khi tạo (lỗi 402, thử ngày 2026-12-11). Gói này cũng chạy được trên máy bất kỳ có Docker.

- **Ollama** chỉ chạy model: Qwen3-0,6B đã gộp adapter vòng 3, chuyển sang GGUF Q8_0 (~600 MB, nằm luôn trong repo của Space).
- **API FastAPI** làm phần còn lại: tìm 5 điều trong `laws.db`, ghép prompt, gọi Ollama, kiểm tra trích dẫn. API gửi prompt thô (`raw`) cho Ollama, ghép đúng chat template lúc train, nên không phụ thuộc template của Ollama.
- Tham số sinh nằm trong `Modelfile`: greedy (`temperature 0`), `num_ctx 8192` (prompt RAG ~3.000 token; mặc định của Ollama chỉ 4.096 và tự cắt prompt dài hơn mà không báo lỗi).

| File | Vai trò |
|---|---|
| `src/poc/deploy/api.py` | API: `GET /health`, `POST /v1/ask` (JSON), `POST /v1/ask/stream` (Server-Sent Events), `GET /v1/models` + `POST /v1/chat/completions` (chuẩn OpenAI, cho Open WebUI), tài liệu tự sinh ở `/docs` |
| `src/poc/deploy/prompt.py` | Ghép prompt theo chat template Qwen3, tắt chế độ suy nghĩ |
| `src/poc/deploy/export_ollama.py` | Gộp adapter, kiểm tra prompt khớp template của tokenizer, tạo model Ollama `luat-poc` từ file GGUF |
| `deploy/space/` | `Dockerfile` (cài Ollama bản CPU, nạp GGUF lúc build), `start.sh`, `requirements.txt`, `README.md` của Space |
| `src/poc/deploy/build_space.py` | Gom code, config, `laws.db`, file GGUF và `Modelfile` vào `outputs/space/` |

```bash
# 1. Gộp adapter → outputs/ollama/merged/
uv run --with "torch==2.2.2" --with "transformers==4.51.3" --with "peft==0.15.2" --with "numpy<2" python -m poc.deploy.export_ollama
# 2. Chuyển outputs/ollama/merged/ sang outputs/ollama/luat-poc.gguf (Q8_0) bằng convert_hf_to_gguf.py của llama.cpp
#    (Ollama 0.24 không tự nhập được Qwen3 từ safetensors)
# 3. Chạy lại lệnh 1 để tạo model Ollama `luat-poc`, thử trên máy:
PYTHONPATH=src uv run --with fastapi --with uvicorn --with "numpy<2" --with "pandas<3" --with "matplotlib<3.10" uvicorn poc.deploy.api:app --port 7860
# 4. Đóng gói và đẩy lên Space
uv run python -m poc.deploy.build_space
hf repos create <owner>/<space> --repo-type space --sdk docker --private
hf upload <owner>/<space> outputs/space . --repo-type space
```

Web kết nối qua **backend của web**: backend giữ HF token và gọi `POST https://<owner>-<space>.hf.space/v1/ask` kèm `Authorization: Bearer <HF_TOKEN>`; trình duyệt không gọi thẳng Space. Chưa đẩy lên Hugging Face lần nào, chưa build thử Docker image. Đã chạy thật trên laptop (Intel i5-8257U, CPU đang bị hạ xuống 56% tốc độ vì nóng): phần chậm là đọc prompt ~3.200 token (19–59 token/giây, tức 1–3 phút), còn viết câu trả lời ~150 token chỉ mất ~20 giây; tốc độ trên Space chưa đo. Bản GGUF chạy bằng engine khác và đã lượng tử hoá, nên **phải đo lại chất lượng** trước khi dùng các con số ở trên cho bản triển khai. Sơ đồ và chi tiết: [tài liệu triển khai](https://claude.ai/artifact/4z22gvx2HNiPdgFYQ9HrLu).

## Dữ liệu, nguồn và giới hạn

- Dữ liệu train: bộ hỏi đáp của **thuvienphapluat.vn** (Hugging Face `tmquan/thuvienphapluat-vn-hdpl`), chỉ dùng cho nghiên cứu nội bộ.
- Câu hỏi thật: **Cổng TTĐT BHXH Việt Nam**, đã ẩn danh trước khi dùng.
- Kho điều luật: nguyên văn từ **VanBan.org**.
- Vì giới hạn giấy phép dữ liệu, model và mọi nơi triển khai phải để **riêng tư, chỉ dùng nội bộ**. Không commit `data/`, `outputs/`, adapter hay khóa API.
- Câu trả lời phản ánh luật tại thời điểm dữ liệu và luôn kèm câu miễn trừ. Câu mẫu, bộ câu đo và nhãn đọc tay do Claude viết, chưa có chuyên gia luật kiểm tra.
