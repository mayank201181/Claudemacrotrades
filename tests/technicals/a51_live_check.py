"""Time one Linux Technicals release, including the existing encrypted cache round trip.

Seed, private cache, encrypted archive and timing evidence belong outside the
published directory. Supply a warm A49 private input root; its history stays
on the machine running this check.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import platform
import time

import pandas as pd

from hybrid.cache_vault import seal, unseal
from technicals.audit import audit_output
from technicals import daily


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('seed', 'private', 'vault', 'out', 'report'):
        parser.add_argument(f'--{key}', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    if platform.system() != 'Linux':
        parser.error('The live timing check requires Linux')
    if args.private.exists() and any(args.private.iterdir()):
        parser.error('Choose an empty transient restore directory')
    for path in (args.seed, args.private, args.vault, args.report):
        if path.resolve().is_relative_to(args.out.resolve()):
            parser.error('Private inputs or timing evidence overlap the publication directory')
    os.environ.setdefault('HYBRID_CACHE_KEY', base64.b64encode(os.urandom(32)).decode())
    seal(args.seed, args.vault)
    start = time.monotonic()
    unseal(args.private, args.vault)
    restored = time.monotonic()
    asof = pd.Timestamp.now(tz='UTC')
    rates = Path(daily.__file__).with_name('base_rates.csv')
    report = daily.run(args.private, args.out, rates, asof, args.workers)
    computed = time.monotonic()
    audit_output(args.out)
    seal(args.private, args.vault)
    finished = time.monotonic()
    files = [p for p in args.out.rglob('*.json') if p.is_file()]
    report.update(platform=platform.platform(), total_including_vault_s=round(finished - start, 3),
                  cache_restore_s=round(restored - start, 3),
                  live_job_s=round(computed - restored, 3),
                  final_audit_and_seal_s=round(finished - computed, 3),
                  public_bytes=sum(p.stat().st_size for p in files), public_json_files=len(files),
                  under_900s=finished-start < 900, audit_passed=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print(json.dumps(report, sort_keys=True))
    if not report['under_900s']:
        raise SystemExit('Linux job exceeded 15 minutes')


if __name__ == '__main__':
    main()
