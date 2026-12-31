#!/bin/bash
# Run with a writable scratch directory as cwd, using the project environment.
set -eu
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
out=$(cd "$(dirname "$0")/.." && pwd)
(cd "$out" && sha256sum -c freeze.sha256 && sha256sum -c code_pre.sha256)
work=$(mktemp -d "$PWD/replay.XXXXXXXX")
export MPLCONFIGDIR="$work/mpl"
nice -n 15 python -u "$out/code/verify_states.py" "$work/state.pkl"
nice -n 15 python -u "$out/code/study_A.py" "$work/state.pkl"
nice -n 15 python -u "$out/code/publish_A.py"
nice -n 15 python "$out/code/check_A.py"
