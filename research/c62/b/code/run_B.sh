#!/bin/bash
# Run from pack/ after creating .venv and installing requirements.
set -euo pipefail
mkdir -p work
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$PWD/work/mpl"
run_stage() {
    flock work/heavy.lock nice -n 15 .venv/bin/python -u "../out/code/$1.py"
}
for stage in state_B matches lead check_lead touch check_paths random_dates core check_B sensitivity persistence charts; do
    run_stage "$stage"
done
for stage in h4 check_h4 publish; do
    run_stage "$stage"
done
