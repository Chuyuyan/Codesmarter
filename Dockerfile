# syntax = docker/dockerfile:1

FROM python:3.11-slim

WORKDIR /app

# git for /clone_and_index, ripgrep for keyword search.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git ripgrep \
    && rm -rf /var/lib/apt/lists/*

# CPU-only torch first: on linux the default wheel bundles CUDA libraries and
# multiplies the image by gigabytes for a machine with no GPU. Installing the
# cpu wheel up front satisfies sentence-transformers' torch dependency.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the embedding model into the image so a cold start does not begin with
# a 90MB download. SENTENCE_TRANSFORMERS_HOME pins the cache to a path that
# exists at runtime regardless of which user the process runs as.
ENV SENTENCE_TRANSFORMERS_HOME=/app/.model-cache
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY backend ./backend
COPY static ./static
COPY templates ./templates

EXPOSE 8080

# One worker: the SQLite database and the file-watcher registry live in this
# process. gthread keeps SSE streams from monopolising the server; the long
# timeout covers indexing a freshly cloned repository inside a request.
CMD ["gunicorn", "backend.app:app", \
     "--bind", "0.0.0.0:8080", \
     "--workers", "1", \
     "--worker-class", "gthread", \
     "--threads", "8", \
     "--timeout", "300"]
