"""Generate item 3 report, PM digest record and turn-by-turn chart from the ledgers."""
from pathlib import Path
import json

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
NAVY = '#18314b'
TEAL = '#086f6b'
BRICK = '#b34b32'
GREY = '#52697b'
URL = 'https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/'


def signed(x, places=2):
    return '—' if pd.isna(x) else f'{x:+.{places}f}'.replace('-', '−')


def chart(ledger, paths):
    groups = [ledger[(ledger.pair == 'USDJPY H.10') & (ledger.period == 'pre')],
              ledger[(ledger.pair == 'USDJPY') & (ledger.period == 'fit')],
              ledger[(ledger.pair == 'USDJPY') & (ledger.period == 'holdout')]]
    extrema = paths.set_index('year').min_J10_pct
    fig, axes = plt.subplots(ncols=3, figsize=(11.4, 5.15), sharey=True,
                             gridspec_kw={'width_ratios': [len(x) for x in groups]})
    fig.subplots_adjust(top=.707, bottom=.17, left=.07, right=.98, wspace=.055)
    fig.text(.035, .937, 'USDJPY rose in seven of eight NY turns. The last three averaged −0.07%.',
             fontsize=15, color=NAVY, fontweight='bold')
    fig.text(.035, .877, 'Long USD from the next close after the signal  ·  January exit year  ·  Spot return before funding and costs',
             fontsize=10, color=GREY)
    handles = [Patch(facecolor=TEAL, label='Session 10 gain'), Patch(facecolor=BRICK, label='Session 10 loss'),
               Line2D([], [], marker='D', color='white', markerfacecolor=NAVY, label='Session 5'),
               Line2D([], [], color=NAVY, lw=1.4, marker='_', ms=10, label='Worst intraday move through session 10')]
    fig.legend(handles=handles, ncol=4, frameon=False, loc='upper left',
               bbox_to_anchor=(.025, .855), fontsize=9, labelcolor=NAVY)
    for i, (ax, frame, title) in enumerate(zip(axes, groups, ['Pre-sample · noon', 'Fit · NY', 'Holdout · NY'])):
        x = np.arange(len(frame))
        ax.set_title(title + '   ' + signed(frame.J10.mean()) + '%', color=NAVY, fontsize=9.5,
                     weight='bold', loc='left', pad=9)
        ax.set_facecolor('#f4f7f8' if i < 2 else '#fdf5f1')
        ax.grid(axis='y', color='#dce5e9', lw=.65)
        ax.set_axisbelow(True)
        ax.axhline(0, lw=.95, color=GREY, zorder=1)
        ax.bar(x, frame.J10, width=.52, color=[TEAL if v > 0 else BRICK for v in frame.J10], zorder=2)
        ax.scatter(x, frame.J5, color=NAVY, marker='D', s=33, edgecolor='white', linewidth=.9, zorder=5)
        if i:
            low = extrema.loc[frame.year]
            ax.vlines(x + .33, 0, low, color=NAVY, linewidth=1.1, zorder=3)
            ax.scatter(x + .33, low, color=NAVY, marker='_', s=62, linewidth=1.55, zorder=4)
        for n, row in enumerate(frame.itertuples()):
            y = max(0, row.J5, row.J10) + .22
            ax.text(n, y, signed(row.J10), ha='center', va='bottom', fontsize=8.5,
                    color=TEAL if row.J10 > 0 else BRICK, weight='bold')
        ax.set_xticks(x, frame.year, color=NAVY, fontsize=8.8)
        ax.set_xlim(-.51, len(frame) - .47)
        ax.set_ylim(-3.05, 5.55)
        ax.set_yticks(np.arange(-3, 6))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:.0f}%'.replace('-', '−')))
        ax.tick_params(length=0, pad=6, colors=NAVY)
        for edge in ax.spines.values():
            edge.set_visible(False)
    fig.text(.035, .060, 'Fed H.10 noon fixes before 2000 lack intraday lows. Later observations use D08 minute or daily FX bars. '
             'The scan had seen all eight NY turns.', fontsize=8.5, color=GREY)
    output = HERE.parents[1] / 'charts/i3.png'
    output.parent.mkdir(exist_ok=True)
    fig.savefig(output, dpi=170, facecolor='white', metadata={'Software': 'D08b'})
    plt.close(fig)


def build():
    details = pd.read_csv(HERE / 'robustness.csv')
    table = details[details.horizon.eq('J10')].set_index('sample')
    j5 = details[details.horizon.eq('J5')].set_index('sample')
    live = json.loads((HERE / 'current.json').read_text())
    scenarios = pd.read_csv(HERE / 'scenarios.csv')
    paths = pd.read_csv(HERE / 'paths.csv')
    minutes = pd.read_csv(HERE / 'minute_check.csv')
    assert minutes.year.tolist() == paths.year.tolist()
    for k in [1, 2, 3]:
        assert minutes[f'touched_minutes{k}'].gt(0).equals(paths[f'hit{k}_J10'])
    ledger = pd.read_csv(HERE / 'events.csv')
    variants = pd.read_csv(HERE / 'variants.csv')
    primary = variants[variants.role.eq('primary')].iloc[0]
    hold = table.loc['Holdout']
    p = pd.read_csv(HERE / 'policy.csv')
    early = variants[variants.variant.str.contains('1975')].iloc[0]
    base = table.loc['All NY']
    late = variants[variants.variant.str.contains('holdout')].iloc[0]
    transfers = ['USDCAD', 'USDCHF', 'USDEUR', 'USDGBP', 'USDAUD', 'USDNZD']
    pooled_n = variants.p_selected.notna().sum()
    assert base.n == 8 and hold.n == 3 and hold.mean_pct < 0
    assert primary.p_selected > .1 and primary.p_shuffled < .1
    assert (table.loc[transfers].mean_pct > 0).sum() == 2
    assert (table.loc[[a + ' holdout' for a in transfers]].mean_pct > 0).sum() == 1
    assert paths.hit1_before10.sum() == 3 and paths.hit2_before10.sum() == 1 and not paths.hit3_before10.any()
    assert (paths.hit1_before10 == paths.hit1_J10).all()
    assert p.calendar_days.tail(3).equals(p.covered_days.tail(3))
    assert int(variants.query("role == 'primary'").matched_replacements.iat[0]) == 0
    assert sorted(ledger.loc[(ledger.pair == 'USDJPY H.10') & (ledger.period.isin(['fit', 'holdout'])), 'year']) == paths.year.tolist()
    # D08 common.py changes Matplotlib globals during an input rebuild.
    with plt.style.context('default'):
        chart(ledger, paths)
    def statsrow(name, label=None):
        s = table.loc[name]
        return (f'| {label or name} | {s.n:.0f} | {s.hit_pct:.0f}% | {signed(s.median_pct)} | '
                f'{signed(s.mean_pct)} | {signed(s.cluster_t)} | {signed(j5.at[name, "mean_pct"])} |')
    def transfer(name):
        s = table.loc[name]
        t = table.loc[name + ' holdout']
        return (f'| {name[3:]} | {s.n:.0f} | {s.positive:.0f}/{s.n:.0f} | {signed(s.mean_pct)} | '
                f'{signed(t.mean_pct)} ({t.n:.0f}) |')
    scen = scenarios.loc[scenarios.assumed_22_pct.eq(0)].iloc[0]
    summary = dict(
        topic='USDJPY in a quiet uptrend over the turn',
        headline=(f'USDJPY gained in {int(base.positive)} of {int(base.n)} turns, but the last three averaged '
                  f'{signed(hold.mean_pct)}% before carry and costs.'),
        n=int(base.n),
        caveat=(f'The scan saw the holdout. Selection p={primary.p_selected:.3f}. '
                'Historical tom-next and executable spreads unavailable.'),
        assets=['USDJPY'], as_of=live['as_of'], grade='D',
        holdout=f'{signed(hold.mean_pct)}% spot · 2/3 up',
        null_rank=f'{primary.shuffled_rank_pct:.1f}% · selection p {primary.p_selected:.3f}',
        state=f'{live["price"]:.3f} · qualifies provisionally, decide 23 Dec',
        pm='Skip the calendar long. Two winners touched −1%.')
    (HERE / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    report = f"""## 3. USDJPY in a quiet uptrend over the turn

**D · Skip the calendar long.** The latest three turns averaged **{signed(hold.mean_pct)}%** in spot. In 2018 a {signed(paths.loc[paths.year.eq(2018), 'J10'].iat[0])}% loss outweighed the other two gains. The earlier noon sample supports the direction, but the result weakens after accounting for selection. The holdout was visible during the scan.

**21 Dec close and 23 Dec decision.** Yahoo’s {live['observed_ny']} New York minute closed at **{live['price']:.3f}**, above the 50- and 200-session means of {live['mean50']:.3f} and {live['mean200']:.3f}. Realised volatility was {live['rv20']:.2f}% against a preceding median of {live['rv_median']:.2f}%. With a flat 22 Dec, the 23 Dec 17:00 NY close would have to exceed approximately **{scen.ma50_break:.3f}** and stay at or below **{scen.rv_high:.3f}**. [Recalculate both thresholds](code/i3/scenarios.csv) after Tuesday. Cancel on a failed trend or volatility test. The frozen entry is the next tradable NY close, expected 24 Dec. Mark 8 Jan and exit 15 Jan 2027, with no stop or barrier.

**Positioning.** The BoJ’s {live['JP_actual_pct']:.2f}% decision on 18 Dec matched the [calendar forecast](https://raw.githubusercontent.com/worrawoot-git/economic-calendar/76b10c264e2c05482f5c1dc6c9befeef7537f3b6/data.json). CFTC leveraged funds were short {abs(live['leveraged_net']):,} yen futures on 16 Dec (released 18 Dec, positions stale by five days), at the {live['leveraged_pctile_3y']:.0f}th percentile of three-year net positioning. A yen squeeze hurts the long, although the short is well inside historical extremes. [CFTC](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf121626.htm) · [D08 ranks]({URL}t10_targets.csv) · [Source receipts](code/i3/sources.csv)

| Sample, January exit year | n | Up | J10 median % | J10 mean % | Cluster t | J5 mean % |
|---|---:|---:|---:|---:|---:|---:|
{statsrow('Fit', 'Fit 2001–14')}
{statsrow('Holdout', 'Holdout 2018, 2020, 2026')}
{statsrow('All NY', 'Full NY proxy')}
{statsrow('1975–99 noon', '1975–99 H.10 pre-sample')}
{statsrow('2000–26 noon', '2000–26 H.10 bridge')}
{statsrow('Other months', 'Other months, same setup')}
{statsrow('Drop best', 'Drop 2013')}
{statsrow('2005+ signals', 'Signals from 2005')}

![USDJPY January outcomes and intraday downside](charts/i3.png)

**Selection.** The full-period mean beat {primary.shuffled_rank_pct:.1f}% of 1,000 date shuffles (p={primary.p_shuffled:.3f}) and all matched draws (p={primary.p_matched:.3f}). Controls matched signal weekday, month and joint moving-average state with identical session lags. At least {primary.matched_min_pool:.0f} matched starts per event were available. Repeating the best standardised score across {pooled_n} modern variants raised p to **{primary.p_selected:.3f}**. The holdout alone had shuffled p={late.p_shuffled:.3f}. This replay covers a subset of the wider D08 search. [All variants](code/i3/variants.csv)

**Cross-checks.** The Fed’s [H.10 noon fixes](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) gave {int(early.positive)}/{int(early.n)} positive pre-sample turns (shuffled p={early.p_shuffled:.3f}). In the overlapping era noon identified all eight NY years, with different holiday and time cuts. Only two of six long-USD transfers had positive means. Only NZD had a positive holdout mean, from one event.

| Long USD vs | n | Up | J10 mean % | Holdout mean % (n) |
|---|---:|---:|---:|---:|
{chr(10).join(transfer(a) for a in transfers)}

**Path risk.** From the next closing mark, **3/8, 1/8 and 0/8** touched −1%, −2% and −3% before session ten. Including the tenth session leaves the counts unchanged. Two winners traded through −1%. The worst low reached {signed(paths.min_J10_pct.min())}% in 2018. One-minute bars reproduce all {minutes.sessions.sum()} session lows. A quoted breach need not fill. [Breach minutes](code/i3/minute_breaches.csv) · [All breach sessions](code/i3/touches.csv) · [First touches and J5 marks](code/i3/paths.csv)

**Robustness.** J10 means by decade were {', '.join(f"{d}s {signed(table.at[str(d) + 's', 'mean_pct'])}% ({int(table.at[str(d) + 's', 'n'])})" for d in (2000, 2010, 2020))}. After a positive signal week the mean was {signed(table.at['Week up','mean_pct'])}% (7), versus {signed(table.at['Week flat/down','mean_pct'])}% (1) otherwise. Every signal had MA50 above MA200. [All splits](code/i3/robustness.csv) · [Other months](code/i3/other_months.csv)

**Execution hurdle.** All returns are spot. The holdout requires **{abs(hold.mean_pct * 100):.1f} bp** of average carry after spreads and fees to break even. Its ex-post [BIS policy differential](code/i3/policy.csv) averaged {p.policy_differential_bp.tail(3).mean():.1f} bp, enough for funding terms to change the sign. Today’s [Fed midpoint](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) of {live['US_midpoint_pct']:.3f}% versus {live['JP_actual_pct']:.2f}% implies {live['policy_bp']:.1f} bp over 22 days at unchanged rates, ACT/365. The [RBA](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) observed roughly two pips before the January 2019 dislocation, about {live['reference_spread_bp']:.1f} bp round trip at today’s level if unchanged at both ends, and 100–300 pips during it. These are illustrations. All eight trades lack a complete executable record.

**Prior research and upgrade.** BIS and AQR document trend returns. The RBA documents turn liquidity risk. The extra return from this December filter remains unproven. Upgrade with fresh wins after actual funding and fees, stronger replication and a pass after selection and pooled BH.

**Sources wanted.** Firm 17:00 NY quotes, fees, value-date tom-next and pre-2000 NY intraday paths. Dukascopy’s 21 Dec tick file returned HTTP 503 and NBER w3818 returned 403. Of 27 NY turns, [one lacked history, 14 missed trend and four missed volatility](code/i3/events.csv). [Methods and reproduction](code/i3/README.md)
"""
    (HERE / 'section.md').write_text(report)


if __name__ == '__main__':
    build()
