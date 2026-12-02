FROM python:3.14-slim-bookworm AS builder
WORKDIR /app

# Pinned, so a new uv release cannot change the build without a commit.
COPY --from=ghcr.io/astral-sh/uv:0.11.26 /uv /uvx /usr/local/bin/
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY src ./src
RUN uv sync --frozen --no-dev

FROM python:3.14-slim-bookworm AS final
WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/src /app/

ENV PATH="/app/.venv/bin:$PATH"
# Uvicorn runs several workers; Prometheus metrics are aggregated across them.
ENV PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus-metrics

# Ready means the API answers and reaches the database. The first start takes 40 s to 2 min
# (migrations, then four workers importing their libraries) depending on the machine. A long
# start period costs nothing: the container turns healthy as soon as one check passes.
HEALTHCHECK --interval=10s --timeout=5s --start-period=180s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/ready', timeout=4)"

COPY docker/shopping_assistant/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
