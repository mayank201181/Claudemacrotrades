#!/usr/bin/env bash
# Run the pinned D06 scan. All input caches and extracted code stay outside the repo.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
unset PYTHONOPTIMIZE
python - <<'PY'
import sys
sys.path.insert(0, "code")
from sources import verify
verify()
PY
if [[ -z "${D06_WORK:-}" ]]; then
    D06_WORK="$(mktemp -d -t d06-replay.XXXXXXXX)"
fi
export D06_WORK
export MPLCONFIGDIR="$D06_WORK/mpl"
python - <<'PY'
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, "code")
from sources import PINS, WORK
if WORK.is_relative_to(Path("../..").resolve()):
    raise SystemExit("Use an external work directory for the source files")
print("Input directory", WORK)
for commit in PINS.values():
    if subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "origin", commit], check=True)
PY
python code/sources.py
python code/markets.py
for topic in 02 01 03 04 05 06 07 08 09 10 11 12; do
    echo "Building topic $topic"
    python "code/t$topic.py"
done
python code/assemble.py
python code/check.py
