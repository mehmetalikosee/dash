FROM python:3.11-slim AS builder

WORKDIR /build

RUN pip install --no-cache-dir --upgrade pip hatchling

COPY pyproject.toml ./
RUN pip install --no-cache-dir --prefix=/install .

COPY src/ ./src/

# ──────────────────────────────────────────────
FROM python:3.11-slim AS runtime

LABEL maintainer="dash-team" \
      description="E-commerce AI Agent — production image"

RUN groupadd --gid 1001 appgroup && \
    useradd --uid 1001 --gid appgroup --shell /bin/false --create-home appuser

COPY --from=builder /install /usr/local
COPY --from=builder /build/src /app/src

WORKDIR /app

RUN mkdir -p /app/logs && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import httpx; r = httpx.get('http://localhost:8080/health'); r.raise_for_status()"

CMD ["uvicorn", "src.api.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
