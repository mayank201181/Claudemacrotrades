#!/usr/bin/env bash
# Replay the captured public observations. No downloads or credentials.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
# The packet permutation uses joint_dates from the captured event windows.
# The market summary subsequently reconstructs that table from captured windows.
python -u code/alfred.py
python -u code/evaluate.py
python -u code/diagnostics.py
python -u code/market_stats.py
python -u code/packets.py
python -u code/robustness.py
python -u code/federal.py
python -u code/market_compare.py
python -u code/scenarios.py
python -u code/publish.py
python -u code/figures.py
python -u code/check.py
