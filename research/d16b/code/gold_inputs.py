"""Inputs for the frozen ISM confirmation. No market analysis on import."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from subprocess import check_output
from urllib.request import Request, urlopen
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache/gold'
CACHE.mkdir(parents=True, exist_ok=True)
D16 = '173b257d30600dd44e8abeda7598ecd012220f6b'
NY = 'America/New_York'
RAW = 'https://raw.githubusercontent.com/'
END = '2026-12-29'  # last completed US close at assignment


def scan(name):
    ref = f'{D16}:research/d16/details/t02_{name}.csv'
    return pd.read_csv(BytesIO(check_output(['git', 'show', ref], cwd=ROOT)))


def fetch():
    sources = scan('sources').set_index('file')
    requests = []
    for source, cache in [('ff.csv','forex_factory_history.csv'), ('gold.parquet','xauusd_m1_full.parquet'),
                          ('GC1d.json','GC%3DF.json'), ('GC5m.json','GC5m.json')]:
        r = sources.loc[source]
        requests.append((cache, r.url, r.sha256 if source in ('ff.csv','gold.parquet') else None))
    requests.extend([
        ('events.csv', RAW+'mayank201181/Claudemacrotrades/c3ae427be5ee379b78ad69f7af66540829126ee5/research/c58/tables/events.csv',
         '41ab55ce1787cb2323818d07fef06d274554dec3bfe969edaca94c63e413e027'),
        ('silver.zip', RAW+'EPSOFT/Database-Currency-Pair/d34d6497b2fcf9e2f1b6ea13fd2ed22f4ad708ea/XAGUSD/XAGUSD%20%282007-2023%29%20Timeframe%20%285M-H-D-W-M%29.zip',
         '8ddc62832e2fa3c7b7fb22a2409e8d966e7197fcc9fec033e744751ec1852aaa'),
        ('silver5.csv', RAW+'getdata-finance/xagusd-5m-ohlcv-metals-historical-data/16f976f2c2d0f47d87b8eebbbf3389cb6ead3206/XAGUSD_5m.csv',
         '7df4fa306e4f26a52fc51240ee1799e392523aa1059ba36056124dd7a5a9be7b'),
        ('SLV.json', 'https://query1.finance.yahoo.com/v8/finance/chart/SLV?interval=1d&period1=1136073600&period2=1798588800', None),
    ])
    for name, symbol, pin in [
        ('silverduk.csv','xagusd_5m','76fde8b1ad0c801f777189f2402577fea2a1fe776e591ac92bcab5446254650d'),
        ('goldduk.csv','xauusd_1m','312f8f21e922a29f3df6c9d2b0d6c9b89aba58324397d85460465735d16b33b8')]:
        requests.append((name, RAW+'ravi-kumar0025/SilverAI/8e55eeb54e501515f7341a53fd17ffee5b366610/data/raw/dukascopy/'+symbol+'.csv', pin))
    requests.append(('xag2023.csv.gz', RAW+'super3461/Trading-data/a97fb0414afadab47f4c8d82ea81e990f96aa133/m1/SILVER_XAG/SILVER_XAG_1m_2023.csv.gz',
                     '3591a550b7ea221f89fd09c71dbcdde18a250df057893b9501883c413aa66e59'))
    # Existing UTC M1 backup, also for holes in EPSOFT's 2019–22 file set.
    # Retain these as supplementary observations only.
    for year, digest in [
        (2019,'79ebc535a2a2078f6092b8849531c6e4adab602972c04382b1f71e1380be531c'),
        (2020,'6ed20baa7b6e4a7f913d810c8af2258a1a8ecc416e1171287ab5178360f9b390'),
        (2021,'9fa84be6fe478c2f0b3fb967d316b20b23891acc95571c72b704a59b1281e01f'),
        (2022,'b84cc7efeead5c9cbc53c5040abf679f6a5a5d72d8134478b6041629d03b7ab3')]:
        requests.append((f'xag{year}.csv.gz', RAW+'super3461/Trading-data/a97fb0414afadab47f4c8d82ea81e990f96aa133/'
                         f'm1/SILVER_XAG/SILVER_XAG_1m_{year}.csv.gz', digest))
    for ticker in ['GCZ26.CMX', 'GCG27.CMX', 'SIH27.CMX']:
        requests.append((ticker+'.5m.json', f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=5m&period1=1793577600&period2=1798588800', None))
    requests.append(('GCG27.CMX.1m.json', 'https://query1.finance.yahoo.com/v8/finance/chart/GCG27.CMX?interval=1m&period1=1796083200&period2=1796169600', None))
    for y in range(2016,2027):
        requests.append((f'real{y}.csv', 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
                         f'daily-treasury-rates.csv/{y}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={y}&page&_format=csv', None))
    audit = []
    for name, url, pin in requests:
        p = CACHE / name
        if not p.exists():
            with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0'}), timeout=100) as f:
                p.write_bytes(f.read())
        digest = sha256(p.read_bytes()).hexdigest()
        if pin:
            assert digest == pin, name
        audit.append(dict(file=name,url=url,sha256=digest))
    pd.DataFrame(audit).to_csv(ROOT/'gold_sources.csv', index=False)


def yahoo(name):
    doc, = json.loads((CACHE/name).read_bytes())['chart']['result']
    stamp = pd.to_datetime(doc['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    x = pd.DataFrame(doc['indicators']['quote'][0], index=stamp)
    x = x[(stamp.weekday < 5) & (stamp.normalize() <= pd.Timestamp(END))]
    if doc['meta']['dataGranularity'] == '1d':
        x = x[x.index.hour < 17]
        x.index = x.index.normalize()
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x


def spot():
    # t02_marks.gold clock and validity checks, retaining intrabar highs/lows.
    x = pd.read_parquet(CACHE/'xauusd_m1_full.parquet',columns=['high','low','close','tick_volume'])
    x = x[x.tick_volume.gt(0) & x.close.between(x.low,x.high) & x.low.gt(0)].copy()
    t = x.index.tz_convert(NY).tz_localize(None)
    late = (t < '2017-05-06') | (t.normalize() == pd.Timestamp('2018-02-02'))
    x.index = t - pd.to_timedelta(late.astype(int),unit='h') + pd.Timedelta('1min')
    x = x.between_time('10:00','10:30')
    assert x.index.is_unique
    return x


def silver():
    from zipfile import ZipFile
    out = []
    with ZipFile(CACHE/'silver.zip') as z:
        for name in sorted(z.namelist()):
            if not name.startswith('5M/XAG') or not any(str(y) in name for y in range(2017,2024)):
                continue
            x = pd.read_csv(z.open(name))
            t = pd.to_datetime(x['Local time'], format='%d.%m.%Y %H:%M:%S.%f GMT%z', utc=True)
            x.index = pd.DatetimeIndex(t).tz_convert(NY).tz_localize(None) + pd.Timedelta('5min')
            out.append(x.rename(columns=str.lower))
    x = pd.read_csv(CACHE/'silver5.csv')
    x.index = pd.DatetimeIndex(pd.to_datetime(x.datetime,utc=True)).tz_convert(NY).tz_localize(None) + pd.Timedelta('5min')
    y = pd.concat(out+[x]).sort_index().between_time('10:00','10:30')
    assert y.index.is_unique
    return y.close.where(y.close.between(y.low,y.high) & y.low.gt(0) & y.volume.gt(0))


def daily_context():
    daily = [pd.read_csv(CACHE/f'real{y}.csv') for y in range(2016,2027)]
    r = pd.concat(daily)
    r.index = pd.to_datetime(r.Date,format='%m/%d/%Y')
    s = r['5 YR'].sort_index().loc[:END]
    assert s.index.is_unique
    slv = yahoo('SLV.json').close
    return pd.DataFrame({'real5_prev': s.index.to_series().shift(), 'real5_bp': 100*s.diff(),
                         'slv_prev': slv.index.to_series().shift(), 'slv_bp': 1e4*slv.pct_change(fill_method=None)})


def reports():
    ff = pd.read_csv(CACHE/'forex_factory_history.csv',header=None,
                     names=['utc','ccy','impact','series','actual','poll','previous'])
    t = pd.to_datetime(ff.utc, utc=True).dt.tz_convert(NY)
    simultaneous = ff[(ff.ccy=='USD') & t.dt.strftime('%H:%M:%S').eq('10:00:00')
                      & ~ff.series.isin(['ISM Manufacturing PMI','ISM Manufacturing Prices'])]
    # Restrict to data releases, excluding named speeches, auctions and meetings.
    exclude = simultaneous.series.str.contains('Speaks|Speech|Testifies|Meeting|Auction|Holiday',case=False,na=False)
    return simultaneous[~exclude].groupby(t.dt.strftime('%F')).series.agg(' / '.join)


def services():
    x = pd.read_csv(CACHE/'events.csv')
    t = pd.to_datetime(x.time_utc,utc=True).dt.tz_convert(NY)
    x = x[x.market_ok & x.release.isin(['S','S_prices']) & t.dt.strftime('%H:%M').eq('10:00')]
    h = x[x.release.eq('S')].set_index('day')
    p = x[x.release.eq('S_prices')].set_index('day')
    fields = ['time_utc','actual','consensus','surprise','source']
    z = h[fields].join(p[fields],rsuffix='_prices',how='left',validate='one_to_one')
    assert z.time_utc[z.time_utc_prices.notna()].eq(z.time_utc_prices.dropna()).all()
    z.index = pd.to_datetime(z.index)
    return z.loc['2017-04-28':END]


def dukascopy(name, step):
    # UTC bid candles left-labelled by the source, no volume field.
    x = pd.read_csv(CACHE/name)
    x.index = pd.DatetimeIndex(pd.to_datetime(x.timestamp,utc=True)).tz_convert(NY).tz_localize(None) + pd.Timedelta(minutes=step)
    x = x[x.close.between(x.low,x.high) & x.low.gt(0)].between_time('10:00','10:30')
    assert x.index.is_unique
    return x


def silver_minutes(year):
    x = pd.read_csv(CACHE/f'xag{year}.csv.gz')
    x.index = pd.DatetimeIndex(pd.to_datetime(x.t,unit='s',utc=True)).tz_convert(NY).tz_localize(None) + pd.Timedelta('1min')
    x = x[x.c.between(x.l,x.h) & x.l.gt(0)].between_time('10:00','10:30')
    assert x.index.is_unique
    return x.c
