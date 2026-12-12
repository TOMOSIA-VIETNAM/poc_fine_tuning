---
title: Hoi dap luat Lao dong BHXH POC
sdk: docker
app_port: 7860
pinned: false
---

# Hỏi đáp luật Lao động và BHXH (POC, chỉ dùng nội bộ)

Dịch vụ API: câu hỏi → tìm 5 điều luật trong kho → Qwen3-0.6B đã gộp LoRA vòng 3 (GGUF Q8_0, chạy bằng Ollama trong cùng container) trả lời → kiểm tra trích dẫn.
Space phải để **riêng tư**: dữ liệu train chỉ được dùng cho nghiên cứu nội bộ.

| Endpoint | Làm gì |
|---|---|
| `GET /health` | `{"status": "ok"}` khi đã nạp xong model |
| `POST /v1/ask` | `{"question": "..."}` → câu trả lời, 5 điều luật, kết quả kiểm tra trích dẫn |
| `POST /v1/ask/stream` | Như trên, trả từng đoạn (Server-Sent Events): `articles` → `token`… → `done` |
| `GET /v1/models`, `POST /v1/chat/completions` | Chuẩn OpenAI, cho giao diện chat (Open WebUI…); 5 điều luật và kiểm tra trích dẫn ghi ở cuối câu trả lời |
| `GET /docs` | Tài liệu API tự sinh |

Gọi từ backend (Space riêng tư nên cần HF token):

```bash
curl -X POST https://<owner>-<space>.hf.space/v1/ask \
  -H "Authorization: Bearer $HF_TOKEN" -H "Content-Type: application/json" \
  -d '{"question": "Đã đóng BHXH 8 năm, năm nay nghỉ ốm 35 ngày, có được hưởng cả 35 ngày không?"}'
```

Chạy trên CPU nên mỗi câu có thể mất vài chục giây; mỗi lúc chỉ trả lời một câu.
Câu trả lời chỉ để tham khảo, có thể sai dù ghi đúng Điều. Kho luật: Bộ luật Lao động 2019 và Luật BHXH 2024, nguyên văn từ VanBan.org.
Dữ liệu fine-tune: thuvienphapluat.vn và Cổng TTĐT BHXH Việt Nam (nghiên cứu nội bộ). Dịch vụ không ghi lại câu hỏi.
