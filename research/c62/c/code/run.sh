#!/bin/bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p work
exec 9>work/heavy.lock
flock 9
g++ -std=c++17 -O3 -shared -fPIC out/code/states.cpp -o work/states.so
g++ -std=c++17 -O3 -shared -fPIC out/code/calendar.cpp -o work/ring.so
for script in rebuild matching attack model secondary numerics open_rates donor_check check_B_claims audit_edges hourly compare; do
  python3 -u out/code/$script.py
done
