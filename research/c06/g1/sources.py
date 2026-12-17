"""Public-only, no cached vendor series. Refresh publisher clocks and recompute new TL1 stats on US rates."""
import csv
import io
import json
import math
import statistics as st
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import get

NOW = lambda: datetime.now(timezone.utc).isoformat(timespec='seconds')
NY = ZoneInfo('America/New_York')
REF = get('trend', 'labels.json')
LABELS = {r['asset']: r for r in REF['rows']}
START = datetime.fromisoformat(REF['generated_utc']).astimezone(NY).year

def read(url, record):
    record.update(url=url, checked_utc=NOW())
    with urlopen(Request(url, headers={'User-Agent':'MacroDesk/C06 public data audit'}), timeout=35) as r:
        raw = r.read()
        record.update(status=r.status)
        return raw

def get_date(url, fmt, date_key, series, record):
    raw = read(url, record)
    txt = raw.decode('utf-8-sig', errors='replace')
    rows = csv.reader(io.StringIO(txt))
    header = next(r for r in rows if any(series == x.strip() for x in r))
    field = [s.strip() for s in header].index(series)
    dates = 0 if not date_key else header.index(date_key)
    obs = []
    for r in rows:
        if len(r) <= max(dates,field) or r[field].strip() in ('', '-', 'NaN'):
            continue
        try:
            obs.append(datetime.strptime(r[dates].strip(),fmt).date())
        except ValueError:
            pass
    record.update(last=max(obs).isoformat(), n=len(obs))

def stats_check(prices, target):
    # Independent vector reconstruction of buffered MA state. Test against published ranks
    # only when reconstructed session count and confirmation signs match.
    bars = []
    short = None
    for i in range(34, len(prices)):
        ma = lambda n: st.fmean(prices[i+1-n:i+1])
        tr = st.fmean(abs(a-b) for a,b in zip(prices[i-20:i],prices[i-19:i+1]))
        diff = ma(5) - ma(35)
        if short is None or abs(diff) > tr/4:
            short = 1 if diff >= 0 else -1
        primary = None if i < 99 else (ma(20) > ma(100)) - (ma(20) < ma(100))
        bars.append(dict(p=primary, s=short, gap=diff*100*short, dev=(prices[i]-ma(20))*100, tr=diff/tr if tr else None))
    last = bars[-1]
    published = target['stats']
    rank = lambda a, x: round(100 * (sum(y<x for y in a) + sum(y==x for y in a)/2) / len(a))
    expected = dict(n_bars=len(bars), unit='bp',strength=round(abs(last['tr'])*last['s'],2))
    if last['p'] == last['s']:
        pool = sorted(b['gap'] for b in bars if b['s']==b['p']==last['s'] and b['gap']>0)
        expected.update(kind='aligned',gap=round(last['gap'],2),n=len(pool),pct=rank(pool,last['gap']),
                        p90=round(pool[round(.90*(len(pool)-1))],2),p95=round(pool[round(.95*(len(pool)-1))],2),max=round(max(pool),2))
    else:
        pool = sorted(b['dev'] for b in bars)
        far = sorted(-x*last['p'] for x in pool if x*last['p']<0)
        expected.update(kind='counter',close_vs_ma20=round(last['dev'],2),pct=rank(pool,last['dev']),
                        p95=round(far[round(.95*(len(far)-1))],2),p98=round(far[round(.98*(len(far)-1))],2),max=round(max(far),2))
    return dict(n_checks=len(expected),fields_differ=[k for k,v in expected.items() if published.get(k)!=v],
                own_observations=len(prices),last=target['last_date'])

def treasury(rec):
    observations, pulls = {}, []
    rec['years'] = pulls
    for y in range(START-3,START+1):
        batch = {}
        pulls.append(batch)
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates'
               f'.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv')
        raw = read(url,batch)
        for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
            observations[datetime.strptime(r['Date'],'%m/%d/%Y').date().isoformat()] = r
    rec['last'] = max(observations)
    for n in (2,5,10,30):
        key = f'UST{n}Y'
        row = LABELS[key]
        obs = [float(r[f'{n} Yr']) for d,r in sorted(observations.items()) if d <= row['last_date'] and r[f'{n} Yr'].strip()]
        rec[key] = stats_check(obs,row)

def yahoo(rec):
    doc = json.loads(read('https://query1.finance.yahoo.com/v8/finance/chart/EURUSD%3DX?interval=60m&range=1mo&includePrePost=false',rec))
    r = doc['chart']['result'][0]
    ts = [datetime.fromtimestamp(t,NY) for t,v in zip(r['timestamp'],r['indicators']['quote'][0]['close']) if v is not None]
    rec.update(n_hours=len(ts), last=ts[-1].isoformat(),closed_weekend_rows=sum(t.weekday()==5 or t.weekday()==4 and t.hour>=17 or t.weekday()==6 and t.hour<17 for t in ts))

if __name__ == '__main__':
    record = dict(reference=REF['generated_utc'])
    for key,action in (
        ('Treasury', treasury),
        ('MOF', lambda rec:get_date('https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv','%Y/%m/%d',None,'10Y',rec)),
        ('ECB', lambda rec:get_date(f'https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?format=csvdata&startPeriod={START}-01-01','%Y-%m-%d','TIME_PERIOD','OBS_VALUE',rec)),
        ('Yahoo', yahoo),
    ):
        row = record[key] = {}
        try:
            action(row)
        except HTTPError as e:
            row.update(status=e.code,reason='source_blocked' if e.code in (401,403,429,451) else 'http_error')
        except (OSError, LookupError, ValueError, StopIteration) as e:
            row.update(reason=type(e).__name__)
    print(json.dumps(record,indent=2))
