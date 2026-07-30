FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system stockhub && useradd --system --gid stockhub stockhub \
    && mkdir -p /var/lib/celery \
    && chown stockhub:stockhub /var/lib/celery

WORKDIR /app
COPY pyproject.toml /app/pyproject.toml
COPY apps/api/src /app/apps/api/src
COPY apps/api/alembic /app/apps/api/alembic
COPY alembic.ini /app/alembic.ini
RUN pip install --upgrade pip && pip install .

USER stockhub
EXPOSE 8000
CMD ["uvicorn", "stockhub.main:app", "--host", "0.0.0.0", "--port", "8000"]
