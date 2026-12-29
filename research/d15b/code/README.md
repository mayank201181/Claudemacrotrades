# Replay the D15b confirmation

These three selections came from twelve scanned topics with many splits each. Read the frozen [joint inference](../rules/inference.md) and the [VIX](../rules/vix.md), [USDJPY](../rules/yen.md) and [gold](../rules/gold.md) specifications before interpreting results.

Use Python 3.12, a checkout containing the two source commits and the public hosts listed in the input scripts. The scripts never need a password, database or key. In the repository root, obtain the source branches if their objects are missing. Use a clean checkout for a replay as the commands regenerate the CSVs and charts.

```sh
git fetch --no-tags origin astra/d15-daily-20261229 codex-inputs
cd research/d15b
python3.12 -m venv .cache/venv
. .cache/venv/bin/activate
python -m pip install -r code/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$PWD/.cache/mpl"
python code/vix_sources.py
python code/yen.py --fetch-only
python code/gold_inputs.py
python code/vix.py
python code/vix_chance.py
python code/vix_quotes.py
# The original run commits the first item's verdict here.
python code/yen.py
python code/gold.py
python code/gold_active_check.py  # verification only, after the frozen ledger
python code/payroll_chance.py
python code/grade.py
python -m unittest discover -s code -p '*_test.py'
```

Raw downloads stay under the ignored `.cache/`. The pinned D15 source supplies the payroll masks and dates, the VIX controls and the original research tables. Match source receipts before treating a replay as identical. Public market endpoints can be revised, delayed or retired. Intraday lookback limits and the last available CFE settlement can also change. The time-stamped quote check runs separately from the historical experiment. The written interpretations are editorial. CSVs and charts are produced by code. Use the committed event ledgers for an offline audit.
