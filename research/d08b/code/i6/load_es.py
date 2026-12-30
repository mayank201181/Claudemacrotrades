"""Rebuild and validate the D08 event clock, close inputs and March coverage.

Only public files in sources.csv are read. Keep downloaded inputs outside git.
Adapted from D08 590753c, t14_inputs.yahoo, markets.yahoo and t14.history.
"""
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import urlsplit

import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
D08 = '590753c4ef3c796014085b8ae2d3c936c4069d47'
END = pd.Timestamp('2026-12-21')
NY = 'America/New_York'
SYMBOLS = {'ES': 'ES=F', 'SPX': '^GSPC', 'NDX': '^NDX', 'ESH27': 'ESH27.CME'}
with (HERE / 'sources.csv').open() as source:
    MANIFEST = {row['file']: row for row in csv.DictReader(source)}


def d08(name):
    rec = MANIFEST[name]
    assert rec['use'] == 'D08'
    raw = subprocess.check_output(
        ['git', 'show', f'{D08}:research/d08/code/{name}'], cwd=HERE
    )
    assert sha256(raw).hexdigest() == rec['sha256']
    return pd.read_csv(BytesIO(raw))


def fetch(cache):
    if cache.is_relative_to(HERE.parents[3]):
        raise ValueError('Cache must be outside the checkout')
    cache.mkdir(exist_ok=True, parents=True)
    for name, rec in MANIFEST.items():
        if rec['use'] != 'input':
            continue
        dest = cache / name
        src = urlsplit(rec['url'])
        assert src.scheme == 'https' and name == Path(name).name
        assert src.hostname in {'query1.finance.yahoo.com', 'raw.githubusercontent.com'}
        if not dest.exists():
            response = requests.get(
                rec['url'], timeout=120, allow_redirects=False,
                headers={'User-Agent': 'D08b-public-research/1.0'}
            )
            if response.status_code != 200:
                raise ValueError(f"{name} unavailable ({response.status_code})")
            dest.write_bytes(response.content)
            if src.hostname == 'query1.finance.yahoo.com':
                time.sleep(2.5)
        if sha256(dest.read_bytes()).hexdigest() != rec['sha256']:
            # Yahoo payloads include a live tick. Check the used fields below.
            if src.hostname != 'query1.finance.yahoo.com':
                raise ValueError(f'Pinned archive changed: {name}')
            print(f'{name}: changed payload, verifying normalised hashes')


def yahoo(cache, name, suffix=''):
    """D08 t14_inputs.yahoo, preserving intraday timestamps before the cutoff."""
    obj, = json.loads((cache / (name + suffix + '.json')).read_text())['chart']['result']
    m = obj['meta']
    assert m['symbol'] == SYMBOLS[name] and m['dataGranularity'] == '1d'
    if suffix == '_cut_1d':
        return float(m['chartPreviousClose'])
    stamp = pd.to_datetime(obj['timestamp'], utc=True, unit='s').tz_convert(m['exchangeTimezoneName'])
    bars = pd.DataFrame(obj['indicators']['quote'][0], index=stamp.tz_localize(None))
    # Daily US stocks have 09:30 bars. The futures tail may contain a later tick.
    if name == 'ES':
        bars = bars.loc[bars.index < END].copy()
        bars.loc[END, 'close'] = yahoo(cache, name, '_cut_1d')
    elif name == 'ESH27':
        bars = bars.loc[bars.index <= END].copy()
        assert bars.at[END, 'close'] == yahoo(cache, name, '_cut_1d')
    bars = bars.dropna(subset=['close'])
    bars.index = bars.index.normalize()
    assert bars.index.is_unique and bars.index.is_monotonic_increasing
    return bars[['open', 'high', 'low', 'close', 'volume']].loc[:END]


def inputs(cache):
    pins = d08('market_coverage.csv').set_index('asset')
    series = {name: yahoo(cache, name) for name in SYMBOLS}
    for name, x in series.items():
        if name != 'ESH27':
            raw = x.close.rename_axis('date').rename('value').to_csv(float_format='%.12g')
            assert sha256(raw.encode()).hexdigest() == pins.at[name, 'sha256'], name
        if name in ('SPX', 'NDX'):
            old = yahoo(cache, name, 'early')
            pair = pd.concat([old.close, x.close], axis=1).dropna()
            assert len(pair) > 490 and pair.iloc[:, 0].equals(pair.iloc[:, 1])
            series[name] = pd.concat([old.loc[:'1999'], x.loc['2000':]])
        assert len(series[name]) and series[name].index[-1] == END
    return series


def price_hashes(series):
    # Pin every field used rather than mutable JSON metadata.
    rows = []
    for name, x in sorted(series.items()):
        fields = {'ES': ['close', 'high', 'low'], 'ESH27': ['close', 'volume']}.get(
            name, ['close', 'open', 'high', 'low']
        )
        payload = x[fields].to_csv(float_format='%.12g', date_format='%Y-%m-%d')
        rows.append(dict(asset=name, start=str(x.index[0].date()), n=len(x),
                         fields=' '.join(fields), sha256=sha256(payload.encode()).hexdigest()))
    return pd.DataFrame(rows)


def state(x):
    """D08 log returns, 20-day sample SD and preceding 252 RV observations."""
    r = 100 * np.log(x / x.shift())
    v = r.rolling(20).std() * np.sqrt(252)
    med = v.shift().rolling(252).median()
    return pd.DataFrame(dict(rv20=v, prior_median=med, ratio=v / med, ret=r,
                             week_bp=10000 * (x / x.shift(5) - 1),
                             above50=x > x.rolling(50).mean()))


def current(series):
    """D08 t14.history bound, applied separately to H27 and generic ES."""
    ref = d08('t14_targets.csv').set_index('sample').loc['ES · holiday']
    calendar = xc.get_calendar('XNYS', start='2025-12-01', end='2027-01-04')
    dec = calendar.schedule.loc[END:'2026-12-31']
    assert dec.index.strftime('%d').tolist() == ['21', '22', '23', '24', '28', '29', '30', '31']
    assert dec.close.iloc[3].tz_convert(NY).hour == 13
    assert dec.close.iloc[-1].tz_convert(NY).hour == 16
    rows = []
    for name in ('ESH27', 'ES'):
        x = series[name]
        z = state(x.close)
        h = z.ret.tail(18)
        floor = np.sqrt(252 * ((h - h.mean()) ** 2).sum() / 19)
        ceiling = np.median([*z.rv20.tail(251), np.inf])
        assert floor > ceiling
        if name == 'ES':
            assert np.allclose([x.close.iloc[-1], floor, ceiling, z.ratio.iloc[-1]],
                               [ref.level, ref.rv20_floor, ref.median_ceiling, ref.rv])
        else:
            dates = x.tail(273).index
            assert dates.equals(series['SPX'].index[-273:])
            assert x.volume.tail(273).notna().all()
        rows.append(dict(asset=name, as_of=END, close=x.close.iloc[-1],
                         rv20=z.rv20.iloc[-1], median=z.prior_median.iloc[-1],
                         week_bp=z.week_bp.iloc[-1], ma50=x.close.tail(50).mean(),
                         rv_floor=floor, median_ceiling=ceiling,
                         zero_reported_volume_273=(x.volume.tail(273) == 0).sum()
                         if x.volume.tail(273).notna().all() else None))
    return pd.DataFrame(rows).set_index('asset'), ref


def verify_es(ledger):
    prior = d08('t14_events.csv')
    prior = prior.loc[prior['sample'].eq('ES · holiday')].set_index('dec_year')
    now = ledger.set_index('year')
    assert len(now) == len(prior) == 26
    for key, frozen in [('signal', 'pre'), ('entry', 'event'), ('expiry', 'exit')]:
        assert (now[key] == pd.to_datetime(prior[frozen])).all()
    assert np.allclose(now.ratio, prior.rv, equal_nan=True, atol=1e-8)


def march_coverage(cache, es):
    """Can the label-specific archive supply a complete fixed March RV history?"""
    strip = pd.read_csv(cache / 'pst_SP500.csv', index_col=0, parse_dates=True)
    strip = strip.loc[(strip.index.hour == 23) & (strip.index.minute == 0)
                      & (strip.index.second == 0) & (strip.index.weekday < 5)].copy()
    strip.index = strip.index.normalize()
    assert strip.index.is_unique
    rows = []
    for year in range(2000, 2026):
        delivery = (year + 1) * 10000 + 300
        prices = strip.PRICE.where(strip.PRICE_CONTRACT == delivery).combine_first(
            strip.FORWARD.where(strip.FORWARD_CONTRACT == delivery)
        )
        cutoff = pd.Timestamp(year, 12, 23)
        prices = prices.loc[:cutoff].dropna()
        expected = es.loc[:cutoff].tail(273).index
        rows.append(dict(year=year, next_march=delivery, marks_available=len(prices),
                         present_last_21=prices.reindex(expected[-21:]).count(),
                         present_last_273=prices.reindex(expected).count(), required=273))
    result = pd.DataFrame(rows)
    assert result.marks_available.max() < 273
    return result


def clock_checks(cache, events, bars):
    """Entry-time uncertainty for ES and a separate, unspliced CFD clock check."""
    q = pd.read_parquet(cache / 'es_15m.parquet')
    assert 'real_multi_instrument' in (cache / 'es15min_readme.md').read_text()
    q.index = q.index.tz_convert(NY).tz_localize(None)
    assert q.index.is_unique
    sun = q[q.index.weekday == 6]
    sunday_starts = sun.groupby(sun.index.normalize()).head(1).index
    assert (sunday_starts.hour == 18).all() and (sunday_starts.minute == 0).mean() > .99
    assert 'SPX500' in (cache / 'oandadoc.md').read_text()
    out = []
    for r in events.itertuples():
        row = dict(year=r.year, entry=r.entry, expiry=r.expiry, daily_bp=r.be_bp,
                   daily_min_bp=r.range_min_bp, daily_max_bp=r.range_max_bp)
        at = r.entry + pd.Timedelta(hours=10)
        fin = r.expiry + pd.Timedelta(hours=15, minutes=45)
        if at in q.index and fin in q.index:
            a, b = q.loc[at], q.loc[fin]
            assert a.volume > 0 and b.volume > 0
            assert bars.at[r.entry, 'low'] <= a.low <= a.high <= bars.at[r.entry, 'high']
            assert bars.at[r.expiry, 'low'] <= b.close <= bars.at[r.expiry, 'high']
            lo, hi = bound_bp(a.low, a.high, b.close)
            row.update(bar_min_bp=lo, bar_max_bp=hi, bar_unclipped_min_bp=1e4 * (
                b.close / a.high - 1), bar_unclipped_max_bp=1e4 * (b.close / a.low - 1))
        key = f'oanda-SPX500_USD-{r.year}-12.csv'
        row['cfd_status'] = 'outside archive'
        if key in MANIFEST:
            z = pd.read_csv(cache / key, index_col='time', parse_dates=True)
            # OANDA archives are UTC, 10:05 / 15:59 New York in December.
            at = r.entry + pd.Timedelta(hours=15, minutes=5)
            fin = r.expiry + pd.Timedelta(hours=20, minutes=59)
            if at in z.index and fin in z.index and min(z.at[at, 'volume'], z.at[fin, 'volume']) > 0:
                row['cfd_status'] = 'both observations'
                row['cfd_bp'] = break_even_bp(z.at[at, 'open'], z.at[fin, 'close'])
            else:
                row['cfd_status'] = 'missing timed mark'
        out.append(row)
    return pd.DataFrame(out)


def break_even_bp(entry, expiry):
    """Continuously centred minimum-width proxy, fees excluded."""
    return 1e4 * np.minimum(np.abs(expiry / entry - 1), .02)


def bound_bp(lo, hi, expiry):
    """The closest entry minimises the debit. One of the endpoints maximises it."""
    lower = break_even_bp(np.clip(expiry, lo, hi), expiry)
    upper = np.maximum(break_even_bp(lo, expiry), break_even_bp(hi, expiry))
    return lower, upper
