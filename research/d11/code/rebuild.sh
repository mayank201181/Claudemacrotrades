#!/usr/bin/env bash
# Run from a checkout of the D11 branch. All intermediate files stay in .work/.
set -euo pipefail
cd "$(dirname "$0")/.."
source code/env.sh
objects=$(python -B -c 'from sources import BASE, PINS; print(BASE, *(PINS[k] for k in ("c12","d08","d10","d10b")))')
for oid in $objects
do
    if ! git cat-file -e "$oid^{commit}" 2>/dev/null
    then
        git fetch --no-tags --no-write-fetch-head origin "$oid"
    fi
done
python -B -c 'from sources import verify; verify()'
for module in sources news markets t01 t02 t03 t04 t05 t06 t07 t08 t09 assemble check
do
    printf '\nD11  %s\n' "$module"
    python -B -u "code/$module.py"
done
