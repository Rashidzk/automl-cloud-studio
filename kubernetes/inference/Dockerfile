FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ARTIFACT_DIR=/app/artifacts
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY inference/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY inference/ ./inference/
RUN useradd --uid 10001 --create-home automl
USER 10001
EXPOSE 8001
CMD ["uvicorn","inference.main:app","--host","0.0.0.0","--port","8001","--workers","1"]
