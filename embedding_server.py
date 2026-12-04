"""Konteyner içindeki web ve worker için tek, yerel MiniLM modeli."""
import json
import os
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("DO_NOT_TRACK", "1")
import torch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from sentence_transformers import SentenceTransformer
from embedding_priority import Scheduler


class EmbeddingHandler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        info = dict(self.server.model_info)
        with self.server.scheduler.condition:
            self.server.scheduler.active()
            info.update(active_chats=len(self.server.scheduler.leases),
                        throttled_batches=self.server.scheduler.throttled_batches)
        if self.server.model.device.type == "cuda":
            info.update(cuda_allocated_mib=round(torch.cuda.memory_allocated() / 2**20, 1),
                        cuda_reserved_mib=round(torch.cuda.memory_reserved() / 2**20, 1),
                        cuda_peak_allocated_mib=round(torch.cuda.max_memory_allocated() / 2**20, 1))
        self.reply(200 if self.path == "/health" else 404,
                   info if self.path == "/health" else {})

    def do_POST(self):
        if self.path.startswith("/priority/"):
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    return self.reply(400, {})
                data = json.loads(self.rfile.read(size))
                token = self.server.scheduler.lease(self.path.rsplit("/", 1)[-1], data.get("token"))
                return self.reply(200, {"token": token})
            except (ValueError, TypeError, AttributeError):
                return self.reply(400, {})
        if self.path != "/encode":
            return self.reply(404, {})
        try:
            size = int(self.headers["Content-Length"])
            if size > 8 * 1024 * 1024:
                return self.reply(413, {})
            texts = json.loads(self.rfile.read(size))
            if not isinstance(texts, list) or not texts or not all(isinstance(s, str) for s in texts):
                return self.reply(400, {})
            query = self.headers.get("X-Embedding-Priority") == "query"
            vectors = []
            start = 0
            while start < len(texts):
                with self.server.scheduler.slot(query=query) as throttled:
                    batch_size = min(2, self.server.batch_size) if throttled else self.server.batch_size
                    batch = self.server.model.encode(texts[start:start + batch_size], batch_size=batch_size,
                                                    normalize_embeddings=True, show_progress_bar=False)
                    vectors.extend(batch.tolist())
                    start += batch_size
            self.reply(200, vectors)
        except (ValueError, TypeError, KeyError):
            self.reply(400, {})


if __name__ == "__main__":
    model_name = os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    device = os.getenv("EMBEDDING_DEVICE", "auto")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device not in {"cpu", "cuda"}:
        raise ValueError("EMBEDDING_DEVICE: auto, cpu veya cuda olmalı")
    dtype = os.getenv("EMBEDDING_DTYPE", "float16")
    if dtype not in {"float16", "float32"}:
        raise ValueError("EMBEDDING_DTYPE: float16 veya float32 olmalı")
    batch_size = int(os.getenv("EMBEDDING_BATCH_SIZE", "8"))
    if not 1 <= batch_size <= 128:
        raise ValueError("EMBEDDING_BATCH_SIZE 1..128 aralığında olmalı")
    dtype = "float32" if device == "cpu" else dtype
    options = {"device": device, "model_kwargs": {"torch_dtype": getattr(torch, dtype)}}
    try:
        model = SentenceTransformer(model_name, local_files_only=True, **options)
    except OSError:
        model = SentenceTransformer(model_name, **options)
    with ThreadingHTTPServer(("127.0.0.1", 8766), EmbeddingHandler) as server:
        server.scheduler = Scheduler()
        server.model = model
        server.batch_size = batch_size
        server.model_info = {"model": model_name, "device": str(model.device),
                             "dtype": str(next(model.parameters()).dtype), "batch_size": batch_size}
        print(json.dumps(server.model_info), flush=True)
        server.serve_forever()
