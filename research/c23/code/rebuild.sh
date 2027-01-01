#!/usr/bin/env bash
# Reproduce the C23 snapshot in a disposable checkout. See ../README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${C23_WORK:?Set C23_WORK to a data cache outside the checkout}"
P=${PYTHON:-python3}
PLOT=${PLOT_PYTHON:-$P}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export C23_MARGIN=0.5
case "${1:-}" in
    --inputs)
        "$P" code/sources.py
        "$P" code/source_checks.py --check-contracts
        "$P" code/switches.py --check-open
        "$P" code/calendar_audit.py
        "$P" code/positioning.py
        ;;
    --tapes)
        "$P" code/source_checks.py
        "$P" code/switches.py
        ;;
    *) echo 'Specify --inputs to process source responses or --tapes for existing normalized tapes.' >&2
       exit 2 ;;
esac
"$P" -m unittest discover -s code -p 'test_*.py'
"$P" -B -S -m unittest discover -s code -p 'test_stay.py'

c23_tables() {
    export C23_MARGIN="$1"
    "$P" -u code/headline.py &
    local distributions=$!
    "$P" -u code/tables.py &
    local scans=$!
    "$P" -u code/guard.py
    "$P" -u code/comparisons.py
    "$P" -u code/market_ends.py
    "$P" -u code/verify_history.py
    wait "$scans"
    "$P" -u code/scan_stress.py
    wait "$distributions"
    "$P" -u code/verify_results.py
}

# Market builders serialise their common, dated context files.
"$P" -u code/build.py
c23_tables 0.5 &
main_tables=$!
C23_MARGIN=1 "$P" -u code/build.py
c23_tables 1 &
check_tables=$!
"$P" -u code/metals.py
"$P" -u code/metal_audit.py
"$P" -u code/position_at_cut.py
"$P" -u code/today.py
"$P" -u code/card_pages.py
"$P" -u code/group_pages.py
"$P" -u code/silver_page.py
wait "$main_tables"
wait "$check_tables"
"$P" -u code/correction.py
"$PLOT" -u code/charts.py
"$P" -u code/reading_tables.py
