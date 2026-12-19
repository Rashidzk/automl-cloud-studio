FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ARTIFACT_DIR=/app/artifacts TRAINING_CPUS=4
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY trainer/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY trainer/ ./trainer/
RUN useradd --uid 10001 --create-home automl
USER 10001
CMD ["python","-m","trainer.main"]
