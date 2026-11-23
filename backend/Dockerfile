FROM python:3.12-slim

# Python konteynerda: .pyc yozmasin, log darhol chiqsin (buferlanmasin) —
# `docker logs` da xato yozuvlari kechikmasligi uchun.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# psycopg/asyncpg va Pillow uchun kerakli tizim kutubxonalari. Alohida qatlam:
# requirements o'zgarmasa, qayta build'da bu bosqich keshdan olinadi.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
