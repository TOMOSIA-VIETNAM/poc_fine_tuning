# Bước 00 — Thiết lập môi trường
> Ngày: 2026-11-30 · Trạng thái: Cần chốt quyết định · Script: `src/poc/steps/s00_check_env.py` · Số liệu: `reports/data/step-00.json`

## Tóm tắt
- Môi trường local sẵn sàng cho xử lý dữ liệu và chấm điểm: Python 3.12.13 qua `uv`, đủ thư viện, còn 151,7 GB ổ đĩa.
- Dataset train truy cập được; dung lượng thực sự cần tải chỉ **351,3 MB** (4 file `documents`), không phải ~7,9 GB của cả repo.
- Model gốc đã chốt: `Qwen/Qwen3-4B-Instruct-2507` — tồn tại, Apache-2.0, không cần xin quyền (đổi từ Llama 3.2 3B vì Qwen3 hỗ trợ tiếng Việt tốt hơn).
- **Máy không có GPU** (Intel i5, 8 GB RAM) → train và sinh câu trả lời chạy trên Colab/Kaggle.
- POC **không dùng API bên ngoài**: chỉ so sánh model gốc vs model fine-tuned bằng chỉ số tự động + chấm tay mù.

## Luồng toàn POC và nơi chạy
```mermaid
flowchart LR
    subgraph LOCAL["Máy local (CPU)"]
        S1["B1 · Làm sạch hdpl"] --> S3["B3 · Dataset SFT"]
        S2["B2 · Test BHXH thật"] --> S3
        S4["B4/B6 · Chấm tự động<br/>+ phiếu chấm tay"]
    end
    subgraph GPU["Kaggle / Colab (GPU T4)"]
        T5["B5 · Fine-tune LoRA<br/>Qwen3-4B"] --> G["Sinh câu trả lời<br/>model gốc & fine-tuned"]
    end
    S3 -- "sft_train/val.jsonl" --> T5
    S3 -- "test1/test2" --> G
    G -- "predictions.jsonl" --> S4
    S4 --> R["Báo cáo + B7 demo"]
```

## Cấu trúc dự án
```mermaid
flowchart TB
    ROOT["fine-tuning-poc/"] --> CFG["configs/poc.yaml<br/>tham số dùng chung"]
    ROOT --> SRC["src/poc/<br/>common/ · steps/"]
    ROOT --> NB["notebooks/<br/>chỉ phần cần GPU"]
    ROOT --> DATA["data/ raw · interim · processed<br/>(không commit)"]
    ROOT --> OUT["outputs/ predictions · adapters<br/>(không commit)"]
    ROOT --> REP["reports/ PROGRESS · step-XX · figures · data"]
```

## Kết quả kiểm tra
| Hạng mục | Kết quả |
|---|---|
| Python | 3.12.13 (máy có sẵn 3.14 — không dùng vì nhiều thư viện ML chưa hỗ trợ) |
| Thư viện chính | pandas 3.1.1 · pyarrow 26.0.1 · datasets 5.2.0 · huggingface-hub 2.5.0 · rapidfuzz 3.14.6 · matplotlib 3.11.2 |
| Phần cứng | Intel i5-8257U, 8 GB RAM, x86_64, không GPU để train |
| Ổ đĩa trống | 151,7 GB |
| Dataset `tmquan/thuvienphapluat-vn-hdpl` | OK · 4 file `documents-*.parquet` · 351,3 MB · cập nhật 2026-09-16 |
| Model gốc `Qwen/Qwen3-4B-Instruct-2507` | OK · Apache-2.0 · không gated |

## Phân chia việc local vs GPU
| Việc | Nơi chạy | Lý do |
|---|---|---|
| Tải, làm sạch, chia dữ liệu (B1–B3) | Local | ~351 MB, pandas đủ nhanh nếu chỉ đọc cột cần |
| Đếm token (B3) | Local | Chỉ cần tokenizer, chạy CPU |
| Fine-tune LoRA (B5) | Kaggle/Colab T4 | QLoRA 4B cần GPU ~10–14 GB VRAM |
| Sinh câu trả lời + perplexity (B4, B6) | Kaggle/Colab T4 | ~600 câu × 2 model; CPU i5 sẽ mất nhiều giờ |
| Chấm tự động, phiếu chấm tay, biểu đồ, báo cáo | Local | |

## Phân tích & đánh giá
- **Chọn Qwen3-4B thay Llama 3.2 3B:** Llama 3.2 không có tiếng Việt trong danh sách hỗ trợ chính thức (en, de, fr, it, pt, hi, es, th), nên mức cải thiện sau fine-tune sẽ lẫn giữa "học viết tiếng Việt" và "học trả lời luật". Qwen3 hỗ trợ tiếng Việt → khoảng cách trước/sau nhỏ hơn nhưng phản ánh đúng kỹ năng trả lời luật, và model cuối dùng thực tế tốt hơn.
- **Tokenizer không phải vấn đề:** đo thử cùng một đoạn hỏi đáp (78 từ), Llama 3.2 cần 93 token tiếng Việt so với 73 token bản tiếng Anh (×1,27), Qwen3 cần 102 so với 78 (×1,31). Khác biệt giữa hai model về tiếng Việt nằm ở dữ liệu huấn luyện, không phải ở tokenizer.
- **Không có LLM-as-judge** → chất lượng tổng thể dựa vào chấm tay mù ~60 câu; cần người chấm dành khoảng 1–2 giờ ở bước 6.
- **8 GB RAM**: bước 1 chỉ đọc các cột cần và lọc lĩnh vực ngay khi đọc.
- **Phụ thuộc Colab/Kaggle** là rủi ro tiến độ: notebook cần lưu checkpoint ra nơi lưu trữ ngoài để chạy tiếp được.

## Quyết định cần chốt
1. **Nơi chạy GPU:** khuyến nghị **Kaggle** cho train (30 giờ GPU/tuần, phiên tối đa ~12 giờ), Colab làm dự phòng.
2. **Người chấm tay** ở bước 4 (30 câu) và bước 6 (~60 cặp): bạn tự chấm hay có thêm người trong team?

## Bước tiếp theo
Bước 1 — tải 4 file `documents` của hdpl, lọc Lao động – Tiền lương + Bảo hiểm, làm sạch, chia train/val/test theo thời gian.
