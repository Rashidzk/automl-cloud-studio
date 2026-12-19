#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for service in frontend api trainer inference; do
  echo "Building automl-$service:2.0"
  sudo docker build -f "$service/Dockerfile" -t "automl-$service:2.0" .
  echo "Importing automl-$service:2.0 into K3s containerd"
  sudo docker save "automl-$service:2.0" | sudo k3s ctr -n k8s.io images import -
done
sudo k3s ctr -n k8s.io images list | grep 'automl-' || true
