"""C20 descriptive event study. See frozen.md and market_notes.md.

Use the first print once per benchmark, including silent model dates. Dated
market horizons are independent. No post-print move enters the lean engine.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from markets_data import build, csv_out
from markets_sources import (D, H, ROOT, EVENTS, LAST, NY, TABLES, chart_jobs, fetch, hour_jobs,
                            manifest, sources)

ZONES = {'jp': 'Asia/Tokyo', 'cn': 'Asia/Shanghai', 'in': 'Asia/Kolkata',
         'kr': 'Asia/Seoul', 'us': NY}
ASSETS = {'jp': ('JPY', 'JGB'), 'cn': ('AUD', 'CNH', 'HSCEI', 'Copper CFD', 'Copper'),
          'us': ('TY', 'DX', 'US10Y', 'DXY'), 'kr': ('KRW', 'KOSPI'), 'in': ('INR', 'Nifty')}
UNITS = {'TY': 'ticks', 'JGB': 'ticks', 'US10Y': 'bp'}
FX = ('JPY', 'CNH', 'AUD', 'KRW', 'INR')
# Classification clocks for daily date labels. These are not tick timestamps.
CLOSE = {'JGB': ('Asia/Tokyo', '15:15'), 'KOSPI': ('Asia/Seoul', '15:30'),
         'HSCEI': ('Asia/Hong_Kong', '16:00'), 'Nifty': ('Asia/Kolkata', '15:30'),
         'US10Y': (NY, '15:00'), 'DXY': (NY, '15:00'), 'Copper': (NY, '13:00')}
KEYS = ['release', 'time_utc', 'benchmark']
MARKET = ['release', 'benchmark', 'asset', 'horizon', 'unit', 'polarity']


def sign_for(release, asset):
    invert = asset in ('TY', 'JGB') or (release == 'kr_cpi' and asset == 'KOSPI')
    return (-1 if invert else 1) * (-1 if release == 'us_claims' else 1)


def move(asset, a, b):
    if asset in ('TY', 'JGB', 'US10Y'):
        return round((b - a) * (64 if asset == 'TY' else 100), 7)
    ratio = a / b if asset in ('JPY', 'CNH', 'KRW', 'INR') else b / a
    return round((ratio - 1) * 100, 10)


def side(surprise, sd):
    if not (np.isfinite(surprise) and np.isfinite(sd) and sd > 0):
        return 'unclassified'
    return 'above' if surprise > .5 * sd else 'below' if surprise < -.5 * sd else 'near'


def local_day(t, zone):
    return t.tz_convert(zone).tz_localize(None).normalize()


@lru_cache(maxsize=150000)
def clock(day, zone, hm):
    h, m = map(int, hm.split(':'))
    return (day + pd.Timedelta(hours=h, minutes=m)).tz_localize(zone).tz_convert('UTC')


@dataclass
class Path:
    start: pd.Timestamp
    stop: pd.Timestamp
    value: float
    pre: float
    src: str
    pre_src: str


def exact(src, t, asset):
    """60 minutes, from the immediately preceding close, no missing bars."""
    x = src.price
    if not len(x) or t < x.index[0] or t > x.index[-1] or t.minute % src.minutes:
        return None
    try:
        k = x.index.get_loc(t)
    except KeyError:
        return None
    j = k + 60 // src.minutes
    if j >= len(x) or x.index[j] != t + H or not np.isfinite(x.values[k:j + 1]).all():
        return None
    # All clocks in a tape are aligned, unique and monotone, so the endpoint
    # plus the bar count proves continuity. Do not interpolate missing bars.
    return move(asset, x.values[k], x.values[j])


def hour(src, t, asset, extra=None):
    after = exact(src, t, asset)
    if after is None:
        return None
    before, prev_name = exact(src, t - H, asset), src.name
    if before is None and asset == 'TY' and extra is not None:
        before, prev_name = exact(extra, t - H, asset), extra.name
    return Path(t, t + H, after, before if before is not None else np.nan, src.name,
                prev_name if before is not None else '')


def close_info(asset, horizon):
    if asset not in FX:
        return CLOSE[asset]
    if horizon == '15:30 IST':
        return 'Asia/Kolkata', '15:30'
    return NY, '12:00' if horizon == 'noon NY' else '17:00'


def daily(src, t, asset, horizon, local_zone):
    """Session on D0 or D+1 by local release clock. Exclude skipped FX marks."""
    market, hm = close_info(asset, horizon)
    label = local_day(t, market)
    if clock(label, market, hm) <= t:
        label += D
    x = src.price
    k = x.index.searchsorted(label)
    if k < 1 or k >= len(x):
        return None
    d0, d1 = x.index[k - 1], x.index[k]
    a, b = clock(d0, market, hm), clock(d1, market, hm)
    if not (a < t < b) or (local_day(b, local_zone) - local_day(t, local_zone)).days not in (0, 1):
        return None

    def change(j):
        if j < 1 or not np.isfinite(x.values[j - 1:j + 1]).all():
            return np.nan
        d, e = x.index[j - 1], x.index[j]
        if (e - d).days > 7:
            return np.nan
        if asset in FX and horizon in ('close', '15:30 IST'):
            between = pd.bdate_range(d + D, e - D)
            if any(day.strftime('%m-%d') not in ('01-01', '12-25') for day in between):
                return np.nan
        if src.contract is not None and src.contract.iloc[j] != src.contract.iloc[j - 1]:
            return np.nan
        return move(asset, x.values[j - 1], x.values[j])

    observed, previous = change(k), change(k - 1)
    if not np.isfinite(observed):
        return None
    return Path(a, b, observed, previous, src.name, src.name if np.isfinite(previous) else '')


def paths_for(t, asset, horizon, feeds, zone, exclude, stamps, extra):
    """Nearest earlier non-overlapping same-clock control from the SAME feed."""
    for src in feeds:
        def get(stamp):
            if horizon == '60m':
                return hour(src, stamp, asset, extra)
            return daily(src, stamp, asset, horizon, zone)
        observed = get(t)
        if observed is None:
            continue
        for back in range(1, 8):
            day = t.tz_convert(zone).tz_localize(None) - back * D
            if day.normalize() in exclude:
                continue
            candidate = day.tz_localize(zone).tz_convert('UTC')
            ctrl = get(candidate)
            if ctrl is None or ctrl.stop > observed.start:
                continue
            if horizon != '60m':
                # A Tokyo morning report follows the NY close on the same
                # Tokyo date. The already-completed NY interval is clean.
                i = stamps.searchsorted(ctrl.start)
                if i < len(stamps) and stamps[i] < ctrl.stop:
                    continue
            return observed, ctrl
        return observed, None
    return None, None


def load_events(file=EVENTS):
    x = pd.read_csv(file, keep_default_na=False, na_values=[''])
    assert x.time_utc.astype(str).str.contains(r'(?:Z|[+-]\d\d:?\d\d)$', regex=True).all()
    x['time_utc'] = pd.to_datetime(x.time_utc, utc=True, format='mixed')
    x = x.loc[x.time_utc < LAST].copy()
    assert x.lean.isin([-1, 0, 1]).all() and x.benchmark.isin(['seasonal', 'consensus']).all()
    assert not x.duplicated(KEYS + ['model']).any()
    assert x.groupby(KEYS)[['surprise', 'sd']].nunique(dropna=False).le(1).all().all()
    return x.sort_values(KEYS + ['model']).reset_index(drop=True)


def disputed_clocks():
    """Quarantine conflicting first-hour clocks, keeping uncontested dates."""
    bad = pd.read_csv(TABLES / 'exceptions.csv')
    bad['time_utc'] = pd.to_datetime(bad.time_utc, format='mixed', utc=True, errors='coerce')
    alt = bad.decision.str.extract(r'\balt (\d{4}-\d{2}-\d{2}T[^, ]+)', expand=False)
    bad['alt_utc'] = pd.to_datetime(alt, format='mixed', utc=True, errors='coerce')
    bad = bad.loc[(bad.time_utc - bad.alt_utc).abs() > pd.Timedelta(minutes=15)]
    csv_out(bad[['series', 'time_utc', 'alt_utc', 'source']], 'disputed')
    return set(zip(bad.series, bad.time_utc))


def ledger(x, tapes, extra):
    disputed = disputed_clocks()
    unique = x[KEYS + ['surprise', 'sd']].drop_duplicates(KEYS)
    unique['country'] = unique.release.str[:2]
    unique['side'] = [side(r.surprise, r.sd) for r in unique.itertuples()]
    unique['local'] = [local_day(r.time_utc, ZONES[r.country]) for r in unique.itertuples()]
    # A calendar report with no usable forecast still disqualifies its date
    # as an ordinary control. Do not count such a report as a surprise.
    dates = pd.read_csv(ROOT / '.cache/events.csv', usecols=['release', 'time_utc', 'actual'])
    dates['time_utc'] = pd.to_datetime(dates.time_utc, utc=True, format='mixed')
    dates = dates[dates.actual.notna() & dates.time_utc.lt(LAST)].copy()
    dates['country'] = dates.release.str[:2]
    dates['local'] = [local_day(r.time_utc, ZONES[r.country]) for r in dates.itertuples()]
    rows = []
    for country, data in unique.groupby('country'):
        zone = ZONES[country]
        all_dates = dates.loc[dates.country == country]
        exclude = set(all_dates.local)
        stamps = pd.DatetimeIndex(all_dates.time_utc).unique().sort_values()
        releases = list(all_dates.drop_duplicates(['release', 'time_utc']).itertuples())
        calendar = {day: list(g.itertuples()) for day, g in all_dates.groupby('local')}
        # Discuss co-prints without attributing the same response twice.
        day_groups = {day: list(g.itertuples()) for day, g in data.groupby('local')}
        for r in data.itertuples():
            holiday = r.local.strftime('%m-%d') >= '12-24' or r.local.strftime('%m-%d') <= '01-02'
            for (asset, horizon), feeds in tapes.items():
                if asset not in ASSETS[country]:
                    continue
                if horizon == '60m' and (r.release, r.time_utc) in disputed:
                    continue
                obs, ctrl = paths_for(r.time_utc, asset, horizon, feeds, zone, exclude, stamps, extra)
                if obs is None:
                    continue
                if horizon == '60m':
                    other = [p for p in calendar[r.local] if p.release != r.release
                             and abs(p.time_utc - r.time_utc) < H]
                else:
                    other = [p for p in releases if p.release != r.release and obs.start < p.time_utc < obs.stop]
                labels = sorted({p.release for p in other})
                companion = 'isolated' if not labels else 'co-release'
                if country in ('jp', 'cn') and labels and r.side in ('above', 'below'):
                    pair = [p.side for p in day_groups[r.local] if p.release in labels
                            and p.benchmark == r.benchmark and p.side in ('above', 'below')]
                    if len(pair) == 1:
                        companion = 'agree' if pair[0] == r.side else 'disagree'
                intraday = horizon == '60m'
                def mark(stamp):
                    return stamp.isoformat() if intraday else str(stamp.tz_convert(
                        close_info(asset, horizon)[0]).date())
                # Supplemental timing audit for the Chicago 09:45 clock.
                extra_clock = {}
                if r.release == 'us_chicago' and intraday and asset in ('TY', 'DX'):
                    src = feeds[0]
                    for label, window in [('event', obs), ('control', ctrl)]:
                        if window and np.isfinite(window.pre) and window.pre_src == src.name:
                            p = src.price
                            end = window.start
                            split = end - pd.Timedelta(minutes=5)
                            extra_clock[label + '_55'] = move(asset, p[end - H], p[split])
                            extra_clock[label + '_5'] = move(asset, p[split], p[end])
                rows.append(dict(release=r.release, time_utc=r.time_utc, benchmark=r.benchmark,
                    asset=asset, horizon=horizon, unit=UNITS.get(asset, '%'),
                    polarity=sign_for(r.release, asset), local_date=str(r.local.date()), holiday=holiday,
                    group=r.side, other_releases=','.join(labels), co_state=companion, tape=obs.src,
                    start=mark(obs.start), end=mark(obs.stop), change=obs.value, pre=obs.pre, pre_tape=obs.pre_src,
                    ordinary_start=mark(ctrl.start) if ctrl else '', ordinary_end=mark(ctrl.stop) if ctrl else '',
                    ordinary=ctrl.value if ctrl else np.nan, **extra_clock))
    df = pd.DataFrame(rows).sort_values(KEYS + ['asset', 'horizon']).reset_index(drop=True)
    assert not df.duplicated(KEYS + ['asset', 'horizon']).any()
    assert df.change.notna().all()
    # Preserve the original survey and seasonal panels. Also record windows
    # without a forecast for the calendar-only holiday comparison.
    unquoted = df.benchmark.eq('no_forecast')
    csv_out(df.loc[unquoted], 'without_survey')
    csv_out(df.loc[~unquoted], 'events')
    return df.loc[~unquoted]


def stats(v, prefix):
    y = v.dropna()
    return {prefix + '_n': len(y), prefix + '_med': y.median() if len(y) else np.nan,
            prefix + '_abs': y.abs().median() if len(y) else np.nan}


def summary(df):
    rows, isolation = [], []
    for key, g in df.groupby(MARKET, sort=True):
        ids = dict(zip(MARKET, key))
        row = dict(ids, first=g.local_date.min(), last=g.local_date.max())
        # One control per event. Never count repeated benchmark/model copies.
        for name in ('above', 'below', 'near', 'unclassified'):
            row.update(stats(g.loc[g.group == name, 'change'], name))
        row.update(stats(g.change, 'all'))
        row.update(stats(g.ordinary, 'ordinary'))
        row.update(stats(g.loc[g.ordinary.notna(), 'change'], 'matched'))
        row['above_less_below'] = row['above_med'] - row['below_med']
        for name, h in (('holiday', g.holiday), ('other', ~g.holiday)):
            row.update(stats(g.loc[h, 'change'], name))
            row.update(stats(g.loc[h, 'ordinary'], name + '_ordinary'))
        rows.append(row)
        for state, z in g.groupby('co_state'):
            item = dict(ids, co_state=state, **stats(z.change, 'all'))
            for group in ('above', 'below', 'near'):
                item.update(stats(z.loc[z.group == group, 'change'], group))
            isolation.append(item)
    csv_out(pd.DataFrame(rows), 'summary')
    csv_out(pd.DataFrame(isolation), 'isolation')


def conditioned(df, x):
    y = df.merge(x[KEYS + ['model', 'lean', 'surprise']], on=KEYS, how='left')
    assert y.model.notna().all()
    y['sign'] = y.lean * y.polarity
    y['oriented'] = y.change * y.sign
    y['drift'] = y.pre * y.sign
    y['result'] = np.sign(y.surprise) * y.lean
    rows = []
    labels = MARKET + ['model']
    for key, all_rows in y.groupby(labels, sort=True):
        g = all_rows.loc[all_rows.lean.ne(0) & all_rows.surprise.notna()]
        row = dict(zip(labels, key))
        for name, select in (('right', g.result > 0), ('wrong', g.result < 0), ('tie', g.result == 0),
                             ('priced', g.drift > 0), ('unpriced', g.drift <= 0)):
            row.update(stats(g.loc[select, 'oriented'], name))
        row.update(stats(g.oriented, 'calls'))
        row.update(stats(g.drift, 'pre'))
        row.update(stats(g.ordinary * g.sign, 'ordinary'))
        row['pre_aligned'] = row['priced_n'] / row['pre_n'] if row['pre_n'] else np.nan
        row['pre_flat_n'] = int(g.drift.eq(0).sum())
        assert row['calls_n'] == row['right_n'] + row['wrong_n'] + row['tie_n']
        assert row['pre_n'] == row['priced_n'] + row['unpriced_n']
        rows.append(row)
    csv_out(pd.DataFrame(rows), 'leans')


def unquoted_dates():
    dates = pd.read_csv(ROOT / '.cache/events.csv')
    dates['time_utc'] = pd.to_datetime(dates.time_utc, utc=True, format='mixed')
    take = dates.actual.notna() & dates.time_utc.lt(LAST) & dates.consensus.isna()
    return dates.loc[take, ['release','time_utc']].assign(benchmark='no_forecast',
                                                          surprise=np.nan, sd=np.nan)


def calendar_comparison(outcomes):
    # Calendar effects do not require a forecast. Use one copy per print.
    added = pd.read_csv(TABLES / 'market_without_survey.csv', parse_dates=['time_utc'])
    check = added.merge(unquoted_dates()[KEYS], how='left', on=KEYS, indicator=True)
    assert check._merge.eq('both').all() and added.group.eq('unclassified').all()
    all_dates = pd.concat([outcomes[outcomes.benchmark.eq('consensus')], added], ignore_index=True)
    grouping = [c for c in MARKET if c != 'benchmark']
    assert not all_dates.duplicated(grouping + ['time_utc']).any()
    rows = []
    for key, g in all_dates.groupby(grouping, sort=True):
        row = dict(zip(grouping, key))
        for label, part in [('holiday', g[g.holiday]), ('other', g[~g.holiday])]:
            row.update(stats(part.change, label))
            row.update(stats(part.ordinary, label + '_ordinary'))
            row.update(stats(part[part.ordinary.notna()].change, label + '_matched'))
            row[label + '_no_survey_n'] = int(part.benchmark.eq('no_forecast').sum())
        rows.append(row)
    csv_out(pd.DataFrame(rows), 'holiday')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-ledger', action='store_true',
                        help='replay the published event changes without rolling vendor feeds')
    args = parser.parse_args()
    x = load_events()
    if not args.from_ledger:
        dates = pd.concat([x[KEYS + ['surprise', 'sd']], unquoted_dates()], ignore_index=True)
        jobs = {**sources(), **hour_jobs(), **chart_jobs(dates)}
        fetch(jobs)
        manifest(jobs)
        tapes, extra = build(jobs)
        ledger(dates, tapes, extra)
    # Summaries always use precisely the stored changes, including rounding.
    outcomes = pd.read_csv(TABLES / 'market_events.csv', parse_dates=['time_utc'])
    joined = outcomes.merge(x.drop_duplicates(KEYS), how='left', on=KEYS, validate='many_to_one')
    assert joined.model.notna().all()
    assert joined.group.eq([side(a, b) for a, b in zip(joined.surprise, joined.sd)]).all()
    calendar_comparison(outcomes)
    summary(outcomes)
    conditioned(outcomes, x)


if __name__ == '__main__':
    main()
