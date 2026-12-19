import os
import uuid
from pathlib import Path

import pandas as pd
from autogluon.tabular import TabularPredictor
from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

app = FastAPI(title="AutoML Inference", version="2.0.0")
ROOT = Path(os.getenv("ARTIFACT_DIR", "/app/artifacts")).resolve()


class Payload(BaseModel):
    rows: list[dict]


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/infer/{job_id}")
def infer(job_id: str, payload: Payload):
    try:
        jid = str(uuid.UUID(job_id))
    except ValueError:
        raise HTTPException(400, "Invalid job ID")
    if not 1 <= len(payload.rows) <= 1000:
        raise HTTPException(400, "Provide 1 to 1000 rows")
    model_dir = ROOT / jid / "model"
    if not model_dir.is_dir():
        raise HTTPException(404, "Model not found")
    try:
        predictor = TabularPredictor.load(str(model_dir))
        data = pd.DataFrame(payload.rows)
        missing = [col for col in predictor.features() if col not in data]
        if missing:
            raise HTTPException(400, {"missing_features": missing})
        return jsonable_encoder({
            "predictions": predictor.predict(data).tolist(),
            "probabilities": predictor.predict_proba(data).to_dict(orient="records"),
        })
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, f"Prediction failed: {type(exc).__name__}: {exc}")
