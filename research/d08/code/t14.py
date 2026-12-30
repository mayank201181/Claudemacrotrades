"""14. Calendar-day holiday IV snapshots and the first regular January bar.

Run python code/t14.py after the D08 shared market build. The Brent panel
comes from t05_inputs.py. No comparison uses a subsequent IV observation.
"""
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

from common import (BRICK, GREY, NAVY, TEAL, chart, finish, fmt, publish, record,
                    states, table)
from sources import CODE, END
from t14_inputs import ASSETS, IV, RBA, acquire, january_bar, market, marks

DEC = 'RV'
DIFF = 'RV minus IV'
PAIRED = 'Matched RV'
CC, SIZE, GAP, MOVE = 'Close %', 'Abs close %', 'Open %', 'Abs open %'
TITLE = 'Holiday volatility and the first January session'
YEARS = range(2000, 2026)


def rms(series):
    return np.sqrt(series.pow(2).mean())


def calendar_vol(r, start, days):
    part = r.loc[start + pd.Timedelta(days=1):start + pd.Timedelta(days=days)]
    assert len(part) and part.notna().all()
    return part.index[-1], np.sqrt(365 / days * part.pow(2).sum())


def history(a, iv, short):
    x, r, bars, roll = market(a)
    z = states(a, px=x)
    assert z.index[-1] == END
    ref = z.iloc[-1].copy()
    winter, first = [], []
    for y in YEARS:
        pre = x.loc[:f'{y}-12-23'].index[-1]
        holiday = r.loc[f'{y}-12-24':f'{y}-12-31']
        event, end = holiday.index[[0, -1]]
        jan = x.loc[f'{y+1}-01'].index[0]
        assert holiday.notna().all() and 3 <= len(holiday) <= 6
        assert 21 <= pre.day <= 23 and end.day >= 29 and 2 <= jan.day <= 5
        assert pre < event <= end < jan <= END and not roll.at[end]
        assert x.loc[pre:jan].index.tolist() == [pre, *holiday.index, jan]
        rv = rms(holiday) * np.sqrt(252)
        term = iv.get(pre, np.nan)
        lag_date = iv.index[iv.index.searchsorted(pre) - 1] if pre > iv.index[0] else pd.NaT
        if pd.notna(lag_date) and (pre - lag_date).days > 4:
            lag_date = pd.NaT
        lag_iv = iv.get(lag_date, np.nan)
        front = short.get(pre, np.nan)
        short_days = 9 if a == 'ES' else 7
        short_end, short_rv = calendar_vol(r, pre, short_days)
        month_end, month_rv = calendar_vol(r, pre, 30)
        obs = dict(**z.loc[pre].to_dict(), dec_year=y, event=event, start=pre, exit=end,
                   context=f'to {end:%d %b} · {len(holiday)} returns', sessions=len(holiday),
                   dates=' '.join(holiday.index.strftime('%Y-%m-%d')), exit_level=x.at[end],
                   roll_count=int(roll.loc[pre:end].sum()), comparison=IV[a], implied=term,
                   lag_date=lag_date, lag_iv=lag_iv, ratio=rv / term,
                   rv_sd=holiday.std(ddof=1) * np.sqrt(252),
                   rv_elapsed=np.sqrt(365 / (end-pre).days * holiday.pow(2).sum()),
                   rv_previous=rms(r.loc[:pre].tail(len(holiday))) * np.sqrt(252),
                   rv30_last=month_end, rv30=month_rv, short_iv=front,
                   short_days=short_days if np.isfinite(front) else np.nan,
                   short_last=short_end if np.isfinite(front) else pd.NaT,
                   short_rv=short_rv if np.isfinite(front) else np.nan)
        if a == 'ES':
            prior_volume = bars.volume.loc[:pre].tail(20)
            holiday_volume = bars.volume.loc[holiday.index]
            assert prior_volume.notna().all() and holiday_volume.gt(0).all()
            obs.update(holiday_volume=holiday_volume.mean(),
                       typical_volume=prior_volume.median(),
                       volume_ratio=holiday_volume.mean()/prior_volume.median())
        obs.update({DEC: rv, PAIRED: rv if np.isfinite(term) else np.nan, DIFF: rv - term})
        winter.append(obs)
        bar = january_bar(a, x, bars, end, jan)
        close = 100 * (x.at[jan] / x.at[end] - 1)
        assert np.isclose(100 * np.expm1(r.at[jan] / 100), close)
        gap = bar.pop('open_pct', np.nan)
        row = dict(**z.loc[end].to_dict(), dec_year=y, event=jan, start=end, exit=jan,
                   context=jan.strftime('%a'), exit_level=x.at[jan], **bar)
        if a == 'ES':
            row.update(jan_volume=bars.at[jan, 'volume'],
                       jan_ratio=bars.at[jan, 'volume']/obs['holiday_volume'])
        row.update({CC: close, SIZE: abs(close), GAP: gap, MOVE: abs(gap)})
        first.append(row)
    w, j = pd.DataFrame(winter), pd.DataFrame(first)
    assert len(w) == len(j) == len(YEARS)
    assert w.exit.equals(j.pre) and w.exit_level.equals(j.level)
    assert w.implied.notna().sum() == [16, 11, 21, 18, 19, 26][ASSETS.index(a)]
    assert j[GAP].notna().sum() == [22, 22, 22, 26, 21, 26][ASSETS.index(a)]
    assert (w.loc[w.implied.notna(), 'lag_date'] < w.loc[w.implied.notna(), 'pre']).all()
    ref['iv_now'] = iv.get(END, np.nan)
    ref['short_now'] = short.get(END, np.nan)
    ref['comparison'] = IV[a]
    if a == 'ES':
        # 23 Dec after two more closes. The minimum sample variance occurs when
        # both unknown returns equal the remaining 18-observation mean.
        v = r.rolling(20).std() * np.sqrt(252)
        h = r.tail(18)
        ref['rv20_floor'] = np.sqrt(252 * ((h-h.mean())**2).sum() / 19)
        ref['median_ceiling'] = np.median([*v.tail(251), np.inf])
        assert ref.rv20_floor > ref.median_ceiling
        assert np.isclose(ref.rv, v.iloc[-1] / v.shift().tail(252).median())
    return w, j, ref


def register(a, w, j, ref):
    label = IV[a].rstrip('*')
    proxy = ' proxy' if IV[a].endswith('*') else ''
    dec = (f'Last close before 24 Dec through last close by 31 Dec, 2000–25. '
           f'Annualized RMS daily log returns in vol points. Matched RV requires a same-date '
           f'{label}{proxy} on the prior close, as do RV minus IV and nearest rows.')
    jan = ('Last Dec close to first regular Jan close or open, 2001–26, in %. '
           'Nearest rows require both. See the measurement note for bar sources.')
    outcomes = [DEC, PAIRED, DIFF] if w.implied.isna().any() else [DEC, DIFF]
    record('14', a, w, ref, outcomes, dec, label=f'{a} · holiday')
    record('14', a, j, ref, [CC, SIZE, GAP, MOVE], jan, label=f'{a} · January')


def f(x):
    if not np.isfinite(x):
        return '—'
    result = Decimal(str(round(float(x), 9))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return str(result).replace('-', '−')


def q(x, *levels):
    return ' / '.join(f(v) for v in x.quantile(list(levels)))


def pair(x, y):
    return f'{f(x)} / {f(y)}'


def cell(x):
    return f'{f(x.median())} ({x.count()})'


def under(x, y):
    mask = x.notna() & y.notna()
    return f'{(x[mask] < y[mask]).sum()}/{mask.sum()}'


def matched(w):
    return w.dropna(subset=['implied'])


def short_table(winter, first):
    rows = []
    for a in ASSETS:
        w, j = matched(winter[a]), first[a]
        high, low = w.loc[w.rv > 1, DEC], w.loc[w.rv <= 1, DEC]
        rows.append([a, IV[a], pair(w[DEC].median(), w.implied.median()),
                     under(w[DEC], w.implied), cell(high) + ' / ' + cell(low),
                     q(j[MOVE], .5, .9) + f' ({j[MOVE].count()})', q(j[SIZE], .5, .9)])
    return table(['Market', 'IV', 'RV / IV', 'RV < IV', 'RV high / low (n)',
                  'Jan open (n)', 'Jan close (26)'], rows)


def details(winter, first, refs, audit):
    main, alt, near, dist, dates, live, paired = [], [], [], [], [], [], []
    for a in ASSETS:
        b, j = winter[a], first[a]
        w = matched(b)
        span = f'{w.dec_year.min()}–{w.dec_year.max()}'
        main.append([a, cell(b[DEC]), span, len(w), f'{w.sessions.min()}–{w.sessions.max()}',
                     f(w.ratio.median()), f(w[DIFF].median()), pair(rms(w[DEC]), rms(w.implied))])
        alt.append([a, under(w[DEC], w.implied), under(w.rv_sd, w.implied),
                    under(w.rv_elapsed, w.implied), under(w[DEC], w.lag_iv),
                    under(w[DEC], w.rv_previous), under(w.rv30, w.implied)])
        s = w.dropna(subset=['short_iv'])
        if len(s):
            near.append([a, f'{s.dec_year.min()}–{s.dec_year.max()}', int(s.short_days.iloc[0]),
                         pair(s.short_iv.median(), s.implied.median()),
                         under(s[DEC], s.short_iv), under(s.short_rv, s.short_iv),
                         pair(rms(s.short_rv), rms(s.short_iv))])
        for k, label in [(GAP, 'Open'), (CC, 'Close')]:
            x = j.set_index('event')[k].dropna()
            top = x.abs().idxmax()
            dist.append([a, label, len(x), ' / '.join(fmt(v) for v in x.quantile([.1, .5, .9])),
                         q(x.abs(), .25, .5, .75, .9), int(x.abs().ge(1).sum()),
                         f'{fmt(x.loc[top])} on {top:%d %b %Y}'])
        valid = j.dropna(subset=[MOVE])
        paired.append([a, len(valid), q(valid[MOVE], .5, .9), q(valid[SIZE], .5, .9),
                       int((valid[SIZE] > valid[MOVE]).sum())])
        ref = refs[a]
        live.append([a, IV[a], f(ref.iv_now), f(ref.short_now), f(ref.rv),
                     fmt(ref.net / 1000, 1), f(ref.pctile)])
        two = j.event.dt.day.eq(2)
        dates.append([a, ' / '.join(str(j.event.dt.day.eq(d).sum()) for d in (2, 3, 4, 5)),
                      q(j.loc[two, SIZE], .5, .9), q(j.loc[~two, SIZE], .5, .9),
                      q(j.excursion_pct, .5, .9) + f' ({j.excursion_pct.count()})'])
    es = winter['ES'].dropna(subset=['short_iv'])
    one = es.loc[es.dec_year == 2018].iloc[0]
    high = winter['ES'].loc[winter['ES'].rv.gt(1)]
    gold = first['Gold']
    diff = (gold.bar_cc_pct - gold[CC]).abs() * 100
    other = gold[SIZE].copy()
    other.loc[gold.dec_year == 2006] = 0
    return [
        '# Holiday volatility and January reopens',
        '[Scan](../stands_out.md) · [Prior states and nearest comparisons](t14_states.md) · '
        '[Annual observations](t14_events.csv) · [Input receipts](t14_sources.csv) · '
        '[Shared marks](market_sources.csv) · [Brent contracts](t05_sources.csv)',
        '## 21 December 2026 snapshot',
        'The final pre-holiday quotes are still ahead. These latest closing marks are for '
        'orientation. A dash means no current mark. Short IV is VIX9D. The 20-session RV ratio '
        'uses its preceding 252 estimates. CFTC contracts in thousands and three-year net '
        'percentiles use the 16 December report released on 18 December. Gold and Brent use '
        'managed money, FX and ES use leveraged funds. USDJPY net refers to the yen contract.',
        table(['Market', 'Comparison', 'IV', 'Short IV', 'RV ×', 'Net k', 'Rank %'], live),
        'Stars denote proxies. See the instrument notes below. The elevated ES percentile '
        'reflects a small short against its own history. The aggregate is still net short.',
        f'With two more closes through 23 December, the minimum possible 20-session ES RV '
        f'is {f(refs["ES"].rv20_floor)} vol. Set the two unknown log returns to the mean of '
        'the 18 retained observations to minimize the sample variance. The greatest possible '
        f'trailing median is {f(refs["ES"].median_ceiling)}, using the latest 251 estimates '
        'and one additional observation above all of them. This fixes the high-RV split '
        'conditional on unchanged bar histories. In that state, 24–31 December ES RV trailed '
        f'the prior VIX in {under(high[DEC], high.implied)} turns. Their RMS levels were '
        f'{pair(rms(high[DEC]), rms(high.implied))} vol.',
        '## How much of the variance showed up before New Year?',
        'Each year starts at the last observed close before 24 December. Include each log return '
        'ending on an observed session from 24 through 31 December. Holiday RV is the square root '
        'of 252 times the mean squared daily log return, in vol points. No zeroes on closed days. '
        'The first RV column uses all 2000–25 turns. Everything to its right uses same-date '
        'pre-window IV matches only. The final column takes the square root of the equal-year '
        'mean of squared annualized volatilities, so large moves carry more weight.',
        table(['Asset', 'All RV median (n)', 'Paired Dec', 'n', 'Daily returns',
               'Median RV/IV', 'Median RV minus IV', 'RMS RV / IV'], main),
        'Each entry below counts years when the left quantity fell below the comparator. '
        'The SD column uses the sample standard deviation of the same log returns times √252. '
        'Elapsed RV uses 365 divided by calendar days from the prior close to the final December '
        'close times the sum of squared returns, then takes the square root. Lag IV uses the previous '
        'available IV observation within four calendar days, guarding against index closes later '
        'than the futures mark. Prior RV uses the same number of daily returns ending at the prior '
        'close. The last column covers the next 30 calendar days from that close, including returns '
        'ending by day 30 and annualizing the sum of squares by 365/30. It only approximates '
        'actual option expiry conventions.',
        table(['Asset', 'RV < IV', 'SD < IV', 'Elapsed < IV', 'RV < lag IV',
               'RV < prior RV', '30d RV < IV'], alt),
        '## What the front end already discounts',
        'On the last close before 24 December, take the same day’s 1-week ATM FX mark or 9-day '
        'SPX index VIX9D and compare with the 1-month mark. Short RV is calculated from all '
        'returns ending in the next 7 or 9 calendar days, using 365/7 or 365/9. The short window '
        'can finish before 31 December or reach January. Each table cell uses the years shown. '
        'Index histories can contain backfilled values. All comparisons are descriptive, with '
        'no execution prices, hedge costs, smile or implied-volatility path.',
        table(['Market', 'Dec years', 'Days', 'Median short / 1m IV', 'Holiday RV < short',
               'Short RV < short', 'Short RMS RV / IV'], near),
        f'For ES in 2018 the nine days after {one.pre:%d %b} delivered {f(one.short_rv)} calendar vol '
        f'against {f(one.short_iv)} VIX9D. That year supplied '
        f'{one.short_rv**2 / es.short_rv.pow(2).sum():.0%} of the squared nine-day RV total in '
        f'{len(es)} Decembers. On the wider 24–31 December session clock the respective RMS '
        f'levels were {f(rms(es[DEC]))} and {f(rms(es.short_iv))}.',
        f'**Holiday participation.** From 2000 to 2025, mean daily ES=F volume on 24–31 December '
        f'was a median {winter["ES"].volume_ratio.median():.0%} of the median across the prior 20 '
        f'sessions, below that reference in {int(winter["ES"].volume_ratio.lt(1).sum())}/26 turns. '
        f'The first regular January session printed a median {f(first["ES"].jan_ratio.median())}× '
        'that holiday mean (n=26). Early closes and contract rolls affect these totals. Volume '
        'measures participation. Depth was unavailable.',
        '## Opening discontinuity and first-session move',
        'January 2001–26. Simple % change from the last December close to the first regular '
        'January session open or close, separately. An open means the vendor’s first bar price '
        'and can reflect overnight trading after settlement. In FX it is a broker quote. '
        'Quantiles use linear interpolation. The largest absolute observation keeps its sign.',
        table(['Asset', 'To', 'n', 'Signed p10 / 50 / 90', 'Absolute p25 / 50 / 75 / 90',
               'Abs ≥1%', 'Largest %'], dist),
        'Restricting both columns to the same years avoids comparing different eras. '
        'Both columns show absolute percentage moves. The last column counts larger moves by '
        'the close than at the open.',
        table(['Market', 'Same years n', 'Open p50 / 90', 'Close p50 / 90', 'Larger by close'], paired),
        'First regular close by date and absolute move in %. The last column uses the larger '
        'absolute move to the session high or low from the bar source’s prior close. A settlement '
        'can conceal a material intraday excursion. The p90 here depends on just a few sessions.',
        table(['Asset', '2 / 3 / 4 / 5 Jan counts', '2 Jan close p50 / 90', 'Other close p50 / 90',
               'High or low p50 / 90 (n)'], dates),
        '## Market clocks and proxy limits',
        '- **FX** uses New York 17:00 session dates, excluding 25 December and 1 January. '
        'Through 2004 the close uses the last timed quote in the 16:00 hour. From 2005 the '
        'historical outcomes use OANDA. Opening observations start in January 2005, using the '
        'timed December 2004 base for that first bar. USDJPY is yen per dollar.',
        '- **Gold** uses GC=F closes. The first-session OHLC check uses a separate gold futures '
        'archive with its own December base through January 2025, then GC=F. Generic contract '
        'selection can differ. The median absolute difference between the two close returns '
        f'is {f(diff.median())} bp across {len(diff)} pairs. On 2 January 2007 GC=F repeats '
        'the full prior OHLCV, the February archive lacks a settlement and the CMES calendar '
        'flags a national day of mourning. The alternate bar had a range but unchanged close. '
        f'Using that zero instead of the fresh 3 January close gives p50 / p90 of '
        f'{q(other, .5, .9)}% over the same 26 turns.',
        '- **Brent** uses the [topic 5](t05_inputs.py) nearby strip. Each daily return divides '
        'the current first contract by its price on the prior day, using the prior second leg '
        'when delivery changes. The pre-event state uses quoted CO1. Historical expiry mapping '
        'is approximate. Brent05 and Brent16 opening bars from January 2006 have matching prior '
        'and current closes. Earlier years lack a paired open. **ES** uses ES=F OHLC. '
        'Both ES and GC generic histories can contain roll effects.',
        '- **One-month IV.** EURUSD and USDJPY use explicitly labelled 1MATM observations '
        'from the RayOlogy archive. EURUSD uses the Kevin Chang ATM_1M file from January 2016. '
        'All 1,423 common dates agree. These are public historical exports with unspecified fixing '
        'times. None of the FX sources supplies a live 21 December 2026 quote.',
        '- **Proxy comparisons.** Direct one-month observations have n=0 for AUDUSD, GC, '
        'Brent and ES. The AUD currency IV history omits tenor and strike. The checks below '
        'compare its companion currency series with labelled ATM tenors over 2010 to June 2021. '
        'The 1m match supports the inference for AUD, which remains unverified. GVZ uses GLD '
        'options, OVX uses USO options with WTI exposure and VIX uses SPX options. The three '
        '30-day indices differ from single-strike futures IV, with particular basis risk for Brent.',
        table(['Companion series', 'Named quote', 'Daily n', 'Correlation', 'Median abs vol gap'], audit),
        'December conditioning ends at the final close before 24 December. January conditioning '
        'ends at the last December close. Comparisons to 21 December 2026 are provisional for both. '
        'Refresh after the 23 December and 31 December closes. 2 January is a Saturday in 2027. '
        'Use the first regular session expected on Monday 4 January, even where trading begins '
        'the prior evening.',
        f'The [RBA’s February 2019 review]({RBA}) identifies thin holiday liquidity and stop-loss '
        'orders as potential amplifiers in FX. Its 3 January Asian episode illustrates the mechanism. '
        'The 09:36 Sydney move was at 17:36 on 2 January New York time, after the first '
        '17:00 close. ES shows reduced holiday participation. Gold and Brent story unknown.'
    ]


def plot(winter, first):
    fig, left = chart('Holiday volatility and the size of the January move',
                      'Daily returns ending 24–31 Dec vs IV at the final prior close, 2000–25. '
                      'January moves from the last December close.', height=4.8)
    left.set_position([.155, .205, .355, .525])
    right = fig.add_axes([.592, .205, .366, .525])
    for ax in (left, right):
        ax.set_ylim(5.6, -.6)
        ax.set_yticks(range(len(ASSETS)))
        ax.grid(axis='x', linewidth=.6)
        ax.grid(axis='y', linewidth=.6)
        ax.tick_params(pad=6, labelsize=9)
    left.set_xlim(0, 2.1)
    left.set_xticks([0, .5, 1, 1.5, 2], ['0', '0.5×', '1×', '1.5×', '2×'])
    left.set_yticklabels([f'{a}  ({len(matched(winter[a]))})' for a in ASSETS])
    left.axvline(1, color=NAVY, linewidth=1, linestyle=(0, (4, 3)))
    right.set_xlim(0, 4.95)
    right.set_xticks(range(5), [f'{k}%' for k in range(5)])
    right.set_yticklabels([])
    for i, a in enumerate(ASSETS):
        ratios = matched(winter[a]).ratio
        assert ratios.min() >= 0 and ratios.max() < 2
        for sample, color in [(ratios[ratios < 1], '#5a9d9b'), (ratios[ratios >= 1], BRICK)]:
            left.scatter(sample, [i] * len(sample), marker='|', color=color, s=132, lw=1.3)
        left.scatter([ratios.median()], [i], marker='D', color=NAVY, s=41,
                     edgecolors='white', linewidths=.8, zorder=3)
        x1, x2 = first[a][[MOVE, SIZE]].quantile(.9)
        assert 0 < x1 < x2 < 4.6
        right.plot([x1, x2], [i, i], lw=2.8, color='#abc7c7')
        right.scatter([x1], [i], color='white', edgecolors=TEAL, s=39, lw=1.7, zorder=3)
        right.scatter([x2], [i], color=NAVY, s=39, zorder=3)
        right.text(x2 + .12, i, f(x2), va='center', fontsize=8.8, weight='bold')
    for ax, headline, sub in [
        (left, 'Holiday RV ÷ IV', 'Diamond marks median. Rust ticks exceed IV.'),
        (right, 'First regular January session', 'Absolute p90 at open ○ and close ●')]:
        ax.text(0, 1.18, headline, fontsize=10.4, weight='bold', transform=ax.transAxes)
        ax.text(0, 1.065, sub, fontsize=8.6, color=GREY, transform=ax.transAxes)
    finish(fig, '14', 'Left n in brackets. EUR and JPY use 1m ATM. AUD tenor inferred. Gold, Brent and ES '
           'use GVZ, OVX and VIX proxies. Right n=26 closes. Opens cover 22 FX, 21 Brent and '
           '26 gold and ES turns. The 2027 first regular session is expected on 4 January.')


def main():
    acquire()
    implied, short, audit = marks()
    winter, first, refs = {}, {}, {}
    for a in ASSETS:
        w, j, ref = history(a, implied[a], short.get(a, {}))
        register(a, w, j, ref)
        winter[a], first[a], refs[a] = w, j, ref
    plot(winter, first)
    notes = details(winter, first, refs, audit)
    (CODE / 't14_measurement.md').write_text('\n\n'.join(notes) + '\n')
    w, j, ref = winter['ES'], first['ES'], refs['ES']
    recent = w.dropna(subset=['short_iv'])
    assert under(w[DEC], w.implied) == '24/26'
    assert under(recent.short_rv, recent.short_iv) == '14/15'
    body = f"""**Keep ES convexity through Monday 4 January.** ES holiday RV ran below VIX in 24/26 turns. At the 21 Dec close VIX9D already traded at {f(ref.short_now)} vs {f(ref.iv_now)} VIX, with 20-day ES RV at {f(ref.rv)}× its trailing median. Over the nine calendar days after the last close before 24 Dec in 2011–25, ES undershot VIX9D 14/15 times. One jump year, 2018, left RMS vol at {f(rms(recent.short_rv))} vs {f(rms(recent.short_iv))} implied.

2000–25. Median annualized RV (√252 × RMS of daily log returns ending 24–31 Dec) and IV at the last prior close, matched years only. High / low splits RV by prior 20-day vol above / at or below its one-year median (ES 2000 unavailable). January shows absolute % p50 / p90 from the last December close to the first regular session’s open and close.

{short_table(winter, first)}

\\* AUD tenor inferred. GVZ on GLD, OVX on WTI-linked USO and VIX on SPX are 30-day proxies. No live FX IV. [Dates, tails and quote checks](code/t14_measurement.md)

ES stays in the high-RV group even with two quiet closes. Only price a short 31 Dec iron fly if post-PCE expiry vol exceeds that group’s {f(rms(w.loc[w.rv.gt(1), DEC]))} holiday RMS (n=9). Risk one wing width less credit to earn the credit.

**Mechanism.** Mean ES volume on 24–31 Dec was a median {w.volume_ratio.median():.0%} of the prior 20-session median (n=26). [RBA, Feb 2019]({RBA}) links thin New Year FX liquidity to amplified stop flows. Gold and Brent story unknown."""
    headline = (f'ES daily RV over 24–31 Dec trailed pre-window VIX in 24/26 turns. '
                f'From the final Dec close, first January absolute p90 was '
                f'{f(j[MOVE].quantile(.9))}% at the open and {f(j[SIZE].quantile(.9))}% by the close.')
    caveat = 'VIX prices 30-day SPX variance. A short December window misses January risk.'
    wanted = [
        'Holiday IV · Direct dated one-month AUDUSD, gold, Brent and ES option histories, '
        'longer USDJPY coverage and live FX marks. Cboe histories redirected outside the allowlist, '
        'Yahoo EVZ, JYVIX and EUVIX returned 404 and FRED EVZCLS returned 503. '
        'Historical currency IV and ETF or index proxies are separate comparisons.'
    ]
    publish('14', TITLE, body, headline, len(w), caveat, ASSETS, wanted=wanted)


if __name__ == '__main__':
    main()
