#!/bin/sh
# Chạy Ollama nền, chờ sẵn sàng rồi chạy API; API gọi Ollama ở localhost:11434.
ollama serve &
until ollama list > /dev/null 2>&1; do sleep 1; done
exec uvicorn poc.deploy.api:app --host 0.0.0.0 --port 7860
