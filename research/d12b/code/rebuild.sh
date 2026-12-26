#!/usr/bin/env bash
# From research/d12b. With no argument, re-run the randomisation and grading
# on the published evidence. --sources also rebuilds the underlying ledgers.
set -euo pipefail
cd "$(dirname "$0")/.."
source code/env.sh
case "${1:---saved}" in
    --saved) python -B code/i3.py --offline ;;
    --sources)
        python -B code/i1.py
        python -B code/i1_chart.py
        python -B code/oil_audit.py
        python -B code/i2.py
        python -B code/i3.py
        ;;
    *) echo 'Use --saved or --sources' >&2; exit 2 ;;
esac
python -B code/chance.py
python -B code/grade.py
python -B code/check.py
