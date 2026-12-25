"""Render PM tables and the per-event clock audit. All paths are relative to verdicts.md."""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from load_es import HERE

NAVY, TEAL, BRICK = '#18314b', '#086f6b', '#b34b32'
MID, LIGHT = '#506477', '#d3dee6'


def chart(out, es, timing):
    path = HERE.parents[1] / 'charts' / 'i6.png' if out == HERE else out / 'i6.png'
    path.parent.mkdir(exist_ok=True, parents=True)
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'text.color': NAVY,
                         'axes.edgecolor': LIGHT, 'font.size': 10})
    fig = plt.figure(figsize=(11.8, 6.5), facecolor='white')
    a = fig.add_axes([.14, .212, .475, .566])
    a.set_xlim(-4, 204)
    a.set_ylim(-.5, len(es) - .5)
    a.invert_yaxis()
    a.set_yticks([])
    a.set_xticks([0, 50, 100, 150, 200])
    a.tick_params(axis='x', colors=MID, length=0, pad=6)
    a.grid(axis='x', color='#d9e2e9', linewidth=.8, zorder=-2)
    a.spines[['left', 'right', 'bottom', 'top']].set_visible(False)
    a.set_facecolor('none')
    fig.text(.038, .924, 'Two of three holdout moves exhausted the 2% wing', fontsize=18,
             weight='bold')
    fig.text(.038, .869, 'Generic ES   /   Break-even credit in bp of entry   /   Continuous ATM strikes, before costs',
             color=MID, fontsize=11)
    for x, label, align in [(.038, 'Year', 'left'), (.14, 'Daily close and entry-day range', 'left'),
                            (.682, 'Debit', 'center'), (.789, 'Move', 'center'), (.911, '10:05 band', 'center')]:
        fig.text(x, .799, label, fontsize=10, weight='bold', ha=align)
    table = timing.set_index('year')
    for j, r in enumerate(es.itertuples()):
        y = .212 + .566 * (1 - (j + .5) / len(es))
        held = r.sample == 'holdout'
        color = BRICK if held else TEAL
        if held:
            fig.patches.append(Rectangle((.026, y - .566 / len(es) / 2), .948, .566 / len(es),
                                         transform=fig.transFigure, fc='#fff2ec', ec='none', zorder=-1))
        fig.text(.038, y, str(r.year), ha='left', va='center', weight='bold', color=color)
        if held:
            fig.text(.09, y, 'test', ha='left', va='center', color=BRICK, fontsize=9)
        a.plot([r.range_min_bp, r.range_max_bp], [j, j], color='#afc1ce',
               lw=5, solid_capstyle='round', zorder=2)
        a.scatter([r.be_bp], [j], color=color, s=85, edgecolor='white', lw=1.3, zorder=3)
        fig.text(.682, y, f'{r.be_bp:.1f}', ha='center', va='center', weight='bold', color=color)
        fig.text(.789, y, f'{r.terminal_bp / 100:+.2f}%'.replace('-', '−'), va='center', ha='center')
        lower, upper = table.loc[r.year, ['bar_min_bp', 'bar_max_bp']]
        if np.isfinite(lower):
            band = f'{lower:.1f}–{upper:.1f}' if lower != upper else f'{lower:.1f}'
        else:
            band = '—'
        fig.text(.911, y, band, ha='center', va='center', color=color if held else MID)
    fig.text(.038, .106, 'Dots use the first session’s close. Grey bars vary entry from the daily low to the high, holding the daily exit fixed.',
             color=MID, fontsize=9.4)
    fig.text(.038, .068, 'The 10:05 band uses any entry in the 10:00–10:15 New York bar and the 15:45 bar close at expiry. Debits cap at 200 bp.',
             color=MID, fontsize=9.4)
    fig.text(.038, .026, 'Sources   Yahoo ES=F daily bars and a separate ES 15-minute archive, 2007–24 events. Neither series identifies delivery.',
             color=MID, fontsize=8.3)
    fig.savefig(path, dpi=160, facecolor='white', metadata={'Software': 'D08b'})
    plt.close(fig)


def publish(out, es, robust, nulls, support, today, ref, fixed, timing, ledger):
    chart(out, es, timing)
    r = robust.set_index(['variant', 'cut'])
    tests = nulls.set_index(['variant', 'sample'])
    full = tests.loc['ES high', 'full']
    hold = tests.loc['ES high', 'holdout']
    t = today.loc['ESH27']
    counts = support.loc[(support.variant == 'ES high') & (support['sample'] == 'full')]
    selected = timing.loc[timing.year.isin(es.loc[es['sample'] == 'holdout', 'year'])]
    assert len(selected) == selected.bar_min_bp.count() == 3
    assert selected.bar_min_bp.eq(200).sum() == 2 and (selected.bar_max_bp < 200).sum() == 1
    lo, hi = selected.bar_min_bp.mean(), selected.bar_max_bp.mean()
    equivalent = (t.close * lo / 1e4, t.close * hi / 1e4)
    ideal_width = .02 * t.close
    assert 0 < equivalent[0] <= equivalent[1] <= ideal_width
    assert full.p_shuffled > .1 and full.p_matched > .1 and full.p_selected > .1
    digest = dict(
        topic='ES holiday volatility with wings',
        headline=(f'In the three high-RV holdout windows, two moves exhausted 2% wings. '
                  f'Intraday ES bars imply {lo:.0f}–{hi:.0f} bp mean break-even credit before costs.'),
        n=len(es),
        caveat=('Generic ES and continuous ATM geometry. No executable historical December fly '
                'credits or complete fixed-March signal archive. Zero strict trades.'),
        assets=['ES', 'SPX', 'NDX'], as_of='2026-12-21', grade='C',
        holdout=f'{hold.observed_bp:.1f} bp required · 2/3 at cap',
        null_rank=f'{full.rank_shuffled:.1f}% · selection p {full.p_selected:.3f}',
        state=f'H27 {t.close:,.2f} · high RV implied for 23 Dec',
        pm='Pass. Both upside and downside jumps exhausted the wing.'
    )
    (out / 'summary.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')

    def table_row(label, variant, cut):
        a = r.loc[variant, cut]
        return (f'| {label} | {int(a.n)} | {a.inside_pct:.1f}% | {a.median_bp:.1f} | '
                f'{a.mean_bp:.1f} | {a.t_cost:.2f} |')

    primary = '\n'.join(table_row(label, 'ES high', cut) for cut, label in [
        ('fit', 'Fit · 2007–17'), ('holdout', 'Holdout · 2018, 2021, 2024'), ('full', 'All high RV'),
        ('drop smallest debit', 'Remove best · 2017')
    ])
    rows = []
    for label, v, cut in [('ES high RV', 'ES high', 'full'), ('ES low RV comparator', 'ES low', 'full'),
                          ('SPX close · pre-2000', 'SPX close', 'pre'),
                          ('NDX close · pre-2000', 'NDX close', 'pre'),
                          ('SPX close · 2000–25', 'SPX close', 'full'),
                          ('NDX close · 2000–25', 'NDX close', 'full')]:
        a = tests.loc[v, cut]
        rows.append(f'| {label} | {int(a.n)} | {a.observed_bp:.1f} | {a.matched_mean_bp:.1f} | '
                    f'{a.shuffled_mean_bp:.1f} | {a.p_matched:.3f} | {a.p_shuffled:.3f} | {a.p_selected:.3f} |')
    rows = '\n'.join(rows)
    repeated = ledger.loc[(ledger.variant == 'SPX open') & (ledger['sample'] == 'pre'), 'same_as_signal']
    def group(names):
        return ' / '.join(f'{r.loc["ES high", name].mean_bp:.0f} ({int(r.loc["ES high", name].n)})'
                          for name in names)
    worst = r.loc['ES high', 'full'].worst_share_pct
    low = tests.loc['ES low', 'full']
    doc = f"""## 6. ES holiday iron fly · C

**Pass on the short fly.** The three holdout windows required {hold.observed_bp:.1f} bp of credit on average, against {hold.matched_mean_bp:.1f} bp on matched dates. The 2018 rally and 2024 selloff each consumed a continuous 2% wing even after allowing for the 10:05 entry clock. Without the four firm prices, profitability is unknown.

**21 Dec vendor close.** [March ES](code/i6/current.csv) was {t.close:,.2f}, up {t.week_bp/100:.2f}% in five sessions and below its {t.ma50:,.0f} 50-day mean. RV20 was {t.rv20:.2f} versus {t['median']:.2f} vol. With unchanged history, even the minimum possible 23 Dec RV of {t.rv_floor:.2f} exceeds the maximum trailing median of {t.median_ceiling:.2f}. Settlement verification matters given zero reported volume on {int(t.zero_reported_volume_273)} of 273 deferred observations. The generic series rolls in this window and gives a floor of {today.loc['ES'].rv_floor:.2f}.

- **Pricing and crowd.** VIX9D {ref.short_now:.2f} versus VIX {ref.iv_now:.2f} suggests some holiday calm is priced. Neither prices this fly. Leveraged funds were net short {abs(int(ref.net)):,} S&P contracts but at the {ref.pctile:.1f}th percentile of three-year net positioning on 16 Dec, released 18 Dec and stale by five days. That leaves little evidence of a crowded futures short.
- **Decision.** Recheck the March settlement series on 23 Dec. Stand down at or below the RV threshold. At 10:05 New York on 24 Dec require the 31 Dec close expiry, the nearest strike (ties down), the narrowest symmetric listed wings at least 2% out, simultaneous firm quotes and a positive credit. The cash session closes at 13:00 that day. Flatten deliveries immediately at expiry.

**Measurement.** Zero strict trades. Historical four-leg prices and delivery-specific signals are incomplete. The historical [March-labelled archive](code/i6/march_coverage.csv) has at most {fixed.marks_available.max()} pre-signal marks per delivery against 273 required. D08’s generic ES series supplies {len(es)} high-RV proxies in 2000–25, with 16 low and one missing state. Use the next US equity session’s close to the last December close. Continuous ATM and exactly 2% wings imply a debit of min(absolute terminal move, 200 bp). The inside-wing frequency is a price diagnostic. A win rate and net return are unobservable. The t-statistic tests mean debit against zero on disjoint windows. The original scan saw the holdout.

| ES high RV | n | Inside wings | Median bp | Mean bp | t |
|---|---:|---:|---:|---:|---:|
{primary}

![Required winged ES credit by event and uncertainty in the entry price](charts/i6.png)

**Clock check.** The [quarter-hour ranges](code/i6/timing.csv) put the holdout mean at {lo:.1f}–{hi:.1f} bp using a separate continuous ES tape. At the 21 Dec close that historical hurdle scales to **{equivalent[0]:.0f}–{equivalent[1]:.0f} ES points** before costs against an ideal {ideal_width:.1f}-point wing. The listed package remains unpriced. The 2024 move cleared 2% by as little as {abs(selected.iloc[-1].bar_unclipped_max_bp)-200:.1f} bp, so actual strike rounding matters. 2008, 2018 and 2024 tie at the daily cap, each contributing {worst:.1f}% of total required credit. A unique worst P&L year needs actual premiums.

| Mean required bp | n | Event | Matched | Shuffled | Matched p | Shuffled p | Selected p |
|---|---:|---:|---:|---:|---:|---:|---:|
{rows}

- **Nulls.** Same regime and session count, {int(counts.matched_candidates.min())}–{int(counts.matched_candidates.max())} controls per primary event by entry weekday, month and prior 50-day trend. Shuffles preserve event year. Each of 1,000 shuffles reselects within era. [BH includes all 18 tests](code/i6/variants.csv) across seven original-era variants including cash opens, seven holdouts and four earlier transfers. The low-RV comparator accounts for much of the apparent seasonal calm. Its {low.observed_bp:.1f} bp supplies no evidence on the premium collected. SPX’s pre-2000 open equals the prior close in {int(repeated.astype(bool).sum())}/{len(repeated)} cases, so rely on the close-clock transfer.
- **[Sensitivity](code/i6/robustness.csv).** Mean bp (n) by decade from the 2000s are {group(['2000s','2010s','2020s'])}. Positive versus non-positive prior week gives {group(['week positive','week flat or down'])}. Above versus at or below the 50-day mean gives {group(['above MA50','at or below MA50'])}. The positive week and below-average level give conflicting reads.
- **Economics.** For strike K and width W the required package credit is min(absolute expiry gap to K, W) plus net costs. Sell the straddle at bids and buy wings at offers. Maximum gain is credit, maximum loss W less credit before fees. Historical spreads, fees, financing and delivery slippage are missing. Monthly option studies support two-sided jump risk but leave the holiday credit unanswered.
- **Grade change.** C is the ceiling without executable premiums. Upgrade only on fresh fixed-delivery trades with positive net results, both nulls and BH surviving.

**Sources wanted.** Historical March settlements, 10:05 firm four-leg books, expiry listings, financing and flattening costs. Yahoo ESH26 returned 404. Dukascopy returned partial 503s. Cboe, Federal Reserve, SSRN and NBER full text requests returned 403. [Receipts](code/i6/sources.csv) · [Event ledger](code/i6/events.csv) · [Methods and exclusions](code/i6/README.md) · [All nulls](code/i6/nulls.csv)
"""
    (out / 'section.md').write_text(doc)
