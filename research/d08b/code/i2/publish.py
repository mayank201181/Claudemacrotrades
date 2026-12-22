"""PM-facing output from the checked EM ledgers."""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

from inputs import ASOF, CCY, CORE, HERE
from study import PRE, PRIMARY, WIDE

NAVY, TEAL, BRICK, SLATE = '#18314b', '#086f6b', '#b34b32', '#496176'


def signed(x):
    return f'{x:+.2f}'.replace('-', '−')


def figure(turns):
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':11,
                         'text.color':NAVY, 'axes.labelcolor':SLATE,
                         'xtick.color':SLATE, 'ytick.color':SLATE,
                         'axes.spines.top':False, 'axes.spines.right':False,
                         'axes.spines.bottom':False, 'axes.spines.left':False})
    fig, ax = plt.subplots(figsize=(12,5.1), dpi=150, facecolor='white')
    fig.subplots_adjust(left=.062, right=.975, top=.746, bottom=.19)
    x = np.arange(len(turns))
    fit = (turns['set'] == 'fit').sum()
    ax.set_axisbelow(True)
    ax.axvspan(fit-.5, x[-1]+.55, color='#eef3f6', lw=0, zorder=-2)
    ax.grid(axis='y', color='#dfe5ea', lw=.7)
    ax.axhline(0, color=NAVY, lw=1)
    ax.bar(x,turns.rank_15, width=.58, color=TEAL, zorder=2)
    ax.scatter(x,turns.fixed_15, marker='D', s=48, c=BRICK, edgecolors='white',
               linewidths=1, zorder=3)
    ax.set_xticks(x, [f'{d:%y}' for d in turns.entry])
    ax.set_ylim(-4.6, 5.6)
    ax.set_yticks([-4,-2,0,2,4])
    ax.set_xlim(-.6, x[-1]+.55)
    ax.tick_params(axis='both', length=0, pad=7)
    ax.text(fit-.22,5.15, 'HOLDOUT   2019–25', ha='left', va='center', color=SLATE,
            fontsize=9.5, weight='bold')
    fig.text(.06,.91,'Re-ranking won 5 of the last 7 turns. Today’s weights won 3.',
             weight='bold', fontsize=17)
    fig.text(.06,.85,'December entry year   /   Spot move to the last joint day by 15 January   /   USD per 100 on each side',
             color=SLATE, fontsize=11.2)
    items = [Patch(color=TEAL, label='Re-rank each December'),
             Line2D([],[],marker='D', color=BRICK, ls='', label='Freeze 21 Dec 2026 weights')]
    fig.legend(handles=items,loc='center left',bbox_to_anchor=(.055,.786),frameon=False,
               ncols=2,fontsize=10.4, handlelength=1.2, borderpad=0)
    fig.text(.06,.042,'BIS daily FX and policy rates   /   Fixed weights are retrospective. Neither series contains forward points or fees.',
             fontsize=10, color=SLATE)
    fn = HERE.parents[1] / 'charts/i2.png'
    fn.parent.mkdir(exist_ok=True)
    fig.savefig(fn, metadata={'Software':'D08b'})
    plt.close(fig)


def publish(core,pre,live,clock,stats,nulls,old,support):
    turns = core[core.turn]
    crisis = pre.loc[pre.entry.dt.year.eq(1998) & pre.turn].iloc[0]
    support_summary = support.drop_duplicates('exclusion').set_index('exclusion')
    clean = support_summary.loc['no shared returns']
    strict = support_summary.loc['no shared signal through exit']
    figures = stats.set_index(['variant','group'])
    v = nulls.set_index('variant')
    sh, sh_tail = v.loc[PRIMARY], v.loc[PRIMARY+'_holdout']
    h, all_ = figures.loc[PRIMARY,'holdout'], figures.loc[PRIMARY,'full']
    fixed = figures.loc['fixed_15','holdout']
    base, scenario = figures.loc[PRIMARY,'other months'], figures.loc['policy_15','holdout']
    legs = []
    for r in live.itertuples():
        pct = '—' if np.isnan(r.lf_net_pct_oi) else f'{r.lf_net_pct_oi:+.1f}%'.replace('-', '−')
        px = f'{r.spot:,.2f}' if r.area == 'ID' else f'{r.spot:.4f}'
        legs.append(f'| {r.ccy} | {r.weight:+.0%} | {px} | {r.cut} | {r.policy:.2f}% | {r.policy_date:%d %b} · {r.age_days}d | {pct} |')
    def row(name,key=PRIMARY,group='holdout'):
        r = figures.loc[key,group]
        fmt = '— | — | —'
        if group in ['full','holdout']:
            test = v.loc[key + ('_holdout' if group == 'holdout' else '')]
            fmt = f'{test.p_shuffled:.3f} | {test.p_matched:.3f} | {test.p_selected:.3f}'
        return (f"| {name} | {int(r.up)}/{int(r.n)} · {r.hit:.0%} | {signed(r['median'])} | "
                f"{signed(r['mean'])} | {r.t:.2f} | {fmt} |")
    table = [row('Fit 2005–18',group='fit'), row('Holdout 2019–25'), row('All turns',group='full'),
             row('Other months',group='other months'), row('By 8 Jan · holdout','rank_08'),
             row('Ex-BRL · holdout','ex_BRL'), row('Today fixed · holdout','fixed_15'),
             row('Nine EM · holdout',WIDE)]
    tests = [row('Ex-BRL · all','ex_BRL','full'), row('Today fixed · all','fixed_15','full'),
             row('Nine EM · all',WIDE,'full'), row('1998–2004 ex-IDR',PRE,'full')]
    carry = live.static_carry.dot(live.weight)
    actual = turns[['w_'+CCY[c] for c in CORE]]
    exact = (actual.to_numpy() == live.weight.to_numpy()).all(axis=1).sum()
    assert exact == 0 and old.same_allocation.all()
    assert (h['mean']>0 and h['median']>0 and sh.p_matched<=.10 and sh.p_selected<=.10)
    assert fixed['median']<0 and int(fixed.up)==3 and int(h.up)==5
    def med(group):
        return signed(figures.loc[PRIMARY,group]['median'])
    def mean(group):
        return signed(figures.loc[PRIMARY,group]['mean'])
    step = turns.loc[turns.worst_step.idxmin()]
    trough = turns.loc[turns.trough.idxmin()]
    tail = old.tail(int(h.n))
    oldmedian = tail.d08_ex_BRL.median()
    summary = dict(
        topic='EM carry over the turn',
        headline=(f"Re-ranking won {int(h.up)}/{int(h.n)} recent turns in spot, median {signed(h['median'])} USD per "
                  f"100 each side. The 21 Dec weights won {int(fixed.up)}/{int(fixed.n)}, median {signed(fixed['median'])}."),
        n=int(all_.n),
        caveat='B for spot only. The scan saw the holdout. Zero complete simultaneous forward or NDF trades. Confirm Jakarta’s 24 Dec closure.',
        assets=['USD'+CCY[c] for c in CORE], as_of=ASOF.date().isoformat(), grade='B',
        holdout=f"Spot {int(h.up)}/{int(h.n)} · median {signed(h['median'])} USD per 100/side",
        null_rank=f'{sh["rank"]:.0f}th · selection p {sh.p_selected:.3f}',
        state='Provisional 22 Dec rank, 23 Dec entry · verify Jakarta',
        pm='Pass on fixed weights. The recent median flips negative without BRL.')
    (HERE/'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False)+'\n')
    note = f"""## 2. EM carry over the turn · B for the spot comparison

**Pass on the provisional basket.** Annual re-ranking earned a median {signed(h['median'])} over the last seven turns. Applying 21 December’s weights retrospectively gave {signed(fixed['median'])}. No historical allocation matched today’s exactly. Amounts below are USD per 100 on each side before tie netting.

**The rank may be due today.** QuantLib’s Jakarta exchange calendar and the holidays package’s Indonesian government calendar both flag 24 December. The [joint calendar](code/i2/clock.csv) puts the 16:00 London rank on **{clock['signal']:%d %b}**, entry on **{clock['entry']:%d %b}** and exit on {clock['exit']:%d %b %Y}. Verify local FX hours, including Mumbai on 15 January. A different holiday calendar moves the clock. Re-rank on effective announced rates at cutoff. Skip the whole basket if any joint day or required firm leg is unverified.

| Local leg | Weight | USD pair, 21 Dec | Cut | Policy | Stamp · age | LF net / OI |
|---|---:|---:|---|---:|---|---:|
{chr(10).join(legs)}

- Policy marks are stale by the days shown versus 21 December. The common US midpoint was {live.usd.iloc[0]:.3f}% on 15 December, stale by 6 days. The CFTC report for 16 December, published 18 December and stale by 5 days, shows leveraged funds were long BRL and MXN and short ZAR. A BRL unwind into MXN strength hurts both sides. The futures data cover three legs and cannot establish NDF consensus.
- **Break-even.** At unchanged spot, flat ACT/365 policy rates imply {carry:+.3f} USD over {(clock['exit']-clock['entry']).days} days, or {carry*50:.2f} bp of gross for the full round trip. The fixed basket’s recent mean needs {abs(fixed['mean']):.2f} USD of forward benefit just to offset spot. On historical re-ranked weights the holdout mean cost budget is {h['mean']:.2f} with zero points or {scenario['mean']:.2f} under static policy accrual. Offshore basis, residual-tenor marks and bid/offer are unknown. **Zero** complete one-month forward trades, including BRL, INR and IDR NDFs, qualify for net P&L.

| Window or basket | Wins/n · hit | Median | Mean | t | Shuffle p | Match p | Selection p |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(table+tests)}

![Annual EM spot performance of the re-ranked basket and current weights](charts/i2.png)

- **Earlier transfer.** [1998–2004](code/i2/prior_ex_IDR.csv) keeps all seven market calendars and ranks only four currencies. No IDR policy rate is imputed. December 2001 lacks the 31 December marks. The 1998 turn lost {abs(crisis[PRE]):.2f} USD, including {signed(crisis.contrib_BRL)} from BRL. Only one earlier variant is available.
- **Concentration.** Adding KRW, PLN, HUF and CZK weakens the result. Excluding BRL on the original calendar flips the recent median, though the [D08 marks](code/i2/scan_comparison.csv) give {signed(oldmedian)} ex-BRL. The new calendar changes {int(old.changed_entry.sum())} entries and {int(old.changed_exit.sum())} exit versus D08. All allocations agree. The original five’s recent median was {signed(tail.d08_rank_15.median())} on D08 marks.
- **Risk.** Five-currency worst joint-session loss {signed(step.worst_step)} on {step.worst_step_date:%d %b %Y}. Worst cumulative mark {signed(trough.trough)} on {trough.trough_date:%d %b %Y}. Both omit intraday risk. Removing the best turn leaves {mean('drop best')} mean. Median for the 2000s, 2010s and 2020s was {med('2000s')}, {med('2010s')}, {med('2020s')}. After a positive versus nonpositive five-session move it was {med('week up')} versus {med('week nonpositive')}. Above both 50/200 means, mixed and below both gave {med('above')}, {med('mixed')} and {med('below')}.
- **What survives.** The original scan saw the holdout. The full mean beats the other-month mean by {all_['mean']-base['mean']:.2f} USD. Matching on entry weekday, month and prior basket trend leaves {int(sh.controls_min)}–{int(sh.controls_max)} controls per turn. {sh.fraction_with_turn_overlap:.0%} of shifted matched windows share days with a turn. [Removing all shared returns](code/i2/support.csv) still leaves a match for {clean.supported}/21 individually, but only {clean.max_simultaneous}/21 simultaneously. Requiring disjoint signals too reduces that to {strict.max_simultaneous}/21. The tail fails the matched and selection tests. Reselecting among 13 variants cannot undo the wider D08 search. A needs independent replication after actual forwards and fees, including a less BRL-dependent result.
- **Evidence and gaps.** [Prior studies](prior_research.csv) document carry crash risk, segmented NDF prices and prefunding. None establishes this calendar premium. BIS daily USD spot and effective rates approximate the London cut. IDR policy begins 5 July 2005, leaving no earlier five-leg December. Of 231 other windows, three lack a verifiable cutoff rank and three signal before the previous position clears. November 2026 uses an Indian observation 31 days old.

[Events and skipped controls](code/i2/events.csv) · [Nine EM](code/i2/transfer.csv) · [Cuts](code/i2/stats.csv) · [Nulls](code/i2/variants.csv) · [Dated sources](code/i2/sources.csv) · [Methods](code/i2/README.md)

**Sources wanted** — simultaneous London bids and offers at entry and for the same delivery at exit, daily marks, fees, archived announcement times and local FX business-day notices. NBER 14082 and 14473 PDFs returned HTTP 403. The public abstracts were available. The 2–3 February 1999 FOMC minutes also returned 403.
"""
    (HERE/'section.md').write_text(note)
    figure(turns)
