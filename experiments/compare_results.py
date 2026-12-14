"""Summarize metrics in the current benchmark working directory."""
import json
from pathlib import Path
import pandas as pd
paths = [Path('results/baseline_metrics.json'), *sorted(Path('results').glob('*/metrics.json'))]
rows = [json.loads(p.read_text()) for p in paths if p.exists()]
if not rows:
    raise SystemExit('No benchmark metrics found in results/')
df = pd.DataFrame(rows)
df.to_csv('results/comparison.csv', index=False)
print(df.to_string(index=False))
