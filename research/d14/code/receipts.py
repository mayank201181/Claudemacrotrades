"""Verify original cached bytes and publish only metadata and the four-date checks."""
from pathlib import Path
import json
import hashlib
import pandas as pd
from common import ROOT,CACHE,CUT,DATES


def collect():
    receipts, audits, errors = [],[],[]
    for path in sorted(CACHE.iterdir()):
        if path.suffix=='.audit':
            r = json.loads(path.read_bytes())
            assert all(str(d.date()) in r for d in DATES)
            last = pd.Timestamp(r['last'])
            assert pd.isna(last) or last<=CUT
            r['calendar_days_before_dec24'] = max(0,(pd.Timestamp('2026-12-24')-last).days) if pd.notna(last) else None
            audits.append(dict(key=path.stem,**r))
        elif path.suffix=='.err' and not (path.with_suffix('').is_file() and path.with_suffix('.json').is_file()):
            errors.append(dict(key=path.stem,**json.loads(path.read_bytes())))
        elif path.suffix=='.json' and path.with_suffix('').is_file() and path.stat().st_size<5000:
            entry = json.loads(path.read_bytes())
            if not isinstance(entry,dict) or 'sha256' not in entry:
                continue
            assert hashlib.sha256(path.with_suffix('').read_bytes()).hexdigest()==entry['sha256'],path
            receipts.append(dict(key=path.stem,**entry))
    for name,rows in [('market_dates',audits),('source_receipts',receipts),('sources_unavailable',errors)]:
        if rows:
            pd.DataFrame(rows).to_csv(ROOT/'tables'/(name+'.csv'),index=False,lineterminator='\n')
            print(name,len(rows))


if __name__=='__main__':
    collect()
