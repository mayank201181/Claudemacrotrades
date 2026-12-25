"""D06 · China. From research/d06 run python code/t06.py after markets.py.

Only the two-tenor hold and the prior fix surprises define the groups. No
returns, subsequent policy decisions or post-release reports define them.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import matplotlib.dates as mdates
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
import requests

from common import (BRICK, CODE, END, GREY, NAVY, TEAL, WORK, _asof, _rates, chart,
                    finish, fmt, price, publish, record, states, table)
from sources import verify

ROOT = WORK / 't06'
NEXT = pd.Timestamp('2026-12-21')
START = pd.Timestamp('2024-01-01')
ONE = pd.Timedelta(days=1)
CUTOFF = pd.Timestamp('2026-12-18T22:00Z')
ASSETS = ('USDCNH', 'CSI300')


def sources():
    """Check the archived inputs, never follow links in third-party data."""
    ROOT.mkdir(exist_ok=True, parents=True)
    for row in pd.read_csv(CODE / 't06_sources.csv').itertuples():
        u = urlsplit(row.url)
        assert u.scheme == 'https' and u.netloc in ('raw.githubusercontent.com', 'codeload.github.com')
        assert row.file == Path(row.file).name and pd.Timestamp(row.archive_utc) <= CUTOFF
        path = ROOT / row.file
        if not path.exists():
            r = requests.get(row.url, timeout=120, allow_redirects=False)
            if r.status_code != 200 or sha256(r.content).hexdigest() != row.sha256:
                raise ValueError(f'{row.file}: HTTP {r.status_code} or pin mismatch')
            path.write_bytes(r.content)
        assert sha256(path.read_bytes()).hexdigest() == row.sha256, row.file


def read_json(stem):
    return json.loads((ROOT / f't06_{stem}.json').read_bytes())


def releases():
    """Monthly regime, not a day-20 rule. Preserve Sunday announcements."""
    rates = pd.read_csv(ROOT / 't06_lpr.csv', index_col=0, parse_dates=[0])
    rates = rates.loc['2019-08-20':END, ['LPR1Y', 'LPR5Y']]
    assert rates.index.to_period('M').equals(pd.period_range('2019-08', '2026-11', freq='M'))
    assert rates.notna().all().all()
    holds = rates.index[rates.diff().eq(0).all(axis=1)]
    assert len(holds) == 73 and pd.Timestamp('2024-02-20') not in holds
    for source, hour in [('forexfactory', '01:00'), ('myfxbook', '01:15')]:
        snapshot = read_json(source)
        assert pd.Timestamp(snapshot['updated_at']) <= CUTOFF
        rows = [r for r in snapshot['events'] if 'Loan Prime Rate' in r['title']
                and r['country'] == 'CNY' and pd.Timestamp(r['date']) == NEXT]
        assert len(rows) == 2
        for r in rows:
            tenor = re.search('[15]', r['title'])[0]
            assert not r['actual'] and r['time'] == hour and r['timezone'] == 'UTC'
            assert float(r['consensus'].rstrip('%')) == float(r['previous'].rstrip('%'))
            assert float(r['previous'].rstrip('%')) == rates['LPR' + tenor + 'Y'].iloc[-1]
    return rates, holds


def wire_estimates(holds):
    """Only dated quotes explicitly published before the 09:15 Shanghai fix."""
    forecasts, confirmed = {}, set()
    with ZipFile(ROOT / 't06_fj.zip') as archive:
        for name in archive.namelist():
            if '/data/archive/' not in name or not name.endswith('.json'):
                continue
            for row in json.loads(archive.read(name)):
                headline = row['headline'].lower()
                if 'pboc' not in headline and 'loan prime rate' not in headline:
                    continue
                t = pd.Timestamp(row['published_at']).tz_convert('Asia/Shanghai')
                if t > CUTOFF:
                    continue
                day = t.tz_localize(None).normalize()
                if 'loan prime rate' in headline and '09:00' <= t.strftime('%H:%M') < '09:15':
                    confirmed.add(day)
                if t.strftime('%H:%M') >= '09:15' or 'estimate' not in headline:
                    continue
                number = re.search(r'pboc.*yuan.*?\b([67]\.\d{4}) per dollar', headline)
                if number:
                    assert day not in forecasts
                    forecasts[day] = (float(number[1]), t.strftime('%H:%M:%S'))
    assert set(holds[-5:]).issubset(confirmed)
    return pd.DataFrame.from_dict(forecasts, orient='index', columns=['wire', 'sgt'])


def majority(x):
    """Count actual cheaper USD fixes, requiring a determinate 3/5 vote."""
    if x.lt(0).sum() >= 3:
        return True
    if x.ge(0).sum() >= 3:
        return False
    return None


def fixing_panel(holds):
    # Cross-check the underlying parity dates before selecting any estimates.
    a = pd.read_csv(ROOT / 't06_fix.csv', parse_dates=['date'], index_col='date').loc[:END]
    b = pd.read_csv(ROOT / 't06_parity.csv', parse_dates=[0], index_col=0).loc[START:END, '美元']
    assert a.index.is_unique and a.index.is_monotonic_increasing and a.index.equals(b.index)
    assert len(a) == 719 and a.index[-1] == END
    np.testing.assert_allclose(a.official_fix, b / 100, atol=1e-8, rtol=0)
    np.testing.assert_allclose(((a.official_fix - a.reuters_estimate)*1e4).round(), a.deviation_points)
    a = a.join(wire_estimates(holds))
    a['gap'] = ((a.official_fix - a.wire.combine_first(a.reuters_estimate)) * 1e4).round()
    a['disagree'] = a.wire.notna() & a.reuters_estimate.notna() & ~np.isclose(a.wire, a.reuters_estimate)
    a['explicit'] = a.wire.notna() | a.forecast_url.fillna('').str.contains('expected')
    groups, audit = [], []
    for d in holds[holds >= START].union(pd.DatetimeIndex([NEXT])):
        # Last five *actual* fixes. Never reach further back for a missing estimate.
        w = a.loc[:d - ONE].tail(5)
        assert len(w) == 5 and majority(w.gap) is not None
        assert majority(w.gap) == majority(w.deviation_points)
        groups.append(dict(event=d, fix_start=w.index[0], fix_end=w.index[-1],
                           estimates=int(w.gap.count()), stronger=int(w.gap.lt(0).sum()),
                           majority=majority(w.gap), mean_pips=w.gap.mean() if w.gap.notna().all() else np.nan,
                           explicit_majority=majority(w.gap.where(w.explicit))))
        for day, row in w.iterrows():
            src = ('FJ pre-fix' if pd.notna(row.wire) else 'missing' if pd.isna(row.gap)
                   else 'forecast' if row.explicit else 'reported estimate')
            audit.append(dict(event=d, fix=day, gap_pips=row.gap, source=src,
                              wire_sgt=row.sgt, estimate_conflict=row.disagree))
    log = pd.DataFrame(audit)
    past = log[log.event != NEXT]
    assert past.gap_pips.count() == 149 and past.fix.is_unique
    assert past.loc[past.estimate_conflict, 'fix'].tolist() == [pd.Timestamp('2026-11-16')]
    assert log.loc[log.event == NEXT, 'gap_pips'].tolist() == [215, 133, 101, -154, 45]
    assert a.tail(5).wire.notna().all() and not a.tail(5).disagree.any()
    log.to_csv(CODE / 't06_fix_gaps.csv', index=False, float_format='%.0f', date_format='%Y-%m-%d')
    result = pd.DataFrame(groups).set_index('event')
    assert result.majority.sum() == 19 and result.majority.is_monotonic_decreasing
    return result.iloc[:-1], result.iloc[-1]


def markets():
    raw = read_json('csi')
    assert raw['name'] == '沪深300' and raw['code'] == '000300' and raw['sources']['close'] == 'akshare:sina'
    csi = pd.Series(raw['close'], index=pd.to_datetime(raw['dates'])).loc[:END].dropna()
    assert csi.index[-1] == END and (csi.index.weekday < 5).all()
    other = pd.read_csv(ROOT / 't06_csi_alt.csv', index_col=0, parse_dates=[0],
                        date_format='%d/%m/%Y', thousands=',')['Closing Price']
    delta = (csi - other).dropna()
    assert len(delta) == 2189 and delta.abs().max() <= .00501
    raw, check = read_json('cgb'), read_json('cgb_alt')
    y = pd.DataFrame(raw['rows'], index=pd.to_datetime(raw['dates']), columns=raw['terms'])['2Y']
    y = y.loc['2023-11-01':END].dropna()
    z = pd.Series(check['cn2'], index=pd.to_datetime(check['dates'])).loc['2023-11-01':END].dropna()
    match = (y - z).dropna()
    assert len(match) == 766 and match.eq(0).all() and y.index[-1] == END
    assert z.index.difference(y.index).equals(pd.to_datetime(['2026-09-20', '2026-10-10']))
    return {'USDCNH': price('USDCNH'), 'CSI300': csi}, y.combine_first(z)


def reactions(asset, px, y, groups):
    local = asset == 'CSI300'
    panel = states(asset, px=px, y2=y, local=local)
    if local:
        # Do not use a same-day bond valuation at a 15:00 Shanghai equity close.
        lagged = _asof(_rates(y), px.index, px.index - ONE, maxlag=4)
        panel[lagged.columns] = lagged
    target = panel.iloc[-1]
    assert target.pre == END and pd.isna(target.net)
    rows = []
    for day, fixing in groups.iterrows():
        i = px.index.searchsorted(day)
        pre, d0, d5 = px.index[i-1], px.index[i], px.index[i+5]
        assert pre < day <= d0 <= d5 <= END and (d5 - d0).days <= 13
        assert d0 == day or (day == pd.Timestamp('2026-09-20') and d0 == day + ONE)
        if (day - pre).days > 8:
            assert local and day == pd.Timestamp('2026-02-24') and pre == pd.Timestamp('2026-02-13')
        state = panel.loc[pre].to_dict()
        assert pd.isna(state['net']) and fixing.fix_end <= pre
        state.update(fixing.to_dict(), event=day, end0=d0, end5=d5,
                     context=f'{fixing.stronger} stronger in {fixing.estimates} known',
                     D0=100*(px.loc[d0]/px.loc[pre]-1), D5=100*(px.loc[d5]/px.loc[pre]-1))
        rows.append(state)
    df = pd.DataFrame(rows)
    clock = ('15:00 Shanghai, CGB 2y strictly before the pre-close date. Includes the '
             '13–24 Feb 2026 holiday gap in the other group.' if local else
             '17:00 New York, CGB 2y through the pre-close date. No fresh CFTC 082744 observations.')
    for flag, text in ((False, 'Other holds'), (True, 'At least 3 stronger fixes')):
        window = ('Last close before both LPRs were held to first close after (D0) and five further '
                  'observed sessions (D5), cumulative %. ' + clock +
                  ' Grouped on the prior five published USD/CNY fixes. [Coverage](t06_audit.md)')
        record('06', asset, df[df.majority == flag], target, ['D0', 'D5'],
               window, label=f'{asset} · {text}')
    return df, target


def draw(fx, equity):
    fig, top = chart('USDCNH fell on 25 of 31 LPR hold days',
                     'From the last pre-hold close to D0 and five more sessions, in %. Each column is one hold.',
                     height=5.65)
    top.set_position([.095, .52, .88, .275])
    lower = fig.add_axes([.095, .148, .88, .29], sharex=top)
    mid = pd.Timestamp('2025-12-05')
    lo, hi = pd.Timestamp('2024-01-01'), pd.Timestamp('2026-12-16')
    for ax, name, df, limits, ticks in [
        (top, 'USDCNH', fx, (-1.39, .79), [-1, -.5, 0, .5]),
        (lower, 'CSI 300', equity, (-4.4, 5.3), [-4, -2, 0, 2, 4]),
    ]:
        ax.set_xlim(lo, hi)
        ax.set_ylim(*limits)
        ax.set_yticks(ticks)
        ax.set_ylabel(name, fontsize=10, weight='bold')
        ax.grid(axis='y')
        ax.axhline(0, color=GREY, lw=.8)
        ax.axvline(mid, color='#8599a5', lw=1, ls='--')
        ax.axvspan(lo, mid, color=TEAL, alpha=.045, lw=0)
        ax.axvspan(mid, hi, color=BRICK, alpha=.045, lw=0)
        for r in df.itertuples():
            color = TEAL if r.majority else BRICK
            y = min(r.D5, limits[1] - .65) if name == 'CSI 300' else r.D5
            ax.vlines(r.event, r.D0, y, color=color, lw=1.1, alpha=.6)
            ax.scatter(r.event, r.D0, s=28, color=color, linewidth=.5, edgecolor='white', zorder=4)
            if y < r.D5:
                assert name == 'CSI 300' and r.event == pd.Timestamp('2024-09-20')
                ax.scatter(r.event, y, s=40, color=color, marker='^', zorder=4)
                ax.annotate(f'{fmt(r.D5)}% at +5', (r.event, y), (8, 0), textcoords='offset points',
                            fontsize=9.2, color=TEAL, va='center', weight='bold')
            else:
                ax.scatter(r.event, y, marker='D', facecolor='white', edgecolor=color,
                           s=25, lw=1.3, zorder=3)
    top.tick_params(labelbottom=False)
    lower.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 5, 9)))
    lower.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    top.text(.015, 1.07, 'At least 3 stronger fixes in the prior 5  ·  19 holds',
             transform=top.transAxes, color=TEAL, weight='bold')
    top.text(.675, 1.07, 'Other weeks  ·  12 holds', transform=top.transAxes,
             color=BRICK, weight='bold')
    markers = [Line2D([], [], ls='', marker=m, markerfacecolor=fg, markeredgecolor=NAVY,
                       markersize=5.5, label=label)
               for m, fg, label in [('o', NAVY, 'D0'), ('D', 'white', '+5')]]
    fig.legend(handles=markers, ncols=2, loc='upper right', bbox_to_anchor=(.98, .93),
               handletextpad=.35, columnspacing=1.25, fontsize=9.5)
    finish(fig, '06', 'USDCNH 17:00 NY  ·  CSI 300 Shanghai cash  ·  OANDA, Sina, AKShare, '
           'ChinaMoney, investingLive and FinancialJuice public archives.')


def hits(series, up=False):
    return f'{int((series > 0 if up else series < 0).sum())}/{len(series)}'


def cell(series, up=False):
    return f'{fmt(series.median())}% ({hits(series, up)})'


def summary_rows(fx, equity, conditions):
    assert fx.event.equals(equity.event)
    return [[name, int(mask.sum()),
             *(cell(df.loc[mask, key], up) for df, up in [(fx, False), (equity, True)]
               for key in ('D0', 'D5'))] for name, mask in conditions]


HEADERS = ['Prior five USD/CNY fixes', 'n', 'USDCNH D0 ↓', 'USDCNH +5 ↓', 'CSI 300 D0 ↑', 'CSI 300 +5 ↑']


def background(px, rates, holds, fx):
    """Simple day counts, without estimating or attributing a policy effect."""
    pre2024 = holds[holds < START]
    prior = px.pct_change(fill_method=None).iloc[px.index.searchsorted(pre2024)]
    assert len(prior) == 42 and prior.notna().all()
    dates = px.index[px.index.searchsorted(rates.index)]
    series = px.pct_change(fill_method=None)
    counts = []
    for _, period in fx.groupby('majority', sort=False):
        days = series.loc[period.end0.min():period.end0.max()]
        days = days[~days.index.isin(dates)]
        counts.append([f'{period.end0.min().date()} to {period.end0.max().date()}',
                       hits(period.D0), hits(days), fmt(100 * days.median(), 3) + '%'])
    return hits(prior), table(['Inclusive NY D0 dates', 'Holds ↓', 'Non-LPR days ↓',
                              'Non-LPR median'], counts)


def audit(fx, equity, groups, prices, rates, holds):
    prior, comparison = background(prices['USDCNH'], rates, holds, fx)
    full = fx.estimates.eq(5)
    scenarios = [
        ('3+ stronger, all known', full & fx.majority),
        ('0–2 stronger, all known', full & ~fx.majority),
        ('All five stronger', fx.stronger.eq(5)),
        ('Any other complete week', full & fx.stronger.lt(5)),
        ('Mean gap below zero', fx.mean_pips.lt(0)),
        ('Mean gap ≥0', fx.mean_pips.ge(0)),
        ('Exactly one stronger', full & fx.stronger.eq(1)),
        ('None stronger', full & fx.stronger.eq(0)),
        ('3+ stronger, stricter sources', fx.explicit_majority.eq(True)),
        ('Other, stricter sources', fx.explicit_majority.eq(False)),
    ]
    rows = summary_rows(fx, equity, scenarios)
    curtailed = equity[~equity.majority & (equity.event - equity.pre).dt.days.le(8)]
    assert len(curtailed) == 11
    log = pd.read_csv(CODE / 't06_fix_gaps.csv')
    dates = log[log.event == str(NEXT.date())]
    fresh = table(['Fix date', 'Estimate time SGT', 'Fix less estimate, pips', 'CNY'],
                  [[r.fix, r.wire_sgt, fmt(r.gap_pips, 0), 'Stronger' if r.gap_pips < 0 else 'Weaker']
                   for r in dates.itertuples()])
    p = fx[full & fx.stronger.eq(1)]
    assert len(p) == 2
    single = table(['LPR date', 'USDCNH D0', 'USDCNH +5', 'CSI 300 D0', 'CSI 300 +5'],
                   [[str(fx.at[i, 'event'].date()), *(fmt(df.at[i, h]) + '%' for df in (fx, equity)
                     for h in ('D0', 'D5'))] for i in p.index])
    note = f"""# 06 · China LPR holds and USD/CNY fixing gaps

[Scan](../stands_out.md) · [Source pins and retrieval times](t06_sources.csv) · [Fixing gaps](t06_fix_gaps.csv) · [Hold ledger](t06_events.csv) · [Pre-event splits and nearest setups](t06_states.md)

## Monday 21 December 2026

Forex Factory and Myfxbook via QuarkFX, archived 18 Dec at 15:32 UTC, both show unchanged 1y / 5y LPR at 3.00% / 3.50%. Their calendars give 09:00 / 09:15 SGT respectively. The calendar numbers give no panel size or market-implied probability.

{fresh}

FinancialJuice's pre-fix estimates agree with all five in the historical archive. The weekly average was **+68 pips**, meaning a weaker CNY than estimated. Over the available history, exactly one stronger fix preceded only these two holds. The July quote carries a warning about a title error. Returns run from each asset’s last pre-release close through the first close after (D0) and five further sessions (+5).

{single}

## Which closes count

- AKShare's public LPR archive has 88 consecutive monthly dates from 20 Aug 2019 to 20 Nov 2026. A hold requires both 1y and 5y unchanged from the previous month. There are {len(holds)} such days. The comparable FX estimate history starts in January 2024, leaving {len(groups)} holds. The preceding {len(holds)-len(groups)} stay unclassified. The 20 Feb 2024 5y cut fails the hold rule. Dated FinancialJuice headlines confirm July–November 2026 releases including Sunday 20 Sep.
- All reaction tables start at the last close before the release. D0 is the first close after it, +5 is the fifth observed session after D0, both simple cumulative %. USDCNH uses 17:00 New York, CSI 300 uses 15:00 Shanghai cash. The Sunday announcement maps to Monday 21 Sep for both. Over Lunar New Year, CSI 300 last closed 13 Feb before 24 Feb 2026. Keeping the observed holiday gap extends C12's eight-day FX cap for this one cash event. Excluding it leaves the other group's CSI 300 D0 at {cell(curtailed.D0, True)} and +5 at {cell(curtailed.D5, True)} (up counts).
- CSI 300 uses index 000300. The 2,189 overlapping Sina closes through 29 Nov 2024 agree with a second cash archive within 0.0051 index point. Two-year control is the ChinaBond government yield to maturity through the prior NY close date for FX and strictly before the Shanghai pre-close date for equities, avoiding same-day valuation timing. All 766 shared two-year marks from 1 Nov 2023 to 30 Nov 2026 agree. The second series supplies two extra valuation dates, 20 Sep and 10 Oct 2026.
- CFTC futures-only 082744 has only two reports in 2024–26, dated 23 and 30 Apr 2024. Neither supplies a released observation within ten days of a pre-event close. CSI 300 has no matching leveraged-fund contract in the TFF tables. Position splits are empty for both assets.

## Estimate quality and definitions

Prior week means the five actual fixes immediately before each release. Holidays can extend that span. The gap is actual USD/CNY central parity minus estimate, multiplied by 10,000. Negative means stronger CNY. The ChinaMoney archive agrees with the separate SAFE-based file on all 719 fix dates and levels through 18 Dec 2026. Neither archive was treated as an independent survey.

- The scan uses a timestamped FinancialJuice estimate before 09:15 SGT when available, then the Reuters estimate reported in the investingLive archive. Historical backfills include some estimates quoted in result headlines. Exact pre-fix publication cannot be certified for every observation. The archive alone yields identical majority assignments.
- There are 149 estimates for 155 prior fixes. Six missing estimates across five holds leave at least three confirmed votes on one side every time. They are never treated as zero. The wire supplies the missing 15 Oct 2026 estimate. On 16 Nov 2026 the tracker estimate matches the previous fix. The 08:22:10 SGT wire implies a gap of +370 pips against the tracker’s −11. Both versions put that hold in the same group.
- Stricter sources require a pre-fix wire or a forecast explicitly marked “expected” in the archived URL. The 20 Jul 2026 hold then lacks a decisive majority. Its 15 Jul quote has a title-error flag. Mean-gap, unanimous and single-fix rows use only complete weeks. On 20 Sep 2024 three fixes were stronger but the mean gap was positive. This single reclassification moves the unusually large CSI 300 +5 outcome between groups.

{table(HEADERS, rows)}

Each entry is median % (down count for USDCNH or up count for CSI 300), last pre-hold close to D0 / +5 as above.

## Date overlap

Every hold with a majority of stronger fixes precedes every other hold in this comparison, so the comparison cannot separate the currency regime from fixing policy. For perspective, USDCNH fell on {prior} earlier holds of both LPRs, 21 Oct 2019 to 20 Dec 2023, measured from the prior 17:00 NY close to D0. Each row below compares that same one-session change on hold days and other NY sessions within the stated dates, removing **all** LPR release sessions from the latter.

{comparison}

USDCNH history, the DXY control, CFTC publication clocks and the C12 state code follow the [shared inputs](README.md). The quote and index sources here are publicly archived secondary copies. No original publisher page outside the allowlist was queried.
"""
    (CODE / 't06_audit.md').write_text(note)


def main():
    verify()
    sources()
    rates, holds = releases()
    groups, now = fixing_panel(holds)
    prices, y = markets()
    fx, state = reactions('USDCNH', prices['USDCNH'], y, groups)
    equity, _ = reactions('CSI300', prices['CSI300'], y, groups)
    assert not now.majority and now.stronger == 1 and now.mean_pips == 68
    comparable = fx[(~fx.majority) & fx.w.gt(0)]
    assert len(fx) == 31 and hits(fx.D0) == '25/31' and hits(comparable.D0) == '4/4'
    draw(fx, equity)
    audit(fx, equity, groups, prices, rates, holds)
    rows = summary_rows(fx, equity, [('≥3 stronger', fx.majority), ('Other · current', ~fx.majority)])
    body = f"""**Only Thursday's fix was stronger** in the five fixes of 14–18 Dec. USD/CNY fixed {now.mean_pips:.0f} pips above estimates on average. Forex Factory and Myfxbook on 18 Dec both showed unchanged 1y / 5y LPR forecasts of 3.00% / 3.50% for 21 Dec.

{table(HEADERS, rows)}

Median % (directional count) from the last pre-hold close to the first following close and five sessions beyond it. USDCNH uses NY 17:00, CSI 300 Shanghai cash. The D0 FX medians differ by less than 1 bp. All 19 holds with ≥3 stronger fixes came in Jan 2024–Nov 2025, the other 12 in Dec 2025–Nov 2026. The split confounds fixing policy with the market regime.

USDCNH rose {state.w:.2f}% from 11 to 18 Dec. In the current group it fell {hits(comparable.D0)} on D0 after up weeks and {hits(comparable.D5)} through +5. The two prior weeks with exactly one stronger fix gave opposite D0 moves. [Fix dates, definition checks and sources](code/t06_audit.md)."""
    publish('06', title='China LPR holds · 21 Dec',
            body=body,
            headline='USDCNH fell from the prior NY close to D0 on 25/31 days when both LPRs held, Jan 2024–Nov 2026. '
                     'The median was −0.09% both with and without ≥3 stronger fixes in the preceding five.',
            n=len(fx), caveat='The groups split completely by date at Dec 2025. Only one of five fixes beat estimates on 14–18 Dec 2026.',
            assets=list(ASSETS),
            wanted=['China · Direct ChinaMoney, PBoC and Reuters/investingLive archives are outside the allowlist. '
                    'AllRates moved its fixing table behind registration. Missing dated estimates before 2024 and '
                    'six in the five-fix windows. No current offshore RMB TFF series.'])


if __name__ == '__main__':
    main()
