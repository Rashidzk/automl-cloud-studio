# AutoML Cloud Studio

**AutoML Cloud Studio** is a self-hosted web application for training, evaluating, and using tabular binary-classification models with AutoGluon. The current implementation (**v2.0**) runs as five separate workloads on a **single-node K3s Kubernetes cluster in OpenStack**. The earlier **v1.1 Docker implementation** and comparative experiments in OpenStack and Yandex Compute Cloud are retained as a reproducible baseline.

> **Scope:** This is a university coursework prototype, not a production multi-tenant AutoML service. The Kubernetes deployment was validated on OpenStack; a Kubernetes deployment on Yandex Cloud has **not** been demonstrated.

## Current architecture — v2.0 (K3s / OpenStack)

```mermaid
flowchart TB
    U["User browser"] -->|"SSH tunnel + kubectl port-forward"| F
    subgraph VM["OpenStack VM — single-node K3s cluster"]
        subgraph NS["Kubernetes namespace: automl"]
            F["frontend Pod<br/>Nginx · HTML / CSS / JS"] -->|"/api and /docs proxy"| A["api Pod<br/>FastAPI"]
            A -->|"enqueue job"| R["redis Pod<br/>Job queue"]
            R -->|"dequeue job"| T["trainer Pod<br/>AutoGluon"]
            A -->|"prediction request"| I["inference Pod<br/>AutoGluon predictor"]
            A <-->|"CSV / job status / metrics"| V[("automl-artifacts PVC<br/>8 GiB")]
            T <-->|"datasets / trained models"| V
            I -->|"read trained models"| V
            R <-->|"Redis data"| Q[("redis-data PVC<br/>1 GiB")]
        end
    end
```

The five deployments are `frontend`, `api`, `redis`, `trainer`, and `inference`. Internal HTTP communication uses Kubernetes **ClusterIP Services** for the frontend, API, Redis, and inference components; the trainer consumes work from Redis without an externally exposed Service. Two **PersistentVolumeClaims** (`automl-artifacts` and `redis-data`) retain model artifacts and queue data across Pod replacement. The PVCs use K3s **local-path storage** on the same VM; they do not provide cross-node or cross-cloud storage mobility.

### Training and prediction

1. A user uploads a CSV, selects the binary target column, and sets a training-time budget in the browser.
2. The frontend proxies the request to FastAPI. The API saves the input and job state to the artifacts volume, then adds a job to the Redis queue.
3. The separate trainer Pod consumes the job and runs AutoGluon. It writes metrics and model artifacts to the shared PVC.
4. The API exposes model listings, job status, and evaluation metrics. Prediction requests are forwarded to the inference service, which reads the saved model from the shared PVC.

**Access:** The application is kept off public HTTP ports. From the OpenStack VM, `kubectl port-forward` binds the frontend to `127.0.0.1:8002`, and an SSH tunnel forwards that port to the user's computer. Kubernetes itself was installed with administrator privileges on the VM; no OpenStack managed-Kubernetes API or cloud-provider API credentials were necessary.

## Verified OpenStack Kubernetes results

These are observed coursework tests, not claims about high availability or production reliability.

| Test | Observed outcome |
| --- | --- |
| Cluster | Single K3s node `Ready`; captured version `v1.37.4+k3s1` |
| Deployment | Five application Deployments running, each `1/1` Ready |
| Internal networking | Kubernetes ClusterIP Services deployed |
| Storage | `automl-artifacts` (8 GiB) and `redis-data` (1 GiB) PVCs `Bound` |
| AutoML | Successful training and prediction through the web UI |
| Model quality (UI test) | Accuracy approximately **87.22%**, ROC-AUC approximately **0.9241**, selected `WeightedEnsemble_L2` |
| Training duration (UI test) | Approximately **23.13 s** (recorded run; 60 s budget) |
| Self-healing | Frontend Pod deleted and a replacement Pod became Ready; approximately **12 s** in the captured test |
| Manual scaling | Frontend scaled from **1 → 3 → 1** replicas; three Pods observed Running/Ready |
| Rollout restart | Trainer and inference Deployments restarted successfully and acquired new Pod names |
| Model persistence | After the restarts, the UI still listed two models, showed metrics, and returned predictions |

A captured **idle-time snapshot** of `kubectl top pods` reported the following values. They are instantaneous readings, **not training peak resource consumption**:

| Workload | CPU (millicores) | Memory (MiB) |
| --- | ---: | ---: |
| API | 4m | 75 |
| Frontend | 1m | 7 |
| Inference | 4m | 161 |
| Redis | 15m | 3 |
| Trainer | 1m | 43 |
| **Total** | **25m** | **289** |

See the [Kubernetes deployment guide](kubernetes/README.md) for reproduction commands and practical limitations. See `docs/` for the report, presentation, and screenshots where included in the repository.

## Previous version — v1.1 (Docker, OpenStack and Yandex Cloud)

The original service combined the FastAPI API, static frontend, training subprocess, and prediction logic in a **single Docker container** with a persistent Docker volume. It was deployed on **Yandex Compute Cloud** and **OpenStack**. The same saved Docker image was transferred from Yandex to OpenStack and loaded without rebuilding. **These results belong to the Docker version, not the Kubernetes deployment.**

### Original AutoML comparison

UCI Adult Census Income binary classification (48,842 records): 26,048 training, 6,513 validation, and 16,281 test records. The baseline was logistic regression; AutoGluon used LightGBM, CatBoost, random forests, extra trees, and an automatically selected weighted ensemble. Both VM experiments used four CPUs for AutoML, without GPUs.

| Held-out test metric | Logistic regression | AutoGluon |
| --- | ---: | ---: |
| Accuracy | 0.8512 | 0.8735 |
| Precision | 0.7275 | 0.7742 |
| Recall | 0.5915 | 0.6560 |
| F1 | 0.6525 | 0.7102 |
| ROC-AUC | 0.9040 | 0.9280 |

The reported model-quality metrics matched between the two tested cloud configurations; observed fit time and batch prediction time differed. These benchmarks used different hardware and are **not a general ranking of cloud providers**. The older measurements must not be presented as K3s benchmark results.

## Repository guide

The repository can include both generations of the application:

```text
.
├── README.md                    # This overview: v2 Kubernetes first
├── kubernetes/                  # v2 Kubernetes application
│   ├── frontend/                # Nginx web frontend
│   ├── api/                     # FastAPI HTTP application
│   ├── trainer/                 # Dedicated AutoGluon training worker
│   ├── inference/               # Dedicated prediction service
│   ├── k8s/                     # Namespace, Deployments, Services and PVCs
│   ├── build-images.sh          # Build and import images into K3s containerd
│   └── README.md                # Complete K3s deployment guide
├── service/                     # v1.1 single-container implementation (if retained)
├── experiments/                 # Original benchmark scripts (if retained)
├── results/                     # Original OpenStack/Yandex results (if retained)
├── deployment/                  # Original Docker setup (if retained)
└── docs/                        # Report, presentation and evidence (if included)
```

Paths marked *if retained / if included* describe the recommended combined repository; adjust this tree to match files actually committed.

## Quick start — Kubernetes on an existing OpenStack VM

**Prerequisites:** SSH access with `sudo`, K3s-compatible Linux VM, Docker available for building images, and sufficient disk/RAM for AutoGluon. Back up the earlier Docker deployment before changing VM configuration.

```bash
# Install K3s as a single-node cluster, without the bundled ingress / service LB:
curl -sfL https://get.k3s.io | sudo sh -s - server --disable traefik --disable servicelb
sudo k3s kubectl get nodes

# Build and import application images to K3s containerd:
cd kubernetes
./build-images.sh

# Create namespace, PVCs, and application workloads:
sudo k3s kubectl apply -f k8s/
sudo k3s kubectl -n automl get pods,pvc,deploy,svc

# On the VM, expose the frontend only to its loopback interface:
sudo k3s kubectl -n automl port-forward --address 127.0.0.1 service/frontend 8002:80
```

On the local computer, in a **separate terminal**:

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 8002:127.0.0.1:8002 ubuntu@OPENSTACK_IP
```

Open <http://localhost:8002> (or <http://localhost:8002/docs>). For a fuller walk-through, image build troubleshooting, and testing, use [the Kubernetes README](kubernetes/README.md).

## Security and limitations

- This is a restricted-access, single-user coursework prototype, **without application-level authentication**. Keep the frontend behind SSH rather than opening it to the Internet.
- The Kubernetes cluster has **one node**. Pod replacement does not protect against a VM or host failure.
- K3s `local-path` PVCs live on the VM. Back up artifacts independently; neither a Pod restart nor the presence of PVCs constitutes disaster recovery.
- Redis job processing does not guarantee exactly-once execution. An interrupted trainer job can require manual recovery; avoid restarting the trainer during a job.
- Only manual **frontend** replica scaling was demonstrated. No HPA, multi-node scaling, RPS improvements, or provider-managed Kubernetes were measured.
- The UCI Adult data contains demographic attributes. This research prototype is not intended for consequential decisions about individuals.

## References

- [K3s documentation](https://docs.k3s.io/)
- [Kubernetes documentation](https://kubernetes.io/docs/)
- [AutoGluon](https://auto.gluon.ai/)
- [UCI Adult dataset](https://doi.org/10.24432/C5XW20)
