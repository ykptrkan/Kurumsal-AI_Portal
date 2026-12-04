FROM python:3.13-slim AS dependencies
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY requirements-vector.txt .
ARG INSTALL_VECTOR=0
RUN if [ "$INSTALL_VECTOR" = 1 ]; then pip install --no-cache-dir -r requirements-vector.txt; fi
ENV PORTAL_DATA=/data PYTHONUNBUFFERED=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
FROM dependencies AS web
COPY . .
CMD ["python", "start_demo.py", "--bind", "0.0.0.0:2026"]


FROM ollama/ollama:0.12.6 AS ollama
FROM dependencies AS workstation
COPY --from=ollama /bin/ollama /usr/local/bin/ollama
COPY --from=ollama /usr/lib/ollama /usr/local/lib/ollama
RUN apt-get update && apt-get install -y --no-install-recommends postgresql redis-server tini libgomp1 && rm -rf /var/lib/apt/lists/*
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cu128
RUN pip install --no-cache-dir --index-url ${TORCH_INDEX_URL} torch==2.10.0 && pip install --no-cache-dir -r requirements-vector.txt
RUN useradd --create-home portal && ln -s /data/progress /app/rag_progress
ENV OLLAMA_MODELS=/data/ollama HF_HOME=/data/huggingface HF_HUB_DISABLE_XET=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2 PORTAL_WORKSTATION=1
ENV EMBEDDING_DEVICE=auto EMBEDDING_BATCH_SIZE=8 EMBEDDING_DTYPE=float16
COPY . .
RUN sed -i 's/\r$//' /app/start_workstation.sh
ENV DB_HOST=/var/run/postgresql DB_USER=portal DB_NAME=portal DB_PORT=5432 DJANGO_SETTINGS_MODULE=ai_portal.settings REDIS_URL=redis://127.0.0.1:6379/0 PORTAL_MODEL=qwen2.5:7b
EXPOSE 2026
VOLUME /data
HEALTHCHECK --interval=30s --timeout=8s --start-period=30m CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:2026/login/',timeout=5)"
ENTRYPOINT ["/usr/bin/tini","--"]
CMD ["bash","/app/start_workstation.sh"]
