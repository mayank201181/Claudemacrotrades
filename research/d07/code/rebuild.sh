#!/usr/bin/env bash
# Only the D07 report is written into the checkout. Source files stay in scratch.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset PYTHONOPTIMIZE
if [[ -z "${D07_WORK:-}" ]]; then
    D07_WORK="$(mktemp -d -t d07-replay.XXXXXXXX)"
fi
export D07_WORK
export MPLCONFIGDIR="$D07_WORK/mpl"
python - <<'PY'
import subprocess
import sys
sys.path.insert(0, "code")
from sources import PINS, WORK, verify
verify()
print("Input directory", WORK, flush=True)
for commit in [PINS["c12"], PINS["d06"]]:
    if subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "origin", commit], check=True)
PY
python code/sources.py
python code/markets.py
python code/curves.py
for topic in 01 02 03 04 05 06 07 08 09 10 11 12; do
    echo "Building topic $topic"
    python "code/t$topic.py"
done
python code/assemble.py
python code/check.py
