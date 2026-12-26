#!/usr/bin/env bash
# Independent replays after a full build. No imports from the study modules.
set -euo pipefail
cd "$(dirname "$0")"
: "${C23_WORK:?Set C23_WORK to the external C23 data cache used by the build}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for item in hand_examples check_rolls check_cards check_stays check_osc check_overlay \
            recheck_primary_e recheck_evidence recheck_regime
do
    echo "Replay $item"
    "${PYTHON:-python3}" -u "$item.py"
done
