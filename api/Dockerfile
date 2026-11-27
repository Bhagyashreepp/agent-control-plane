FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY api ./api
COPY gateway ./gateway
COPY sdk ./sdk
COPY scripts ./scripts
COPY alembic.ini ./
RUN pip install --no-cache-dir .
RUN addgroup --system app && adduser --system --ingroup app app
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
