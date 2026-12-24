# POC: fine-tune model nhỏ hỏi đáp luật Lao động & BHXH

POC kiểm tra xem fine-tune (LoRA) có giúp model nhỏ trả lời câu hỏi pháp luật tiếng Việt về **Lao động – Tiền lương** và **Bảo hiểm xã hội** tốt hơn chính model gốc hay không.

Luồng cuối cùng: câu hỏi → tìm 5 Điều luật trong kho SQLite (Bộ luật Lao động 2019, Luật BHXH 2024) → **Qwen3-0.6B** trả lời và trích Điều. So bản gốc với bản fine-tune (vòng 3) trên cùng câu hỏi, cùng 5 điều luật.

**Kết luận:** fine-tune dạy tốt hành vi (đúng khuôn trả lời, biết từ chối câu không nên trả lời 46% → 94%, nêu đúng Điều 26% → 49%), nhưng không dạy được việc áp luật vào hoàn cảnh cụ thể (câu hỏi thật của người dân đúng ý chính 2/20).

- Báo cáo tổng kết: [reports/step-08-tong-ket.md](reports/step-08-tong-ket.md)
- Tiến độ và quyết định từng bước: [reports/PROGRESS.md](reports/PROGRESS.md)

## Cấu trúc

```
configs/poc.yaml     tham số dùng chung (đường dẫn, ngưỡng, model, prompt)
src/poc/steps/       mỗi bước một script, s00 → s11 theo thứ tự chạy
src/poc/common/      đọc ghi dữ liệu, chuẩn hoá văn bản, nhận diện trích dẫn, prompt, nạp model/LoRA
src/poc/demo/        trang demo Gradio: bản gốc và bản fine-tune cạnh nhau
notebooks/           phần cần GPU (sinh câu trả lời, train, demo) chạy trên Colab T4
reports/             báo cáo từng bước, số liệu (data/) và biểu đồ (figures/)
data/, outputs/      dữ liệu, câu trả lời, điểm, adapter
```

## Các bước thực hiện dự án

Cần Python 3.12 và [uv](https://docs.astral.sh/uv/). Lệnh `uv run` chạy trên máy (không cần GPU); bước có ghi **Colab** chạy notebook trên GPU T4. Mọi script đọc tham số trong `configs/poc.yaml` và có `--limit` để chạy thử nhỏ trước.

**Lưu ý:** một số file đầu vào do các thử nghiệm trước tạo ra, nay không còn script dựng lại; phải có sẵn trên máy:
`data/processed/{sft_train,eval_dev,small_questions,small_questions_v2}.jsonl`, `outputs/predictions/{rag_context,base_rag__dev}.jsonl`, `outputs/scores/step-06.2-{doc-tay.jsonl,key.json}`.

### Bước 1: Thu thập dữ liệu, dựng kho luật

```bash
uv sync                                               # cài thư viện
uv run python -m poc.steps.s00_check_env              # kiểm tra môi trường, quyền tải dataset/model
uv run python -m poc.steps.s01_prepare_hdpl           # tải + làm sạch hỏi đáp thuvienphapluat, chia train/val/test theo thời gian
uv run python -m poc.steps.s02_collect_bhxh           # tải 590 câu hỏi thật từ cổng BHXH (1 request/giây), ẩn danh
uv run python -m poc.steps.s02_1_collect_extra        # tải thêm câu hỏi thật (không trùng 590 câu trên) để train
uv run python -m poc.steps.s03_laws                   # tải luật từ VanBan.org → data/processed/laws.db, đo phần tìm kiếm
uv run python -m poc.steps.s04_questions              # chọn câu đo, tìm sẵn 5 điều luật cho mỗi câu
```

### Bước 2: Đo model gốc

```bash
zip -r outputs/colab/poc-answer-bundle.zip src configs/poc.yaml data/processed/answer_questions.jsonl -x '*__pycache__*'
# Colab: chép zip lên MyDrive/poc/, chạy notebooks/05_answer_base_colab.ipynb, tải về answer.zip
unzip -o answer.zip -d outputs                        # → outputs/answer/predictions/
uv run python -m poc.steps.s06_score_base             # chấm bản gốc → reports/data/step-06.4.json
```

### Bước 3: Fine-tune vòng 2

```bash
# configs/poc.yaml: answer.round: 2
uv run python -m poc.steps.s07_train_data             # dựng dữ liệu train → data/processed/answer_train.jsonl
zip -r outputs/colab/poc-answer-ft-bundle.zip src configs/poc.yaml data/processed/answer_{questions,train}.jsonl -x '*__pycache__*'
# Colab: notebooks/08_train_v2_colab.ipynb (train + trả lời câu đo), tải về answer_ft.zip
unzip -o answer_ft.zip -d outputs                     # → outputs/answer_ft/{adapters,predictions,train}
uv run python -m poc.steps.s09_score_v2               # so vòng 2 với bản gốc → reports/data/step-06.4-ft.json
```

### Bước 4: Fine-tune vòng 3

```bash
# configs/poc.yaml: answer.round: 3 (bản này dùng cho demo)
uv run python -m poc.steps.s07_train_data             # thêm cặp câu đối chứng Có/Không → answer_train_v3.jsonl, answer_pairs.jsonl
zip -r outputs/colab/poc-answer-v3-bundle.zip src configs/poc.yaml data/processed/answer_{questions,train_v3,pairs}.jsonl outputs/answer_ft/adapters -x '*__pycache__*'
# Colab: notebooks/08_train_v3_colab.ipynb, tải về answer_v3.zip
unzip -o answer_v3.zip -d outputs                     # → outputs/answer_v3/adapters/answer_v3 (adapter cuối)
uv run python -m poc.steps.s10_score_v3               # so vòng 3 với vòng 2 và bản gốc → reports/data/step-06.4-v3.json
uv run python -m poc.steps.s11_summary                # số liệu cho báo cáo tổng kết → reports/data/step-08.json
```

`s06`, `s09`, `s10` còn xuất phiếu đọc tay (câu trả lời giấu tên A/B) vào `outputs/scores/`. Gán nhãn vào `reports/data/step-06.4-*doc-tay*.json` rồi chạy lại lệnh đó để gộp kết quả đọc tay.

### Bước 5: Demo và báo cáo

```bash
zip -r outputs/colab/poc-demo-bundle.zip src configs/poc.yaml data/processed/laws.db outputs/answer_v3/adapters -x '*__pycache__*'
# Colab: notebooks/demo_colab.ipynb, mở link Gradio tạm thời
uv run --with markdown-it-py python -m poc.export_reports   # xuất reports/step-*.md ra PDF
```

## Nguồn dữ liệu và giới hạn

- Hỏi đáp pháp luật: **thuvienphapluat.vn** (HF `tmquan/thuvienphapluat-vn-hdpl`). Câu hỏi thật: **Cổng TTĐT BHXH Việt Nam**, đã ẩn danh. Văn bản luật: **VanBan.org**.
- Câu trả lời phản ánh luật tại thời điểm dữ liệu. Câu mẫu, câu đo và nhãn đọc tay do Claude viết, chưa có chuyên gia luật kiểm tra.
