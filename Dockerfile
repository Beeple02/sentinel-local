# Pinned multi-arch index digest for python:3.11-slim-bookworm (2026-12-04).
FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 sentinel \
    && mkdir -p /app/data \
    && chown -R sentinel:sentinel /app

USER sentinel

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD sentinel --help > /dev/null || exit 1

CMD ["sentinel", "run", "--role", "node", "--source", "synthetic", "--headless"]
