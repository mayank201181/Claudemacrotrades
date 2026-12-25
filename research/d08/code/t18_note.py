"""Presentation layer for D08 topic 18. Calculations and source checks are in t18.py."""
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from common import BRICK, CODE, GREY, NAVY, TEAL, chart, finish, fmt, publish, table

BIS = 'https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress'
TITLE = 'EM carry over the turn'


def figure(d):
    fig, ax = chart('The median spot gain was larger when rates were ranked each December',
                    'Local spot spread in pp  ·  last joint marks by 24 Dec → 15 Jan  ·  USD 100 per side, before costs',
                    height=5.05)
    years = d.event.dt.year.to_numpy()
    values = d.spot15.to_numpy()
    fig.subplots_adjust(left=.085, right=.974, top=.735, bottom=.222)
    ax.bar(years, values, color=np.where(values < 0, BRICK, TEAL), width=.63)
    ax.scatter(years, d.fixed15, s=41, marker='o', facecolor='white', edgecolor=NAVY, linewidth=1.5, zorder=6)
    ax.axhline(0, lw=.85, color=GREY, zorder=4)
    ax.set_xticks(years, [f'’{y % 100:02d}' for y in years])
    ax.set_xlim(2004.3, 2025.7)
    ax.set_ylim(-4.28, 5.12)
    ax.set_yticks([-4, -2, 0, 2, 4], ['−4', '−2', '0', '+2', '+4'])
    ax.tick_params(axis='x', labelsize=9)
    ax.set_xlabel('December entry year', labelpad=7)
    handles = [
        Patch(facecolor=TEAL, label=f'Rank each turn   {fmt(d.spot15.median())} median   ·   {d.spot15.gt(0).sum()}/21 up'),
        Line2D([], [], linestyle='', marker='o', markeredgecolor=NAVY, markerfacecolor='white',
               markeredgewidth=1.5, label=f'21 Dec 2026 weights   {fmt(d.fixed15.median())}   ·   {d.fixed15.gt(0).sum()}/21 up')]
    ax.legend(handles=handles, loc='lower center', ncol=2, bbox_to_anchor=(.5, 1.023),
              columnspacing=3, handlelength=1.4, borderaxespad=0, fontsize=9.5)
    finish(fig, '18', 'Rank MXN, BRL, ZAR, INR and IDR by policy rate. Buy the top two and sell the bottom two. '
           'Ties split a slot. Circles use today’s mix in every year. Sources · BIS, central bank releases, Jin10, OANDA, H.10 and ECB fixes.')


def pair_table(live, stats):
    s = stats.set_index(['asset', 'third', 'trend'])
    rows = []
    for a, r in live.iterrows():
        cells = []
        for c, state in [('L', 'All'), ('M', 'All'), ('H', 'All'), ('All', r.trend)]:
            z = s.loc[(a, c, state)]
            cells.append(f'{fmt(z.usd15)} ({int(z.n)})')
        rows.append([a, f'{r["diff"]:.3f} · {r.third}', *cells[:3], f'{r.trend} {cells[3]}'])
    return table(['USD pair', '21 Dec pp · tier', 'Low', 'Mid', 'High', 'Current trend'], rows)


def timing_table(d, others):
    same = d.event.eq(d.planned)
    top = d.weight_BRL.eq(.5) & d.weight_ZAR.eq(.5)
    losses = d.spot15[d.spot15 < 0]
    exact = d[d.spot15.notna()]
    spans = [
        ('24 Dec → 8 Jan', exact.spot8),
        ('24 Dec → 15 Jan', exact.spot15),
        ('24 Dec → last mark by 31 Dec', exact.month_end),
        ('Last mark by 31 Dec → 15 Jan, reset notionals at 31 Dec', exact.after_month_end),
        ('Actual 24 Dec entries only → 15 Jan', exact.spot15[same]),
        ('One joint mark before main entry → 15 Jan', exact.prior_close),
        ('First joint mark on or after 24 Dec → 15 Jan', exact.later),
        ('H.10 noon for MXN and ZAR too → 15 Jan', exact.noon),
        ('Rate ranking five joint observations earlier → 15 Jan', exact.lagged),
        ('BRL and ZAR both in high pair → 15 Jan', exact.spot15[top]),
        ('Fixed 21 Dec 2026 weights → 8 Jan', exact.fixed8),
        ('Fixed 21 Dec 2026 weights → 15 Jan', exact.fixed15),
        ('Worst daily mark from entry through 15 Jan', exact.worst),
        ('Losing exits only → 15 Jan', losses),
        ('Other months, 24th → following 15th', others.spot15),
        ('Other months excluding overlapping ties', others[others.gross_abs.gt(1.99)].spot15),
    ]
    return spread_table(spans)


def spread_table(spans):
    return table(['Window or portfolio', 'Up / n', 'p25', 'Median', 'p75', 'Mean', 'Worst'],
                 [[label, f'{x.gt(0).sum()}/{len(x)}', *[fmt(v) for v in
                   [x.quantile(.25), x.median(), x.quantile(.75), x.mean(), x.min()]]] for label, x in spans])


def exposures(d, live):
    entries = [('Top two alone', d.long15), ('Short bottom two alone', d.short15),
               ('Both sides', d.spot15), ('Highest minus lowest only', d.first_last),
               ('Frozen accrual alone', d.carry15), ('Spot with accrual', d.proxy15)]
    entries.extend([('Exclude ' + a[3:] + ', re-rank four', d['ex_' + a[3:]]) for a in live.index])
    by_leg = []
    for a in live.index:
        c = a[3:]
        x, w = d['pnl_' + c], d['weight_' + c]
        by_leg.append([c, w.gt(0).sum(), w.lt(0).sum(), (x[w.gt(0)] > 0).sum(), (x[w.lt(0)] > 0).sum(),
                       fmt(x.where(w.gt(0), 0).mean()), fmt(x.where(w.lt(0), 0).mean()), fmt(x.mean())])
    return spread_table(entries), table(['Leg', 'Long n', 'Short n', 'Long wins', 'Short wins',
                                         'Long pp', 'Short pp', 'Total pp'], by_leg)


def bins(stats):
    s = stats.set_index(['asset', 'third', 'trend'])
    rows = []
    for a in stats.asset.unique():
        for c in ['L', 'M', 'H', 'All']:
            band = s.loc[(a, c, 'All')]
            cells = []
            for t in ['Above', 'Mixed', 'Below']:
                r = s.loc[(a, c, t)]
                cells.append(f'{fmt(r.usd15)} ({int(r.n)})')
            rows.append([a, c, *cells, f'{int(band.usd_down)}/{int(band.n)}', fmt(band.usd15), fmt(band.local15),
                         fmt(band.carry15), fmt(band.proxy15)])
    return table(['USD pair', 'Tier', 'Above', 'Mixed', 'Below', 'Down / n', 'USD pair',
                  'Local', 'Accrual', 'Local + accrual'], rows)


def report(d, other, legs, stats, live, activity, hist, target):
    posted = table(['Leg', 'Policy %', 'Last mark or decision', 'vs US pp', 'Tercile cuts pp',
                    'Weight %', 'Spot', '5d / 21d %', 'TFF rank'],
                   [[a[3:], f'{v.local_rate:.2f}', str(v.local_stamp.date()), f'{v["diff"]:.3f}',
                     f'{v.lower_cut:.3f} / {v.upper_cut:.3f}', fmt(v.weight*100, 0),
                     f'{v.latest:.4f}', f'{fmt(v.w)} / {fmt(v.m)}', fmt(v.pctile, 1, False)]
                    for a, v in live.iterrows()])
    annual = table(['Rank on', 'Start', 'End', 'Local weights %', 'To 8 Jan', 'To 15 Jan', 'Worst mark', 'With accrual'],
                   [[str(v.pre.date()), str(v.event.date()), str(v.exit15.date()), v.slots, fmt(v.spot8), fmt(v.spot15),
                     fmt(v.worst), fmt(v.proxy15)] for v in d.itertuples()])
    scenario, attribution = exposures(d, live)
    allw = pd.concat([d, other]).sort_values('event')
    scalar = (live.weight * live.static_accrual22).sum()
    mth = table(['Entry month', 'Up / n', 'p25', 'Median', 'p75', 'Mean'],
                [[f'{m:02d}', f'{q.spot15.gt(0).sum()}/{len(q)}', *[fmt(z) for z in [
                    q.spot15.quantile(.25), q.spot15.median(), q.spot15.quantile(.75), q.spot15.mean()]]]
                 for m, q in allw.groupby(allw.planned.dt.month)])
    mix = d.weight_BRL.eq(.5) & d.weight_ZAR.eq(.5)
    hits = d[np.logical_and.reduce([np.isclose(d['weight_' + a[3:]], live.at[a, 'weight']) for a in live.index])]
    brl = legs[legs.asset.eq('USDBRL') & legs.trend.eq('Above')]
    worst = d.loc[d.worst.idxmin()]
    m = activity.groupby('asset').ratio.median()
    below = hist[hist.ma50.eq(0) & hist.ma200.eq(0)]
    up = below.w.gt(0) & below.m.gt(0)
    assert target.ma50 == target.ma200 == 0 and target.w > 0 and target.m > 0
    assert below.spot15.gt(0).all() and not up.any()
    text = f"""# 18 · EM carry, concentration and the year turn

[Scan](../stands_out.md) · [Annual spread ledger](t18_turns.csv) · [Monthly controls](t18_other_months.csv) · [Legs and basket](t18_events.csv) · [Pre-state and nearest](t18_states.md) · [Inputs](t18_sources.csv) · [Prices](market_sources.csv)

## Provisional basket at 21 December 2026

Use the higher-rate currencies against the lower-rate ones only if live forward and NDF quotes still favour that ranking at entry. The policy gap alone implies {fmt(scalar)} pp over 24 Dec 2026 → 15 Jan 2027 under static rates for 22 calendar days. Turn basis, NDF pricing and dealing costs can consume that much. Treat this as a check on the hurdle.

{posted}

- **Rank.** At the last common observation strictly before entry, order currencies by local effective policy rate less the US rate. Buy the two highest and sell the two lowest with equal initial USD amounts. A tie divides the remaining slots equally. The 6.25% IDR/MXN tie divides one short slot. A weight of +50 means long USD 50 of that currency. Re-rank once per turn. No within-window rebalancing. For the coming turn the intended rank date is 23 Dec, for entry on 24 Dec if all marks exist.
- **Clocks.** [Live inputs](t18_live.csv) show each policy observation. BIS has the US midpoint of 4.125% and Brazil at 13.75% through 15 Dec and South Africa at 7.25% through 11 Dec. The [dated receipts](t18_sources.csv) identify the 9 Dec Brazil and 17 Dec Mexico holds, the 16 Dec Bank Indonesia hike and RBI release 64116 of 4 Dec. The BIS India series ends on 19 Oct. The provisional basket includes those subsequent decisions. A stale policy mark or new decision can change the weights.
- **Positioning.** Leveraged-fund net percentiles refer to long local currency futures over three years, report 16 Dec, released 18 Dec. BRL positioning is considerably longer than ZAR. No matching TFF for IDR or INR. At 21 Dec, MXN and ZAR are at 16:59 NY, BRL at 16:45 NY, INR at 14:49 NY and IDR at the ECB reference. [Five closing conventions](close_check.csv).
- **Mismatch.** BRL and ZAR were both in the top pair on {mix.sum()} turns, with {d.loc[mix, 'spot15'].gt(0).sum()} gains through 15 Jan. The exact provisional basket occurred {len(hits)} times. USDBRL declined in {brl.spot15.lt(0).sum()}/{len(brl)} above-both turns, but only {brl.m.lt(0).sum()} followed a negative 21-session move. The largest such preceding decline was {fmt(brl.m.min())}%, against {fmt(live.at['USDBRL','m'])}% over 19 Nov–21 Dec 2026. The [event rows](t18_events.csv) give the actual pre-close and 21-mark origins.

- **Current basket trend.** The geometric basket index defined below rose {fmt(target.w)}% over {target.w_start:%d %b}–21 Dec and {fmt(target.m)}% over {target.m_start:%d %b}–21 Dec 2026, but remained below both moving averages. From the last joint marks by 24 Dec to the last by 15 Jan, all {len(below)} below-both turns produced a positive spot spread, median {fmt(below.spot15.median())} pp. None of those {len(below)} had also risen over both periods before entry. The full current combination has no precedent in the sample.

## Dates and units

Use the common sample from the first December with all five BIS rates, 2005, to January 2026. For each currency the main entry is the last joint date on or before 24 Dec. Exits are the last joint dates on or before 8 or 15 Jan. The longer holding periods span {d.days.min()}–{d.days.max()} calendar days. MXN and ZAR use 17:00 NY, BRL and INR H.10 noon NY and IDR the ECB reference cross. These observed dates can differ from a tradable holiday calendar. H.10 is a retrospective fixing archive, with delayed publication. The leg prices have different clocks. A simultaneous fill is unverified. Individual C12 state ends at each asset’s last observed close strictly before entry.

For USDXXX quoted in local units per dollar, pair change is 100 × (end / start − 1). The inverted local return is 100 × (start / end − 1). Spread in pp is weighted long **less** weighted short local returns on USD 100 per side, before financing, costs and slippage. To express per USD 200 gross, halve the figure. A negative USD pair return is local appreciation. Worst means the lowest common daily close from entry, excluding intraday moves.

The [rate and weight ledger](t18_turns.csv) uses BIS WS_CBPOL observations effective by the rank date, including earlier national conventions. Those histories can be revised. Ranking five common observations earlier leaves the turn spread unchanged in all 21 years. For the separate accrual proxy, hold entry rates flat. If d is the number of calendar days and rates are annual percentages, multiply the inverted gross spot return by (1 + local × d / 36,500) / (1 + US × d / 36,500). Apply the same signed dollar weights. Forward points, delivery restrictions and basis are absent. Do not read the proxy as realised P&L.

For [basket conditioning](t18_states.md) only, apply that turn’s selected weights to the log of each local spot series over the trailing 300 common observations and exponentiate, rebased to 100 at the first mark. Use C12 on that geometric price for the pre-state. The post-entry spread remains arithmetic. No single TFF contract exists for this composite.

## Dates, denominators and concentration

All rows use the 24 Dec → 15 Jan convention unless explicitly changed. For alternatives, keep the original weights except where ranking itself changes. The 31 Dec split starts fresh notionals at the year-end mark. For the H.10 check use the same dates with MXN and ZAR replaced by noon NY fixes. All entries are spot spreads in pp.

{timing_table(d, other)}

The worst mark was {fmt(worst.worst)} pp on {worst.worst_date:%d %b %Y} from {worst.event:%d %b %Y}. The same basket ended at {fmt(worst.spot15)} pp on {worst.exit15:%d %b %Y}. The four negative final returns ranged from {fmt(d.spot15.min())} to {fmt(d.loc[d.spot15 < 0,'spot15'].max())} pp.

## What paid

Same 24 Dec → 15 Jan window. Re-rank after each exclusion. The short row is positive when the low-rate side weakened. Only the two labelled accrual rows use policy interest.

{scenario}

Both sides made money on {((d.long15 > 0) & (d.short15 > 0)).sum()}/{len(d)} turns. The long side gained in {d.long15.gt(0).sum()}/{len(d)} and the short side in {d.short15.gt(0).sum()}/{len(d)}. Average contributions below include zero for an inactive position. The sums can differ by rounding. BRL, MXN and ZAR explain almost all of the mean result. In particular, MXN has been on both sides.

{attribution}

## Returns by policy differential and trend

Each currency has 21 completed turns. L/M/H are descriptive terciles of that currency’s own December policy differential across those 21 years. Interpolate the 1/3 and 2/3 quantiles and put equality in the lower tier, leaving an uneven ZAR split. These full-history labels are separate from the observable yearly ranking. Above means USDXXX above both its 50- and 200-session means at the last observation before entry. Below means at or below both means. Mixed covers the other states.

24 Dec → 15 Jan. Trend cells are median USD pair changes in % (n). Other columns use the whole stated tier. Local reverses the quotation exactly. The medians of spot, carry and total need not add. [All counts and both horizons](t18_thirds.csv)

{bins(stats)}

## Other months and mechanism

Apply identical ranks, clocks and USD notionals to each month from Dec 2005 through Nov 2026, from last joint date by the 24th to last joint date by the next 15th. Ties in Aug–Nov 2018 straddled both cutoffs, so the overlapping positions netted to USD 100 gross. The comparison above also excludes these four windows. October and November 2026 use the latest Indian official observation through 19 Oct. All entries here are spot spreads in pp.

{mth}

**Mechanism.** The [BIS Quarterly Review, 5 Mar 2019]({BIS}) documents dealer balance-sheet constraints at reporting dates and earlier dollar-funding spikes against EUR and JPY. On 24 Dec, OANDA's activity field was a median {m['USDMXN']:.0%} for MXN and {m['USDZAR']:.0%} for ZAR of each preceding 20-session median ([{int(len(activity)/2)} observed holidays per pair](t18_activity.csv)). Dealer capacity can recover in January. That is a possible channel for the larger January leg. These broker observations cannot measure global flows. The specific flow story for BRL, INR and IDR is unknown.

## Annual ledger

Weights are in % of one side. All moves are in pp from the listed start, through the last common mark by the respective January date. Worst is through the final exit. The final column adds the static policy accrual estimate to each leg before aggregation.

{annual}
"""
    (CODE / 't18_carry.md').write_text(text)


def write(d, other, legs, stats, live, activity, hist, target):
    report(d, other, legs, stats, live, activity, hist, target)
    figure(d)
    x = d.spot15
    n = len(d)
    main = pair_table(live, stats)
    body = f"""**Prefer relative EM carry.** On 21 Dec the basket was long BRL and ZAR 50% each against INR 50%, MXN and IDR 25% each. Leveraged-fund net positions ranked p{live.at['USDBRL','pctile']:.0f} in BRL vs p{live.at['USDZAR','pctile']:.0f} in ZAR on 16 Dec, released 18 Dec. Use forwards and NDFs only if executable carry supports those rankings at entry.

Rank by policy rate at the joint close before entry. Buy the two highest-rate currencies against the two lowest, USD 100 per side. Ties share slots. Last joint marks by **24 Dec → 15 Jan**, 2005–25 starts, gave **{fmt(x.median())} pp** median local spot spread ({x.gt(0).sum()}/{n} positive). By 8 Jan it was {fmt(d.spot8.median())} pp ({d.spot8.gt(0).sum()}/{n}), falling to {fmt(d.fixed8.median())} pp ({d.fixed8.gt(0).sum()}/{n}) at fixed 21 Dec weights. Other months’ 24th → next 15th gave {fmt(other.spot15.median())} pp ({other.spot15.gt(0).sum()}/{len(other)}).

Median USD pair % over 24 Dec → 15 Jan (n) by each pair’s own local minus US policy tercile. The last column conditions separately on being above or below both 50/200-day means at the prior close. Negative means a stronger local currency.

{main}

The 15 Jan spot spread’s middle half ran {fmt(x.quantile(.25))} to {fmt(x.quantile(.75))} pp. Four losing exits ranged from {fmt(x.min())} to {fmt(x[x < 0].max())} pp. Worst intervening close was {fmt(d.worst.min())} pp. Without BRL the median shrank to {fmt(d.ex_BRL.median())} pp ({d.ex_BRL.gt(0).sum()}/{n}). Holding today’s weights every year gave {fmt(d.fixed15.median())} pp ({d.fixed15.gt(0).sum()}/{n}). Adding estimated policy accrual to the annually re-ranked basket lifts the median to {fmt(d.proxy15.median())} pp ({d.proxy15.gt(0).sum()}/{n}). It lacks forward basis. Spot clocks differ.

**Mechanism.** [BIS, 5 Mar 2019]({BIS}) describes year-end dollar-funding pressure. Dealer capacity may recover in January. [Weights, accrual, contributions and all trend cells](code/t18_carry.md)"""
    headline = (f'From the last joint marks by 24 Dec to those by 15 Jan, the two highest-rate currencies '
                f'beat the lowest two by {fmt(x.median())} pp at the median in spot, positive in {x.gt(0).sum()}/{n} turns.')
    caveat = (f'2005–25 December starts. Rates proxy carry. Without BRL the median fell to {fmt(d.ex_BRL.median())} pp. '
              f'Repeating the provisional 21 Dec weights gave {d.fixed15.gt(0).sum()}/{n} gains.')
    wanted = ['Executable broken-date forwards and NDFs for all five currencies across the turn. '
              'ECB BRL history timed out. The 19 Nov South Africa news file returned 404. '
              'The latest BIS South African policy observation is 11 Dec.']
    publish('18', TITLE, body, headline, n, caveat, list(live.index), wanted)
    print('EM carry', n, 'turns,', len(other), 'other months,', len(legs), 'single-currency windows')
