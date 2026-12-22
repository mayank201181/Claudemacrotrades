"""Item 4 pipeline. Run python study.py /external/cache [--offline] with D08 Git objects present."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from events import (GRIDS, HORIZONS, LEVELS, START, check_scan, classify, complete,
                    cost_sensitivity, diagnostic_sets, stats, tape)
from figure import chart
from inputs import END, HERE, acquire, h15_and_treasury, positioning, verify_vintage
from nulls import match_calendar, scan_penalty, tests


def write(frame, name):
    frame.to_csv(HERE / f'{name}.csv', index=False, float_format='%.12g', date_format='%Y-%m-%d')


def add_paths(e, y):
    for day, ev in e[e['sample'].ne('blocked')].iterrows():
        last = END if pd.isna(ev.end20) else ev.end20
        path = (ev.entry_bp - 100*y.loc[ev.entry:last]).round()
        if len(path):
            e.loc[day, ['through', 'mark_n', 'last_yield_bp', 'last_pnl_bp', 'mae_bp', 'mfe_bp']] = [
                str(last.date()), len(path), round(100*y.loc[last]), path.iloc[-1], -path.min(), path.max()]


def describe(samples, variants):
    rows, cuts = [], []
    for name, (e, b) in samples.items():
        q = complete(e)
        groups = list(diagnostic_sets(e, b))
        groups.append(('non-crossing rises since holdout began',
                       b[b.index >= q.index[q['sample'].eq('holdout')].min()]))
        if name == '10y round':
            groups.append(('excluding 4.50%', q[q.level_bp.ne(450)]))
        for h in HORIZONS:
            for label, frame in groups + [('drop best', q.drop(q[f'long{h}'].idxmax()))]:
                info = stats(frame, h)
                rows.append(dict(grid=name, cut=label, h=h, **info))
                if (label == 'original' or (name != '5y round' and label.startswith('level '))
                        or (name, label, h) == ('10y round', 'holdout', 20)):
                    continue
                cuts.append(dict(variant=f'{name} / {label} / +{h}', role='diagnostic', n=info['n']))
    for h in HORIZONS:
        cuts.append(dict(variant=f'10y executable same issue / +{h}', role='unavailable', n=0))
    return pd.DataFrame(rows), pd.concat([variants, pd.DataFrame(cuts)], ignore_index=True)


def matched_diagnostics(e, b):
    q = complete(e)
    nearest = np.abs(q.ix.to_numpy()[:, None] - b.ix.to_numpy()).min(axis=0)
    rows = []
    for label, base in [('ordinary', b), ('exclude all signal overlap', b[nearest >= 20])]:
        solutions = match_calendar(q, base)
        for h in HORIZONS:
            target = q[f'long{h}'].to_numpy()[solutions[:, 0]].mean(axis=1)
            other = base[f'long{h}'].to_numpy()[solutions[:, 1]].mean(axis=1)
            rows.append(dict(pool=label, h=h, available=len(base), max_matched=solutions.shape[-1],
                             assignments=len(solutions), signal_bp=target.mean(),
                             control_bp=other.mean(), gap_bp=(target-other).mean(),
                             min_gap=(target-other).min(), max_gap=(target-other).max()))
    return pd.DataFrame(rows)


def fmt(x):
    return (f'{x:+.1f}' if x else '0.0').replace('-', '−')


def format_stats(d):
    rows = ['| Sample | n | +12 hit | Median | Mean | t | +20 hit | Median | Mean | t |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for grid, label, title in [
        ('10y round', 'earlier', '1962–89'),
        ('10y round', 'fit', 'Fit · 2003–08'),
        ('10y round', 'holdout', '**Holdout · 2023–26**'),
        ('10y round', 'original', 'Original era · 1990+'),
        ('10y round', 'all non-crossing rises', 'Other rises · all'),
        ('10y round', 'spaced non-crossing rises', 'Other rises · spaced'),
        ('10y placebo', 'original', 'Placebo · +15 bp'),
        ('5y round', 'original', '5y · same rule'),
    ]:
        a, b = [d.loc[grid, label, h] for h in HORIZONS]
        assert a.n == b.n
        fields = [title, str(int(a.n))]
        for r in (a, b):
            fields.extend([f'{r.hit:.0%}', fmt(r['median']), fmt(r['mean']), f'{r.t:.2f}'.replace('-', '−')])
        rows.append('| ' + ' | '.join(fields) + ' |')
    return '\n'.join(rows)


def format_levels(samples):
    rows = ['| Round | n | +12 mean | +20 mean | Placebo | n | +12 mean | +20 mean |',
            '|---|---:|---:|---:|---|---:|---:|---:|']
    for lev in LEVELS:
        fields = []
        for key in ['10y round', '10y placebo']:
            _, offset = GRIDS[key]
            done = complete(samples[key][0])
            q = done[done.level_bp == lev + offset]
            fields.extend([f'{(lev+offset)/100:.2f}%', str(len(q))])
            fields.extend([f"{q[f'long{h}'].mean():+.2f}".replace('-', '−') if len(q) else '—'
                           for h in HORIZONS])
        rows.append('| ' + ' | '.join(fields) + ' |')
    return '\n'.join(rows)


def report(samples, variants, diagnostics, wider, matching, costs, net, rank):
    d = diagnostics.set_index(['grid', 'cut', 'h']).sort_index()
    e, _ = samples['10y round']
    q = complete(e)
    r = variants[variants.role == 'primary'].iloc[0]
    tail = variants[variants.variant == '10y round / holdout / +20'].iloc[0]
    assert int(r.n) == len(q) == 9 and r.p_shuffled > .1 and r.p_selected > .1
    h = d.loc['10y round', 'holdout', 20]
    live = e[e['sample'].eq('open')].iloc[0]
    latest = e.loc[END]
    assert latest.blocked_by == live.name == pd.Timestamp('2026-12-01')
    # K.8 holiday list. This is an expected calendar only. Count actual prints for any exit.
    projection = pd.bdate_range(live.name, '2026-12-31').difference(pd.to_datetime(['2026-12-25']))
    assert projection[int(live.mark_n)] == END and projection[20] == pd.Timestamp('2026-12-30')
    recent = costs[costs['sample'].ne('earlier') & costs.horizon.eq(20)]
    five = q[q.level_bp.eq(500)]
    matches = matching[matching.h.eq(20)].iloc[0]
    purge = matching[matching.h.eq(20)].iloc[1]
    assert len(q[q.level_bp.eq(450)]) == 4 and h.wins == 3 and latest.signal_bp == 502
    summary = dict(
        topic='US 10y · mixed-trend round-level crossings',
        headline=f'All three recent longs gained on CMT, averaging +{h["mean"]:.0f} bp. The 21 Dec recross falls inside the 1 Dec window.',
        n=len(q),
        caveat=f'Nine completed CMT proxies. Earlier mean −4.6 bp, selection p {r.p_selected:.3f}. No same-CUSIP net test.',
        assets=['US10Y', 'US5Y'], as_of=str(END.date()), grade='C',
        holdout=f'3/3 · {fmt(h["mean"])} bp mean, {fmt(h["median"])} median, CMT',
        null_rank=f'{r.rank_pct:.1f}% · selection p {r.p_selected:.3f}',
        state='5.02% · 21 Dec cross inside 1 Dec proxy window',
        pm='Pass even if flat. Most of the gain came at 4.50%.')
    (HERE / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    section = f"""## 4. US 10y · the 5% recross falls inside an existing window

**C · Pass on a fresh buy.** The [Treasury close](code/i4/sources.csv) rose from {latest.prior_bp/100:.2f}% on 18 Dec to {latest.signal_bp/100:.2f}% on 21 Dec. The prior close sat below its 50-mark mean ({latest.prior_ma50_bp/100:.4f}%) and above its 200 ({latest.prior_ma200_bp/100:.4f}%). On the continuous signal clock, the 1 Dec cross at {live.signal_bp/100:.2f}% blocks re-entry. Its 2 Dec entry proxy at {live.entry_bp/100:.2f}% was {fmt(live.last_pnl_bp)} bp at D+{live.mark_n:.0f}, down from {fmt(live.mfe_bp)} bp. D+20 projects to 30 Dec, subject to actual CMT prints. If the 1 Dec trade was skipped, the recross qualifies for 22 Dec at 15:30 NY (13:00 if an early close is announced). Missing execution legs cancel entry. The rule has no price stop.

- **Positioning.** Leveraged funds were net short {abs(net)/1e6:.3f}m 10y futures, at the {rank:.1f}th percentile over three years ([CFTC](code/positioning.csv), 16 Dec, released 18 Dec, positions stale by 5 days versus the close). A squeeze would hurt shorts, though cash-futures basis hedges can inflate that net. At 5% alone the median gain was {fmt(five.long20.median())} bp against up to {five.mae_bp.max():g} bp adverse on closes.
- **What was known.** [Fed work](prior_research.csv) links the 2023 move through 5% to term premium and the reversal partly to changing rate expectations. Treasury auction cycles also move on-the-run premia. Neither establishes incremental value from the round number.

**Measurement.** A positive bp result means yields fell from D+1 to the indicated CMT mark. This approximates the gain per DV01. Of 18 original-era triggers, eight overlapped and one remains open. The same nine completed signals enter both horizons. No trade had verified same-CUSIP bid, offer, fees and financing. The latest three were visible in D08, so the holdout is contaminated.

{format_stats(d)}

Both controls require an upward day, the same mixed trend, no round cross and prior yields of 3.75–5.75%. The all-days benchmark has 24 overlapping-window clusters at +20. Spacing through +20 leaves 35 trades. Each level below counts only retained signals in its own pooled grid.

{format_levels(samples)}

![Completed 10y signals and paths after the four 5% crossings](charts/i4.png)

- **Selection.** At +20 the full mean beat {r.rank_pct:.1f}% of 1,000 disjoint date shuffles (p {r.p_shuffled:.3f}). The final three draw slots alone gave p {tail.p_shuffled:.3f} against the holdout. There was just one joint assignment matching those three dates. Repeating the best of {variants.p_selected.count()} full-period comparisons gave p {r.p_selected:.3f}. Shifting the wider [D08 search](code/i4/scan_menu.csv) together gave p {wider['p']:.3f} across {wider['unique']} distinct windows and groups.
- **Matching.** Exact weekday, calendar month and trend controls exist separately for all nine, but the two October slots conflict. Across {matches.assignments:.0f} maximum assignments only {matches.max_matched:.0f}/9 can be matched without overlap. The average gap was {fmt(matches.gap_bp)} bp. Removing controls sharing any signal exposure leaves {purge.max_matched:.0f}/9 and {fmt(purge.gap_bp)} bp. No full-support pass.
- **Concentration.** Drop the best event and +20 averages {fmt(d.loc['10y round', 'drop best', 20]['mean'])} bp. Exclude 4.50% and it falls to +7.0, close to the +5.8 all-days control. The 2000s supplied the entire fit and the 2020s the entire holdout. Prior-week up versus flat/down gave +18.5/+11.3 bp (n = 2, 7). Rising versus non-rising prior 50-mark mean gave +16.1/+1.5 bp (n = 7, 2). Earlier history had one win and two flats. The 5y transfer averaged −14.8 bp in fit and +29.3 in holdout.
- **Execution.** Gross +20 break-even drag was {fmt(r.mean_bp)} bp per entry DV01, just {fmt(r.mean_bp-d.loc['10y round', 'all non-crossing rises', 20]['mean'])} bp incremental to other rises. [Treasury Fig. 4.7](https://home.treasury.gov/system/files/276/joint-staff-report-the-us-treasury-market-on-10-15-2014.pdf#page=72) suggests about 4.5/256 price points round trip, 8/256 stressed, or {recent.spread_bp.mean():.2f}/{recent.stress_spread_bp.mean():.2f} bp on model DV01. Indicative par accrual less effective fed funds averaged {recent.carry_bp.mean():+.2f} bp. Financing is unsecured here. Actual repo, roll effects, fees and fills remain unmeasured.
- **Upgrade** if independent signals outside 4.50% beat fully matched controls after selection and BH with the same issue priced at both ends.

**Sources wanted.** Archived benchmark quotes at 15:30 NY and 13:00 on announced early closes, issue repo and fees. Treasury CMT uses indicative inputs around 15:30. FRED returned 503 for SOFR, DFF and CMT cross-checks. NBER PDFs returned 403 and two Federal Reserve liquidity article links returned 404. [Source log](code/i4/sources.csv) · [Events and skips](code/i4/events.csv) · [All splits](code/i4/diagnostics.csv) · [Nulls](code/i4/variants.csv) · [Method](code/i4/README.md)
"""
    (HERE / 'section.md').write_text(section)


def run(cache, offline):
    scan = acquire(cache, offline)
    ys, ff = h15_and_treasury(cache, scan)
    net, rank, history = positioning(cache, scan)
    verify_vintage(ys, ff, history)
    samples = {}
    for name, (tenor, offset) in GRIDS.items():
        x = tape(ys[tenor], offset)
        e, b = classify(x)
        add_paths(e, ys[tenor])
        if name == '10y round':
            cross = check_scan(x, e, b, scan)
        samples[name] = e, b
    ledger = pd.concat([a.assign(grid=name) for name, (a, _) in samples.items()])
    cols = ['grid', 'sample', 'strict_trade', 'blocked_by', 'level_bp', 'prior_bp', 'prior_ma50_bp',
            'prior_ma200_bp', 'week_bp', 'slope_bp', 'signal_bp', 'entry', 'entry_bp', 'end12',
            'long12', 'end20', 'long20', 'through', 'mark_n', 'last_yield_bp', 'last_pnl_bp', 'mae_bp', 'mfe_bp']
    write(ledger[cols].rename_axis('signal').reset_index(), 'events')
    variants, support = tests(samples)
    e, b = samples['10y round']
    menu, wide = scan_penalty(ys[10], cross, scan['t16_summary.csv'], complete(e).long20.mean())
    write(menu, 'scan_menu')
    write(pd.DataFrame([wide]), 'scan_null')
    write(support, 'match_candidates')
    matching = matched_diagnostics(e, b)
    write(matching, 'match_check')
    diagnostics, variants = describe(samples, variants)
    assert variants.variant.is_unique
    write(diagnostics, 'diagnostics')
    write(variants, 'variants')
    costs = cost_sensitivity(e, ff)
    write(costs, 'costs')
    chart(ys[10], e, HERE.parents[1] / 'charts/i4.png')
    report(samples, variants, diagnostics, wide, matching, costs, net, rank)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    run(args.cache, args.offline)
