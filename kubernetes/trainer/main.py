import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import redis

ROOT = Path(os.getenv("ARTIFACT_DIR", "/app/artifacts")).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True, socket_timeout=35, socket_connect_timeout=3)
CPUS = int(os.getenv("TRAINING_CPUS", "4"))


def set_status(path, state, **extras):
    temp = path / "status.json.tmp"
    temp.write_text(json.dumps({"job_id": path.name, "status": state, **extras}))
    temp.replace(path / "status.json")


def train(job):
    try:
        job_id = str(uuid.UUID(job["job_id"]))
        budget = int(job["time_limit"])
        target = str(job["target"])
    except (KeyError, ValueError, TypeError):
        print("Discarded malformed queued job", flush=True)
        return
    path = ROOT / job_id
    if not (path / "dataset.csv").is_file() or not (path / "status.json").is_file():
        print(f"Missing artifacts for {job_id}", flush=True)
        return
    set_status(path, "running")
    try:
        with (path / "training.log").open("w") as log:
            subprocess.run(
                [sys.executable, "-m", "trainer.train_once", "--job-dir", str(path), "--target", target, "--time-limit", str(budget), "--cpus", str(CPUS)],
                stdout=log, stderr=subprocess.STDOUT, check=True, timeout=budget + 180,
            )
        set_status(path, "completed")
        print(f"Completed {job_id}", flush=True)
    except Exception as exc:
        set_status(path, "failed", error=str(exc))
        print(f"Failed {job_id}: {exc}", flush=True)


def main():
    print("AutoML worker ready", flush=True)
    while True:
        try:
            data = client.brpop("automl:jobs", timeout=10)
            if data:
                try:
                    train(json.loads(data[1]))
                except Exception as exc:
                    print(f"Worker job error: {exc}", flush=True)
        except redis.RedisError as exc:
            print(f"Queue unavailable: {exc}", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()
