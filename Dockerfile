# Single-service image: FastAPI serves the compiled React app from /app/dist.
# Build: docker build -t ufdr-sentinel:local .
# Run:   docker run -p 8000:8000 -e UFDR_ADMIN_PASSWORD=... -e UFDR_JWT_SECRET=... -v ufdr_data:/app/backend/data ufdr-sentinel:local

FROM node:20-alpine AS frontend
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.ts tsconfig.json tsconfig.app.json tsconfig.node.json eslint.config.js ./
COPY public ./public
COPY src ./src
RUN npm run build

FROM python:3.11-slim
WORKDIR /app/backend
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UFDR_ENV=local \
    UFDR_LIGHTWEIGHT_MODE=true \
    UFDR_DATA_DIR=/app/backend/data \
    UFDR_UPLOAD_DIR=/app/backend/uploads \
    UFDR_VECTOR_DIR=/app/backend/vector_index \
    UFDR_FRONTEND_DIR=/app/dist \
    UFDR_CORS_ORIGINS=http://127.0.0.1:8000

COPY backend/requirements-core.txt ./
RUN pip install --no-cache-dir -r requirements-core.txt && useradd --create-home --uid 10001 ufdr

COPY backend/app ./app
COPY backend/evaluation ./evaluation
COPY --from=frontend /src/dist /app/dist

RUN mkdir -p data uploads vector_index && chown -R ufdr:ufdr /app/backend /app/dist
USER ufdr

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

# Honour PORT for hosts such as Render; default 8000 locally.
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
