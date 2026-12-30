# Source from research/d12b. Keep the entire working set below this directory.
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/.cache/lib${PYTHONPATH:+:$PYTHONPATH}"
export TMPDIR="$PWD/.cache/tmp" PIP_CACHE_DIR="$PWD/.cache/pip"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$TMPDIR" "$PIP_CACHE_DIR" .cache/lib tables charts
