FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY api ./api
COPY gateway ./gateway
COPY sdk ./sdk
RUN pip install --no-cache-dir .
RUN addgroup --system app && adduser --system --ingroup app app
USER app
EXPOSE 8001
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health')"]
CMD ["uvicorn", "gateway.main:app", "--host", "0.0.0.0", "--port", "8001"]
