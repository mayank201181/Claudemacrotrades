"""Non-energy prices and common-date breakevens. Keep yield candles separate."""
from __future__ import annotations

from datetime import date, datetime, timezone
import gzip
from hashlib import sha256
from io import BytesIO
import json

import pandas as pd

from analogs import rates
from hybrid import us_inflation
from research.c13 import prices
from .readers import OHLC, git_blob

# The C24 Nifty and CSI archives provide earlier full candles than Yahoo.
NIFTY = ('PriyamSrivastava1507/Nifty50-Trend-Predictor/f892070c5b5b614f4184557e6b243508216ae022/'
         'Nifty-50-Trend-Predictor/content/nifty.csv')
CSI = ('Ymy1ovo/ashare-fund-agent-new/86fbb9053dcb88310a940670a5a80c6f0c9af9cd/'
       'reports/evidence/phase3B6_2_3_1_0/hist_000300_20040101_20261127.json')
JP_DIGEST = '85710e5037db557a8e1a81455f477c0e07738e3b041c7dda6d7c8248eda15908'
EXTRA = {'DJI': '^DJI', 'KOSDAQ': '^KQ11', 'TSX': '^GSPTSE', 'AEX': '^AEX',
         'SHCOMP': '000001.SS', 'SENSEX': '^BSESN', 'SMI': '^SSMI', 'MXX': '^MXX'}
RATES = ('US2', 'US5', 'US10', 'US30', 'JP10', 'DE2', 'DE10', 'UK10', 'AU10')


def same_day(nominal, real):
    values = nominal.sub(real).dropna()
    return values.to_frame('close')


def sovereign(c, s):
    """C32.sovereign, restricted to the nine issuers/tenors. All levels in bp."""
    end = date.fromisoformat(s.END)
    panel = {}

    def get(url):
        return BytesIO(c.get(url))

    def save(code, values):
        panel[code] = s.sessions(values.dropna()).astype(float).round(8).to_frame('close')

    for cc, reader in [('US', rates._us), ('UK', rates._uk), ('AU', rates._au)]:
        for n, pct in reader(get, end).items():
            key = f'{cc}{n}'
            if key in RATES:
                save(key, pct * 100)
    real = us_inflation.treasury(c.get, True, date(2003, 1, 1), end)
    for n in (5, 10):
        panel['BE' + str(n)] = same_day(panel[f'US{n}'].close, s.sessions(pd.Series(real[n])))

    name = 'jp/mof_jgb_yields.csv'
    blob = git_blob(s.INPUTS, name, JP_DIGEST)
    url = f'https://github.com/mayank201181/Claudemacrotrades/blob/{s.INPUTS}/{name}'
    c.receipts[url] = dict(url=url, fetched_utc='2026-12-26', sha256=JP_DIGEST, bytes=len(blob))
    jp = []
    for raw in (blob, c.get(rates.MOF + 'jgbcme.csv')):
        src = pd.read_csv(BytesIO(raw), skiprows=1, na_values=['-'], encoding='cp932')
        jp.append(rates._dated(src, 'Date', '%Y/%m/%d', {'10Y': 10}))
    official = rates._merge(jp)[10].loc['2010-07-01':]
    cash = s.generic(c, 'rates', 'GJGB10').loc[:'2010-06-30']
    panel['JP10'] = pd.concat([
        (v * 100).round(6).to_frame('close').assign(segment=label)
        for v, label in [(cash, 'JGB benchmark'), (official, 'MoF')]
    ], verify_integrity=True)
    dates = panel['JP10'].index
    panel['JP10'] = panel['JP10'].loc[~dates.strftime('%m-%d').isin(['01-01', '01-02', '01-03', '12-31'])]

    latest = pd.read_csv(BytesIO(c.repo(s.SOV + 'de.csv')), index_col='date', parse_dates=True)
    for n in (2, 10):
        key = f'BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{n:02}XX.R.A.A._Z._Z.A'
        raw = c.repo(s.BUND + f'zero_{n:02}y.csv')
        if key.encode() not in raw.splitlines()[0]:
            raise ValueError('Wrong Bundesbank curve')
        old, new = s.bund_csv(raw), latest[f'{n}Y'].dropna()
        c.compare(f'DE{n}', old, new, .01)
        save(f'DE{n}', pd.concat([old, new.loc[new.index > old.index.max()]]) * 100)
    panel.update(s.supplemental(c, panel))
    return panel


def quoted(c, s, code):
    """Use the original close if O/H/L fail bounds, retaining no suspect range."""
    x = c.yahoo(code)  # C32 cache and C13 symbol, timezone and interval parser
    ticker = s.TICKERS[code]
    doc = prices._chart(c.ctx, ticker, '1d')
    m = doc['meta']
    kind = 'FUTURE' if code in s.FUT else 'INDEX'
    if m['instrumentType'] != kind or m['symbol'] != ticker or m['dataGranularity'] != '1d':
        raise ValueError('Invalid daily metadata for ' + code)
    if code == 'SHCOMP':
        # Christmas is a trading day on this exchange. C32 drops that date
        # generically, so re-admit Shanghai's own validated active bars.
        original = prices.yahoo(c.ctx, ticker, volume=True)
        x = s.sessions(original.loc[original.high.gt(original.low) & original.close.gt(0), OHLC])
    if code not in s.FUT:
        return x
    # A settlement can lie outside a thin contract's actual trading range.
    ts = pd.to_datetime(doc['timestamp'], unit='s', utc=True)
    dates = ts.tz_convert(m['exchangeTimezoneName']).tz_localize(None).normalize()
    raw = pd.DataFrame(doc['indicators']['quote'][0], index=dates)
    raw = s.sessions(raw.loc[~dates.duplicated(keep='first')])
    live = raw.close.gt(0) & raw.volume.gt(0) & (raw.index.strftime('%m-%d') != '12-25')
    return x.reindex(raw.index[live]).assign(close=raw.loc[live, 'close'])


def validate_latest_roll(c, s, panel):
    """C24 recent-delivery audit. The entire switch step is still excluded."""
    for code, ticker in [('GOLD', 'GCG27.CMX'), ('SILVER', 'SIZ26.CMX'), ('COPPER', 'HGZ26.CMX')]:
        path = c.base / 'yahoo' / s.END / (ticker + '-1d.json.gz')
        if c.offline and not path.is_file():
            raise FileNotFoundError(path)
        listed = prices._chart(c.ctx, ticker, '1d')
        raw = gzip.decompress(path.read_bytes())
        end = int(pd.Timestamp(s.END, tz='UTC').timestamp()) + 86400
        url = ('https://query1.finance.yahoo.com/v8/finance/chart/' + ticker
               + f'?interval=1d&period1=946684800&period2={end}')
        c.receipts[url] = dict(url=url, sha256=sha256(raw).hexdigest(), bytes=len(raw),
                               fetched_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat())

        def bars(doc, expected):
            meta = doc['meta']
            if (meta['symbol'] != expected or meta['instrumentType'] != 'FUTURE'
                    or meta['dataGranularity'] != '1d' or meta['exchangeTimezoneName'] != 'America/New_York'):
                raise ValueError('Wrong dated futures metadata')
            t = pd.to_datetime(doc['timestamp'], unit='s', utc=True)
            days = t.tz_convert('America/New_York').tz_localize(None).normalize()
            frame = pd.DataFrame(doc['indicators']['quote'][0], index=days)
            return s.sessions(frame.loc[~days.duplicated(), OHLC + ['volume']])

        main = s.TICKERS[code]
        x = bars(prices._chart(c.ctx, main, '1d'), main).tail(65)
        y = bars(listed, ticker).reindex(x.index)
        same = (x - y).abs().lt(.0001).all(axis=1)
        first = panel[code].roll_rule.dropna().index[-1]
        if not same.any() or not x.index[same].equals(x.index[x.index >= first]):
            raise ValueError('Unconfirmed last roll for ' + code)
        c.checks.append(dict(series=code + ' vs ' + ticker, overlap=len(x), within=int(same.sum()),
                             tolerance=.0001, first=s.stamp(first), last=s.stamp(x.index[-1])))


def indices(c, r):
    s = r.sources
    s.TICKERS.update(EXTRA)
    panel = {k: quoted(c, s, k) for k in s.TICKERS if k not in {'EXV1', 'MOVE'}}
    s.metallinks(c, panel)
    validate_latest_roll(c, s, panel)

    # Replace just the early history, conditional on overlap checks.
    nifty = pd.read_csv(BytesIO(c.repo(NIFTY)), index_col='Date', na_values='-')
    if set(nifty['Index Name']) != {'NIFTY 50'}:
        raise ValueError('Wrong NSE index')
    nifty.index = pd.to_datetime(nifty.index, format='%d %b %Y')
    nifty.columns = nifty.columns.str.lower()
    nifty = s.sessions(nifty[OHLC])
    newer = panel['NIFTY']
    c.compare('NIFTY', nifty.close, newer.close, .10, minimum=2000)
    panel['NIFTY'] = pd.concat([nifty.loc[nifty.index < newer.index[0]].assign(segment='NSE'),
                                newer.assign(segment='Yahoo')])
    topix = pd.read_csv(BytesIO(c.repo(s.JPX)), index_col='Date')
    topix.columns = topix.columns.str.lower()
    panel['TOPIX'] = s.sessions(topix[OHLC])
    for key, code, tol in [('TOPIX', 'TPX', .10), ('SX5E', 'SX5E', .50)]:
        early = s.generic(c, 'equities', code)
        if key == 'TOPIX':
            early = early.loc[early.index.isin(panel['NKY'].index)]
        c.compare(key, early, panel[key].close, tol, .9)
        panel[key] = s.append_prefix(panel[key].assign(segment='OHLC'), early)
        panel[key]['segment'] = panel[key].segment.fillna('benchmark')

    doc = json.loads(c.repo(CSI))
    old = pd.DataFrame(doc['data'])
    if not doc['success'] or set(old.indexCode) != {'000300'} or set(old.indexNameEn) != {'CSI 300'}:
        raise ValueError('Wrong CSI index')
    old.index = pd.to_datetime(old.tradeDate, format='%Y%m%d')
    old = s.sessions(old[OHLC]).loc['2005-04-08':]  # launch, omit backcast
    new = s.sessions(pd.read_csv(BytesIO(c.repo(s.CN2)), index_col='date')[OHLC])
    c.compare('CSI300', old.close, new.close, .10, minimum=200)
    panel['CSI300'] = pd.concat([old.assign(segment='CSI'),
                                 new.loc[new.index > old.index[-1]].assign(segment='000300 cash')])

    # The current VIX methodology launched September 2003. Ignore prior backcasts.
    vix = panel['VIX']
    panel['VIX'] = vix.loc[vix.index.isin(panel['SPX'].index)].loc['2003-09-22':]
    c.compare('VIX', s.generic(c, 'volatility', 'VIX'), panel['VIX'].close, .02, .90)
    return panel
