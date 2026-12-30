"""D07 USD/RMB. Run from research/d07 after sources.py and markets.py.

The seasonal calendar and adverse excursion conventions reproduce D06 t01.py
at c1de7ecf. The remarks screen is new. Its manual labels are in t01_review.csv.
"""
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from common import CODE, END, INK, TEAL, BRICK, chart, finish, fmt, price, publish, record, states, table
from markets import ohlc
from t01_archive import quotes, receipts, scan

TITLE = 'USDCNH year-end and official appreciation remarks'
SEASON = ('2011–25 USDCNH, cumulative % from the last NY close before 22 Dec to the last on or before '
          '30 Dec (Dec, 4–7 observed sessions) and the first January close (Jan, 6–9). '
          'The 2026 reference is provisional through Friday 18 Dec.')
SPEECH = ('USD/RMB cumulative % from the last observed close strictly before the report date to '
          '5 and 20 observed closes after D0, the first close on or after that date. '
          'The reference is offshore on 18 Dec 2026 before the 20 Dec report.')
CASES = ('bank', 'wider', 'action')
MA = {0.: 'B', 1.: 'A'}
GROUPS = [('BBD', 'Below both · down'), ('ABD', 'Above 200 · down'),
          ('AAU', 'Above both · up')]
POLICY = ['Plus5', 'Plus20']


def stamp(date):
    return pd.Timestamp(date).strftime('%d %b %Y').lstrip('0')


def pct(value, digits=2):
    return fmt(value, digits) + '%' if pd.notna(value) else '—'


def state_key(r):
    return (MA.get(r.ma200, '?') + MA.get(r.ma50, '?')
            + ('U' if r.m > 0 else 'D' if r.m < 0 else 'F'))


def with_controls(pair, px, early):
    z = states(pair, px=px, local=early)
    y = price('US2Y')
    for n in [5, 21]:
        z[f'y{n}_start'] = z.ydate.map(y.index.to_series().shift(n))
    z['pair'] = pair
    z['state_200_50_21'] = z.apply(state_key, axis=1)
    return z


def year_end(x, z):
    bars = ohlc('USDCNH')
    dxy = price('DXY')
    rows = []
    for year in range(2011, 2026):
        event = pd.Timestamp(year, 12, 22)
        i = x.index.searchsorted(event) - 1
        j = x.index.searchsorted(pd.Timestamp(year, 12, 30), side='right') - 1
        k = x.index.searchsorted(pd.Timestamp(year + 1, 1, 1))
        pre, dec, jan = x.index[[i, j, k]]
        assert pre.year == dec.year == year and jan.year == year + 1
        assert pre.month == dec.month == 12 and jan.month == 1
        r = z.iloc[i]
        assert r.pre == pre and r.ma200 == int(r.level > x.iloc[i-199:i+1].mean())
        assert r.ma50 == int(r.level > x.iloc[i-49:i+1].mean())
        # Use bars in the exact closing-price sample. Omit the entry day's range.
        path = bars.loc[x.index[i+1:j+1]]
        assert path.volume.gt(0).all() and path.index[0] > pre and path.index[-1] == dec
        assert np.isclose(bars.at[pre, 'close'], r.level)
        rows.append(dict(r, event=event, year=year, clock='NY 17', context=f'to {dec:%d %b} / {jan:%d %b}',
                         Dec_end=dec, Jan_end=jan, Dec_sessions=j-i, Jan_sessions=k-i,
                         Dec_level=x.loc[dec], Jan_level=x.loc[jan],
                         Dec=100*(x.loc[dec]/r.level-1), Jan=100*(x.loc[jan]/r.level-1),
                         Dec_high=100*(path.high.max()/r.level-1), Dec_low=100*(path.low.min()/r.level-1),
                         Dec_DXY=100*(dxy.at[dec]/dxy.at[pre]-1),
                         earlier_state=z.iloc[i-1].state_200_50_21, earlier_pre=z.index[i-1]))
    d = pd.DataFrame(rows)
    assert len(d) == 15 and d.pre.is_unique
    assert (d.Dec_sessions.min(), d.Dec_sessions.max(), d.Jan_sessions.min(), d.Jan_sessions.max()) == (4, 7, 6, 9)
    assert d.Dec_high.ge(d.Dec-1e-7).all() and d.Dec_low.le(d.Dec+1e-7).all()
    assert (d.ma50.eq(1) == d.m.gt(0)).all()
    assert set(d.state_200_50_21) == {k for k, _ in GROUPS}
    t = z.iloc[-1].copy()
    assert t.pre == END and t.state_200_50_21 == 'BAU'
    # A one-observation update solves P=(sum of n-1 old marks + P)/n.
    t['cross200'], t['cross50'] = x.tail(199).mean(), x.tail(49).mean()
    t['base21_date'], t['base21'] = x.index[-21], x.iloc[-21]
    assert t.cross50 < t.base21 < t.level < t.cross200
    ranking = record('01', 'USDCNH', d, t, ['Dec', 'Jan'], SEASON, label='USDCNH · D06 year-end calendar')
    assert len(ranking) == 7
    return d, t


def reaction(label, stamp_day, streams):
    event = pd.Timestamp(stamp_day)
    source = 'onshore' if event.year < 2010 else 'offshore' if event.year == 2010 else 'NY'
    x, z, clock = streams[source]
    i = x.index.searchsorted(event)
    assert i > 0 and i+20 < len(x) and x.index[i-1] < event <= x.index[i]
    r = z.iloc[i-1]
    result = dict(r, event=event, clock=clock, decision=label.decision, speaker=label.speaker_or_subject,
                  archive=label.archive, locator=label.locator, report_day=label.source_day,
                  context=f'{r.pair[-3:]} · {label.speaker_or_subject}')
    for field, n in [('D0', 0), ('Plus5', 5), ('Plus20', 20)]:
        result[field+'_end'] = x.index[i+n]
        result[field+'_level'] = x.iloc[i+n]
        result[field] = 100*(x.iloc[i+n]/r.level-1)
    return result


def events(review, target, on, off, x, z):
    streams = {'onshore': (on, with_controls('USDCNY', on, True), 'CFETS daily'),
               'offshore': (off, with_controls('USDCNH', off, True), 'Eastmoney daily'),
               'NY': (x, z, 'NY 17')}
    selected = review[review.decision.isin(CASES)]
    d = pd.DataFrame([reaction(a, a.event_day, streams) for a in selected.itertuples()])
    assert d.pre.is_unique and d.Plus20_end.lt(END).all()
    core = d[d.decision.eq('bank')]
    lens = d[~d.decision.eq('action')]
    assert len(core) == 1 and len(lens) == 6 and lens.m.lt(0).all()
    assert d.loc[d.event.dt.year.lt(2010), 'pair'].eq('USDCNY').all()
    assert d.loc[d.event.dt.year.ge(2010), 'pair'].eq('USDCNH').all()
    record('01', 'USDCNH', core, target, POLICY, SPEECH +
           ' One explicit PBoC attribution in a wire headline. Early CNH has no 200-session mean. '
           'A single observation cannot support distance ranking.', label='USDCNH · bank-attributed endorsement')
    ranked = record('01', 'USD/RMB', lens, target, POLICY, SPEECH +
                    ' Sensitivity only. The same bank case plus five weaker attributions or conditional remarks. '
                    'CNY before 2010 and CNH thereafter. Different regimes, mixed clocks and limits on speaker rank. '
                    'See the review before comparing.', label='USD/RMB · broader language and attribution check')
    assert len(ranked) == len(lens)
    record('01', 'USD/RMB', d[d.decision.eq('action')], target, POLICY, SPEECH +
           ' The only historical observation is the 2005 onshore CNY reset. Its return includes the revaluation. '
           'Excluded from both remarks samples.', label='USD/RMB · separate policy action')
    label = next(review[review.decision.eq('bank')].itertuples())
    alt = reaction(label, label.source_day, streams)
    alt['decision'] = 'alternate day for same bank report'
    pd.DataFrame([alt]).to_csv(CODE/'t01_clock.csv', index=False, date_format='%Y-%m-%d', float_format='%.10g')
    return d, pd.Series(alt)


def cell(data, field):
    a = data[field]
    return f'{(a < 0).sum()}/{len(a)} · {pct(a.median())}' if len(a) else '—'


def seasonal_table(years, t):
    labels = [(t.state_200_50_21, '**Below / above / up · Fri**'),
              ('BBD', 'Below / below / down'), ('ABD', 'Above / below / down'), ('AAU', 'Above / above / up')]
    rows = []
    for key, name in labels:
        g = years[years.state_200_50_21.eq(key)]
        rows.append([name, len(g), cell(g, 'Dec'), cell(g, 'Jan')])
    return table(['200d / 50d / 21d', 'n', 'Through 30 Dec', 'First Jan close'], rows)


def figure(years, cases, t):
    fig, left = chart('USDCNH  |  No year-end match for Friday’s mix in 15 years',
                      f'18 Dec 2026 NY   ·   Below the 200-day mean, above the 50-day mean and up {t.m:.2f}% over 21 sessions. '
                      'One NY close to entry.', height=4.75)
    fig.subplots_adjust(left=.07, right=.68, bottom=.24, top=.71)
    right = fig.add_axes([.715, .24, .255, .47], sharey=left)
    right.tick_params(labelleft=False)
    fig.text(.035, .79, 'Year end   /   2011–25', weight='bold', fontsize=10)
    fig.text(.715, .79, 'Three CNH reports', weight='bold', fontsize=10)
    fig.text(.035, .745, '●  Through 30 Dec', color=TEAL, fontsize=9, weight='bold')
    fig.text(.211, .745, '◆  First January close', color=BRICK, fontsize=9, weight='bold')
    fig.text(.715, .745, '●  +5', color=TEAL, fontsize=9, weight='bold')
    fig.text(.79, .745, '◆  +20 sessions', color=BRICK, fontsize=9, weight='bold')
    for ax in (left, right):
        ax.grid(axis='y')
        ax.set_ylim(-1.60, 1.76)
        ax.set_yticks(np.arange(-1.5, 1.1, .5))
        ax.axhline(0, lw=1.0, color=INK)
        ax.tick_params(axis='x', pad=6, labelsize=8)
    left.yaxis.set_major_formatter(FuncFormatter(lambda y, p: f'{y:g}%'.replace('-', '−')))
    left.tick_params(axis='y', labelsize=8)
    order, marks = [], []
    for k, (key, note) in enumerate(GROUPS):
        block = years[years.state_200_50_21 == key]
        start = len(order) + k*.85
        end = start+len(block)-1
        if k != 1:
            left.axvspan(start-.55, end+.55, color='#f1f6f6', zorder=-1)
        left.text((start+end)/2, 1.53, f'{note} ({len(block)})', ha='center', va='center',
                  fontsize=7.8, weight='bold')
        order.extend(block.index)
        marks.extend(start+np.arange(len(block)))
    left.set_xlim(-.7, max(marks)+.7)
    left.set_xticks(marks, [f'’{yr%100:02d}' for yr in years.loc[order].year])
    left.set_xlabel('Grouped by 50d and 200d trend and 21-session direction', labelpad=6, fontsize=8.5)
    chosen = cases[cases.pair.eq('USDCNH')].sort_values('event')
    assert len(chosen) == 3
    right.set_xlim(-.55, 2.55)
    right.axvspan(.55, 1.45, color='#f1f6f6', zorder=-1)
    right.set_xticks(range(3), ['10 Oct ’10\nPace only', '30 Dec ’10\nPBoC', '21 May ’21\nRank unclear'])
    right.text(1, 1.53, 'Strict sample shaded (n=1)', ha='center', va='center', fontsize=7.6)
    for ax, points, early, late in [(left, np.asarray(marks), years.loc[order].Dec, years.loc[order].Jan),
                                    (right, np.arange(3), chosen.Plus5, chosen.Plus20)]:
        offset = .10 if ax is left else .055
        ax.plot([points-offset, points+offset], [early, late], color='#99abae', lw=1.3)
        ax.scatter(points-offset, early, s=41, c=TEAL, marker='o', zorder=3, edgecolors='white', linewidths=.7)
        ax.scatter(points+offset, late, s=29, c=BRICK, marker='D', zorder=4, edgecolors='white', linewidths=.7)
    finish(fig, '01', 'Left uses the last NY close before 22 Dec to the last on or before 30 Dec and the first January close. '
           'Right uses the pre-report close to D0 + 5 and +20. D0 is the first close on or after the report. Negative means stronger CNH.')


def full_calendar(years):
    rows = []
    for r in years.itertuples():
        rows.append([stamp(r.pre), f'{r.level:.5f}', r.state_200_50_21, pct(r.m, 3),
                     f'{r.Dec_end:%d %b} · {r.Dec_sessions}', pct(r.Dec, 3),
                     f'{r.Jan_end:%d %b %Y} · {r.Jan_sessions}', pct(r.Jan, 3),
                     pct(r.Dec_high, 3), pct(r.Dec_DXY, 3)])
    return table(['Entry', 'Spot', 'State', 'Prior 21', 'Dec end · days', 'Dec', 'Jan end · days',
                  'Jan', 'High to Dec', 'DXY to Dec'], rows)


def event_table(cases):
    rows = []
    for r in cases.itertuples():
        label = {'bank': 'Bank', 'action': 'Action', 'wider': 'Wider'}.get(r.decision, 'Clock')
        rows.append([stamp(r.event), f'{label} · {r.speaker}', r.pair[-3:], f'{stamp(r.pre)} · {r.level:.5f}',
                     pct(r.m, 3), r.state_200_50_21, stamp(r.D0_end),
                     f'{stamp(r.Plus5_end)} · {pct(r.Plus5, 3)}',
                     f'{stamp(r.Plus20_end)} · {pct(r.Plus20, 3)}'])
    return table(['Report', 'Status · source', 'Leg', 'Pre close', 'Prior 21', 'State', 'D0', '+5', '+20'], rows)


def audit(years, t, cases, shifted, archive_counts, chart_error, quotes_check):
    under = years[years.state_200_50_21 == 'BBD']
    fallers = years[years.m < 0]
    early = years.earlier_state.eq(t.state_200_50_21).sum()
    b = cases[cases.decision.eq('bank')].iloc[0]
    action = cases[cases.decision.eq('action')].iloc[0]
    lens = cases[~cases.decision.eq('action')]
    official = lens[lens.event.eq('2021-05-21')].iloc[0]
    narrow = years[years.year == 2018].iloc[0]
    crossover = table(['21 Dec NY spot, indicative thresholds', '200d / 50d / 21d', 'Matching entries'],
                      [[f'≤ {t.cross50:.6f}', 'Below / below / down', 8],
                       [f'> {t.cross50:.6f} and < {t.base21:.6f}', 'Below / above / down', 0],
                       [f'= {t.base21:.6f}', 'Below / above / flat', 0],
                       [f'> {t.base21:.6f} and ≤ {t.cross200:.6f}', 'Below / above / up', 0],
                       [f'> {t.cross200:.6f}', 'Above / above / up', 4]])
    headline = f"""# 01 · USDCNH at year end and the strength of the language

[Main scan](../stands_out.md) · [Prior states and nearest setups](t01_states.md) · [Dated observations](t01_events.csv) · [Decision log](t01_review.csv) · [Archive receipts](t01_sources.csv) · [Market receipts](market_sources.csv)

## The date that can change the call

**Friday 18 Dec at 17:00 New York is the last available price.** The 21 Dec NY close falls at 06:00 Singapore on Tuesday 22 Dec. The 20 Dec report is known before entry. Nothing after 18 Dec enters a return, moving average, yield or position.

- USDCNH **{t.level:.5f}**, below the 200-session mean of {t.mean200:.5f} and above the 50-session mean of {t.mean50:.5f}. The change from {stamp(t.m_start)} to {stamp(t.pre)} was {pct(t.m, 3)}. USDCNH moved {pct(t.w)} and DXY {pct(t.dxy5)} over the five marks ending 18 Dec. No fresh CNH leveraged-fund report qualified.
- **Zero matches among 15** at the D06 entry. Measuring the setup one close earlier in each prior year also finds {early}/15. Ignoring the 50-day and monthly filters would import eight below-200 years in which spot was already falling.
- Monday's crossover for an n-session mean equals the average of the latest n−1 marks. Its 21-session base is {stamp(t.base21_date)}. Levels below are rounded, and an exact equality with a mean belongs on the lower side.

{crossover}

A close below both means with a down month requires a move of about {pct(100*(t.cross50/t.level-1))} from Friday. A rally of more than about {pct(100*(t.cross200/t.level-1))} takes USD above both means. The intervening states lack a seasonal comparison.

## Reconstructing D06

{SEASON} Negative returns mean a stronger yuan. The counts below are USD declines / n followed by median cumulative change.

{seasonal_table(years, t)}

- The 50-day and monthly direction filters selected the same years. Among the {len(fallers)} below the 50-day mean and down over 21 sessions, {cell(fallers, 'Dec')} through 30 Dec and {cell(fallers, 'Jan')} into January. In 2018 spot sat just {abs(narrow.level-narrow.mean50)*1e4:.1f} pip below the 50-day mean. The 2014 broker history has multiweek gaps in June and July, so that year's long mean covers extra calendar time.
- **Path risk.** From the session after entry through the Dec endpoint, the high exceeded entry in {under.Dec_high.gt(0).sum()}/8 years below both means. Median adverse move {pct(under.Dec_high.median(), 3)}, maximum {pct(under.Dec_high.max(), 3)}. In {under.Dec.abs().lt(.02).sum()}/8 the final decline was under 2 bp. DXY fell in {under.Dec_DXY.lt(0).sum()}/8 over the same closing dates. This leaves little basis for attributing all of the move to conversion.
- **Possible flow.** Reuters on 29 Dec 2020 tied yuan demand to year-end cash needs and dollar weakness. Its 13 Dec 2021 report cited settlement demand and central bank efforts to limit gains. Exporters selling USD for local cash could transmit to CNH. These reports do not measure offshore flow. See the two rows marked `flow` in the [decision log](t01_review.csv).
- **Watch only.** If Monday closes below {t.cross50:.5f}, a 30 Dec USD put spread would cap losses on a USD rebound. Compare any debit with the small {abs(under.Dec.median())*100:.0f} bp median drop and check the actual expiry cut. A recovery above the 50-day mean or a renewed policy brake would weaken the case. No option premium or fixing survey is inferred from spot.

Codes read **200d / 50d / prior 21 sessions**. A is above, B is at or below, U is up, D is down, F is flat and ? is insufficient history. Both the high and DXY use the Dec window. The high omits the entry bar.

{full_calendar(years)}

## Which comments count

**One historical bank-attributed report, no matched pre-state.** The 2005–26 search required a public statement endorsing gains or their economic benefits, attributed to the central bank or a senior Chinese official. A market forecast, reform, past gain, stability pledge or stronger fix alone fails. The unit is the dated public report. The archive cannot establish the first time the underlying remarks became public.

- **20 Dec 2026, unscored.** A Bloomberg Economics RSS summary at 13:00 SGT cited CCTV on Han Wenxiu supporting the economic benefits of moderate price increases and orderly yuan appreciation. Eastmoney separately identifies his senior role at the central financial and economic affairs office. The summary sets no USD level or pace. FinancialJuice had already flagged a stronger-than-expected fix on 17 Dec at 09:18 SGT, following a reported FX deposit reserve ratio increase on 3 Nov. Market pricing of the weekend news is unobserved at this cut.
- **30 Dec 2010, n=1.** The Reuters headline credits the benefits of a small rise to the central bank. It carries 29 Dec at 18:50 UTC, after midnight Beijing. Use 30 Dec and the 29 Dec close. The bank's full text and publication hour are missing. Using 29 Dec as the event and the 28 Dec close changes the 50-day side and yields {pct(shifted.Plus5)} / {pct(shifted.Plus20)}, versus {pct(b.Plus5)} / {pct(b.Plus20)}. The [clock check](t01_clock.csv) is excluded from counts. The window also spans year end.
- **10 Oct 2010 and 21 May 2021, each n=1, wider only.** Zhou discussed pace and warned against fast revaluation. Reuters on 21 May attributed a call to curb import inflation by letting RMB rise to a bank official of unconfirmed rank. US Treasury’s December 2021 FX report, p 21 note 13, cites Deputy Governor Liu Guoqiang’s two-way message and former official Sheng Songcheng’s 30 May warning. The 31 May FX reserve announcement further clouds the move to {pct(official.Plus20)} by 18 June. BIS WP 446, p 6, also documents a binding CNH conversion quota in October 2010.
- **21 Jul 2005, action only, n=1.** The archived PBoC announcement reset the rate to 8.11 at 19:00 Beijing. The CFETS file reflects the reset on the 21st, so 20 Jul is the last unaffected daily observation available. No pre-release intraday mark on 21 Jul was verified. D0 alone accounts for {pct(action.D0)}. Including the reset would build an official price change into the response.

{SPEECH} The wider comparison contains the bank report and the five rows marked Wider. All {len(lens)} entered with the pair down on the month. All {lens.ma50.count()} available 50-day and all {lens.ma200.count()} available 200-day flags were at or below trend. The month-up side has **n=0** at both horizons. The [state tables](t01_states.md) rank the broader cases separately because the one bank report cannot support a distance estimate. Concurrent news can also move prices over these windows.

{event_table(cases)}

**Same bank report using the archive day, for timing sensitivity only**

{event_table(pd.DataFrame([shifted]))}

## Source checks and coverage

- [Decisions and locators](t01_review.csv) link to the [source manifest](t01_sources.csv) by archive code. Each date is the report date or the dated statement cited by the source. The separate event day converts the two identified late US dates into Chinese dates. BIS dates are speech dates. TrendRadar times are first observed snapshots. The US Treasury pages on 2006 commitments, January 2007 commerce research, April 2011 inflation remarks and May 2021 policy pushback were read manually.
- [Archive code](t01_archive.py) checks every selected identifier against the pinned files, including BIS speech text hashes. English filters cover yuan, RMB, renminbi, CNH, CNY, PBoC and China near currency or exchange rate. Chinese filters cover 人民币, 汇率 and 升值. The [decision log](t01_review.csv) records relevant inclusions, specific near misses, context and exclusions. Counts below include duplicate wires and unrelated uses of yuan. Coverage has gaps, particularly before 2007 and in Chinese original releases. No inference of completeness.
- **Prices.** Use the public CFETS daily close in `USDCNY.IB.xlsx` before 2010. For 2010 the Eastmoney series is named 离岸人民币 (offshore RMB) despite the generic `usdcny` key. It starts on 23 Aug 2010. Use only its observed closes, with no CNY backfill. The exact fixing hour is unspecified. Both early series use US controls through the preceding calendar day. Later CNH events and seasonal entries use the [shared NY series](market_coverage.csv), with US controls through the same date. CFTC contract 082744 has no estimate sufficiently recent at these marks.
- **Instrument check.** The five successive Eastmoney closes starting 8 Oct and 27 Dec 2010 trace the offshore path in BIS WP 446, Graph 1. The largest absolute gap is {chart_error:.1f} pips at chart resolution. No chart prices enter returns. Across {quotes_check[0]} common dates in 2011–13, Eastmoney's median absolute distance to the broker CNH close was {quotes_check[1]:.1f} pips versus {quotes_check[2]:.1f} to CFETS CNY. Clock differences remain possible.

{table(['Search coverage', 'Verification or broad hits'], archive_counts)}
"""
    (CODE/'t01_audit.md').write_text(headline)


def write_scan(years, t, cases):
    bank = cases[cases.decision == 'bank'].iloc[0]
    body = f"""**Wait for the 21 Dec NY close.** On Friday 18 Dec at 17:00 NY, USDCNH was **{t.level:.5f}**, below its 200d mean ({t.mean200:.5f}), above its 50d ({t.mean50:.5f}) and {pct(t.m)} from 19 Nov. **No exact match in 15 years.**

2011–25, last NY close before 22 Dec to the last on or before 30 Dec (4–7 sessions) and the first January close (6–9). Cells show USD declines / n and median cumulative return.

{seasonal_table(years, t)}

- **Trigger.** Below {t.cross50:.5f} at Monday’s NY close, consider a 30 Dec USD put spread. Even in those eight down years, every window traded above entry before the Dec exit (median high {pct(years.loc[years.state_200_50_21.eq('BBD'), 'Dec_high'].median())}). Year-end cash needs and exporter conversion could support CNH (Reuters, 29 Dec 2020 and 13 Dec 2021).
- **Remarks.** Bloomberg, citing CCTV, reported Han Wenxiu’s support for orderly gains on 20 Dec. One past headline credited the PBoC with endorsing modest gains (30 Dec 2010 Beijing, n=1). USDCNH was down {abs(bank.m):.2f}% over 21 sessions and below the 50d mean (200d unavailable). From the 29 Dec close it moved {pct(bank.Plus5)} / {pct(bank.Plus20)} by 5 / 20 sessions after the 30 Dec close. In the [broader screen](code/t01_audit.md), **0/6** entered with USD/RMB up on the month. [Sources](code/t01_sources.csv)"""
    publish('01', TITLE, body,
            f'Last close before 22 Dec to the last on or before 30 Dec, 2011–25. '
            f'USDCNH fell in all 8 years below both means with a down month. Friday matched 0 of 15.',
            len(years),
            '21 Dec NY close pending. The sole PBoC-attributed headline followed a down month and has uncertain timing.',
            ['USDCNH', 'USDCNY'],
            wanted=['PBoC and State Council releases, CCTV transcript and full Reuters and Bloomberg reports '
                    'for publication times, rank and 2010 attribution. Only archive '
                    'records were available for the key reports.',
                    'A NY-cut offshore series for 2010. Stooq required browser verification. Yahoo and Dukascopy lacked '
                    'the early CNH window. Eastmoney supplies daily offshore marks with an unspecified closing hour.'])


def main():
    files = receipts()
    review, counts = scan(files)
    on, off, error = quotes(files)
    x = price('USDCNH')
    compare = pd.concat([off, x, on], axis=1, keys=['off', 'broker', 'on']).dropna().loc['2011':'2013']
    gap = [(compare.off - compare[name]).abs().median()*1e4 for name in ('broker', 'on')]
    assert gap[0] < gap[1]
    z = with_controls('USDCNH', x, False)
    years, target = year_end(x, z)
    cases, alt = events(review, target, on, off, x, z)
    assert pd.concat([years.net, cases.net, pd.Series([target.net])]).isna().all()
    figure(years, cases, target)
    audit(years, target, cases, alt, counts, error, (len(compare), *gap))
    write_scan(years, target, cases)


if __name__ == '__main__':
    main()
