"""Independent Treasury replication and a coverage audit of public Seasonality artifacts.
Run from repository root. No access to History. The public yield levels stay outside the repository.
"""
import csv
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from bisect import bisect_right
from io import StringIO
from pathlib import Path
from statistics import median
import json
import sys
import urllib.request
import hashlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import CACHE, get, download

def inputs(last):
    base = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates"
    cache = CACHE / "public_treasury"
    cache.mkdir(parents=True, exist_ok=True)
    out, hashes = {}, {}
    for year in range(last.year-22, last.year+1):
        url = f"{base}.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
        path = cache / f"{year}.csv"
        if not path.exists():
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"MacroDesk/C06"}), timeout=40) as f:
                path.write_bytes(f.read())
        hashes[year] = hashlib.sha256(path.read_bytes()).hexdigest()
        for r in csv.DictReader(StringIO(path.read_text(encoding="utf-8-sig"))):
            d = datetime.strptime(r["Date"],"%m/%d/%Y").date()
            if d <= last:
                out[d] = r
    return out, hashes


def calc_yearly(series, t, h, ny):
    dates, levels = series
    ys = []
    for y in range(t.year-1, t.year-1-ny, -1):
        try:
            day = t.replace(year=y)
        except ValueError:
            day = t.replace(year=y,day=28)
        i = bisect_right(dates, day) - 1
        if (i<0 or i+h>=len(dates) or (day-dates[i]).days>6 or (dates[i+h]-dates[i]).days>h*2+12):
            ys.append(None)
        else:
            ys.append(levels[i+h] - levels[i])
    return ys


def walk(series, m, lb, h, n, threshold):
    dates, levels = series
    won = done = pending = 0
    next_ok = 0
    for i in range(len(dates)-m["bt_sessions"],len(dates)):
        if i<next_ok:
            continue
        ys = calc_yearly(series, dates[i], h, lb)
        if None in ys:
            continue
        center = median(ys)
        if abs(center) < round(100*threshold) or sum(x*center > 0 for x in ys)*100 < n*lb:
            continue
        next_ok = i+h
        if next_ok >= len(dates):
            pending += 1
        else:
            done += 1
            won += (levels[next_ok]-levels[i])*center>0
    return [won,done,pending]


def replicate(m, ups, bt, today):
    inputs_by_date, hashes = inputs(today)
    result = {}
    for tenor in [1,2,3,5,7,10,20,30]:
        sid = f"CRV_US_GOV_{tenor}Y"
        col = f"{tenor} Yr"
        series = list(zip(*[(d, int(Decimal(r[col])*1000)) for d,r in sorted(inputs_by_date.items())
                             if r.get(col,'').strip() and r[col]!='N/A']))
        n = n_valid = n_bad = 0
        for date_used, entries in zip(m['entries'], ups[sid], strict=True):
            for h, available in zip(m["horizons"], entries, strict=True):
                reference = calc_yearly(series, date.fromisoformat(date_used),h,m['years'])
                n += len(reference)
                n_valid += sum(v is not None for v in reference)
                n_bad += sum(a!=b for a,b in zip(reference,available,strict=True))
        stats = []
        for lb in m['lookbacks']:
            for h in m['horizons']:
                for hit in m['hits']:
                    for threshold in m['meds']:
                        stats.extend(walk(series,m,lb,h,hit,threshold))
        result[sid] = dict(last=str(series[0][-1]), cells=n, observed=n_valid, mismatch=n_bad,
                           walk_triples=len(stats)//3,
                           walk_mismatches=sum(stats[j:j+3]!=bt[sid][j:j+3] for j in range(0,len(stats),3)))
    return result, hashes


def main():
    m, ups, bt, an = [get('seasonality',f'{k}.json') for k in ('meta','upcoming','bt','analogs')]
    today = date.fromisoformat(m['asof'])
    names = {x['id']:x for x in m['series']}
    assert names.keys() == ups.keys() == bt.keys() == an.keys()
    assert all(0 <= a <= b and c in (0,1) for data in bt.values() for a,b,c in zip(*[data[i::3] for i in range(3)]))
    calendars = {s:d for g in m['groups'] for s,d in get('seasonality',g['file']).items()}
    assert names.keys() == calendars.keys()
    missing = Counter()
    for key, c in calendars.items():
        for i in range(12):
            if not any(x[i] is not None for x in c['m'].values()):
                missing['missing_month']+=1
        if not any(x[52] is not None for x in c['w'].values()):
            missing['no_week_53']+=1
    series = list(names.values())
    bars = Counter(s['status'] for s in series)
    lags = sum(x['last']<m['asof'] for x in series)
    count = Counter()
    for x in series:
        vals=ups[x['id']][0][m['horizons'].index(5)][:5]
        if None in vals:
            continue
        count['eligible']+=1
        if all(v>0 for v in vals) or all(v<0 for v in vals):
            count['same_sign']+=1
            if abs(median(vals)) >= round(.4 * x['scale'] * (10 if x['unit']=='bp' else 1)):
                count['passes_both']+=1
                if x['last']<m['asof']:
                    count['older_passes']+=1
                if x['status']!='ok':
                    count['unconfirmed_passes']+=1
    summary = download('seasonality','seasonality_summary.txt').read_text().splitlines()
    assert int(summary[-1].split()[0]) == count['passes_both']
    # Look at declared vs usable years in the plotted paths, independently of the rendering code.
    short = min(series,key=lambda x:(x['years'],x['id']))
    deep = get('seasonality','deep/'+short['id'].lower()+'.json')
    path_years = sum(int(y)<today.year for y in deep['paths'])
    counts = dict(as_of=m['asof'],generated=m['generated'],index=m['coverage'],status=bars,
                  calendar_missing=missing, lagging_rows=lags, wide_filter=count,
                  summary_denominator=int(summary[-1].split()[2]),
                  summary_sign_expectation=round(count['eligible']*2**-4,2),
                  short_example=dict(id=short['id'],prior_paths=path_years),
                  analog_arrays=sum(len(v) for v in an.values()),
                  walk_triples=sum(len(v)//3 for v in bt.values()))
    print(counts,flush=True)
    counts['treasury'],counts['annual_response_sha256'] = replicate(m,ups,bt,today)
    print(counts['treasury'])
    (HERE/'checks.json').write_text(json.dumps(counts,indent=2,sort_keys=True)+'\n')

if __name__ == '__main__':
    main()
