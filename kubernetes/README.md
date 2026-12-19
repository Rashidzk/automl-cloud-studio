# AutoML Cloud Studio v2 — K3s OpenStack proof of concept

This version **preserves the original browser UI and training algorithm** while decomposing the application into independent Kubernetes workloads: Nginx frontend, FastAPI API, Redis FIFO job queue, AutoGluon trainer, and AutoGluon inference service. The implementation was **deployed and tested on the OpenStack K3s cluster**. See the validation section below for observed results. It remains a coursework proof of concept rather than a production service.

## Existing environment and safe setup

The existing Docker-based `automl-studio` container, Docker image, and `automl-studio-artifacts` volume are not modified by these files. The new Kubernetes deployment uses its own `automl-artifacts` and `redis-data` PVCs. It **does not automatically import models trained by version 1.1**. On a shared VM, do not run both training stacks under heavy load simultaneously.

You need OpenStack VM SSH access with sudo, Ubuntu 24.04, Internet access to install K3s and pull base images, roughly 8 vCPUs / 15 GiB RAM / sufficient free disk. K3s uses its own containerd image store; Docker images must be imported explicitly. The K3s installation uses a single-node cluster, not a highly available production cluster.

### 1 — Before installation

```bash
sudo docker ps -a
sudo docker volume ls
df -h /
free -h
lscpu | grep -E '^CPU\\(s\\):|Model name:'
```

Back up existing data and ensure the VM disk has space for both Docker images and K3s/containerd layers. Existing `automl-studio` container can remain stopped during this project. K3s installation is an OS service change: perform it only if you are authorized to administer this VM.

### 2 — Install K3s

```bash
curl -sfL https://get.k3s.io | sudo sh -s - server --disable traefik --disable servicelb
sudo systemctl status k3s --no-pager
sudo k3s kubectl get nodes -o wide
sudo k3s kubectl get pods -A
sudo k3s kubectl get storageclass
```

Do **not** make `/etc/rancher/k3s/k3s.yaml` world-readable or commit it to GitHub: it contains cluster administrator credentials.

### 3 — Copy the `automl-k3s` directory to the VM and build images

On Windows (PowerShell), from the directory containing the ZIP file:

```powershell
scp .\automl-k3s.zip ubuntu@OPENSTACK_IP:~/
```

On the VM:

```bash
sudo apt-get update && sudo apt-get install -y unzip
cd ~ && unzip automl-k3s.zip
cd ~/automl-k3s
./build-images.sh
```

The first AutoGluon image build can be large. This builds four images and imports them into the `k8s.io` namespace of K3s containerd. The Redis and BusyBox images are pulled by Kubernetes when deployed. Check available disk space beforehand.

### 4 — Deploy Kubernetes resources

```bash
sudo k3s kubectl apply -f k8s/00-namespace.yaml
sudo k3s kubectl apply -f k8s/01-pvc.yaml
sudo k3s kubectl apply -f k8s/02-redis.yaml
sudo k3s kubectl apply -f k8s/03-api.yaml
sudo k3s kubectl apply -f k8s/04-trainer.yaml
sudo k3s kubectl apply -f k8s/05-inference.yaml
sudo k3s kubectl apply -f k8s/06-frontend.yaml
sudo k3s kubectl -n automl get pods,pvc,deploy,svc
sudo k3s kubectl -n automl rollout status deployment/redis --timeout=180s
sudo k3s kubectl -n automl rollout status deployment/api --timeout=180s
sudo k3s kubectl -n automl rollout status deployment/frontend --timeout=180s
```

If a Pod does not become ready, run `sudo k3s kubectl -n automl describe pod POD_NAME` and `sudo k3s kubectl -n automl logs deployment/NAME`. If images cannot be pulled, verify outbound Internet and check the imported images.

### 5 — Access privately through SSH

On the VM, open a **separate SSH terminal** and run:

```bash
sudo k3s kubectl -n automl port-forward --address 127.0.0.1 service/frontend 8002:80
```

On Windows, in a separate PowerShell window:

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 8002:127.0.0.1:8002 ubuntu@OPENSTACK_IP
```

Visit `http://localhost:8002` and `http://localhost:8002/docs`. The old Docker service can continue using localhost:8001; this v2 UI uses localhost:8002. No public app ports need to be opened.

### 6 — Test

Use the existing `train.csv` from the original experiment. Upload it, choose target `income`, set budget 60 and start. Observe:

```bash
sudo k3s kubectl -n automl get pods
sudo k3s kubectl -n automl logs -f deployment/trainer
sudo k3s kubectl -n automl get pvc
```

After training, select the model and upload `prediction_samples.csv`. Ensure results and probabilities appear. Check Pod replacement with the frontend (not during training):

```bash
sudo k3s kubectl -n automl rollout restart deployment/frontend
sudo k3s kubectl -n automl rollout status deployment/frontend
```

For self-healing demonstration, delete a frontend Pod (not the training Pod while working):

```bash
sudo k3s kubectl -n automl get pods -l app=frontend
sudo k3s kubectl -n automl delete pod -l app=frontend
sudo k3s kubectl -n automl get pods -w
```

Kubernetes will replace the frontend Pod. `kubectl port-forward service/frontend` may disconnect during replacement; reconnect it.

### Constraints and limitations

- K3s is a real Kubernetes distribution. This setup uses a **single-node** Kubernetes cluster; deleting a Pod can trigger replacement, but there is no VM-level HA.
- The Kubernetes cluster does **not** use OpenStack-specific cloud-controller or CSI credentials. PVCs use K3s `local-path` storage on the VM; no automatic volume mobility.
- Jobs are queued with Redis LPUSH/BRPOP. A worker crash while training can leave its job in `running`; a Redis crash between enqueue and execution may also need reconciliation. Redis persists its queue with AOF but this is **not exactly-once** job execution. For coursework, show failure recovery with the frontend Pod, not the trainer during a job.
- Only one training worker Pod should be used with this queue and local PVC. Do **not** scale the trainer replicas arbitrarily. Inference and API can be improved for multi-replica scaling later.
- `kubectl top` depends on metrics-server being healthy; use `kubectl get pods -A` to verify it. Container memory requirements are estimates.
- The browser is still designed for one user. No application authentication is implemented; access is through SSH tunnels only.
- Version 2 uses new empty Kubernetes volumes and does not migrate old Docker model artifacts automatically.
- The manifests have been verified on an OpenStack K3s VM. Keep v1.1 available as a rollback option. The live-tested cluster is single-node and is not production high-availability infrastructure.

### 7 — Verified Kubernetes experiments (OpenStack)

The following outcomes were captured during the live OpenStack deployment:

- One K3s node `Ready` (captured version `v1.37.4+k3s1`).
- Five independent Deployments (`frontend`, `api`, `redis`, `trainer`, `inference`) reached `1/1` Ready. Four ClusterIP Services and two PVCs were deployed.
- `automl-artifacts` (8 GiB) and `redis-data` (1 GiB) PVCs were `Bound`.
- AutoML training and prediction worked in the web interface; a recorded job selected `WeightedEnsemble_L2`, with accuracy about 87.22%, ROC-AUC 0.9241, and 23.13 s training time.
- Deletion of a frontend Pod triggered its replacement (approximately 12 s in the recorded test). Manual frontend scaling `1 → 3 → 1` was observed; all three scaled Pods became Ready.
- `rollout restart` of trainer and inference succeeded. After replacement, the interface still displayed two trained models, metrics, and prediction output.
- Idle snapshot from `kubectl top pods`: API 4m / 75 MiB, frontend 1m / 7 MiB, inference 4m / 161 MiB, Redis 15m / 3 MiB, trainer 1m / 43 MiB. These are **not peak training values**.

To repeat the restart and persistence check, first confirm that **no training is active** and note a model ID:

```bash
sudo k3s kubectl -n automl get pods -o wide
sudo k3s kubectl -n automl rollout restart deployment/trainer
sudo k3s kubectl -n automl rollout restart deployment/inference
sudo k3s kubectl -n automl rollout status deployment/trainer --timeout=180s
sudo k3s kubectl -n automl rollout status deployment/inference --timeout=180s
sudo k3s kubectl -n automl get pods -o wide
sudo k3s kubectl -n automl get pvc
```

In the UI, verify that the **same model** is still listed and can predict **without retraining**. This demonstrates availability of stored model artifacts across those Pod replacements; it does not demonstrate host-failure recovery.

To demonstrate manual scaling **only for the stateless frontend**:

```bash
sudo k3s kubectl -n automl scale deployment/frontend --replicas=3
sudo k3s kubectl -n automl rollout status deployment/frontend --timeout=180s
sudo k3s kubectl -n automl get pods -l app=frontend
sudo k3s kubectl -n automl scale deployment/frontend --replicas=1
```

Do not treat these tests as measured HTTP throughput improvement or automatic horizontal autoscaling.
