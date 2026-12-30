#!/usr/bin/env bash
# Recompute the analytical tables and figures. No writes outside research/d12.
set -euo pipefail
cd "$(dirname "$0")/.."
source code/env.sh
python code/sources.py
python code/news.py
python code/positions.py
for topic in 1 2 3 4 5 6 7 8; do
  python "code/t${topic}.py"
done
python code/turns.py
python code/market_audit.py
python code/check.py
