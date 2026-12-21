#!/usr/bin/env bash
# The common driver verifies the pinned task before any network or file generation.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mode="${1:-check}"
source code/sterling.sh "$mode"
if [[ "$mode" == replay ]]; then
    python code/positioning.py --build
    python code/g10/check.py --cache
    python code/gold/study.py
    python code/gold/search.py --build
    python code/gold/chart.py
    python code/korea/acquire.py
    python code/korea/study.py
    python code/korea/chart.py
    python code/korea/slowing.py --build
    python code/korea/stress.py --build
    python code/korea/stress_chart.py
    python code/korea/check.py --cache
    python code/combine.py
    python code/plateau.py
    python code/hurdles.py --build
else
    python code/korea/check.py
fi
python code/positioning.py
python code/gold/check.py
python code/gold/search.py
python code/korea/slowing.py
python code/korea/stress.py
python code/hurdles.py
python code/check.py
