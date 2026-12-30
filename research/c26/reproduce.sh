#!/usr/bin/env bash
# Public downloads and replay. Requires the main checkout and the object
# 7347b50e9ea982b251341c058608c93cbc1b2d0a from origin/codex-inputs.
set -eu -o pipefail
dir=$(cd "$(dirname "$0")" && pwd)
cd "$dir/../.."
: "${C26_WORK:?set C26_WORK to a new absolute directory outside the checkout}"
export C26_WORK PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MPLCONFIGDIR="$C26_WORK/mpl"
git cat-file -e '7347b50e9ea982b251341c058608c93cbc1b2d0a:us_surveys/nonus_calendar_tradingview_20261226.csv'
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -q research/c26/
for job in exchanges fx onshore news rates rates_inventory fx_spread
do
    C26_RECORD="$job" python "$dir/$job.py"
done
C26_RECORD=fx_audit python "$dir/fx.py" --audit
C26_RECORD=study python "$dir/study.py" both
C26_RECORD=snapshot python "$dir/snapshot.py"
python "$dir/results.py"
python "$dir/views.py"
python "$dir/accounting.py"
python "$dir/charts.py"
python "$dir/validate.py" "$C26_WORK/tables" --blind
printf 'Outputs in %s/tables\n' "$C26_WORK"
