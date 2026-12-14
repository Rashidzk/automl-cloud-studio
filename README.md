# AutoML Cloud Studio

A portable, containerized binary classification AutoML service built with AutoGluon and FastAPI, deployed and evaluated on Yandex Cloud (public cloud) and OpenStack (private cloud).

Developed as a university cloud computing course project. The goal is to demonstrate service abstraction, CPU-based model training, persistent storage, reproducibility and portability across IaaS environments — not to introduce a new AutoML algorithm.

![AutoML Cloud Studio running in Yandex Cloud](docs/screenshots/yandex.jpg)

## Features

- Upload tabular CSV datasets, choose a binary target and set a 10–300 second training budget.
- Train candidate models and automatically construct an ensemble using AutoGluon.
- Track training jobs, inspect evaluation metrics and make batch predictions.
- Use a browser interface or REST API with Swagger documentation.
- Store datasets, models, metrics and job states in a persistent Docker volume.
- Deploy the same image on independent public and private cloud VMs.

## Architecture

![Application architecture](docs/architecture.png)

The browser communicates with a FastAPI backend through HTTP (over an SSH tunnel for remote deployments). A single-worker queue launches training in a separate Python process. AutoGluon uses CPU-based training; inference loads the stored model. Application artifacts survive container restarts through a named Docker volume.

## Quick start

Prerequisites: Docker Engine or Docker Desktop with Linux containers, ideally four available logical CPUs and at least 6 GiB of memory available to the container (plus host overhead). The tested image was Linux/amd64. No cloud account is required for local use.

From the repository root:

```bash
docker build -f deployment/Dockerfile.studio -t automl-cloud-studio:1.1 .
docker run -d --name automl-studio --restart unless-stopped --cpus=4 --memory=6g -p 127.0.0.1:8000:8000 -v automl-studio-artifacts:/app/artifacts automl-cloud-studio:1.1
```

Alternatively, use the newly added Compose configuration:

```bash
docker compose up -d --build
```

Open <http://localhost:8000> for the UI, <http://localhost:8000/docs> for Swagger and <http://localhost:8000/health> for the health check. Do not expose this unauthenticated service directly to the Internet.

To try the application, use a CSV with at least 100 rows, a binary target with at least 10 examples of each class, and at least one feature. The upload limit is 20 MiB. To reproduce the coursework demonstration, obtain the Adult dataset using [the experiment guide](docs/experiments.md), upload `train.csv`, select `income`, set 60 seconds, and wait for completion. Then upload [prediction_samples.csv](examples/prediction_samples.csv) in the prediction panel. The UI converts prediction CSV rows to JSON for the API.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service status |
| POST | `/train` | CSV file, target and time_limit (multipart form) |
| GET | `/jobs/{job_id}` | Job status |
| GET | `/models` | Completed models |
| GET | `/models/{job_id}/metrics` | Evaluation metrics |
| POST | `/predict/{job_id}` | JSON body with `rows` (1–1000 feature records) |

See [deployment guide](docs/deployment.md) for SSH tunneling, migration and API examples.

## Experimental evaluation

Dataset: [UCI Adult](https://archive.ics.uci.edu/dataset/2/adult), 48,842 records, 14 input features. The original training partition was split into 26,048 training and 6,513 validation records (stratified, seed 42); the original 16,281 test records were kept separate. Logistic regression uses imputation, scaling and one-hot encoding. AutoGluon 1.6.1 uses `medium_quality`, ROC-AUC, GBM/CAT/RF/XT candidates, four CPUs and no GPU, with 60- and 300-second budgets.

### Classification quality

| Metric | Logistic regression | AutoGluon |
|---|---:|---:|
| Accuracy | 85.12% | 87.35% |
| Precision | 72.75% | 77.42% |
| Recall | 59.15% | 65.60% |
| F1 | 65.25% | 71.02% |
| ROC-AUC | 90.40% | 92.79% |

All recorded quality metrics matched across clouds for the corresponding configurations. Both AutoGluon budgets selected `WeightedEnsemble_L2` and yielded the same quality.

### Cloud performance

| Environment | Budget | Training (s) | Batch predict (ms) |
|---|---:|---:|---:|
| OpenStack | 60 s | 42.81 | 196.54 |
| OpenStack | 300 s | 42.51 | 198.65 |
| Yandex Cloud | 60 s | 51.70 | 171.03 |
| Yandex Cloud | 300 s | 51.66 | 169.96 |

Mean training times: 42.66 s (OpenStack) and 51.68 s (Yandex). Mean batch prediction times: 197.60 ms and 170.49 ms respectively. Prediction times cover all 16,281 test rows, not REST latency. GNU time reported approximately 372–385% CPU and maximum RSS below 1 GiB for these AutoGluon runs; RSS is not aggregate container peak memory.

The tested VMs had different CPUs and VM sizes; one run per configuration was recorded. These measurements do not establish a general provider ranking or statistical significance. Financial costs were not measured. The standalone benchmark is distinct from the Studio's own training/evaluation split.

See [raw comparison CSV](results/comparison.csv), [OpenStack results](results/openstack/), [Yandex results](results/yandex/) and [experiment guide](docs/experiments.md).

## Cross-cloud portability

The image built in Yandex Cloud was exported, transferred and loaded in OpenStack without rebuilding. The saved deployment records show the same image ID in both environments. Each deployment uses a separate persistent volume. The application is portable, not a distributed multi-cloud scheduler.

![OpenStack deployment](docs/screenshots/openstack.jpg)

## Repository layout

| Directory | Contents |
|---|---|
| `service/` | FastAPI backend, training worker and HTML/CSS/JavaScript UI |
| `deployment/` | Original Studio Dockerfile |
| `experiments/` | Dataset preparation, baseline, AutoGluon and comparison scripts |
| `results/` | Historical measurements, environment logs, deployment evidence and plots |
| `examples/` | Example prediction input |
| `docs/` | Architecture, screenshots, reproduction instructions and academic materials |

## Limitations

Single-user research prototype, one training worker, binary tabular classification only, no built-in authentication, autoscaling, orchestration, high availability or distributed training. Use locally or over an SSH tunnel with trusted data. Job artifacts accumulate on disk. A newly built image may resolve different dependency versions; historical dependency snapshots are included for reference.

## Academic materials and provenance

See [academic documents](docs/academic/) (Russian) and [repository preparation notes](docs/provenance.md). The repository combines final coursework backups and adds packaging/documentation for publication. The original service source and Dockerfile are preserved. No new cloud benchmark or container build was performed during packaging.

## License

No public reuse license has been selected yet. See [license notes](LICENSE-NOTES.md). Third-party software and datasets retain their respective licenses.
