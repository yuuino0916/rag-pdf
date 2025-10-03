# ---------- Stage 1: build frontend ----------
FROM node:20-alpine AS fe
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ .
RUN npm run build

# ---------- Stage 2: backend ----------
FROM python:3.11-slim AS be
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir uvicorn[standard]

COPY src/ ./src/
COPY data ./data

# frontend build artifacts
COPY --from=fe /web/dist/ ./web_dist/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WEB_DIST_DIR=web_dist

EXPOSE 8000

RUN mkdir -p /app/data/raw /app/data/chroma

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]



