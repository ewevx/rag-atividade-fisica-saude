# Image of the API (step 6.5): FastAPI + RAG over the Guia de Atividade Física (Ministério da Saúde).
#
# The guide index and the embedding model are built INTO the image, so the container starts
# without downloads and every copy answers from the same index. The Groq key is NOT in the image:
# it is passed when the container runs.
#
# Build:  docker build -t rag-atividade-fisica .
# Run:    docker run --rm -p 8000:8000 --env-file .env rag-atividade-fisica
# Docs:   http://127.0.0.1:8000/docs

FROM python:3.10-slim

# Python and pip settings: no .pyc files, logs shown at once, no pip cache in the image
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Unprivileged user (uid 1000, as Hugging Face Spaces expects); its home holds the model cache
RUN useradd --create-home --uid 1000 app
WORKDIR /app

# CPU-only PyTorch first: the default wheel brings CUDA libraries (gigabytes) the API never uses.
# Its own layer, so changing the project code does not reinstall it.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
    --extra-index-url https://pypi.org/simple

# Project dependencies from pyproject.toml. A stub package is enough to install them, so this
# layer is reused while only the code under src/ changes.
COPY pyproject.toml ./
RUN mkdir -p src/rag_health && touch src/rag_health/__init__.py \
    && pip install -e .

# Code and data. The editable install keeps the package in /app/src, so the paths the code
# derives from its own location (data/, chroma_db/) point inside /app.
COPY src/ src/
COPY scripts/ scripts/
COPY data/ data/

# Everything below runs as the unprivileged user
RUN chown -R app:app /app
USER app
ENV HF_HOME=/home/app/.cache/huggingface \
    RAG_INDEX_DIR=/app/chroma_db

# Guide PDF: uses data/guia.pdf if it was in the build folder, otherwise downloads it from the
# official link. Either way the SHA-256 is checked, so the cited pages match the evaluated version.
# Then the index is built (this also downloads the embedding model into the image).
RUN python scripts/download_data.py --only guia.pdf \
    && python scripts/build_index.py

# From here on the model is read from the image only (no calls to Hugging Face at startup)
ENV HF_HUB_OFFLINE=1

# Hosts such as Render and Hugging Face Spaces set PORT; locally it defaults to 8000.
# --proxy-headers: behind the host's proxy, the rate limit sees each user's IP, not the proxy's.
EXPOSE 8000
CMD ["sh", "-c", "uvicorn rag_health.api.app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
