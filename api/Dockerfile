FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY api ./api
COPY gateway ./gateway
COPY sdk ./sdk
COPY scripts ./scripts
COPY alembic.ini ./
RUN pip install --no-cache-dir .
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
