"""Rebuild the Japan holiday chart, tables and compact section."""
from __future__ import annotations

import json
import math

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from t02_scan import D, TMP, T, common, daily_supplement, inputs, panel

WINDOWS = {
    'dec': 'Last Tokyo 17:00 → 31 Dec NY close',
    'jan': '31 Dec NY close → first Tokyo 09:00',
    'shut': 'Pre-break Tokyo 17:00 → reopen 09:00',
    'day0': 'Reopen 09:00 → same Tokyo 17:00',
    'day1': 'Reopen 09:00 → next Tokyo 17:00',
    'day2': 'Reopen 09:00 → second subsequent Tokyo 17:00'
}
BASES = {
    'w5': ('5 closes', 0), 'w21': ('21 closes', 0),
    'ma50': ('50-close mean', 0), 'ma200': ('200-close mean', 0),
    'high63': ('At 63-close high', 0), 'rv': ('20-day RV / prior-year median', 1),
    'pos': ('JPY leveraged net contracts', 0), 'pctile': ('Three-year net percentile', 50),
    'y5': ('JGB 2y, five changes', 0), 'y21': ('JGB 2y, 21 changes', 0),
    'us5': ('US 2y, five changes', 0), 'us21': ('US 2y, 21 changes', 0),
    'near_buy': ('Within 1% of prior YTD buy-day high', 0),
    'iv1m': ('USDJPY 1m IV, vol points', 10),
    'ny_w5': ('Prior NY 5 closes', 0), 'ny_w21': ('Prior NY 21 closes', 0),
    'ny_ma50': ('Prior NY 50-close mean', 0), 'ny_ma200': ('Prior NY 200-close mean', 0),
    'ny_high63': ('Prior NY at 63-close high', 0), 'ny_rv': ('Prior NY 20-day RV / median', 1)
}


def pct(x):
    return f'{x:+.2f}%' if np.isfinite(x) else '—'


def pair(a, b, flag=None):
    def item(x):
        x = x.dropna()
        if not len(x):
            return '—'
        hit = x.gt(0) if flag is None else flag(x)
        return f'{hit.sum()}/{len(x)}' + (f' · {pct(x.median())}' if flag is None else '')
    return item(a) + ' vs ' + item(b)


def matched(ctrl, a, name):
    eligible = ctrl[ctrl.event.isin(a.index[a[name].notna()]) & ctrl.shut.notna()]
    return eligible.reset_index().drop_duplicates(['start', 'reopen'])


def qtail(n, k, p):
    return sum(math.comb(n, j)*p**j*(1-p)**(n-j) for j in range(k, n+1))


def summary_table(a, c, turn):
    title = ['| USDJPY, % from each start | Up and median vs matched | Median low vs matched | Median high vs matched | Worst low and date JST |',
             '|---|---:|---:|---:|---:|']
    for key, label in WINDOWS.items():
        if not turn and key in ('dec','jan'):
            continue
        x = a.dropna(subset=[key])
        y = matched(c, a, key).dropna(subset=[key])
        low, high = key+'_low', key+'_high'
        j = x[low].idxmin()
        ts = x.loc[j, key+'_lo_time'] + pd.Timedelta(hours=9)
        title.append(f'| {label} | {pair(x[key], y[key])} | {pct(x[low].median())} vs {pct(y[low].median())} '
                     f'| {pct(x[high].median())} vs {pct(y[high].median())} | {pct(x.loc[j,low])} · {ts:%Y-%m-%d} |')
    return '\n'.join(title)


def state_table(a, turn):
    title = ['| Pre-close field | Side | N / known | Dec leg | Jan leg | Closure | Reopen → D0 | → +1 | → +2 |',
             '|---|---|---:|---|---|---|---|---|---|']
    records = []
    for key, (label, bar) in BASES.items():
        eligible = a[a[key].notna()]
        if key.endswith('high63') or key == 'near_buy':
            groups = [('Yes', eligible[key].eq(0 if key.endswith('high63') else 1)),
                      ('No', eligible[key].ne(0 if key.endswith('high63') else 1))]
        else:
            groups = [(f'>{bar}', eligible[key].gt(bar)), (f'≤{bar}', eligible[key].le(bar))]
        for side, keep in groups:
            selected = eligible[keep]
            n = len(selected)
            note = ' THIN' if 0<n<6 else ''
            values = []
            for w in WINDOWS:
                if not turn and w in ('dec','jan'):
                    values.append('—')
                    continue
                values.append(pair(selected[w], eligible[w]))
                if note and len(selected[w].dropna()):
                    observed = selected[w].dropna()
                    up = int(observed.gt(0).sum())
                    base = eligible[w].dropna()
                    p = base.gt(0).mean()
                    mass = math.comb(len(observed), up)*p**up*(1-p)**(len(observed)-up)
                    records.append(dict(field=key, side=side, window=w, up=up, n=len(observed),
                                        base_up=int(base.gt(0).sum()), base_n=len(base),
                                        iid_probability_exact_up_count=mass,
                                        starts=' '.join(observed.index.strftime('%Y-%m-%d'))))
            title.append(f'| {label} | {side}{note} | {n}/{len(eligible)} | ' + ' | '.join(values) + ' |')
    return '\n'.join(title), records


def plot(a):
    fig, axes = plt.subplots(ncols=3, figsize=(12, 8.6), sharey=True, sharex=True)
    ink, grey, teal, alert = '#132e44', '#536b7b', '#007568', '#ab402a'
    fig.patch.set_facecolor('#fbfcfd')
    fig.subplots_adjust(top=.85, bottom=.116, left=.078, right=.98, wspace=.05)
    fig.text(.04,.942,'USDJPY while Tokyo banks were closed for New Year', fontsize=19, color=ink, weight='bold')
    fig.text(.04,.902,'Each row is the January reopening year. Lines show the minute low and high from each start. Dots show the final return.',
             fontsize=11, color=grey)
    years = a.reopen.dt.year.to_numpy()
    for ax,key,title in zip(axes,('dec','jan','shut'),('Tokyo close → 31 Dec NY','31 Dec NY → Tokyo open','Tokyo close → Tokyo open')):
        ax.set_facecolor('#fbfcfd')
        ax.set_title(title,loc='center',color=ink,fontsize=12,weight='bold',pad=10)
        ax.set_xlim(-5.65,2.9)
        ax.set_xticks([-5,-4,-3,-2,-1,0,1,2])
        ax.set_yticks(years)
        ax.set_ylim(years.min()-.6,years.max()+.6)
        ax.grid(axis='x',color='#dce5e8',lw=.7)
        ax.axvline(0,color='#7d919d',lw=1)
        ax.tick_params(axis='both',length=0,colors=grey,labelsize=10,pad=6)
        ax.spines[:].set_visible(False)
        for y,(_,r) in zip(years,a.iterrows()):
            color = alert if y in [2008,2019] else teal
            if y in [2008,2019]:
                ax.axhspan(y-.45,y+.45,color='#faeae1',zorder=-1)
            ax.hlines(y,r[key+'_low'],r[key+'_high'],color=color,lw=2.1,zorder=2)
            ax.scatter(r[key],y,color=ink,s=26,edgecolor='white',linewidth=.4,zorder=3)
            if key=='shut' and color==alert:
                ax.text(2.72,y,pct(r[key+'_low']),ha='right',va='center',fontsize=9,color=alert,weight='bold')
    fig.text(.04,.049,'Change in %   /   17:00 JST on the last banking day to 09:00 JST on reopening. Split at the final NY close through 31 Dec.',
             color=ink, fontsize=10)
    fig.text(.04,.022,'Pepperstone and OANDA public archives. 24 complete turns. Gaps at Jan 2002, 2005 and 2017. Earlier turns lack Tokyo minutes.',color=grey,fontsize=9.3)
    fig.savefig(D/'charts/t02_tokyo.png',dpi=150)
    plt.close(fig)


def build(df, ctrl, target, nearest, ops, noon, alt):
    sets = {k:d.dropna(subset=['shut']) for k,d in df.groupby('family')}
    a = sets['Turn']
    c = matched(ctrl,a,'shut')
    assert len(a)==24 and len(c)==735 and a.shut_low.le(-4).sum()==2
    assert a.index[a.shut_low.le(-4)].year.to_list()==[2007,2018]
    assert len(ops)==45 and ops.near.sum()==14 and ops.holiday.sum()==3
    assert len(nearest)==5 and (nearest.blocks>=3).all()
    assert (a.index<a.reopen).all() and a.iv1m.count()==2
    plot(a)
    control_keys=['dec','jan','shut','shut_low','shut_high','day0','day1','day2','either','both',
                  'break_low','break_high','break_worst']
    c[['event','start','reopen']+control_keys].to_csv(D/'t02_matched.csv',index=False,float_format='%.5f')
    tail = qtail(len(a),2,c.shut_low.le(-4).mean())
    extreme = ['| From reopening 09:00 JST through final January NY close | Broken vs equal-length controls |',
               '|---|---:|']
    for key, label in [('break_low','Holiday low'),('break_high','Holiday high'),('either','Either'),
                       ('both','Both'),('break_worst','Side furthest from last Tokyo close')]:
        g = matched(ctrl,a,key)
        extreme.append(f'| {label} | {pair(a[key],g[key],lambda s:s.eq(1))} |')
    controls_block = []
    thin = []
    for name, title in [('Turn','New Year'),('Golden','Golden Week'),('September','September')]:
        group = sets[name]
        split, cells = state_table(group, name=='Turn')
        for cell in cells:
            thin.append({'sample':name,**cell})
        controls_block.extend([f'## {title} · {len(group)} complete breaks',
                               summary_table(group,ctrl,name=='Turn'), '### Pre-close splits', split])
    pd.DataFrame(thin).to_csv(D/'t02_thin.csv', index=False,float_format='%.5f')
    near = ['| Last Tokyo day | Distance · blocks | Dec leg | Jan leg | Closure | Low | High | Reopen → D0 | → +1 | → +2 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for d,r in nearest.iterrows():
        vals = [pct(r[k]) for k in ['dec','jan','shut','shut_low','shut_high','day0','day1','day2']]
        near.append(f'| {d:%Y-%m-%d} | {r.distance:.2f} · {r.blocks} | '+' | '.join(vals)+' |')
    h10 = ['| US noon NY on the named Japanese dates | Rise count, median vs matched |','|---|---:|']
    for field, name in [('pre','Last Tokyo date → 31 Dec'),('post','31 Dec → reopening date'),
                        ('full','Last Tokyo date → reopening date'),('day1','Reopen → +1'),('day2','Reopen → +2')]:
        x = noon[noon.event.dt.year<1999].dropna(subset=[field])
        h10.append(f'| {name} | {pair(x[field],alt.loc[alt.event.isin(x.event),field])} |')
    actions = ['| Purchase | ¥bn | JP holiday | Dates and Tokyo session distance |','|---|---:|---|---|']
    for r in ops[ops.near].itertuples():
        actions.append(f"| {r.date:%Y-%m-%d} | {r.JPY_100mn/10:,.1f} | {'yes' if r.holiday else 'no'} | {r.holidays} |")
    latest_high = ops.day_high_proxy.loc[ops.date.eq(T('2026-07-30'))].item()
    text = f"""# 2. USDJPY around Japanese bank holidays

**The two largest yen rallies came after 31 December.** On 3 January 2008 and 3 January 2019 the holiday lows were 4.31% and 5.06% below the previous Tokyo close. The 2019 low printed at 07:36 JST, before Tokyo would normally open. USDJPY was down 2.31% by the reopening, split into −0.74% to the final New York close and −1.59% from there. Both sides of that holiday range held through month-end. Spot prints vary across venues.

- Two of 24 lows reached −4% from the last Tokyo close, against {c.shut_low.le(-4).sum()}/{len(c)} controls. **THIN**. Independent draws from that base would produce two or more in {tail:.1%} of samples of 24. The threshold was chosen descriptively. The ordinary windows overlap.
- The median largest absolute excursion to the first Tokyo open was {a.abs_worst.median():.2f}% vs {c.abs_worst.median():.2f}% over matching periods. The largest positive excursion reached {a.shut_high.max():.2f}% during the January 2009 reopening window.
- **Calendar ahead** · 30 Dec 2026 17:00 JST to 31 Dec 17:00 New York, then to 4 Jan 2027 09:00 JST. The first two Tokyo sessions end at 17:00 on 4 and 5 Jan. D+2 closes 6 Jan. Check range breaks through 29 Jan 17:00 New York. No 2026–27 outcome is available.
- [RBA, February 2019](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) links the 3 January flash move to low liquidity around the New York handover, made worse by the absence of Japanese bank market makers. This is a possible liquidity mechanism. The Golden Week and September directional stories are unknown.

## What happened after the holiday

{chr(10).join(extreme)}

A strict print beyond the low or high qualifies. The comparison runs for the same number of calendar days from 09:00 JST on the control date to 17:00 New York. The January 2000 follow-up contains a missing close. In [individual cases](t02_cases.csv), blank means unknown. The further endpoint is the side of the holiday range furthest from the last Tokyo close, with ties assigned to the low.

## Nearest to 28 December 2026 at 17:00 JST

This is a provisional comparison, two local sessions before the holiday. JPY=X closed the 07:00 UTC hour at {target.tokyo:.3f}, a 63-session high. The last 5 and 21 Tokyo closes gained {target.w5:.2f}% and {target.w21:.2f}%, spot was {target.ma50:.2f}% and {target.ma200:.2f}% above the means, and RV was {target.rv:.2f}× its prior-year median. CFTC leveraged funds were net {target.pos:,.0f} JPY contracts on 21 Dec, published 23 Dec, percentile {target.pctile:.1f}. A reading above the median can still mean net short. JGB 2y and recent IV were unknown on 28 Dec. The July 30 intervention-day high proxy of {latest_high:.3f} is within 1% of this Tokyo mark. Actual MoF deal levels are unavailable.

{chr(10).join(near)}

The C12 distance averages standardized squared gaps within run-up, trend, local yields, yen positioning and RV groups, then equally across available groups before taking the square root. Missing target fields drop out. Missing candidate fields cost one squared unit. Require at least three overlapping groups. JGB data on the target date were absent so only four groups were possible. [Fields and outcomes](t02_nearest.csv).

## How to read the tables

- Units are USDJPY simple %. Rising means yen weakness. Each entry gives **rises/n · median vs base rises/n · median**. Low and high are the worst intraday excursions down and up from the same start, including both endpoints. Reopening to D0, +1 and +2 mean 09:00 JST to 17:00 on that day, the next banking day and the second subsequent banking day. The split at 31 Dec uses the last NY close through that date. An early or Friday close is identified in [the ledger](t02_cases.csv). Each leg resets to its own starting mark.
- For each break, [New Year controls](t02_matched.csv) and other controls use all same-year windows with the same starting weekday and elapsed time to 09:00 JST, with no intervening Japanese closure or Christmas through D+2. New Year controls allow 30 days before year end for January comparisons. Pool unique windows. The control split is the same day offset from the start as the actual NY split. Active FX hours around 1 January can differ. A break crossing a weekend can include gaps in liquidity.
- In split tables, compare each side with all closures in that family **where that field is known**. The base for each window includes all valid observations, including flats. For split groups below six, [dates and chance calculations](t02_thin.csv) give the probability of exactly that many rises from the observed base under independent draws. These are descriptions of tiny cells.
- Pre-state uses the final local close. Use 5 and 21 simple returns, distance from 50/200 arithmetic averages, equality to the highest of 63 closes, 20 log-return sample SD relative to the previous 252 such readings’ median, and domestic/US 2y changes in bp over 5/21 closes. [C12](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12) adapted to USDJPY orientation. US marks and release-gated TFF stop at the prior US date. Supplementary NY fields use the last preceding NY close. Full lookbacks are required. Missing Tokyo Christmas quotes limit local history.
- [C10 Tokyo indications](https://github.com/mayank201181/Claudemacrotrades/blob/6ffe732e7e52a2ab6ae8b73c67f3ea4affb04165/research/c10/iv.csv) give 477 irregular USDJPY option reports through 17 Dec 2026. Use 1m only when published no more than five days before the cutoff. **THIN**. At the 30 Dec 2024 and 2025 Tokyo closes, the latest eligible marks were 10.57 on 27 Dec 2024 and 8.78 on 29 Dec 2025. Only one per side of 10 vol. These two points cannot characterize a volatility regime. The monthly measure was unknown on 28 Dec 2026.

"""
    text += '\n\n'.join(controls_block)
    text += f"""

## Yen purchases around Japanese holidays

{chr(10).join(actions)}

- [MoF daily operations](https://www.mof.go.jp/english/policy/international_policy/reference/feio/foreign_exchange_intervention_operations.csv) from April 1991 through September 2026. We checked all 142 consecutive quarterly totals against daily entries before joining prices. Filter on USD sold and JPY bought. [All 45 days](t02_interventions.csv) include three on a holiday and eleven additional days within three Tokyo sessions. Count open days through the purchase, minus for dates before, plus after. Include actual public dates, substitutes and bank closures. A plain weekend alone does not count.
- The [October](https://www.mof.go.jp/english/policy/international_policy/reference/feio/monthly/20261030e.html) and [November](https://www.mof.go.jp/english/policy/international_policy/reference/feio/monthly/20261130e.html) aggregates both show zero through 26 Nov. Later operations and pre-April 1991 are unknown. No execution prices are published. Use the NY-session high on any earlier same-year purchase date as an upper proxy. Classify within ±1% inclusive. The test uses retrospective operation dates. A qualifying past high survives any subsequent undisclosed activity, but absence of later purchases cannot be inferred.

## Coverage and clocks

- [Calendar](t02_calendar.csv) frozen before price joins. Enumerate all 37 last Tokyo business dates of 1990–2026 and the next business dates. Exclude weekends, Japan national and observed holidays and 31 Dec through 3 Jan. These sessions match **every** date in the [MoF JGB history](https://github.com/mayank201181/Claudemacrotrades/blob/{common.INPUTS}/jp/mof_jgb_yields.csv) from January 1990 through November 2026. Compare every uninterrupted closure containing a weekday holiday on 29 Apr–6 May or in September with at least four calendar days between last and next sessions. An intervening open day separates episodes. Ad hoc partial days may be missing.
- Pepperstone via C12 from 1999 through 2004, then [OANDA](https://github.com/bunqii/OANDA_USDJPY_USDJPY/tree/4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5) minute OHLC through 11 Dec 2026. Use the opening print of the 00:00 UTC minute and last completed bar starting within five minutes before 08:00 UTC. Stored extreme times are UTC bar starts. Each path requires all intervening NY 17:00 closes Monday–Friday except 25 Dec and 1 Jan. For 31 Dec 2012–15 only, accept the final early mark matching the same vendor’s daily close, 18:01 UTC in 2012–13 and 19:00 UTC in 2014–15. Thin bars and gaps within days can miss live extremes. January 2002, 2005 and 2017 fail the close test at 31 Dec 2001, 31 Dec 2004 and 2 Jan 2017 respectively. Pre-1999 Tokyo times are missing.
- [22–28 Dec audit](t02_marks.csv) · Yahoo FX hourly bars use their actual UTC start, never a daily date label. Tokyo selects 07:00 UTC, New York 16:00 local. The 25 Dec Tokyo hour traded while the NY session was closed. Weekends are excluded. Tokyo and NY FX, US 2y through 28 Dec, [JGB 2y](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv) through 25 Dec with 28 Dec unknown. H.10 ends 24 Dec. CFTC report dates, MoF operations and dated IV quotes are not daily closes. No IV observations in the audit week. [Input hashes](t02_sources.csv) and [shared sources](common_sources.csv).

### 1990–98 supplement · different clock

{chr(10).join(h10)}

[Federal Reserve H.10](https://www.federalreserve.gov/releases/h10/hist/dat00_ja.htm) via the full XML archive, NY noon on the named dates, same-length ordinary controls. First leg can be zero when both dates coincide. Exclude missing eligible US weekdays. These marks miss the Tokyo opening and intraday extremes. [Separate date-only returns](t02_noon.csv) span all years. None enter the minute sample.

### Sources wanted

Time-stamped Tokyo USDJPY through 1998, the missing NY closes, executed MoF levels, daily interventions after September, a regular dated pre-break ATM option series and 28 Dec JGB2. Cboe JYVIX request denied (403), Yahoo JYVIX unavailable (404), FRED IV queries and Dukascopy hourly probe unavailable (503). No implied-volatility estimate was substituted for missing data.
"""
    (D/'t02_tables.md').write_text(text)
    return a, c, tail


def run():
    df, ctrl, target, nearest, ops = panel(inputs())
    noon, alt = daily_supplement()
    a, c, tail = build(df, ctrl, target, nearest, ops, noon, alt)
    section(a, c, tail)


def section(a, c, tail):
    lines = ['| USDJPY, start → end | Rises/n · median | Same weekday and length |',
             '|---|---:|---:|']
    for key, label in WINDOWS.items():
        x,y = pair(a[key],c[key]).split(' vs ')
        lines.append(f'| {label} | {x} | {y} |')
    known = a[a.high63.notna()]
    high = known[known.high63.eq(0)]
    assert len(high)==3 and len(known)==13
    note = f"""## 2. Tokyo New Year · the unusual part was the downside tail

**Median absolute excursion was 1.14% vs 1.11% over ordinary windows.** From the final Tokyo 17:00 to the first 09:00 JST, USDJPY printed a low at least 4% below the starting mark twice in 24 turns vs 10/735 controls. **THIN** · 3 Jan 2008 and 3 Jan 2019, lows of −4.31% and −5.06%. Independent draws at that base give {tail:.1%} odds of at least two. Controls overlap and the cutoff is descriptive.

{chr(10).join(lines)}

- **Ahead** · 30 Dec 2026 17:00 JST → 31 Dec NY close → 4 Jan 2027 09:00 JST. Reopening to the last January NY close broke either holiday extreme in 22/23 vs 696/700 controls. The 2019 range alone held. [RBA](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) cites absent Japanese market makers during the thin NY handover.
- **Pre-state** · 28 Dec at 17:00 JST was a 63-close high. At such highs, USDJPY rose over the closure in {pair(high.shut,known.shut)} across all known states (rises/n · median). **THIN**, December 2000, 2009 and 2024. The final pre-holiday mark is still ahead. [All splits, five nearest, Golden Week and September](t02_tables.md). Early Tokyo minutes are missing and only two turns have eligible 1m IV.
- **MoF** · The [daily ledger](t02_interventions.csv) has 14 of 45 yen purchases within three Tokyo sessions of holidays, including three on holidays, 29 Apr 2024 and 4 and 6 May 2026. Daily disclosures stop at September 2026. Execution levels are unknown.

![USDJPY ranges in the two legs around 31 Dec and across the whole closure](charts/t02_tokyo.png)
"""
    (TMP/'section.md').write_text(note)
    (TMP/'bullet.md').write_text(f'- **Tokyo closure** · Last Tokyo 17:00 → first 09:00 JST saw ordinary median absolute excursions (1.14% vs 1.11%) but two USDJPY lows at least 4% below the start in 24 turns vs 10/735 matched windows. **THIN**, Jan 2008 and 2019, {tail:.1%} by independent draws. Controls overlap.\n')
    digest = dict(topic=2, headline='USDJPY traded at least 4% below the last Tokyo close in two of 24 New Year shutdowns, January 2008 and 2019.',
                  n=24,base_rate='10/735 matching ordinary windows from 17:00 to 09:00 JST. Median absolute excursion 1.14% over closures vs 1.11% matched.',
                  caveat='THIN. Both extremes came after 31 Dec. Overlapping controls, no Tokyo minutes before 1999, three incomplete later turns.',
                  assets=['USDJPY'],as_of='2026-12-28',
                  why_rejected='The 2019 flash move stood out, but the usual maximum absolute excursion exceeded comparable dates by only 0.03 percentage points.')
    (TMP/'digest.json').write_text(json.dumps(digest,indent=2)+'\n')
    coverage = [
        ('Calendar coverage and gap audit', 'done','All 37 turns enumerated from 1990. Exact agreement with Japan JGB dates through Nov 2026.'),
        ('Last Tokyo close to first open, returns and intraday excursions','partial','24 complete turns. No 1990–98 Tokyo tape. Three later turns fail a close check. Separate H.10 noon supplement.'),
        ('31 Dec split','done','Both legs for each complete turn, last NY session through 31 Dec with four dated early closes.'),
        ('Reopening through two following sessions','partial','D0, +1, +2 on 24 comparable turns. Separate available legs in t02_cases.csv.'),
        ('Matched same-length ordinary windows','done','735 distinct year, weekday and length matches for the complete turns.'),
        ('Golden Week and September comparison','partial','39 and 35 observed breaks with intraday paths, same controls and splits. No early tape.'),
        ('Three-month high','partial','63 Tokyo closes required. 13 turns have complete lookbacks, previous NY independently reported.'),
        ('Implied volatility','partial','Two pre-close published monthly indications within five days. Thin, 28 Dec unknown.'),
        ('Realised volatility','partial','Tokyo RV20 / prior 252 median and NY sensitivity. Missing local closes limit full histories.'),
        ('JPY CFTC leveraged positions','partial','15 sample turns with reports available by the prior US date.'),
        ('Same-year intervention level within 1%','partial','Official execution levels unavailable. Same NY session high proxy, retrospective dates.'),
        ('Every yen purchase on or within three sessions of holidays','partial','All 45 MoF days and 14 qualifying dates. Apr 1991–Sep 2026 published, later monthly zero through 26 Nov.'),
        ('January range breaks','partial','23 paths through month-end. Both, either and furthest side vs matched windows.'),
        ('C12 pre-state, conditional counts and reactions','partial','5/21 changes, 50/200 means, local and US 2y, RV and TFF. Missing windows excluded explicitly.'),
        ('Nearest five and ensuing paths','done','Provisional 28 Dec 17:00 JST. JGB 2y missing on target day, distance uses remaining blocks.'),
        ('22–28 Dec data check and timestamps','done','t02_marks.csv distinguishes Tokyo 25 Dec print from NY holiday. US and Tokyo FX through 28 Dec.'),
        ('Base rates, thin cases and odds','done','Matched windows or all known states alongside conditional figures. Dates and simple counts in t02_thin.csv.'),
        ('Seasonal mechanism','done','RBA February 2019 on closure liquidity. Other seasonal directions unknown.'),
        ('Chart and tables','done','t02_tables.md and charts/t02_tokyo.png. Individual dates, outcomes and nearest in CSV.')
    ]
    (TMP/'coverage.md').write_text(''.join(f'| 2 | {item} | {status} | {detail} |\n' for item,status,detail in coverage))


if __name__ == '__main__':
    run()
