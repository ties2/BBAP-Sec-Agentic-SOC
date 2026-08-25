# Multi-stage build. Fixes vs. the reference doc:
#  - "buildessential" -> "build-essential" (real apt package)
#  - HEALTHCHECK targets /health, which the app now actually exposes
#  - runs as a non-root user (least privilege)
FROM python:3.11-slim AS builder
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.11-slim AS runtime
ENV PYTHONUNBUFFERED=1 APP_HOME=/app PATH="/install/bin:$PATH" PYTHONPATH=/app/src
WORKDIR $APP_HOME
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 appuser
COPY --from=builder /install /install
COPY . .
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD curl -f http://localhost:8000/health || exit 1
CMD ["uvicorn", "soc_triage.serving.app:app", "--host", "0.0.0.0", "--port", "8000"]
