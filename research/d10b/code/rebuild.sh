#!/usr/bin/env bash
# From the pinned git inputs and the exact public response cache through the final checks.
set -euo pipefail
cd "$(dirname "$0")/.."
export D10B_CACHE="${D10B_CACHE:-$HOME/.cache/d10b-20261224}"
export MPLCONFIGDIR="${MPLCONFIGDIR:-$D10B_CACHE/mpl}"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1
mkdir -p "$D10B_CACHE"
python code/inputs.py
python - <<'PY'
import os
from pathlib import Path
import pandas as pd

def receipts(file):
    return pd.read_csv(file).set_index("file")[["url", "status", "sha256", "size"]].sort_index()

expected = receipts("code/sources.csv")
observed = receipts(Path(os.environ["D10B_CACHE"]) / "sources.csv")
if not observed.equals(expected):
    bad = expected.ne(observed.reindex(expected.index)).any(axis=1)
    raise SystemExit("Original public snapshot unavailable or changed. Check the cache receipts. "
                     "Use python code/check.py for offline verification. "
                     + ", ".join(expected.index[bad]))
PY
python code/scan.py
python code/inference.py
python code/facts.py
python code/charts.py
python code/report.py
python code/check.py --bars
