# syntax=docker/dockerfile:1

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    BOLETARIA_PROJECT_ROOT=/app \
    BOLETARIA_ENV=production \
    PORT=8080

RUN groupadd --system boletaria \
    && useradd --system --gid boletaria --home-dir /app --shell /usr/sbin/nologin boletaria

WORKDIR /app

# Install Python package + cloud extras (gunicorn) first for better layer caching.
COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --upgrade pip \
    && pip install ".[cloud]"

# Copy runtime configuration, pre-built zone rasters, web UI, and worker scripts.
COPY config ./config
COPY data ./data
COPY web ./web
COPY scripts/sync_weather_store.py scripts/send_daily_alerts.py ./scripts/

RUN mkdir -p \
        /app/data/weather_cache \
        /app/data/tile_cache \
        /app/data/vision_images \
        /app/data/users \
        /app/data/permits \
        /app/data/user_reports \
        /tmp/matplotlib \
    && chown -R boletaria:boletaria /app /tmp/matplotlib \
    && chmod 1777 /tmp

USER boletaria

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4)" || exit 1

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers ${GUNICORN_WORKERS:-1} --threads ${GUNICORN_THREADS:-4} --timeout 120 --access-logfile - boletus_madrid.wsgi:app"]
