#!/usr/bin/env bash
# Rebuild the published date. Run in a separate checkout to keep any local work.
set -euo pipefail
if [[ $# -ne 1 ]]; then
    printf 'Usage: bash code/rebuild.sh /absolute/path/to/external-cache\n' >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd -P)
work=$(realpath -m -- "$1")
repo=$(git -C "$root" rev-parse --show-toplevel)
if [[ "$work" == "$repo" || "$work" == "$repo/"* ]]; then
    printf 'Choose a cache directory outside the repository.\n' >&2
    exit 2
fi
cd "$root"
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1
export D08B_WORK="$work" MPLCONFIGDIR="$work/mpl"
export D08B_WIRES="$work/shared/cache/wires.zip" D08B_OIL_WORK="$work/i1" D08B_I3_WORK="$work/i3"
mkdir -p "$work/shared/cache" "$work/i1" "$work/i4" "$MPLCONFIGDIR"
for commit in 590753c4ef3c796014085b8ae2d3c936c4069d47 ba4d863e9534369c48c5da76053eee7df9c95d18 \
              ea075065a0e4f471628242a7786d8dd97de5fce5 7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834; do
    git cat-file -e "$commit^{commit}"
done
python code/context.py "$work/shared/cache"
python code/i1/run.py
python code/i1/check.py
python code/i2/run.py --cache "$work/i2/cache" --verify-live
python code/i2/check.py
python code/i3/run.py
python code/i4/study.py "$work/i4"
(cd code/i4 && I4_CACHE="$work/i4" python -m unittest test_i4)
python code/i5/run.py
python code/i6/confirm.py --cache "$work/i6/cache"
python -m unittest discover -s code/i6 -p test_es.py
python code/scorecard.py
python code/assemble.py
python code/verify.py
