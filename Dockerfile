FROM debian:trixie-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-flask \
    python3-flask-session \
    python3-msgspec \
    python3-cachelib \
    python3-flask-talisman \
    python3-flaskext.wtf \
    python3-flask-limiter \
    python3-dotenv \
    python3-slugify \
    python3-httpx \
    python3-uvicorn \
    python3-asgiref \
    python3-pytest \
    python3-pytest-cov \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app

EXPOSE 48889

CMD ["python3", "-m", "uvicorn", "stars.asgi:app", "--host", "0.0.0.0", "--port", "48889", "--workers", "1"]
