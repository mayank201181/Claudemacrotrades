"""Standalone USDJPY cross-check using raw market files and public calendars.

Run from the repository root. Requires pandas, numpy, pyarrow and the three
referenced historical Git commits. Use --cache for the directory containing
sources/{ff.csv,USDJPY_5.json,USDJPY_60.json} and market/intraday_raw/USDJPY.zip.
No C41 code or computed returns are inputs. Outputs contain no raw prices.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from math import erfc, sqrt
from pathlib import Path
from subprocess import check_output
from zipfile import ZipFile

import numpy as np
import pandas as pd

ZONE = 'America/New_York'
START, SPLIT, JOIN, END = map(pd.Timestamp, ['2007-01-01', '2019-01-01', '2026-10-01', '2026-12-24'])
C33 = 'b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba:research/c33/events.csv'
C24 = '9565b1ed99593c02856414964d0bfcf63778697b:research/c24/schedule.csv'
TV = '7347b50e9ea982b251341c058608c93cbc1b2d0a:us_surveys/us_calendar_tradingview_20261226.csv'
CUT = {'Non-Farm Employment Change': 50, 'Core CPI m/m': .1, 'Core PCE Price Index m/m': .1,
       'Retail Sales m/m': .3, 'ISM Manufacturing PMI': 1, 'ISM Services PMI': 1,
       'Average Hourly Earnings m/m': .1}
TV_KEYS = {'Core Inflation Rate MoM': 'Core CPI m/m', 'Core PCE Price Index MoM': 'Core PCE Price Index m/m',
           'Retail Sales MoM': 'Retail Sales m/m'}
EXCEPTIONS = pd.to_datetime(['2008-02-05', '2012-10-29', '2014-03-05', '2014-06-02', '2015-08-03'])
CLOCKS = ('08:30', '10:00')


def git_csv(source):
    return pd.read_csv(BytesIO(check_output(['git', 'show', source])))


def calendars(raw, blocks='timestamp'):
    """Read FF UTC timestamps, apply first-print fixes, split on prior study dates."""
    ff = pd.read_csv(raw, names='time ccy impact title actual forecast previous'.split(), low_memory=False)
    ff = ff[ff.ccy == 'USD'].copy()
    ff['ny'] = pd.to_datetime(ff.time, utc=True).dt.tz_convert(ZONE).dt.tz_localize(None)
    high_times = ff.loc[ff.impact == 'High Impact Expected', 'ny']
    high = set(high_times.dt.normalize())
    if blocks == 'timestamp':
        # At the 17:00 cut or later the first strictly subsequent close moves
        # to the next active session. Keep the originating date blocked too.
        high.update((high_times + pd.Timedelta(hours=7)).dt.normalize())
    ff = ff[ff.title.isin(CUT)].copy()
    for col in ['actual', 'forecast']:
        ff[col] = pd.to_numeric(ff[col].str.rstrip('K%'))
    tv = git_csv(TV)
    tv['ny'] = pd.to_datetime(tv.date, utc=True).dt.tz_convert(ZONE).dt.tz_localize(None)
    tv = tv[(tv.ny > ff.ny.max()) & (tv.ny < END + pd.Timedelta(days=1)) & tv.title.isin(TV_KEYS)].copy()
    tv['title'] = tv.title.map(TV_KEYS)
    releases = pd.concat([ff, tv], ignore_index=True)
    releases['date'] = releases.ny.dt.normalize()
    releases['clock'] = releases.ny.dt.strftime('%H:%M')
    on = lambda d, name: (releases.date == d) & (releases.title == name)
    releases.loc[on('2014-06-02', 'ISM Manufacturing PMI'), 'actual'] = 53.2
    releases.loc[on('2020-05-08', 'Non-Farm Employment Change'), 'actual'] = -20500
    releases['gap'] = (releases.actual - releases.forecast).round(8)
    releases['rank'] = releases.title.map({t: i for i, t in enumerate(CUT)})
    fed = git_csv(C24)
    seen = git_csv(C33)
    blocked = high | set(releases.date) | set(pd.to_datetime(fed.loc[fed.event == 'fed', 'date']))
    old = set(pd.to_datetime(seen.date))
    misses = set(releases.loc[(releases['rank'] == 0) & (releases.gap <= -50), 'date'])
    assert misses == set(pd.to_datetime(seen.loc[seen.kind == 4, 'date']))
    relevant = releases[(releases.gap.abs() >= releases.title.map(CUT)) &
                        ~((releases.title == 'ISM Services PMI') & (releases.date < '2008-02-01')) &
                        ~releases.date.isin(old | misses)]
    new = relevant.sort_values(['ny', 'rank']).drop_duplicates('date').set_index('date')
    assert new.index.is_monotonic_increasing and (new.ny.dt.hour < 17).all()
    return new, sorted(misses - {pd.Timestamp('2020-04-03')}), sorted(blocked)


def hourly(raw):
    with raw.open() as f:
        q = json.load(f)['chart']['result'][0]
    ts = pd.to_datetime(q['timestamp'], unit='s', utc=True).tz_convert(ZONE).tz_localize(None)
    return pd.DataFrame(q['indicators']['quote'][0], index=ts).sort_index()


def oanda(archive, interval):
    for path in sorted(archive.namelist()):
        if path.endswith('.parquet') and f'/{interval}/' in path:
            if interval == '1' and not ('2007-01' <= path.split('_')[-3][:7] < '2026-10'):
                continue
            with archive.open(path) as data:
                yield pd.read_parquet(BytesIO(data.read()))


def daily(archive, hour):
    bars = pd.concat(oanda(archive, 'D'), ignore_index=True)
    ts = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert(ZONE)
    assert ts.dt.strftime('%H:%M').eq('17:00').all()
    bars.index = ts.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    bars = bars[(bars.index >= '2005-01-01') & (bars.index < JOIN) & (bars.volume > 0) &
                (bars.high > bars.low) & bars[['open', 'high', 'low', 'close']].gt(0).all(axis=1)]
    terminal = hour.at_time('16:00').close.dropna()
    terminal.index = terminal.index.normalize()
    complete = hour[['open', 'high', 'low', 'close']].gt(0).all(axis=1)
    complete &= (hour.low <= hour[['open', 'close']].min(axis=1)) & (hour.high >= hour[['open', 'close']].max(axis=1))
    whole = hour[complete & (hour.index.minute == 0) & (hour.index.second == 0)]
    parts = whole.groupby((whole.index + pd.Timedelta(hours=7)).normalize())
    enough = parts.size() == 24
    late = pd.DataFrame({'close': terminal, 'high': parts.high.max().where(enough),
                         'low': parts.low.min().where(enough)})
    late = late.loc[JOIN:END].dropna(subset=['close'])
    d = pd.concat([bars[['high', 'low', 'close']], late]).sort_index()
    d = d[(d.index.weekday < 5) & ~d.index.strftime('%m-%d').isin(['01-01', '12-25'])].copy()
    assert d.index.is_unique and d.index.min() < START and d.index.max() == END
    return d


def pre_release(archive, hour, five, days):
    """Take the close of the exact interval ending at announcement time."""
    pieces = []
    for frame in oanda(archive, '1'):
        # Filter to possible 08:29 and 09:59 NY minute starts, both EST and EDT.
        mask = ((frame.time // 60) % 1440).isin([749, 809, 839, 899]) & (frame.volume > 0)
        pieces.append(frame.loc[mask, ['time', 'close']])
    mins = pd.concat(pieces, ignore_index=True)
    m = pd.to_datetime(mins.time + 60, unit='s', utc=True).dt.tz_convert(ZONE).dt.tz_localize(None)
    tick = pd.Series(mins.close.to_numpy(), index=m)
    assert tick.index.is_unique
    out = {}
    for clock in CLOCKS:
        stamps = days + pd.Timedelta(clock + ':00')
        early = tick.reindex(stamps).to_numpy()
        late = five.close.reindex(stamps - pd.Timedelta(minutes=5)).to_numpy()
        aligned = hour.close.reindex(stamps - pd.Timedelta(hours=1)).to_numpy()
        out[clock] = np.where(days < JOIN, early, np.where(np.isfinite(late), late, aligned))
    return out


def measures(d):
    """Scale each day from exactly 21 preceding valid links. Lock denominator at t-1."""
    prev = d.close.shift()
    link = d.index.to_series().diff().dt.days.le(7) & (d.index != JOIN)
    bp = ((d.close - prev) * 10000 / prev.abs()).where(link)
    usable = bp.dropna().abs()
    hist = usable.rolling(21).mean().mul(1.2533).clip(lower=1)
    oldest = usable.index.to_series().shift(20)
    normal = hist.reindex(d.index, method='ffill').shift()
    age = d.index.to_series() - oldest.reindex(d.index, method='ffill').shift()
    normal = normal.where(age.dt.days <= 63)
    scale = (10000 / (prev.abs() * normal)).where(link)
    end = d.index.to_series().shift(-5)
    valid = link.rolling(5).sum().shift(-5).eq(5) & end.notna() & ((d.index < SPLIT) == (end < SPLIT))
    post = (d.close.shift(-5) - d.close).where(valid) * scale
    return normal.to_numpy(), scale.to_numpy(), post.to_numpy()


def touch_days(d, target, post):
    hits = np.full(len(d), np.nan)
    ok = np.isfinite(post) & np.isfinite(target)
    for h in range(5, 0, -1):
        lo, hi = d.low.shift(-h).to_numpy(), d.high.shift(-h).to_numpy()
        ok &= np.isfinite(lo) & np.isfinite(hi)
        hits[(lo <= target) & (target <= hi)] = h
    return np.where(ok, np.nan_to_num(hits), np.nan)


def match(i, coordinate, z, normal, days, donors):
    """Rank only by characteristics known at the first close. No outcomes here."""
    a, b = coordinate.searchsorted([coordinate[i] - 504, coordinate[i] - 20])
    ix = np.arange(a, b)
    band = lambda x: np.searchsorted([.5, 1, 2], np.abs(x), side='right')
    good = (donors[ix] & (z[ix] * z[i] > 0) & (band(z[ix]) == band(z[i])) &
            (normal[ix] >= normal[i] / 2) & (normal[ix] <= normal[i] * 2))
    ix = ix[good]
    score = (np.abs(z[ix] - z[i]) + .25 * np.abs(np.log(normal[ix] / normal[i])) +
             .15 * (days[ix].weekday != days[i].weekday()))
    return ix[np.lexsort((-ix, score))[:3]]


def collect(new, blocked, d, pre, normal, scale, post, blocks='timestamp'):
    days = d.index
    assert new.index.isin(days).all()  # all these US prints occurred on active FX sessions
    # Compare how announcements on a closed FX date affect next-open eligibility.
    calendar = [t for t in blocked if blocks in ('timestamp', 'all') or t.weekday() < 5]
    positions = days.searchsorted(calendar)
    daily_ok = np.array(days >= START)
    daily_ok[positions[positions < len(days)]] = False
    same_day = (days >= START) & ~days.isin(blocked)
    donors = {'close': daily_ok, 'touch': same_day if blocks == 'aligned' else daily_ok}
    distance = {'close': np.arange(len(days)), 'touch': np.busday_count('2000-01-03', days.to_numpy('datetime64[D]'))}
    starts = {'close': d.close.diff().to_numpy() * scale}
    starts.update({k: (d.close.to_numpy() - v) * scale for k, v in pre.items()})
    touches = {k: touch_days(d, v, post) for k, v in pre.items()}
    rows = []
    for date, release in new.iterrows():
        i = days.get_loc(date)
        for kind in ('close', 'touch'):
            key = 'close' if kind == 'close' else release.clock
            row = dict(date=date, release=release.title, test=kind, paired=False)
            rows.append(row)
            if kind == 'touch' and (date in EXCEPTIONS or key not in pre):
                row.update(reason='exceptional time')
                continue
            z = starts[key]
            outcomes = post if kind == 'close' else touches[key]
            row.update(initial_z=z[i], post_z=post[i])
            if not np.isfinite(z[i]) or z[i] == 0:
                row.update(reason='missing or zero start')
                continue
            if not np.isfinite(outcomes[i]):
                row.update(reason='incomplete outcome')
                continue
            ix = match(i, distance[kind], z, normal, days, donors[kind])
            ix = ix[np.isfinite(outcomes[ix])]
            if kind == 'close':
                row.update(success=int(z[i] * post[i] < 0), gross_z=-np.sign(z[i]) * post[i],
                           net_z=-np.sign(z[i]) * post[i] - 4 / normal[i])
                control = z[ix] * post[ix] < 0
            else:
                row.update(success=int(outcomes[i] > 0), touch_day=outcomes[i], walk=erfc(abs(z[i]) / sqrt(10)))
                control = outcomes[ix] > 0
            if len(ix):
                row.update(paired=True, controls=','.join(days[ix].strftime('%Y-%m-%d')),
                           control_rate=control.mean(), n_controls=len(ix))
            else:
                row.update(reason='no control')
    return pd.DataFrame(rows)


def summarize(results, old):
    report = {}
    for name, early in [('all', None), ('2007_2018', True), ('2019_2026', False)]:
        sample = results if early is None else results[(results.date < SPLIT) == early]
        history = old if early is None else old[(old.date < SPLIT) == early]
        fade = sample.loc[(sample.test == 'close') & sample.paired]
        hit = sample.loc[(sample.test == 'touch') & sample.paired]
        report[name] = {
            'new_dates': len(sample) // 2,
            'paired': len(fade), 'reversed': int(fade.success.sum()),
            'reversal_rate': float(fade.success.mean()), 'matched_rate': float(fade.control_rate.mean()),
            'kept': 1 - fade.gross_z.sum() / fade.initial_z.abs().sum(),
            'mean_fade_z': fade.gross_z.mean(), 'mean_fade_net_z': fade.net_z.mean(),
            'touch_paired': len(hit), 'touched': int(hit.success.sum()), 'touch_rate': float(hit.success.mean()),
            'touch_matched': hit.control_rate.mean(), 'touch_walk': hit.walk.mean(),
            'c33_weak': len(history), 'c33_declines': int((history.post_z < 0).sum()),
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--blocks', choices=['timestamp', 'all', 'weekdays', 'aligned'], default='timestamp',
                        help='timestamp blocks NY event dates and their first subsequent FX closes. '
                             'all ignores event times, rolls every blocked date forward. '
                             'weekdays omits weekend events. '
                             'aligned also requires a same-date block for intraday donors.')
    args = parser.parse_args()
    raw = args.cache / 'sources'
    archive = args.cache / 'market/intraday_raw/USDJPY.zip'
    ff, h1, m5 = raw / 'ff.csv', raw / 'USDJPY_60.json', raw / 'USDJPY_5.json'
    new, misses, blocked = calendars(ff, args.blocks)
    hour = hourly(h1)
    with ZipFile(archive) as z:
        bars = daily(z, hour)
        pre = pre_release(z, hour, hourly(m5), bars.index)
    normal, scale, post = measures(bars)
    events = collect(new, blocked, bars, pre, normal, scale, post, args.blocks)
    old = pd.DataFrame({'date': misses, 'post_z': pd.Series(post, index=bars.index).loc[misses].to_numpy()})
    assert old.post_z.notna().all()
    stats = summarize(events, old)
    stats['block_rule'] = args.blocks
    stats['raw_sha256'] = {p.name: sha256(p.read_bytes()).hexdigest() for p in (ff, archive, h1, m5)}
    args.out.mkdir(parents=True, exist_ok=True)
    events.to_csv(args.out / 'independent_dates.csv', index=False)
    old.to_csv(args.out / 'independent_weak.csv', index=False)
    payload = json.dumps(stats, indent=2, allow_nan=False)
    (args.out / 'independent_summary.json').write_text(payload + '\n')
    print(payload)


if __name__ == '__main__':
    main()
