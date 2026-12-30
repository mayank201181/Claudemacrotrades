"""D10/09 data. D06 t08 supplies release dates, first prints and an independent reaction check only."""
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import requests

from sources import CACHE, CODE, END, NY, WORK, read_git
from t06 import PINS, calendar, yahoo

ROOT = WORK / 't09'
ROOT.mkdir(exist_ok=True)
D06 = 'c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9'
RAW = 'https://raw.githubusercontent.com/'
TREND = 'bobkingdom/TrendRadar/4c8d7f963e6f7e0207566076d862449870ab09ba/output/'
SINA = 'peter678007/json01/c5aba578bb0f5bfcb30ad4ed9e6113037384b717/sina_news_txt/daily/'
FX = dict(USDSGD='6242d3f83b035e8a193c9d7e7e2d137d9e5850bf',
          **{p: PINS[p] for p in ['USDCNH','EURUSD','USDJPY','USDCHF','USDTHB']})
SG = 'Asia/Singapore'
SHEET = '2020_2022'
BIS = 'https://www.bis.org/pages/statistics/weightsb.xlsx'
NEWS = {
    '2023-11-23': ('Sina', 3.3, 3.1, 'sina_2023-11-23.txt', '核心CPI年率3.3%，预期3.1%'),
    '2024-09-23': ('Sina', 2.7, 2.6, 'sina_2024-09-23.txt', '核心CPI同比增长2.7%，预估2.6%'),
    '2025-04-23': ('Sina', 0.5, 0.7, 'sina_2025-04-23.txt', '核心CPI同比增长0.5%，预估0.7%'),
    '2025-11-24': ('FastBull analysts', 1.2, 0.7, 'press_2025-11-24_14时06分.txt',
                   '核心CPI同比上涨1.2%，此前分析师预期为上涨0.7%'),
    '2025-12-23': ('Reuters poll via FastBull', 1.2, 1.3, 'press_2025-12-23_14时06分.txt',
                   '核心CPI同比上涨1.2%（路透调查预估为上涨1.3%）'),
    '2026-01-23': ('Reuters match via FastBull', 1.2, 1.2, 'press_2026-01-23_13时09分.txt',
                   '核心CPI同比上涨1.2%，与此前路透社预测一致'),
    '2026-05-25': ('Sina', 1.4, 1.8, 'sina_2026-05-25.txt', '核心CPI同比增长1.4%；预估1.8%'),
    '2026-08-24': ('FastBull', 2.0, 2.2, 'press_2026-08-24_13时34分.txt', '核心CPI同比增长2.0%，预估2.2%'),
    '2026-09-23': ('Bloomberg poll via CNA', 2.2, 2.2, 'cna0926.html','符合彭博（Bloomberg）調查預期'),
    '2026-12-23': ('FastBull', 1.9, 1.7, 'press_2026-12-23_14时56分.txt', '核心CPI同比增长1.9%，预估1.7%'),
}
# Matching a forecast does not establish the identity of a survey.
MATCH = {'2023-06-23': ('a754b17b2933', 4.7), '2023-07-24': ('b142260a377c', 4.2),
         '2026-07-23': ('4706c6c038b7', 1.6)}


def d06_file(name):
    path = 'research/d06/code/' + name
    dest = ROOT / name
    if not dest.exists():
        dest.write_bytes(read_git(D06, path))
    return dest, 'git:' + D06 + ':' + path


def acquire():
    docs = dict(d06_file(name) for name in ['t08_coverage.csv', 't08_sources.csv'])
    prev = pd.read_csv(ROOT / 't08_sources.csv').set_index('file')
    for name in ['sgs.csv', 'decisions.csv', 'schedule.json', 'mas_next.json', 'cna0926.html']:
        docs[ROOT / name] = prev.at[name, 'url']
    docs[ROOT / 'weightsb.xlsx'] = BIS
    docs[ROOT / 'sgs_now.json'] = RAW + 'jiawenlee297-sggg/Dashboard/efb57e28a8e4c274eb9f8384eedabdf1aceb98ba/data/sgd.json'
    for day, (_, _, _, name, _) in NEWS.items():
        if name.startswith('sina'):
            docs[ROOT / name] = RAW + SINA + day + '.txt'
        if name.startswith('press'):
            date = pd.Timestamp(day).strftime('%Y年%m月%d日')
            docs[ROOT / name] = RAW + TREND + date + '/txt/' + name.split('_')[-1]
    for day, pin in [('2026-10-23','8d2a5b7e4a6da4c7c906b9eca1ac829f009e535c'),
                     ('2026-12-23','eee3c9067f29d5424b567ba5313d32f2fb4a5854')]:
        docs[ROOT / f'te_{day}.json'] = RAW + f'hayhahen-ui/Trade.2026/{pin}/data/economic_calendar_data.json'
    for pair, pin in FX.items():
        name = f'OANDA_{pair}_{pair}'
        base = RAW + f'bunqii/{name}/{pin}/'
        daily = name + '_D_2020-01-01_to_2029-12-31.parquet'
        docs[history(pair)] = base + 'D/' + daily
        for m in pd.period_range('2022-08', '2026-11', freq='M'):
            docs[ROOT / f'{pair}_{m}.parquet'] = base + f'1/{name}_1_{m}-01_to_{m}-{m.days_in_month}.parquet'
        url = json.loads((CACHE / (pair+'.json.meta')).read_text())['url'].split('?')[0]
        docs[ROOT / f'y_{pair}.json'] = url + '?period1=1798001700&period2=1798005600&interval=1m'
    register = CODE / 't09_sources.csv'
    saved = pd.read_csv(register).set_index('file') if register.exists() else None

    def check(doc):
        p, url = doc
        if not p.is_file():
            assert p.parent == ROOT and urlsplit(url).hostname in (
                'raw.githubusercontent.com', 'www.bis.org', 'query1.finance.yahoo.com')
            r = requests.get(url, headers={'User-Agent': 'D10-public-research/1.0'},
                             allow_redirects=False, timeout=90)
            if r.status_code != 200:
                raise ValueError(f'{p.name}: HTTP {r.status_code}')
            p.write_bytes(r.content)
        digest = sha256(p.read_bytes()).hexdigest()
        if p.name in prev.index:
            assert digest == prev.at[p.name, 'sha256']
        if saved is not None:
            assert saved.at[p.name, 'url'] == url
            if not p.name.startswith('y_'):
                assert saved.at[p.name, 'sha256'] == digest
        return dict(file=p.name, url=url, sha256=digest,
                    fetched_utc=datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec='seconds'))

    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(check, docs.items()))
    for name in ['wires.zip'] + [p+ext for p in FX for ext in ('.json', '_last.json')]:
        meta = json.loads((CACHE / (name+'.meta')).read_text())
        assert sha256((CACHE / name).read_bytes()).hexdigest() == meta['sha256']
        receipts.append(meta)
    result = pd.DataFrame(receipts).sort_values('file')
    assert result.file.is_unique
    result.to_csv(register if saved is None else ROOT/'replay.csv', index=False)


def read(name):
    return json.loads((ROOT / name).read_text())


def sgs():
    """Splice on exact overlap, following D06 t08_inputs.sgs."""
    values = {}
    with (ROOT / 'sgs.csv').open() as source:
        for cols in csv.reader(source):
            candidates = [j for j, h in enumerate(cols) if h.endswith(' 2-Year Bond Yield')]
            if candidates:
                column, = candidates
                continue
            if len(cols) < 4:
                continue
            if cols[0]:
                year = cols[0]
            if cols[1]:
                month = cols[1]
            if cols[column]:
                values[f'{year}-{month}-{cols[2]}'] = float(cols[column])
    hist = pd.Series(values)
    hist.index = pd.to_datetime(hist.index, format='%Y-%b-%d')
    data = read('sgs_now.json')
    assert pd.Timestamp(data['generated']) < END.tz_localize(NY) + pd.Timedelta(hours=17)
    tail = pd.Series(dict(data['series']['SGS2Y']['data'])).rename(index=pd.Timestamp)
    ov = hist.index.intersection(tail.index)
    assert len(ov) > 650 and hist.loc[ov].equals(tail.loc[ov])
    assert tail.index[-1] == END
    return tail.combine_first(hist).sort_index()


def releases():
    prev = pd.read_csv(ROOT / 't08_coverage.csv', index_col='event', parse_dates=['event'])
    z = prev[['reference', 'core_yoy']].copy()
    z.loc[END] = ['2026-11', NEWS[str(END.date())][1]]
    assert z.index.to_period('M').equals(pd.period_range('2022-08', '2026-12', freq='M'))
    z['kind'], z['source'], z['receipt'] = 'No numerical press comparison', '', ''
    z['comparison'] = np.nan
    for day, (title, level, estimate, name, text) in NEWS.items():
        lines = (ROOT / name).read_text().splitlines()
        assert any(text in ln and '新加坡' in ln for ln in lines), day
        assert z.at[pd.Timestamp(day), 'core_yoy'] == level
        kind = 'Poll' if 'poll' in title else 'Forecast match' if 'match' in title else 'Press estimate'
        z.loc[day, ['kind', 'source', 'receipt', 'comparison']] = [kind, title, name, estimate]
    assert '8月核心通膨率年增2.2%' in (ROOT/'cna0926.html').read_text()
    assert '新加坡11月份CPI同比增长2.3%，预估2.1%' in (ROOT/NEWS['2026-12-23'][3]).read_text()
    with ZipFile(CACHE / 'wires.zip') as archive:
        head = []
        for path in archive.namelist():
            if '/headlines/provider=reuters/' in path and path.endswith('.parquet') and any(
                    f'publication_year={y}/' in path for y in (2023, 2026)):
                items = pq.read_table(BytesIO(archive.read(path)), columns=['publication_day','article_id','headline'])
                q = items.to_pandas()
                head.append(q[q.headline.str.contains('Singapore', na=False)])
        h = pd.concat(head)
    for day, (key, actual) in MATCH.items():
        row, = h[h.article_id.str.startswith(key)].itertuples()
        assert str(row.publication_day)[:10] == day and f'{actual}%' in row.headline
        assert 'core inflation' in row.headline and ('matches forecast' in row.headline or 'as expected' in row.headline)
        assert z.at[pd.Timestamp(day), 'core_yoy'] == actual
        z.loc[day, ['kind','source','receipt','comparison']] = ['Forecast match', 'Reuters '+key, 'wires.zip', actual]
    for day in ['2026-10-23','2026-12-23']:
        name = 'te_'+day+'.json'
        doc = read(name)
        assert pd.Timestamp(doc['generatedAt']) < pd.Timestamp(day+' 05:00Z')
        row, = [r for r in doc['sheets']['Recent'] if r['Country']=='Singapore'
                and r['Event']=='Core Inflation Rate YoY' and r['Date']==day]
        assert row['Actual']=='' and row['Time']=='05:00 AM' and row['Timezone']=='UTC'
        if day=='2026-10-23':
            assert row['Consensus']=='2.3%' and row['Forecast']=='2.4%'
            z.loc[day, ['kind','source','receipt','comparison']] = ['Consensus', 'Trading Economics', name, 2.3]
        else:
            assert row['Consensus']=='' and row['Forecast']=='1.6%'
    z['gap_pp'] = (z.core_yoy-z.comparison).round(4)
    # Only named polls and the pre-published consensus supply consensus errors.
    z['surprise_pp'] = z.gap_pp.where(z.kind.isin(['Poll','Consensus']))
    earlier = z.surprise_pp.shift()
    z['prior_n'] = earlier.expanding().count().astype(int)
    z['prior_sd_pp'] = earlier.expanding(min_periods=2).std()
    z['z'] = z.surprise_pp / z.prior_sd_pp.replace(0, np.nan)
    assert list(z.surprise_pp.dropna()) == [-.1, 0., -.3]
    assert z['z'].notna().sum() == 1 and pd.isna(z.at[END,'z'])
    assert (z.kind.eq('Press estimate') & z.gap_pp.gt(0)).sum()==4
    return z, prev


def history(p):
    if p == 'USDSGD':
        return ROOT / 'daily.parquet'
    name = f'OANDA_{p}_{p}_D_2020-01-01_to_2029-12-31.parquet'
    return WORK/'t06'/name if (WORK/'t06'/name).exists() else ROOT/name


def closes(p):
    raw = pd.read_parquet(history(p), columns=['time','close','volume'])
    stamps = pd.to_datetime(raw.time, unit='s', utc=True).dt.tz_convert(NY)
    assert (stamps.dt.hour.eq(17) & stamps.dt.minute.eq(0)).all() and raw.volume.gt(0).all()
    raw.index = stamps.dt.tz_localize(None).dt.normalize()+pd.Timedelta(days=1)
    cal = calendar(True)
    hist = raw.close.reindex(cal[(cal>='2020-01-01') & (cal<'2026-12-01')])
    tail = yahoo(p+'.json',p,NY).close
    tail = tail[(tail.index.hour==16) & (tail.index.minute==0)]
    tail.index = tail.index.normalize()
    tail = tail.reindex(pd.bdate_range('2026-12-01',END))
    mins = yahoo(p+'_last.json',p,NY).close
    tail.at[END] = mins.at[END+pd.Timedelta(hours=16, minutes=59)]
    x = pd.concat([hist,tail])
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
    return x


def ticks(p, day):
    """Stamps are opening minutes. Use only completed bars at each boundary."""
    if day == END:
        obj, = read('y_'+p+'.json')['chart']['result']
        assert obj['meta']['symbol'] in {p+'=X', p[3:]+'=X'}
        bars = pd.Series(obj['indicators']['quote'][0]['close'], index=obj['timestamp']).dropna()
    else:
        d = pd.read_parquet(ROOT / f'{p}_{day:%Y-%m}.parquet',columns=['time','close','volume'])
        bars = d[d.volume.gt(0)].set_index('time').close
    bars.index = pd.to_datetime(bars.index, unit='s', utc=True).tz_convert(SG).tz_localize(None)
    assert bars.index.is_unique and bars.index.is_monotonic_increasing
    marks = []
    for hour in [13,14]:
        time = day+pd.Timedelta(hours=hour,minutes=-1)
        selected = bars.loc[:time].tail(1)
        lag = (time-selected.index[0])/pd.Timedelta(minutes=1)
        assert 0 <= lag <= 4 and selected.iloc[0] > 0, (p, day, lag)
        assert p in ['USDCHF','USDTHB'] or lag==0
        marks.extend([selected.iloc[0],int(lag)])
    return marks


def tape(z, old):
    matrix = pd.read_excel(ROOT / 'weightsb.xlsx', sheet_name=SHEET, header=5, index_col=1)
    raw = matrix.loc['SG',['US','CN','XM','JP','CH','TH']].astype(float)
    weights = raw / raw.sum()
    assert 49.9 < raw.sum() < 50
    def combine(x):
        # A rise means that one SGD buys more foreign currency.
        cross = (x.USDCNH**weights.CN * x.USDJPY**weights.JP * x.USDCHF**weights.CH
                 * x.USDTHB**weights.TH / x.EURUSD**weights.XM) / x.USDSGD
        return pd.DataFrame({'USDSGD':x.USDSGD, 'SGD basket':cross})
    daily = pd.DataFrame({p:closes(p) for p in FX})
    assert daily.notna().all().all()
    prices = combine(daily)
    quotes = []
    for p in FX:
        rows = pd.DataFrame([ticks(p,d) for d in z.index], index=z.index,
                            columns=['initial','initial_lag_min','hour','hour_lag_min'])
        rows['pair'] = p
        for n in range(3):
            rows[f'D{n}'] = daily[p].shift(-n).reindex(z.index)
        quotes.append(rows)
    marks = pd.concat(quotes)
    marks.to_csv(CODE/'t09_marks.csv', float_format='%.12g')
    start, one = [combine(marks.pivot(columns='pair',values=field)) for field in ['initial','hour']]
    rel = {}
    for asset in prices:
        v = pd.DataFrame({'H1':one[asset]})
        for n in range(3):
            v[f'D{n}'] = prices[asset].shift(-n).reindex(z.index)
        rel[asset] = (v.div(start[asset],axis=0)-1)*10000
    check = rel['USDSGD'].loc[old.index]
    np.testing.assert_allclose(check.H1, old.m60_bp, atol=1e-6)
    diff = (check.D0-old.release_to_D0_pct*100).abs()
    assert diff.max() < 1e-5, diff.nlargest()
    return prices, rel, weights, raw.sum()
