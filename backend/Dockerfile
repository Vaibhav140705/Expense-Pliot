FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/backend

WORKDIR /app/backend

RUN apt-get update \
    && apt-get install --no-install-recommends -y tesseract-ocr tesseract-ocr-eng libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 expensepilot \
    && useradd --system --uid 10001 --gid expensepilot --home-dir /app expensepilot

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY alembic ./alembic
COPY alembic_fresh ./alembic_fresh
COPY migration_ops ./migration_ops
COPY alembic.ini migrate.py ./

RUN mkdir -p /app/backend/uploads/receipts \
    && chown -R expensepilot:expensepilot /app/backend /app

USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-m", "app.container_entrypoint"]
CMD ["python", "-m", "app.run"]
