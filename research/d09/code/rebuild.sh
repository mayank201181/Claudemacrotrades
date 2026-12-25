#!/usr/bin/env bash
# Replay from public sources in an external scratch directory.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${D09_WORK:?Set D09_WORK outside the checkout}"
export D09_WORK PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1
export MPLCONFIGDIR="$D09_WORK/mpl"
unset PYTHONOPTIMIZE
python - <<'PY'
import subprocess
import sys
sys.path.insert(0, 'code')
from sources import BASE, PINS, WORK, verify
print("Scratch directory", WORK, flush=True)
for commit in (BASE, PINS["c12"], PINS["d08"]):
    if subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "origin", commit], check=True)
verify()
PY
python code/sources.py
python code/markets.py
python code/close_check.py
for topic in {01..10}; do
    echo "Building topic $topic"
    python "code/t$topic.py"
done
python code/assemble.py
python code/check.py "$@"
