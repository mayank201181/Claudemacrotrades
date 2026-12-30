#!/usr/bin/env bash
# Run from any directory in the checkout. All generated files stay in d11b.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
export MPLCONFIGDIR="$PWD/.cache/mpl" XDG_CACHE_HOME="$PWD/.cache" TMPDIR="$PWD/.cache"
mkdir -p .cache
python -B code/sources.py
python -B code/analyse.py
python -B code/check.py
python -B code/tables.py --check
python -B code/chart.py
