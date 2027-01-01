#!/bin/bash
# Optional source refresh. Yahoo's rolling window changes. Use a separate copy.
set -euo pipefail
mkdir -p work/h4
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
nice -n 15 .venv/bin/python -u ../out/code/hour_fetch.py ES=F NQ=F NIY=F CL=F duka:EURUSD:9 duka:USDJPY:9 duka:GBPUSD:9 duka:AUDUSD:9 duka:NZDUSD:9 duka:USDCAD:9 duka:USDCHF:9 duka:USDSEK:9 duka:USDNOK:9 duka:XAUUSD:9
flock work/heavy.lock nice -n 15 .venv/bin/python -u ../out/code/hour_panel.py
