"""Conference Board consumer confidence. Run from research/d09 after markets.py."""
import json
import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CACHE, CODE, END, NY, fetch, verify

ID = '03'
TITLE = 'US consumer confidence down at least eight points'
MARKETS = {'SPX': 'S&P 500 %', 'US2Y': 'US 2y bp', 'US10Y': 'US 10y bp', 'DXY': 'DXY %'}
HORIZONS = ['D0', '+5', '+20', '+60']
ECON = {'payrolls': ('Payrolls, k', 1), 'claims': ('Initial claims, k', 2),
        'real_pce': ('Real PCE, %', 2)}
WINDOW = ('D0 runs from the prior close to the release close. +5, +20 and +60 run from the '
          'release close to that many subsequent observed sessions. Base covers all prior '
          'Conference Board releases, Jan 2007–Nov 2026. Reference is the last close before 22 Dec.')


def inputs():
    verify()
    for r in pd.read_csv(CODE / 't03_sources.csv').itertuples():
        fetch((r.file, r.url, r.sha256))
    ff = pd.read_csv(CACHE / 't03_events.csv', header=None)
    dates = ff.loc[(ff[1] == 'USD') & (ff[3] == 'CB Consumer Confidence'), [0, 4, 6]].copy()
    dates.columns = ['utc', 'actual', 'prior']
    tv = json.loads((CACHE / 't03_tvdata.json').read_text())
    assert pd.Timestamp(tv['fetched'], unit='s', tz='UTC') < pd.Timestamp('2026-12-22 22:00Z')
    row, = [i for i in tv['events'] if i['id'] == '1001650048401']
    assert row['title'] == 'CB Consumer Confidence' and row['country'] == 'US'
    dates.loc[len(ff)] = [row['date'], row['actual'], row['previous']]
    dates['utc'] = pd.to_datetime(dates.utc, utc=True, format='mixed')
    dates.index = pd.DatetimeIndex(dates.utc).tz_convert(NY).tz_localize(None).normalize().rename('event')
    # The calendar has no October 2012 date and two November releases. Treat the
    # 1 November print as the missing October survey, retaining its actual event date.
    dates['survey_month'] = dates.index.to_period('M')
    dates.loc['2012-11-01', 'survey_month'] = pd.Period('2012-10')
    assert pd.PeriodIndex(dates.survey_month).equals(pd.period_range('2007-01', '2026-12', freq='M'))
    assert dates.index.max() == END and dates.utc.dt.hour.between(13, 15).all()
    dates[['actual', 'prior']] = dates[['actual', 'prior']].astype(float)
    dates['change_pts'] = (dates.actual - dates.prior).round(1)
    dates['hit'] = dates.change_pts.le(-8)
    # The next monthly release supplies a revised level for this month. Never use it for entry.
    dates['next_prior_change'] = (dates.prior.shift(-1) - dates.prior).round(1)
    assert dates.hit.iloc[-1] and dates.hit.sum() == 22
    return dates


def macro(dates):
    tracker = json.loads((CACHE / 't03_tracker.json').read_text())
    assert pd.Timestamp(tracker['generatedAt']) < pd.Timestamp('2026-12-22 22:00Z')

    def series(name):
        record, = [i for i in tracker['indicators'] if i['source']['sourceUrl'].endswith('/' + name)]
        x = pd.DataFrame(record['points'])
        return x.set_index(pd.to_datetime(x.t)).value

    jobs = series('PAYEMS').loc['2007':]  # monthly change in thousands
    old = pd.read_csv(CACHE / 't03_ICSA.csv', index_col=0, parse_dates=True).value
    claims = series('ICSA')
    overlap = (claims - old).dropna()
    assert len(overlap) >= 550 and overlap.loc[:'2026-08'].eq(0).all()
    weeks = claims.combine_first(old).loc['2007':]
    assert weeks.index.equals(pd.date_range('2007-01-06', '2026-12-12', freq='W-SAT'))
    # Exclude any incomplete month incl. the December partial observations.
    claims = weeks.resample('MS').mean().loc[:'2026-11'] / 1000
    spending = pd.read_csv(CACHE / 't03_PCEC96.csv', index_col=0, parse_dates=True).PCEC96
    assert jobs.index.equals(claims.index) and jobs.index.equals(pd.date_range('2007-01', '2026-11', freq='MS'))
    assert spending.index.equals(pd.date_range('2007-01', '2026-10', freq='MS'))
    np.testing.assert_allclose(spending.pct_change().dropna() * 100, series('PCEC96'), atol=.005)
    m = pd.DataFrame(index=pd.PeriodIndex(dates.survey_month).to_timestamp())
    for h in [1, 2, 3]:
        m[f'payrolls_{h}'] = jobs.rolling(h).sum().shift(-h)
        m[f'claims_{h}'] = (claims.shift(-h) - claims).round(6)
        m[f'real_pce_{h}'] = 100 * (spending.shift(-h) / spending - 1)
    m.index = dates.index
    return m


def markets(asset, dates):
    x = price(asset)
    is_yield = asset.startswith('US')
    s = states(asset, kind='yield' if is_yield else 'price')
    # Do not carry marks across exchange closures. Each historical release has a same-date observation.
    assert dates.index[:-1].isin(x.index).all()
    z = s.reindex(dates.index - pd.Timedelta(days=1), method='ffill').set_axis(dates.index)
    z['event'] = z.index
    z['context'] = dates.change_pts.map(lambda y: f'{y:.1f} pts')
    assert (z.pre < z.event).all() and z.pre.iloc[-1] == END - pd.Timedelta(days=1)
    for label, n in zip(HORIZONS, [0, 5, 20, 60]):
        a, b = (x.shift(), x) if n == 0 else (x, x.shift(-n))
        move = 100 * (b - a if is_yield else b / a - 1)
        z[label] = move.round(9)
        z['end_' + label] = x.index.to_series().shift(-n)
    base = z.iloc[:-1]
    hit = base.loc[dates.hit]
    assert hit[HORIZONS].notna().all().all()
    record(ID, asset, hit, z.iloc[-1][s.columns], HORIZONS, MARKETS[asset] + '. ' + WINDOW, base=base)
    return z


def pair(x, y, digits):
    return f'{fmt(x.median(), digits)} ({x.count()}) / {fmt(y.median(), digits)} ({y.count()})'


def yield_chart(ten, selected):
    fig, ax = chart('US 10y yield after a Conference Board confidence drop of ≥8 points',
                    'Release close to the 20th subsequent Treasury mark, bp   ·   Grouped by the prior close   ·   Jan 2007–Nov 2026', 3.95)
    ax.grid(False)
    ax.grid(axis='x')
    ax.axvline(0, color=GREY, lw=1)
    labels, details = [], []
    for y, state, name in [(1, 1, 'Above'), (0, 0, 'At or below')]:
        mask = ten.ma50.eq(state)
        a, b = ten.loc[mask & selected, '+20'].dropna(), ten.loc[mask, '+20'].dropna()
        # Separate coincident observations vertically without altering their x coordinate.
        off = (a.groupby(a).cumcount() - (a.groupby(a).transform('size') - 1) / 2) * .15
        ax.scatter(a, y + .12 + off, s=36, color=TEAL, zorder=3)
        ax.scatter(a.median(), y - .10, marker='D', color=NAVY, s=52, zorder=4)
        ax.scatter(b.median(), y - .27, marker='D', color=BRICK, s=52, zorder=4)
        labels.append(f'{name}\n50-day mean')
        details.append((name, pair(a, b, 1)))
    ax.set_yticks([1, 0], labels)
    ax.set_ylim(-.58, 1.55)
    ax.set_xlim(-98, 34)
    for color, text, mark in [(TEAL, 'Each qualifying move', 'o'), (NAVY, 'Median after fall', 'D'),
                              (BRICK, 'All releases, same state', 'D')]:
        ax.scatter([], [], s=32, color=color, label=text, marker=mark)
    ax.legend(loc='upper left', ncol=3, borderpad=0)
    finish(fig, ID, 'Median bp (n) after fall / all releases in that state. '
           + '   •   '.join(f'{label} {stats}' for label, stats in details) + '.')
    return details


def main():
    dates = inputs()
    m = macro(dates)
    prev = dates.iloc[:-1]
    sel = prev.hit
    now = dates.iloc[-1]
    z = {a: markets(a, dates) for a in MARKETS}
    full = dates.join(m)
    rows = []
    for a, label in MARKETS.items():
        p = z[a].iloc[:-1]
        digits = 1 if a.startswith('US') else 2
        rows.append([label] + [pair(p.loc[sel, k], p[k], digits) for k in HORIZONS]
                    + [fmt(z[a].iloc[-1].D0, digits)])
        keep = ['pre', *HORIZONS, *['end_' + h for h in HORIZONS]]
        full = full.join(z[a][keep].add_prefix(a + '_'))
    full.to_csv(CODE / 't03_releases.csv', float_format='%.9g')
    econ = [[label] + [pair(m.loc[prev.index[sel], f'{k}_{h}'], m[f'{k}_{h}'], d)
                       for h in [1, 2, 3]] for k, (label, d) in ECON.items()]
    ten = z['US10Y'].iloc[:-1]
    above, below = yield_chart(ten, sel)
    assert z['US10Y'].ma50.iloc[-1] == 1
    later = prev.next_prior_change.le(-8)
    lost, added = (sel & ~later).sum(), (~sel & later).sum()
    pce = m.real_pce_3
    consumption = pce.loc[prev.index[sel]]
    head = f'Real PCE rose a median {consumption.median():.2f}% from the survey month to month +3 after confidence fell ≥8 points.'
    base = f'Real PCE rose a median {pce.median():.2f}% over the same three months across all {pce.count()} completed releases.'
    caveat = f'Next-month revisions remove {lost} of {sel.sum()} events and add {added}. Overlapping periods include 2008 and 2020.'
    assert np.isfinite(z['DXY'].iloc[-1].D0)
    dxy_note = ' DXY uses the 16:59 NY minute on both 21 and 22 Dec. The 22 Dec SPX daily close includes the closing auction.'
    body = f"""**22 Dec at 10am New York** · {now.actual:.1f} against a revised {now.prior:.1f} in November (first reported {prev.actual.iloc[-1]:.1f}), down {abs(now.change_pts):.1f} points. The typical three-month increase in real spending barely differed from the full sample.

**Medians (n) after ≥8-point falls / all releases.** {WINDOW} The final column shows 22 Dec alone.{dxy_note}

{table(['Asset', *HORIZONS, '22 Dec D0'], rows)}

**US 10y, release close to +20 marks.** The prior yield was above its 50-day mean on 21 Dec. Median bp (n) after a fall / all releases in the same state were {above[1]} above the mean and {below[1]} at or below it.

**Revised data, survey month to each named month.** Median changes (n) after falls / all releases. Payrolls are cumulative. Claims compare monthly averages of weekly initial filings. Real PCE growth is cumulative, unannualised.

{table(['Series', 'Month +1', 'Month +2', 'Month +3'], econ)}

[Release ledger](code/t03_releases.csv) · [Sources](code/t03_sources.csv). Archived actual minus that release’s prior approximates the initial change. The 1 Nov 2012 release is assigned to the missing October survey. {caveat}"""
    publish(ID, TITLE, body, head, consumption.count(), caveat, [*MARKETS, 'PAYEMS', 'ICSA', 'PCEC96'],
            wanted=['FRED graph downloads for PAYEMS, ICSA and PCEC96 returned HTTP 503. Public dated FRED snapshots supply the revised outcomes.'],
            base_rate=base, why_rejected=f'A confidence shock looked like a spending warning. Median real PCE growth over the next three months was +{consumption.median():.2f}% after drops versus +{pce.median():.2f}% for all releases.')


if __name__ == '__main__':
    main()
