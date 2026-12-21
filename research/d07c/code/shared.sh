# Source this file from research/d07c. Keep public inputs outside all worktrees.
set -euo pipefail
unset PYTHONOPTIMIZE D07_AUDIT_VARIANTS
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
python code/pins.py
: "${D07_WORK:?Set D07_WORK to an external scratch directory}"
export D07_WORK="$(realpath -m "$D07_WORK")"
python - <<'PY'
from pathlib import Path
import os
if Path(os.environ['D07_WORK']).is_relative_to(Path.cwd().parents[1]):
    raise SystemExit('D07_WORK must be outside the checkout')
PY
mkdir -p "$D07_WORK"
export MPLCONFIGDIR="$D07_WORK/mpl"
prev="${D07_PREVIOUS:-$D07_WORK/previous}"
prev="$(realpath -m "$prev")"
original='a7d86398af3d2053e7af209682407a7fab6d71f4'
while IFS= read -r rev; do
    git cat-file -e "$rev^{commit}" 2>/dev/null || git fetch --no-tags origin "$rev"
done < <(PYTHONPATH=code python -c 'import pins; print(*pins.PREVIOUS.values(), sep="\n")')
if [ ! -e "$prev" ]; then
    git worktree add --detach "$prev" "$original"
fi
test "$(git -C "$prev" rev-parse HEAD)" = "$original"
test -z "$(git -C "$prev" status --porcelain -- research/d07b astra_tasks)"
old="$prev/research/d07b"
export PYTHONPATH="$old/code:$D07_WORK/d07code"
(
    cd "$old"
    python code/inputs_d07.py
    python code/i01/sources_uk.py
)
python code/uk/acquire.py
python code/receipts.py
