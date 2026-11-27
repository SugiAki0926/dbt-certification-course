FROM python:3.12-slim-bookworm

ENV TZ=Asia/Tokyo
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    tzdata \
    && ln -snf /usr/share/zoneinfo/"$TZ" /etc/localtime \
    && echo "$TZ" > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "psycopg[binary]==3.3.9"

WORKDIR /app

COPY src/eth_generator ./src/eth_generator

ENTRYPOINT ["python", "-m", "eth_generator.cli"]
