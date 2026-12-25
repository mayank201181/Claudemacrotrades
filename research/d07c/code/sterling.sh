#!/usr/bin/env bash
# Sterling and common selection replay. Run from anywhere in the checkout.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
case "${1:-check}" in
    check)
        unset D07_WORK PYTHONPATH
        python code/pins.py
        ;;
    replay)
        source code/shared.sh
        python code/uk/quotes.py
        python code/uk/risk.py
        python code/uk/sweep.py
        python code/uk/diagnostics.py
        python code/uk/chart.py
        python code/controls/ledger.py
        python code/controls/conditional.py
        python code/controls/diagnostics.py
        python code/controls/chart.py
        python code/g10/study.py
        python code/g10/chart.py
        python code/selection/build.py
        python code/selection/resample.py
        python code/selection/chart.py
        python code/literature/check.py --fetch
        ;;
    *) echo 'Use check or replay' >&2; exit 2 ;;
esac
python code/uk/check.py
python code/controls/check.py
python code/g10/check.py
python code/selection/check.py
python code/literature/check.py
