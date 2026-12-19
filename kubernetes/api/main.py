import json
import os
import uuid
from pathlib import Path

import httpx
import pandas as pd
import redis
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

app = FastAPI(title="AutoML Cloud Studio API", version="2.0.0")
ROOT = Path(os.getenv("ARTIFACT_DIR", "/app/artifacts")).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
INFERENCE_URL = os.getenv("INFERENCE_URL", "http://inference:8001")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=2, socket_timeout=3)


def status_path(path):
    return path / "status.json"


def write_status(path, status, **more):
    temp = path / "status.json.tmp"
    temp.write_text(json.dumps({"job_id": path.name, "status": status, **more}))
    temp.replace(status_path(path))


def load_status(path):
    return json.loads(status_path(path).read_text())


def job_dir(job_id):
    try:
        name = str(uuid.UUID(job_id))
    except (ValueError, AttributeError):
        raise HTTPException(400, "Invalid job ID")
    path = ROOT / name
    if not status_path(path).is_file():
        raise HTTPException(404, "Job not found")
    return path


@app.get("/health")
def health():
    try:
        queue_ok = redis_client.ping()
    except redis.RedisError as exc:
        raise HTTPException(503, f"Queue unavailable: {type(exc).__name__}")
    return {"status": "healthy", "framework": "AutoGluon", "training_cpus": 4, "queue": "redis", "queue_ready": bool(queue_ok)}


@app.post("/train", status_code=202)
def train(file: UploadFile = File(...), target: str = Form(...), time_limit: int = Form(60, ge=10, le=300)):
    if not target.strip():
        raise HTTPException(400, "Target is required")
    try:
        redis_client.ping()
    except redis.RedisError:
        raise HTTPException(503, "Training queue is unavailable")
    content = file.file.read(20 * 1024 * 1024 + 1)
    if not content or len(content) > 20 * 1024 * 1024:
        raise HTTPException(413 if content else 400, "CSV must contain 1 byte to 20 MiB")
    path = ROOT / str(uuid.uuid4())
    path.mkdir()
    (path / "dataset.csv").write_bytes(content)
    try:
        if target not in pd.read_csv(path / "dataset.csv", nrows=0).columns:
            raise ValueError("Target column not found")
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        (path / "dataset.csv").unlink()
        path.rmdir()
        raise HTTPException(400, str(exc))
    write_status(path, "queued")
    try:
        # LPush/BRPop gives FIFO consumption with a single trainer.
        redis_client.lpush("automl:jobs", json.dumps({"job_id": path.name, "target": target, "time_limit": time_limit}))
    except redis.RedisError:
        write_status(path, "failed", error="Could not enqueue job")
        raise HTTPException(503, "Could not enqueue job")
    return {"job_id": path.name, "status": "queued", "status_url": f"/jobs/{path.name}"}


@app.get("/jobs/{job_id}")
def jobs(job_id: str):
    return load_status(job_dir(job_id))


@app.get("/models")
def models():
    matches = []
    for path in sorted(ROOT.iterdir()):
        if status_path(path).is_file():
            try:
                if load_status(path).get("status") == "completed" and (path / "metrics.json").exists():
                    matches.append({"model_id": path.name, "metrics_url": f"/models/{path.name}/metrics"})
            except (OSError, ValueError):
                pass
    return {"models": matches}


@app.get("/models/{job_id}/metrics")
def metrics(job_id: str):
    path = job_dir(job_id)
    if load_status(path)["status"] != "completed" or not (path / "metrics.json").exists():
        raise HTTPException(409, "Model not ready")
    return json.loads((path / "metrics.json").read_text())


class PredictionRequest(BaseModel):
    rows: list[dict]


@app.post("/predict/{job_id}")
def predict(job_id: str, request: PredictionRequest):
    path = job_dir(job_id)
    if load_status(path)["status"] != "completed":
        raise HTTPException(409, "Model not ready")
    if not 1 <= len(request.rows) <= 1000:
        raise HTTPException(400, "Provide 1 to 1000 rows")
    try:
        with httpx.Client(timeout=120.0) as client:
            response = client.post(f"{INFERENCE_URL}/infer/{path.name}", json={"rows": request.rows})
    except httpx.RequestError:
        raise HTTPException(503, "Inference service unavailable")
    try:
        payload = response.json()
    except ValueError:
        raise HTTPException(502, "Invalid inference response")
    if response.status_code >= 400:
        raise HTTPException(response.status_code, payload.get("detail", payload))
    return jsonable_encoder(payload)
