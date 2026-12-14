#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
ENVIRONMENT="${1:-local}"
if [[ ! "$ENVIRONMENT" =~ ^[a-zA-Z0-9_-]+$ ]]; then echo 'Invalid environment label' >&2; exit 2; fi
RUN="$ROOT/runs/${ENVIRONMENT}_$(date -u +%Y%m%dT%H%M%SZ)_$$"
mkdir -p "$RUN/data/raw" "$RUN/results/logs" "$RUN/models"
if [[ -f "$ROOT/.venv/bin/activate" ]]; then source "$ROOT/.venv/bin/activate"; fi
cd "$RUN"
{ date -Iseconds; cat /etc/os-release; lscpu; free -h; df -h /; python --version; python -m pip show autogluon.tabular; } > results/environment.txt
python -m pip freeze > results/requirements-lock.txt
for f in adult.data adult.test; do
  curl -fL --retry 3 "https://archive.ics.uci.edu/ml/machine-learning-databases/adult/$f" -o "data/raw/$f"
done
sha256sum data/raw/* > results/dataset_sha256.txt
python "$ROOT/experiments/prepare_data.py"
/usr/bin/time -v -o results/logs/baseline_resources.txt python "$ROOT/experiments/train_baseline.py" --environment "$ENVIRONMENT" 2>&1 | tee results/logs/baseline.log
for budget in 60 300; do
  /usr/bin/time -v -o "results/logs/automl_${budget}s_resources.txt" python "$ROOT/experiments/train_automl.py" --time-limit "$budget" --cpus 4 --environment "$ENVIRONMENT" 2>&1 | tee "results/logs/automl_${budget}s.log"
done
python "$ROOT/experiments/compare_results.py"
printf 'Results: %s\n' "$RUN/results"
