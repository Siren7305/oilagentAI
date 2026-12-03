FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --ignore-scripts; else npm install --ignore-scripts --no-audit --no-fund; fi
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OIL_STATIC_DIR=/app/static
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --system oilagent && useradd --system --gid oilagent --home-dir /app oilagent
COPY backend/pyproject.toml ./pyproject.toml
# Install the pinned dependency set in a source-independent layer. The real
# package source is copied afterwards, so ordinary code changes do not force a
# new download of the large ML wheels.
RUN mkdir -p app && touch app/__init__.py \
    && pip install --no-cache-dir .
COPY backend/app ./app
COPY --from=frontend-builder /build/frontend/dist ./static
RUN chown -R oilagent:oilagent /app

USER oilagent
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
