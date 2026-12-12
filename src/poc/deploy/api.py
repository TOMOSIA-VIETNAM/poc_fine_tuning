"""Dịch vụ API cho phần AI (Hugging Face Docker Space): câu hỏi → tìm 5 điều luật → model Ollama (Qwen3-0.6B đã gộp LoRA vòng 3) trả lời → kiểm tra trích dẫn.

Cùng luồng với Bước 6.4 và trang demo: tìm luật bằng câu hỏi gốc, prompt ngắn, tắt chế độ suy nghĩ, greedy.
Ollama chỉ chạy model; tìm luật, ghép prompt và kiểm tra trích dẫn nằm ở đây.
Input : data/processed/laws.db, model Ollama `deploy.ollama_model` (tạo bằng poc.deploy.export_ollama), configs/poc.yaml
API   : GET  /health
        POST /v1/ask         {"question": "..."} → câu trả lời, 5 điều luật, kết quả kiểm tra trích dẫn (JSON)
        POST /v1/ask/stream  như trên, trả từng đoạn (Server-Sent Events): articles → token … → done
        GET  /v1/models, POST /v1/chat/completions  chuẩn OpenAI, để giao diện chat như Open WebUI kết nối vào;
                             cùng luồng như trên, 5 điều luật và kết quả kiểm tra trích dẫn ghi ở cuối câu trả lời
Chạy  : PYTHONPATH=src uvicorn poc.deploy.api:app --port 7860   (cần Ollama đang chạy; tài liệu API tự sinh ở /docs)
Không ghi lại câu hỏi người dùng gửi.
"""
import json
import re
import sqlite3
import time
from contextlib import asynccontextmanager

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from poc.common.config import load_config
from poc.common.legal import cited
from poc.common.prompt import chat_prompt, rag_messages
from poc.steps import s03_laws as laws

CFG, ANSWER, DEP = load_config()["demo"], load_config()["answer"], load_config()["deploy"]
FIELDS = ("van_ban", "so_hieu", "dieu", "tieu_de", "noi_dung")
STATE: dict = {}


def generate(prompt: str, stream: bool) -> requests.Response:
    """Gửi prompt thô cho Ollama; tham số sinh (greedy, ngữ cảnh, số token tối đa) nằm trong Modelfile.
    Lưu ý: raw=True để Ollama không bọc thêm template của nó, prompt giữ đúng như lúc train;
    keep_alive=-1 để model không bị dỡ khỏi bộ nhớ sau 5 phút không ai hỏi."""
    r = requests.post(f"{DEP['ollama_url']}/api/generate", stream=stream, timeout=600,
                      json={"model": DEP["ollama_model"], "prompt": prompt, "raw": True, "stream": stream, "keep_alive": -1})
    r.raise_for_status()
    return r


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Nạp một lần khi dịch vụ khởi động: danh sách điều trong kho, model vector câu, và nạp model vào Ollama."""
    con = sqlite3.connect(laws.DB)
    STATE["known"] = set(laws.article_ids(con).values())
    laws.search(con, "khởi động")   # nạp sẵn model vector câu để câu hỏi đầu tiên không bị chậm
    generate(chat_prompt([{"role": "user", "content": "Xin chào"}]), stream=False)   # Ollama nạp model ở lần gọi đầu
    STATE["ready"] = True
    yield


app = FastAPI(title="Hỏi đáp luật Lao động và BHXH (POC)", lifespan=lifespan)


class AskRequest(BaseModel):
    """Thân request của /v1/ask và /v1/ask/stream."""
    question: str


def prepare(question: str) -> tuple[list[dict], str]:
    """Kiểm tra câu hỏi, tìm 5 điều luật và dựng đúng prompt lúc train; trả về điều luật và prompt."""
    question = question.strip()
    if not question:
        raise HTTPException(422, "Câu hỏi trống.")
    if len(question) > CFG["max_question_chars"]:
        raise HTTPException(422, f"Câu hỏi dài quá {CFG['max_question_chars']} ký tự.")
    con = sqlite3.connect(laws.DB)   # mỗi request một kết nối, vì FastAPI chạy request ở nhiều luồng
    articles = laws.search(con, question)
    return articles, chat_prompt(rag_messages(ANSWER["system_prompt"], articles, question))


def check_citations(answer: str, articles: list[dict]) -> list[dict]:
    """Mỗi Điều câu trả lời nêu: trong 5 điều được đưa, được 5 điều đó dẫn chiếu tới, ngoài 5 điều, hay không có trong kho.
    Lưu ý: chỉ kiểm tra Điều lấy từ đâu, không kiểm tra nội dung đúng sai; quy tắc giống trang demo."""
    given = {laws.key(a) for a in articles}
    referred = set(re.findall(r"Điều\s+(\d+)", " ".join(a["noi_dung"] for a in articles)))
    out = []
    for c in sorted(cited(answer), key=lambda c: int(c.split("#")[1])):
        law, n = c.split("#")
        status = ("trong_5_dieu" if c in given else "duoc_dan_chieu" if law != "khac" and n in referred
                  else "ngoai_5_dieu" if c in STATE["known"] else "khong_co_trong_kho")
        out.append({"so_hieu": law, "dieu": n, "trang_thai": status})
    return out


def finish(answer: str, articles: list[dict], seconds: float) -> dict:
    """Phần kết của câu trả lời: chữ, kết quả kiểm tra trích dẫn, thời gian sinh."""
    cites = check_citations(answer, articles)
    return {"answer": answer, "citations": cites,
            "citation_ok": all(c["trang_thai"] in ("trong_5_dieu", "duoc_dan_chieu") for c in cites), "seconds": round(seconds, 1)}


def sse(event: str, data: dict) -> str:
    """Một sự kiện Server-Sent Events."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/health")
def health() -> dict:
    """Dịch vụ đã sẵn sàng (đã nạp kho luật và model) hay chưa."""
    return {"status": "ok" if STATE.get("ready") else "loading"}


@app.post("/v1/ask")
def ask(req: AskRequest) -> dict:
    """Trả lời một câu hỏi, trả JSON khi đã viết xong.
    Lưu ý: Ollama tự xếp hàng các request; CPU chỉ chạy nổi một câu một lúc nên request sau chờ request trước."""
    articles, prompt = prepare(req.question)
    t0 = time.time()
    answer = generate(prompt, stream=False).json()["response"].strip()
    return {"articles": [{k: a[k] for k in FIELDS} for a in articles], **finish(answer, articles, time.time() - t0)}


@app.post("/v1/ask/stream")
def ask_stream(req: AskRequest) -> StreamingResponse:
    """Trả lời một câu hỏi, gửi từng đoạn: 5 điều luật trước, rồi chữ của câu trả lời, cuối cùng là kết quả kiểm tra trích dẫn."""
    articles, prompt = prepare(req.question)

    def events():
        """Chuỗi sự kiện gửi cho client; Ollama trả mỗi dòng một đoạn JSON.
        Lưu ý: kiểm tra trích dẫn chỉ làm được sau khi câu trả lời viết xong, nên nằm ở sự kiện cuối."""
        yield sse("articles", {"articles": [{k: a[k] for k in FIELDS} for a in articles]})
        parts, t0 = [], time.time()
        for line in generate(prompt, stream=True).iter_lines():
            piece = json.loads(line)["response"]
            if piece:   # dòng cuối của Ollama (done) không có chữ
                parts.append(piece)
                yield sse("token", {"text": piece})
        yield sse("done", finish("".join(parts).strip(), articles, time.time() - t0))

    return StreamingResponse(events(), media_type="text/event-stream")


# ---------- chuẩn OpenAI, cho giao diện chat (Open WebUI…) ----------
STATUS_TEXT = {"trong_5_dieu": "nằm trong 5 điều đã tìm", "duoc_dan_chieu": "được 5 điều đó dẫn chiếu tới",
               "ngoai_5_dieu": "NGOÀI 5 điều đã tìm, cần kiểm tra lại", "khong_co_trong_kho": "KHÔNG có trong kho luật, có thể bịa"}


class ChatRequest(BaseModel):
    """Thân request /v1/chat/completions; các trường khác của chuẩn OpenAI (temperature…) bị bỏ qua vì tham số sinh cố định trong Modelfile."""
    model: str = ""
    messages: list[dict]
    stream: bool = False


def last_question(messages: list[dict]) -> str:
    """Câu hỏi = tin nhắn cuối của người dùng.
    Lưu ý: bỏ lịch sử hội thoại, vì model chỉ được train hỏi một câu đáp một câu; nội dung có thể là chuỗi hoặc danh sách phần (chuẩn OpenAI)."""
    content = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    if isinstance(content, list):
        content = " ".join(p.get("text", "") for p in content if p.get("type") == "text")
    return content


def footer(articles: list[dict], result: dict) -> str:
    """Phần ghi thêm ở cuối câu trả lời: 5 điều luật đã đưa cho model và kết quả kiểm tra trích dẫn."""
    found = "\n".join(f"- Điều {a['dieu']} {a['van_ban']}: {a['tieu_de']}" for a in articles)
    checks = "\n".join(f"- Điều {c['dieu']} ({c['so_hieu']}): {STATUS_TEXT[c['trang_thai']]}" for c in result["citations"]) or "- Câu trả lời không nêu Điều nào"
    return f"\n\n---\n**5 điều luật đã tìm:**\n{found}\n\n**Kiểm tra trích dẫn:**\n{checks}"


def completion(text: str, delta: bool, finish: str | None = None) -> dict:
    """Một kết quả (hoặc một đoạn khi stream) theo khuôn chat.completion của OpenAI."""
    key = "delta" if delta else "message"
    return {"id": "chatcmpl-poc", "object": "chat.completion.chunk" if delta else "chat.completion", "created": int(time.time()),
            "model": DEP["ollama_model"], "choices": [{"index": 0, key: {"role": "assistant", "content": text}, "finish_reason": finish}]}


@app.get("/v1/models")
def models() -> dict:
    """Danh sách model theo chuẩn OpenAI: chỉ một model, là cả luồng tìm luật + trả lời."""
    return {"object": "list", "data": [{"id": DEP["ollama_model"], "object": "model", "created": 0, "owned_by": "poc"}]}


@app.post("/v1/chat/completions")
def chat_completions(req: ChatRequest):
    """Trả lời câu hỏi cuối của người dùng theo chuẩn OpenAI, có stream; 5 điều luật và kiểm tra trích dẫn nằm ở cuối câu trả lời."""
    articles, prompt = prepare(last_question(req.messages))
    t0 = time.time()
    if not req.stream:
        answer = generate(prompt, stream=False).json()["response"].strip()
        return completion(answer + footer(articles, finish(answer, articles, time.time() - t0)), delta=False, finish="stop")

    def events():
        """Từng đoạn chữ theo chuẩn OpenAI, rồi phần ghi thêm, rồi [DONE]."""
        parts = []
        for line in generate(prompt, stream=True).iter_lines():
            piece = json.loads(line)["response"]
            if piece:
                parts.append(piece)
                yield f"data: {json.dumps(completion(piece, delta=True), ensure_ascii=False)}\n\n"
        answer = "".join(parts).strip()
        yield f"data: {json.dumps(completion(footer(articles, finish(answer, articles, time.time() - t0)), delta=True, finish='stop'), ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
