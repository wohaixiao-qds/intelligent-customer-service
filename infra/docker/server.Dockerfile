FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY server /app/server
COPY infra/docker/server-entrypoint.sh /app/server-entrypoint.sh

WORKDIR /app/server

RUN python -m pip install --upgrade pip \
    && python -m pip install -e ".[dev]" \
    && chmod +x /app/server-entrypoint.sh

EXPOSE 8000

CMD ["/app/server-entrypoint.sh"]
