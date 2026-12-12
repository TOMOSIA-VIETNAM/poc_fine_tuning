# Docker Space trên Hugging Face: dịch vụ API của POC (src/poc/deploy/api.py) + Ollama chạy model, cùng một container. Gói CPU miễn phí.
FROM python:3.12-slim

# Ollama cho Linux, bỏ thư viện GPU (gói miễn phí không có GPU) để image nhẹ. Ghim phiên bản cho build lặp lại được.
ARG OLLAMA_VERSION=0.24.0
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl zstd \
 && curl -fsSL "https://ollama.com/download/ollama-linux-amd64.tar.zst?version=${OLLAMA_VERSION}" | tar --zstd -x -C /usr \
 && rm -rf /usr/lib/ollama/cuda* /usr/lib/ollama/rocm* /usr/lib/ollama/vulkan* \
 && apt-get purge -y curl zstd && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

# Space chạy container bằng người dùng id 1000.
RUN useradd -m -u 1000 user
USER user
# Một request một lúc: CPU chỉ chạy nổi một câu, và mỗi request song song sẽ cần thêm bộ nhớ ngữ cảnh.
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONPATH=/home/user/app/src \
    OLLAMA_NUM_PARALLEL=1
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Tải sẵn model vector câu (tìm luật) lúc build, để Space thức dậy không phải tải lại.
RUN python -c "from huggingface_hub import hf_hub_download; [hf_hub_download('intfloat/multilingual-e5-small', f'onnx/{n}') for n in ('model.onnx', 'tokenizer.json')]"

COPY --chown=user . .
# Nạp file GGUF vào Ollama lúc build. Tên model phải trùng deploy.ollama_model trong configs/poc.yaml.
RUN ollama serve > /tmp/ollama-build.log 2>&1 & \
    until ollama list > /dev/null 2>&1; do sleep 1; done \
 && cd outputs/ollama && ollama create luat-poc -f Modelfile

EXPOSE 7860
CMD ["sh", "start.sh"]
