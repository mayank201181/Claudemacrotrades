"""D12.8 | FOMC minutes. Rebuild with python code/t8.py from research/d12.

The dated calendar is committed. Refresh separately via code/t8_calendar.py.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import exchange_calendars as xc
import common
from t8_bars import spx, us10y

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / 'tables'
ASSETS = ['2y', '10y', 'DXY', 'SPX']
UNIT = {'2y': 'bp', '10y': 'bp', 'SPX': '%', 'DXY': '%'}
# Window keys are repeated in column headers and in each grouped observation.
DAY = 'prior_close_to_D0'
NEXT = 'prior_close_to_D1'
HOUR = 'pre14_to_15'
INTRA0 = 'pre14_to_D0'
INTRA1 = 'pre14_to_D1'
WINDOWS = [DAY, NEXT, HOUR, INTRA0, INTRA1]
INTRADAY = {'DXY': ('DX-Y.NYB', '1h', None), '10y': ('^TNX', '5m', '2026-10-29'),
            'SPX': ('^GSPC', '5m', '2026-10-29')}
CUT = pd.Timestamp('2026-12-24')
FUTURE = pd.Timestamp('2026-12-30')
SERIES = ['meeting', 'hiking', 'turn', 'dissent', 'action_bp', 'confirmed_NY']


def write_table(df, stem):
    df.to_csv(TAB/f't8_{stem}.csv', index=False, float_format='%.7g', date_format='%Y-%m-%d')


def calendar():
    cal = pd.read_csv(ROOT/'code/t8_calendar.csv', parse_dates=['release', 'meeting']).set_index('release')
    assert cal.index.is_unique and cal.index.is_monotonic_increasing
    assert cal.scheduled_only.sum() == 1 and cal.loc[FUTURE, 'scheduled_only']
    cal['turn'] = ((cal.index.month == 12) & (cal.index.day >= 26)) | (
        (cal.index.month == 1) & (cal.index.day <= 8))
    assert cal.loc['2019-01-01':, 'confirmed_NY'].eq('14:00').all()
    assert len(cal) == 185 and cal.loc[FUTURE, 'hiking'] and not cal.loc[FUTURE, 'dissent']
    published = cal.loc[:CUT, SERIES]
    assert published.turn.sum() == 21 and (published.turn & published.hiking).sum() == 8
    assert published.hiking.sum() == 77 and published.dissent.sum() == 76
    assert (published.index[published.turn & published.hiking].month == 1).all()
    return published


def sources():
    prices = common.us()
    # Validate sessions before lags. Keep genuine DXY prints on US cash holidays.
    nyse = xc.get_calendar('XNYS', start='2002-01-01', end=CUT).sessions
    marks = {}
    for a in ASSETS:
        px = marks[a] = prices[a].loc['2002':CUT]
        assert px.index.is_unique and px.notna().all() and px.index[-1] == CUT
        assert not (px.index.dayofweek >= 5).any()
        holes = nyse.difference(px.index)
        if a in ('2y','10y'):
            # The H.15 calendar also closes for Columbus and Veterans Day.
            assert all((d.month == 10 and 8 <= d.day <= 14 and d.weekday() == 0) or
                       (d.month == 11 and d.day in [11, 12]) for d in holes)
        else:
            assert holes.empty
    assert marks['2y'].index.equals(marks['10y'].index)
    return marks


def change(a, start, end):
    return (100 * (end - start) if UNIT[a] == 'bp' else 100 * (end / start - 1)).round(7)


def daily(a, px):
    day = px.index.to_series()
    t = pd.DataFrame({'pre_date': day.shift(1), 'next_date': day.shift(-1),
                      'pre': px.shift(1), 'close': px, 'next': px.shift(-1)})
    t.index.name = 'release'
    t[DAY] = change(a, t.pre, t.close)
    # No cross-year blend. Ordinary dates with a nonzero December and January
    # leg are not controls for the single-leg cumulative +1 sample.
    same_year_next = t.next_date.dt.year.eq(t.index.year)
    t[NEXT] = change(a, t.pre, t.next).where(same_year_next)
    # Where the event is January's first print, the December leg is zero by
    # construction. The declared anchor is the calendar's last mark on/before 31.
    crosses = t.pre_date.dt.year.lt(t.index.year)
    t['dec31_mark_date'] = t.pre_date.where(crosses)
    t['pre_to_dec31'] = change(a, t.pre, t.pre).where(crosses)
    t['dec31_to_D0'] = t[DAY].where(crosses)
    t['dec31_to_D1'] = t[NEXT].where(crosses)
    return t.loc['2004':].copy()


def intraday(a, t, audit):
    for name in ['pre14', 'at15', 'intra_close', 'intra_next', HOUR, INTRA0, INTRA1]:
        t[name] = np.nan
    t['intraday_source'] = ''
    if a not in INTRADAY:
        return
    symbol, step, begin = INTRADAY[a]
    if a == 'SPX':
        raw = spx().copy()
    elif a == 'DXY':
        raw = common.dxy_hourly().copy()
    else:
        raw = common.hourly(symbol, interval=step, start=begin).close.copy()
    raw.index = raw.index.tz_convert('America/New_York')
    if a == 'SPX':
        symbol = 'SPX archive'
    precision = {'DXY':3, '10y':3, 'SPX':2}[a]
    raw = raw.round(precision)
    # No hourly bars straddling the announcement. 13:00-13:59 for DXY,
    # 13:55-13:59 for SPX and TNX. End on the last bar closing at 15:00 NY.
    dates = t.index
    early = pd.Timedelta(minutes=60 if step=='1h' else 5)
    for hour, name in [(14, 'pre14'), (15, 'at15')]:
        stamp = dates + pd.Timedelta(hours=hour) - early
        t[name] = raw.reindex(stamp.tz_localize('America/New_York')).to_numpy()
    if step=='5m':
        starts = (dates+pd.Timedelta(hours=14)).tz_localize('America/New_York')
        pairs = (t.pre14.notna() & t.at15.notna()).values
        assert all(raw.reindex(starts[pairs]+pd.Timedelta(minutes=m)).notna().all()
                   for m in range(-5,60,5))
    t.loc[t.pre14.notna() & t.at15.notna(), 'intraday_source'] = symbol+' '+step
    # The 10y intraday yield index finishes at 15:00. Do not splice that
    # quote into Treasury's differently constructed daily CMT fixing.
    if a == '10y':
        t['intra_close'] = t.at15
        t['intra_next'] = t.at15.shift(-1)
        # Earlier TVC cash yield, same-source 17:00 NY end for each leg.
        # Require a subsequent bar to guard against a truncated 14:00 hour.
        tape = us10y()
        def mark(hour):
            stamps = (dates + pd.Timedelta(hours=hour)).tz_localize('America/New_York')
            return pd.Series(tape.reindex(stamps).values,index=dates)
        prior, at15, later, at17 = [mark(h) for h in (13,14,15,16)]
        pair = prior.notna() & at15.notna() & later.notna()
        assert not t.loc[pair, 'pre14'].notna().any()
        t.loc[pair, 'pre14'] = prior[pair]
        t.loc[pair, 'at15'] = at15[pair]
        t.loc[pair, 'intra_close'] = at17[pair]
        t.loc[pair, 'intra_next'] = at17.shift(-1)[pair]
        t.loc[pair, 'intraday_source'] = 'TradingView US10Y 1h'
        for d in common.CHECK:
            assert tape.index.max().tz_localize(None) < d
            audit.append(dict(asset=a, source='TradingView US10Y 1h', day=d,
                              final_observation=tape.last_valid_index().isoformat(), raw_n=0, valid_n=0))
    else:
        t['intra_close'] = t.close.where(t.pre14.notna())
        t['intra_next'] = t.next.where(t.pre14.notna())
    t.loc[t.pre14.isna(), ['intra_close', 'intra_next']] = np.nan
    active = t.pre14.notna() & t.at15.notna()
    t[HOUR] = change(a, t.pre14, t.at15).where(active)
    t[INTRA0] = change(a, t.pre14, t.intra_close).where(active)
    t[INTRA1] = change(a, t.pre14, t.intra_next).where(t[INTRA0].notna() & t.next_date.dt.year.eq(dates.year))
    assert t.loc[t[INTRA0].isna(),INTRA1].isna().all()
    for d in common.CHECK:
        obs = raw[raw.index.tz_localize(None).normalize()==d]
        audit.append(dict(asset=a, source=symbol+' '+step, day=d, final_observation=raw.last_valid_index().isoformat(),
                          raw_n=len(obs), valid_n=obs.notna().sum(), pre14=t.pre14.get(d), at15=t.at15.get(d)))


def stats(s, prefix=''):
    val = s.dropna()
    return {prefix+'n': len(val), prefix+'up_pct': 100*(val>0).mean(),
            prefix+'median': val.median(), prefix+'med_abs': val.abs().median()}


def grouped(a, x, ctl):
    out = []
    groups = {'all minutes': x, 'hiking': x[x.hiking], 'other regime': x[~x.hiking],
              '26 Dec–8 Jan': x[x.turn], 'outside turn': x[~x.turn],
              'dissent': x[x.dissent], 'unanimous': x[~x.dissent]}
    for window in WINDOWS:
        for label, sample in groups.items():
            out.append(dict(asset=a, unit=UNIT[a], window=window, group=label,
                            **stats(sample[window]), **stats(x[window], 'all_'),
                            **stats(ctl[window], 'ordinary_')))
    return pd.DataFrame(out)


def run():
    cal, rates = calendar(), sources()
    panel, grouped_tables, audit, split_tables, nearest_tables, state_tables = [], [], [], [], [], []
    for a, px in rates.items():
        for d in common.CHECK:
            audit.append(dict(asset=a, source='daily', day=d, final_observation=str(px.index.max().date()),
                              raw_n=int(d in px.index), valid_n=int(pd.notna(px.get(d))), close=px.get(d)))
        t = daily(a, px)
        intraday(a, t, audit)
        ctl = t[~t.index.isin(cal.index)]
        x = cal.join(t)
        x.insert(0, 'asset', a)
        x.insert(1, 'unit', UNIT[a])
        missing = x.index[x[DAY].isna()].strftime('%Y-%m-%d').tolist()
        assert missing == (['2004-11-11'] if a in ('2y','10y') else [])
        assert not x.next_date.dt.year.gt(x.index.year).any()
        assert x.loc[x[HOUR].notna(), 'confirmed_NY'].eq('14:00').all()
        assert x[HOUR].count() == {'2y':0,'10y':62,'DXY':21,'SPX':53}[a]
        # Missing D0 on Veterans Day is retained, no compressed session count.
        x['note'] = np.where(x[DAY].isna(), 'No H.15 on Veterans Day', '')
        if missing:
            # The bond holiday leaves D0 and the cumulative path unscored.
            # The preceding price, state and next dated mark are still observable.
            h = pd.Timestamp('2004-11-11')
            before,after = pd.Timestamp('2004-11-10'),pd.Timestamp('2004-11-12')
            x.loc[h,['pre_date','next_date']] = [before,after]
            x.loc[h,['pre','next']] = [px.at[before],px.at[after]]
            assert x.loc[h,WINDOWS].isna().all()
        # NYSE closed at 13:00 ET on 3 July 2024, before the 14:00 release.
        # A post-release daily CMT and DXY close is also unverified for that
        # shortened session. Report the standard +1 path where its anchor is clear.
        early = pd.Timestamp('2024-07-03')
        assert early in xc.get_calendar('XNYS', start='2002-01-01', end=CUT).early_closes
        x.loc[early, DAY] = np.nan
        x.loc[early, 'note'] = 'Short session, post-release close unverified'
        if a == 'SPX':
            x.loc[early, 'pre_date'] = early
            x.loc[early, 'pre'] = x.loc[early, 'close']
            x.loc[early, NEXT] = round((x.loc[early,'next']/x.loc[early,'pre']-1)*100, 7)
            x.loc[early, 'note'] = '13:00 NY close before release. +1 starts at this close'
        panel.append(x.reset_index())
        grouped_tables.append(grouped(a, x, ctl))
        pre = pd.concat([x.pre_date, pd.Series({FUTURE: CUT})])
        pre.index.name = 'release'
        st = common.states(px, pre, kind='yield' if UNIT[a]=='bp' else 'price', tff=a)
        # The early-close rate lag also applies to the provisional reference.
        if a == 'SPX':
            assert common.rate_cutoff([early],a)[0] < early
        target = st.loc[FUTURE]
        history = st.loc[x.index]
        state_tables.append(st.assign(asset=a, pre_date=pre).rename_axis('release').reset_index())
        splits = common.splits(history, x[WINDOWS])
        # Retain the all-minutes denominator and additionally disclose the
        # denominator with this particular feature available (e.g. TFF).
        known = pd.DataFrame([
            dict(horizon=h, feature=f, **stats(x.loc[history[f].notna(), h], 'known_'))
            for h in WINDOWS for f in common.FEATURES])
        splits = splits.merge(known.drop(columns='known_med_abs'), on=['horizon','feature'],
                              how='left', validate='many_to_one')
        assert (splits.groupby(['horizon','feature']).n.sum() ==
                splits.groupby(['horizon','feature']).known_n.first()).all()
        splits.insert(0, 'asset', a)
        splits.insert(1, 'unit', UNIT[a])
        split_tables.append(splits)
        # Rank on complete daily paths only. Intraday is a sparse annotation.
        nn = common.nearest(history, target, x[[DAY, NEXT]])
        assert len(nn) == 5 and nn.index.is_unique and nn[[DAY, NEXT]].notna().all().all()
        nn = nn.join(x[['pre_date','next_date','hiking','dissent','turn',HOUR, INTRA0, INTRA1]])
        nn.insert(0, 'asset', a)
        nn.insert(1, 'unit', UNIT[a])
        nn.insert(2, 'rank', range(1,6))
        nearest_tables.append(nn.rename_axis('release').reset_index())
    write_table(pd.DataFrame(audit), 'check')
    write_table(pd.concat(panel), 'releases')
    g = pd.concat(grouped_tables, ignore_index=True)
    # Guard the digest base, inclusive dates and clocks against silent revisions.
    rates10 = g[g.asset=='10y'].set_index(['window','group'])
    turn = rates10.loc[(DAY, '26 Dec–8 Jan')]
    assert (turn.n,turn.med_abs,turn.all_n,turn.all_med_abs,turn.ordinary_n,turn.ordinary_med_abs) == (21,5,182,3,5566,3)
    assert rates10.loc[(INTRA1, 'hiking'), 'n'] == 24
    assert rates10.loc[(INTRA1, 'hiking'), 'up_pct'] == 75
    timed_next = rates10.loc[(INTRA1, 'hiking')]
    assert timed_next.ordinary_n == 1792 and round(timed_next.ordinary_up_pct*1792/100)==899
    write_table(g, 'groups')
    s, n, st = [pd.concat(q, ignore_index=True) for q in (split_tables, nearest_tables, state_tables)]
    write_table(s, 'splits')
    write_table(n, 'nearest')
    write_table(st, 'states')
    return g, s, n, st


if __name__ == '__main__':
    from t8_notes import render
    from t8_plot import chart
    run()
    render()
    chart()
