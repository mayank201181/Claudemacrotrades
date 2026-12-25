#!/usr/bin/env bash
# Replay D08 with public inputs in a separate scratch directory.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset PYTHONOPTIMIZE
if [[ -z "${D08_WORK:-}" ]]; then
    D08_WORK="$(mktemp -d -t d08-replay.XXXXXXXX)"
fi
export D08_WORK
export MPLCONFIGDIR="$D08_WORK/mpl"
python - <<'PY'
import subprocess
import sys
sys.path.insert(0, 'code')
from sources import BASE, PINS, WORK, verify
print("Public inputs", WORK, flush=True)
for commit in [BASE, PINS["c12"], PINS["c03"], PINS["d05"]]:
    if subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "origin", commit], check=True)
verify()
PY
python code/sources.py
python code/markets.py
python code/curves.py
python code/close_check.py
for topic in {01..18}; do
    echo "Building topic $topic"
    python "code/t$topic.py"
done
python code/assemble.py
python code/check.py "$@"
