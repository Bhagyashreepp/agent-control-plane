FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir 'fastapi>=0.115,<1' 'uvicorn[standard]>=0.32,<1'
COPY gateway ./gateway
CMD ["uvicorn", "gateway.main:app", "--host", "0.0.0.0", "--port", "8001"]

