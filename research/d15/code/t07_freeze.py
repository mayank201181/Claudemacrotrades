"""D15 §7. Establish coverage, identify month ends and freeze eligible states without returns."""
from functools import lru_cache

import numpy as np
import pandas as pd

from common import D, END, AUDIT
from market import fixings, h10, tape, quotes, hours


TMP = D / '.cache/t07'
CCY = 'PHP IDR INR KRW TWD MYR THB VND BRL MXN TRY'.split()
FUNDS = {'BRL': '102741', 'MXN': '095741'}
MEETINGS = D / 'market_meetings.csv'
TRY_HOLES = {'2008-09', '2015-06', '2016-04', '2021-11'}


@lru_cache(None)
def reference(code):
    marks = fixings(code)
    # In 1999 the INR and BRL reporting calendar still followed US holidays.
    # Use one pre-2000 publication grid for all 11 series.
    joint = h10().count(axis=1).reindex(marks.index, fill_value=0).ge(4)
    marks = marks.loc[(marks.index.year >= 2000) | joint]
    if code == 'VND':
        daily = tape('VND=X').copy()
        daily.index -= pd.offsets.BDay()
        join = pd.concat({'hourly': marks.loc['2025':], 'adjusted': daily,
                          'raw': tape('VND=X')}, axis=1)
        counts = {}
        for series in ['adjusted', 'raw']:
            diff = (join[series] / join.hourly - 1).abs().dropna()
            counts[series] = (len(diff), diff.le(.0001).sum())
        assert counts['adjusted'][1] > .8 * counts['adjusted'][0]
        print('VND H1 and D1 validation, n and within 1bp', counts)
        update = marks.loc['2025':].isna()
        index = update.index[update]
        assert len(index) == 6
        fill = daily.reindex(index)
        assert fill.notna().all()
        assert (fill / marks.ffill().reindex(index) - 1).abs().lt(.02).all()
        marks.loc[index] = fill
    assert marks.index[-1] == END and marks.index.is_unique
    assert marks.dropna().gt(0).all()
    return marks


def inputs(code, marks):
    report = quotes(code).reindex(AUDIT)
    report['hourly_age'] = hours(code).age_h.reindex(AUDIT)
    report['code'] = code
    report['date'] = AUDIT
    report['in_grid'] = AUDIT.isin(marks.index)
    assert report.loc[report.in_grid].mark.notna().all()
    return report


def classify(code, marks):
    """Use 12 complete calendar months ending on reference date or provisional 28 Dec."""
    s = marks
    prev = s.shift().rolling(252).max()
    fresh = s.gt(prev).where(s.notna() & prev.notna())
    daily = pd.DataFrame({'code': code, 'date': s.index, 'mark': s, 'previous_252': prev})
    daily = daily.loc[s.gt(prev) & (s.index.year >= 1995)]
    dates = s.index.to_series().loc['1995':].groupby(lambda d: d.to_period('M')).last()
    result = []
    for anchor in dates:
        start = anchor.replace(day=1) - pd.DateOffset(months=11)
        trail = s.loc[start:anchor]
        i = s.index.get_loc(trail.index[0])
        year = fresh.loc[start:anchor]
        if year.isna().any():
            hits = np.nan
            qualify = 'unknown'
        else:
            hits = int(year.sum())
            qualify = 'yes' if hits >= 15 and s.loc[anchor] >= .99 * trail.max() else 'no'
        high = np.nan if trail.isna().any() else trail.max()
        result.append(dict(code=code, date=anchor, start=trail.index[0], n_grid=len(year),
                           previous_252_from=s.index[i-252], missing_window=int(trail.isna().sum()),
                           missing_lead=int(s.iloc[i-252:i].isna().sum()), hits=hits, peak=high,
                           mark=s.loc[anchor], gap_pct=100*(s.loc[anchor]/high-1),
                           qualifies=qualify, year_end=anchor.month==12, live=anchor==END))
    return pd.DataFrame(result), daily


def check_php():
    s = reference('PHP')
    last_gap = s[s.isna()].index[-1]
    continuous = s.loc[s.index > last_gap]
    assert continuous.index[0].year <= 1999 and continuous.notna().all()
    records = continuous.gt(continuous.shift().cummax()).loc['2026':]
    previous = continuous.loc[:'2025'].max()
    results = []
    for name, series in [('reference', continuous), ('rounded 2 decimals', continuous.round(2))]:
        ath = series.gt(series.shift().cummax()).loc['2026':]
        fresh = series.gt(series.shift().rolling(252).max()).loc['2026':]
        results.append(dict(series=name, start=series.index[0], last=series.index[-1],
                            prior_peak=series.loc[:'2025'].max(), records=int(ath.sum()),
                            fresh=int(fresh.sum()), record_dates=' '.join(ath[ath].index.strftime('%Y-%m-%d'))))
    assert records.sum()==41 and previous<continuous.loc[END]
    pd.DataFrame(results).to_csv(D/'t07_php.csv', index=False, float_format='%.7f')


def build():
    TMP.mkdir(parents=True, exist_ok=True)
    gaps, checks, states, highs, quality = [], [], [], [], []
    for code in CCY:
        prices = reference(code)
        checks.append(inputs(code, prices))
        screen, records = classify(code, prices)
        states.append(screen)
        highs.append(records)
        for year, g in prices.loc['1994':].groupby(lambda t:t.year):
            missing = g[g.isna()].index
            filled = g.index[quotes(code).mark.reindex(g.index).isna() & g.notna()]
            gaps.append(dict(code=code, year=year, start=g.index[0], end=g.index[-1],
                             n_grid=len(g), n_missing=len(missing),
                             missing=' '.join(missing.strftime('%m-%d')) if len(missing)<len(g) else 'all',
                             secondary_fill=' '.join(f'{d:%m-%d}={g.loc[d]:g}' for d in filled)))
        # Flag large one-day transients before determining any reaction.
        suspect = ((prices/prices.shift()-1).abs().gt(.075) &
                   (prices.shift(-1)/prices.shift()-1).abs().lt(.025))
        for d, level in prices.loc[suspect & (prices.index.year>=1994)].items():
            quality.append(dict(code=code, date=d, mark=level,
                                fed_h10=h10()[code].get(d) if code in h10() else np.nan))
    joined = pd.concat(states,ignore_index=True)
    assert len(joined)==len(CCY)*32*12 and joined.live.sum()==len(CCY)
    meetings = pd.read_csv(MEETINGS,parse_dates=['date'])
    assert not meetings.duplicated(['code','date']).any()
    for code,group in meetings.groupby('code'):
        assert group.date.is_monotonic_increasing
        assert group.date.diff().dt.days.max() <= (110 if code=='TWD' else 90)
        print(code,group.date.min().date(),group.date.max().date(),len(group))
    # Known Turkish skipped meetings and all other limitations are recorded in the calendar audit.
    pd.concat(checks).to_csv(D/'t07_marks.csv', index=False, float_format='%.7f')
    pd.DataFrame(gaps).to_csv(D/'t07_coverage.csv',index=False)
    pd.DataFrame(quality).to_csv(D/'t07_quality.csv',index=False)
    pd.concat(highs).to_csv(D/'t07_highs.csv',index=False,float_format='%.9f')
    joined.to_csv(D/'t07_screen.csv', index=False, float_format='%.9f')
    # Pre-outcome sensitivity. Replace both flagged BRL transients with published Fed marks.
    alt = reference('BRL').copy()
    disputed = [r['date'] for r in quality if r['code']=='BRL']
    alt.loc[disputed] = h10().BRL.loc[disputed]
    alternate, _ = classify('BRL', alt)
    original = joined[joined.code.eq('BRL')].reset_index(drop=True)
    changed = alternate[alternate.qualifies.ne(original.qualifies)]
    assert not changed.year_end.any()
    changed.to_csv(D/'t07_brl_check.csv', index=False)
    check_php()
    print(pd.crosstab(joined.loc[joined.year_end,'code'],joined.loc[joined.year_end,'qualifies']))
    print(joined.loc[joined.live,['code','date','hits','gap_pct','qualifies']])
    return joined


if __name__ == '__main__':
    build()
