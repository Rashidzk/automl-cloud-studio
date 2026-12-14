# Reproducing the benchmark

Use Linux (or WSL2), Python 3.12, curl, GNU time and four available logical CPUs. These experiments run directly in a Python environment, separately from the Studio service. New runs are written under ignored `runs/` directories so the committed coursework results are preserved.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash run_benchmarks.sh local
```

Use `openstack` or `yandex` instead of `local` to label runs on those VMs. The runner downloads the two original UCI Adult files, records checksums, splits the original training partition, trains logistic regression and AutoGluon (60/300 s, four CPUs), and writes JSON, CSV, model files, logs and GNU time measurements. Dependency versions and machine characteristics are recorded. The result path is printed when finished.

For data preparation only (from repository root):

```bash
mkdir -p data/raw
curl -fL https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.data -o data/raw/adult.data
curl -fL https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.test -o data/raw/adult.test
python experiments/prepare_data.py
```

This produces `data/processed/train.csv`, `validation.csv`, and `test.csv`. Upload `train.csv` to Studio for the demo. Studio splits its upload internally (64/16/20), so its metrics are not the standalone benchmark metrics.

## Recorded results

Historical raw files are under `results/openstack/` and `results/yandex/`, including baseline metrics, AutoGluon leaderboards, timing and memory logs and deployment snapshots. `results/comparison.csv` is the combined historical CSV from the Yandex backup. The logs capture different VM hardware. The time limit is a budget, not a mandatory duration. GNU time wall-clock time includes more than model fitting, and maximum RSS is not aggregate memory across all workers. Exact timings may vary on reruns. No financial cost or end-to-end HTTP throughput measurements were collected.

Dataset source: UCI Machine Learning Repository, Adult, https://archive.ics.uci.edu/dataset/2/adult. Review its terms before redistributing data; raw training datasets are not included.
