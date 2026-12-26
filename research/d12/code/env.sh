# Source from research/d12.
if [[ -x /workspace/.macro-venv/bin/python ]]; then
  export PATH="/workspace/.macro-venv/bin:$PATH"
fi
export PYTHONPATH="$PWD/code:$PWD/.work/lib"
export MPLBACKEND=Agg MPLCONFIGDIR="$PWD/.work/mpl" XDG_CACHE_HOME="$PWD/.work/xdg"
export TMPDIR="$PWD/.work/tmp" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
mkdir -p .work/{tmp,mpl,xdg,cache,prices,run} charts tables
