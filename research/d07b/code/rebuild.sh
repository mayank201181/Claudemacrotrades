#!/usr/bin/env bash
# Usage from this directory or its parent: bash code/rebuild.sh [check|replay]
set -euo pipefail
cd "$(dirname "$0")/.."
mode="${1:-check}"
export PYTHONPATH="$PWD/code" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset PYTHONOPTIMIZE D07_AUDIT_VARIANTS
extra=()
case "$mode" in
    check) unset D07_WORK ;;
    replay)
        : "${D07_WORK:?Provide an external scratch directory for the source cache}"
        export D07_WORK="$(realpath -m "$D07_WORK")"
        python -c 'from inputs_d07 import verify, REPO, Path, os; verify(); assert not Path(os.environ["D07_WORK"]).is_relative_to(REPO)'
        mkdir -p "$D07_WORK"
        export MPLCONFIGDIR="$D07_WORK/mpl"
        python code/inputs_d07.py
        export PYTHONPATH="$PWD/code:$D07_WORK/d07code"
        export D07_AUDIT_VARIANTS="$(python -c 'from family import PRIMARY; print(",".join(PRIMARY.values()))')"
        python code/i01/study.py
        python code/i01/chart.py
        python code/i02/study.py
        python code/i02/chart.py
        python code/i03/gold.py
        python code/i04/acquire.py
        python code/i04/study.py
        python code/i04/chart.py
        python code/i05/confirm.py
        python code/i05/chart.py
        python code/i06/study.py
        python code/i06/chart.py
        python code/family.py
        python code/null_audit.py
        extra=(--cache)
        ;;
    *) echo 'Usage: bash code/rebuild.sh [check|replay]' >&2; exit 2 ;;
esac
python code/check.py
python -m pytest -p no:cacheprovider -q code/test_inference.py code/test_null_audit.py
python code/i01/check.py
python code/i02/check.py "${extra[@]}"
python code/i03/check.py
python code/i04/check.py "${extra[@]}"
python code/i05/check.py
python code/i06/check.py --release "${extra[@]}"
