"""Gọi model qua Ollama ở chế độ raw: code tự dựng chuỗi prompt theo chat template, để điền sẵn phần ẩn
rồi cho model viết tiếp (một lượt = model viết nhãn → code điền số → model viết tin khách).

Không thêm thư viện: dùng urllib gọi /api/generate.
"""
import json
import time
import urllib.request


def generate(prompt: str, model: str, url: str, options: dict, stop: list[str], fmt: dict | None = None,
             keep_alive: str = "30m") -> dict:
    """Sinh tiếp từ một chuỗi prompt đã dựng sẵn; trả về chữ sinh ra và số đo tốc độ.
    fmt: JSON schema ép đầu ra (dùng khi sinh lại nhãn bị sai danh sách).
    Lưu ý: Ollama có thể đẩy phần chữ nằm sau <think> sang trường `thinking`, nên ghép cả hai trường."""
    body = {"model": model, "prompt": prompt, "raw": True, "stream": False,
            "options": {**options, "stop": stop}, "keep_alive": keep_alive}
    if fmt:
        body["format"] = fmt
    req = urllib.request.Request(f"{url}/api/generate", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=900) as resp:
        out = json.loads(resp.read())
    text = (out.get("thinking") or "") + (out.get("response") or "")
    eval_s = out.get("eval_duration", 0) / 1e9
    return {"text": text, "seconds": round(time.time() - t0, 2),
            "prompt_tokens": out.get("prompt_eval_count", 0), "gen_tokens": out.get("eval_count", 0),
            "prompt_seconds": round(out.get("prompt_eval_duration", 0) / 1e9, 2),
            "tok_per_s": round(out.get("eval_count", 0) / eval_s, 2) if eval_s else None}
