# One image, one link: the web app and the API served together.

# 1. Build the web app.
FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# 2. The API, serving the built web app and the Naira Eye model.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NV_WEB_DIR=/app/web \
    NV_NOTE_MODEL_PATH=/app/models/naira_eye.tflite

WORKDIR /app
RUN useradd --create-home --uid 10001 app

COPY backend/pyproject.toml ./
COPY backend/nairavoice ./nairavoice
RUN pip install ".[vision]"

COPY backend/migrations ./migrations
COPY backend/start.sh ./
COPY --from=web /web/build ./web
COPY android/app/src/main/assets/naira_eye.tflite ./models/naira_eye.tflite
RUN chmod +x start.sh && chown -R app:app /app

USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/healthz')"
CMD ["./start.sh"]
