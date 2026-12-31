"""Independent date checks. Run from project root. No downloaded levels enter out/."""
from pathlib import Path
import csv, gzip, hashlib, json, random, statistics, subprocess
from datetime import datetime
from zoneinfo import ZoneInfo

cache = Path("work/prices")
cache.mkdir(exist_ok=True, parents=True)
out = Path("out")
codes = dict(N225='NIKKEI225', SPX='SP500', NDX='NASDAQ100', KOSPI='KS11',
             DAX='GDAXI', US2Y='DGS2', US5Y='DGS5', US10Y='DGS10', US30Y='DGS30')
panel = {m:{} for m in codes}
with gzip.open("pack/a_out/panel/bars.csv.gz", "rt") as f:
    for row in csv.DictReader(f):
        m = row['market']
        if m in codes:
            assert row['date'] not in panel[m]
            panel[m][row['date']] = float(row['close'])

urls, hashes, ref = {}, {}, {}
for m, code in [*codes.items(), ('NDX_yahoo','NDX')]:
    yahoo = code in ('KS11','GDAXI','NDX')
    file = cache / (code + ('.json' if yahoo else '.csv'))
    urls[m] = ('https://query1.finance.yahoo.com/v8/finance/chart/%5E' + code + '?range=10y&interval=1d'
               if yahoo else 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + code)
    if code=='NDX':
        file = cache/'NDX_history.json'
        urls[m]=urls[m].replace('range=10y','period1=946684800&period2=1798675200')
    if not file.exists():
        body = subprocess.check_output(['curl','--max-time','60','--retry','2','-A',
                                         'Mozilla/5.0 (X11; Linux x86_64)','-fsSL',urls[m]])
        file.write_bytes(body)
    hashes[m] = hashlib.sha256(file.read_bytes()).hexdigest()
    if yahoo:
        j = json.loads(file.read_text())['chart']['result'][0]
        assert j['meta']['symbol'] == '^' + code
        assert j['meta']['dataGranularity']=='1d'
        tz = ZoneInfo(j['meta']['exchangeTimezoneName'])
        obs = [(datetime.fromtimestamp(t, tz).date().isoformat(), x) for t,x in
               zip(j['timestamp'],j['indicators']['quote'][0]['close'],strict=True) if x is not None]
    else:
        with file.open() as f:
            obs = [(r['observation_date'],float(r[code])) for r in csv.DictReader(f) if r[code] not in ('','.')]
    ref[m] = dict(obs)
    assert len(ref[m]) == len(obs)

dates = sorted(set.intersection(*(set(panel[m]) & set(ref[m]) for m in codes)))
sample = sorted(random.Random(62031).sample(dates, 50))
results = ['# External dates and closes','',
    f'Fifty shared sessions were drawn without replacement from {len(dates):,} dates on which all nine markets had both marks ({dates[0]} to {dates[-1]}). Python Random(62031) drew from sorted dates before testing differences. [Individual differences](prices.csv) are panel minus external. Index differences are relative bp of external close. CMT differences are yield bp. One-day shifts compare the same panel mark with the preceding and following nonmissing external sessions.',
    '', 'A second pass uses every overlapping date for each market separately. The tolerance is 0.01 index point or 0.01 yield bp, with 1e-9 rounding slack. The two missing columns count panel-only and external-only dates between each pair’s common start and end. No date was filled. All difference summaries are absolute bp.',
    '', '|Market|50 within tolerance|50 median|50 max|Prior median|Next median|Full overlap|Panel only|External only|Full outside tolerance|Full max|Max date¹|',
    '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
with (out/'prices.csv').open('w') as f:
    w = csv.writer(f)
    w.writerow(['market','date','type','same_bp','prev_external_date','prev_bp','next_external_date','next_bp','within_tolerance'])
    for m in codes:
        p,r = panel[m],ref[m]
        rate = m.startswith('US')
        def delta(t,s):
            return (p[t]-r[s])*(100 if rate else 10000/r[s])
        def ok(t):
            return int(abs(p[t]-r[t])*(100 if rate else 1)<=.010000001)
        both = sorted(set(p)&set(r))
        cal = sorted(r)
        loc = {d:i for i,d in enumerate(cal)}
        offsets = []
        for d in sample:
            i = loc[d]
            assert i>0 and i+1<len(cal)
            before,after = cal[i-1],cal[i+1]
            a,b,c = [delta(d,k) for k in [d,before,after]]
            offsets.append((abs(a),abs(b),abs(c)))
            w.writerow([m,d,'yield' if rate else 'relative',f'{a:.8f}',before,f'{b:.8f}',after,f'{c:.8f}',ok(d)])
        med,pm,nm = map(statistics.median, zip(*offsets))
        worst = max(both,key=lambda t:abs(delta(t,t)))
        peak = abs(delta(worst,worst))
        missing = [sum(both[0]<=d<=both[-1] for d in set(x)-set(y)) for x,y in [(p,r),(r,p)]]
        results.append(f'|{m}|{sum(map(ok,sample))}|{med:.4f}|{max(offsets)[0]:.4f}|{pm:.2f}|{nm:.2f}|{len(both)}|{missing[0]}|{missing[1]}|{len(both)-sum(map(ok,both))}|{peak:.4f}|{worst if peak else "—"}|')
results += ['', '¹ First maximum when nonzero. FRED supplies index closes and H.15 Treasury yields. Yahoo quote closes use exchange-local dates (Seoul and Berlin). The A sources were Investing for these indices and Treasury for the yields. These are alternate distribution channels and may share the original fixing. This checks alignment and transcription only. It cannot verify release times, intraday ranges, execution, FX cuts, or omitted holidays outside joint coverage.',
            '', '## Downloads', '', 'Fetched 2026-12-31. Reuse cached responses under work/prices to replicate exactly. Public histories can roll forward or revise. Each series link points to the data download. The fingerprint is SHA-256.', '']
us = sorted(d for d in set(ref['US30Y'])-set(panel['US30Y']) if '2000-01-03'<=d<='2026-12-29')
p,r,y = panel['NDX'],ref['NDX'],ref['NDX_yahoo']
outliers = sorted(t for t in set(p)&set(r) if abs(p[t]/r[t]-1)*1e4>1)
check = [t for t in outliers if t in y]
agree_p = sum(abs(p[t]/y[t]-1)*1e4<.1 for t in check)
agree_r = sum(abs(r[t]/y[t]-1)*1e4<.1 for t in check)
k=results.index('## Downloads')
results[k:k]=[
   f'The {len(us)} additional DGS30 dates run from {us[0]} through {us[-1]}. They are inside the [Treasury suspension](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?data=yield&page=7). Keeping that break is appropriate.',
   '',
   f'NDX differs from FRED by over 1 relative bp on {len(outliers)} dates from {outliers[0]} through {outliers[-1]}, including {sum(t>="2019" for t in outliers)} since 2019. As a follow-up, Yahoo has {len(check)} of those dates. Within 0.1 bp it agrees with the panel on {agree_p} and FRED on {agree_r}. No prices were substituted.', '']
for m in urls:
    results.append(f'- {m} [{codes.get(m,"NDX")}]({urls[m]}) `{hashes[m]}`')
(out/'prices.md').write_text('\n'.join(results)+'\n')
