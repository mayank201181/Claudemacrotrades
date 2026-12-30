#!/usr/bin/env bash
# Run inside research/d05 in a git clone with the referenced public objects.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/work/mpl"
mkdir -p work/mpl charts
python - <<'PY'
from hashlib import sha256
from subprocess import check_output
source = '61acde6ad136f6f446afb963d5ce5b75d40f10f0:astra_tasks/D05_daily_2026-12-19.md'
expected = '545880f7e19022e6b8bc5efaac16f842d650d056009696cb86be2eb861210c81'
if not __debug__ or sha256(check_output(['git', 'cat-file', 'blob', source])).hexdigest() != expected:
    raise SystemExit('Run without -O and check the task revision')
PY
for step in inputs prices gaps wire_inputs wire_checks holiday holiday_checks boj_inputs boj bot pce exports cpi funding krw_checks companion brief check
do
    echo "D05 $step"
    if [[ $step == gaps ]]; then
        python code/gaps.py --require-wires
    else
        python "code/$step.py"
    fi
done
