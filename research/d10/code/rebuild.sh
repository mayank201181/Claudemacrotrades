#!/usr/bin/env bash
# Reuse saved public payloads, requesting a missing file only from its documented source.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/code"
export MPLBACKEND=Agg
export MPLCONFIGDIR="$PWD/.work/mpl"
mkdir -p "$MPLCONFIGDIR"
# Pinned assignment, C12, C03, D06, D08, D09. Only acquire objects missing locally.
for oid in 17c8a4c45fd050ab562feaef7cf12f9f44ae9c04 \
           ba4d863e9534369c48c5da76053eee7df9c95d18 \
           9d8052a742960f610468e3fbab950ae261984177 \
           c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9 \
           590753c4ef3c796014085b8ae2d3c936c4069d47 \
           a8454d2e395419aab575b3b3d87ff5c3705220f3
do
    if ! git cat-file -e "$oid^{commit}" 2>/dev/null
    then
        git fetch --no-tags --no-write-fetch-head origin "$oid"
    fi
done
python -c 'from sources import verify; verify()'
# JGB marks precede 01/07. The calendars in 02 also supply 07/10.
for module in sources news markets seoul rbi_sources t08 t01 t02 t03 t04 t05 t06 t07 t09 t10 t11 t12 assemble check
do
    printf '\nD10  %s\n' "$module"
    python -u "code/$module.py"
done
