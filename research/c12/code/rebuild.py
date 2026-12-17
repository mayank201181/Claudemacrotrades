"""Reproduce C12 from the checked-in ledgers, or reconstruct those ledgers from public sources."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    print('+', *args, flush=True)
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', action='store_true', help='Start with the pinned public inputs')
    parser.add_argument('--offline', action='store_true', help='Require a complete cache when using --raw')
    args = parser.parse_args()
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
        raise RuntimeError('Run with Python assertions enabled')
    work = ROOT / 'work'
    work.mkdir(exist_ok=True)
    os.environ.update(MPLCONFIGDIR=str(work / 'mpl'), TMPDIR=str(work),
                      OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    if args.raw:
        flags = ['--offline'] if args.offline else []
        run('code/calendar_asia.py', '--check-public', *flags)
        run('code/calendar_west.py', '--audit-fed', *flags)
        run('code/releases.py', *flags)
        run('code/fx.py', *flags)
        run('code/early_fx.py', '--overlap', *flags)
        run('code/panel.py', 'prepare')
        run('code/rates.py', '--verify', *flags)
        run('code/tff.py', '--audit-weekly', *flags)
        run('code/tff_checks.py')
        run('code/panel.py', 'join')
        run('code/clock_audit.py')
    run('code/scan.py')
    run('code/tables.py')
    run('code/figures.py')
    run('code/check.py', *(['--cache'] if args.raw else []))
    run('code/check_stats.py')


if __name__ == '__main__':
    main()
