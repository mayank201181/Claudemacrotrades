"""Regenerate the two linked tables, figure and short D15 section after the T01 mark build."""
import json
from matplotlib import pyplot as plt
import numpy as np
import pandas as pd

from common import D, AUDIT, END
from t05_scan import run, intraday, save, W


def read(name):
    return pd.read_csv(D/f't05_{name}.csv')


def verify_tape():
    rows=[]
    for series in ['dxyhour','dxy5','ust10hour','TU','TY']:
        if series in ('TU','TY'):
            q=pd.read_csv(D/f'.cache/t01/{series}_panel.csv',index_col='date',parse_dates=True)
            for d,r in q.reindex(AUDIT).iterrows():
                rows.append(dict(series=series,date=d,clock=r.clock,last=r.c,source=r.mark))
        else:
            y=intraday(series).close
            for d in AUDIT:
                a=y.loc[y.index.normalize()==d].dropna()
                rows.append(dict(series=series,date=d,clock=a.index[-1].strftime('%H:%M') if len(a) else None,
                                 last=a.iloc[-1] if len(a) else None,source='Yahoo last bar by NY date'))
    save(pd.DataFrame(rows),'tape_check')


def chart(s):
    fig,axs=plt.subplots(1,2,figsize=(10,4.1))
    ink='#193449'
    fig.subplots_adjust(top=.70,left=.16,right=.97,bottom=.23,wspace=.19)
    fig.text(.03,.895,'A large goods miss usually preceded a lower GDPNow estimate',color=ink,
             size=15,weight='bold')
    fig.text(.03,.80,'08:30 NY goods release → first update that day or later, vs prior estimate for the same quarter',
             color='#425765',size=10.5)
    for ax,title,k in zip(axs,['Any downgrade','Cut of at least 1.0 pp'],['delta','one_point']):
        a=s.loc[('linked',slice(None),k),:].reset_index().set_index('condition')
        a=a.loc[['z <= -1','-1 < z < 1','z >= 1']]
        num=list(a.lower)+[a.all_lower.iloc[0]]
        den=list(a.n)+[a.all_n.iloc[0]]
        p=np.array(num)/den*100
        ax.barh([3,2,1,0],p,color=['#00796f','#6188a1','#6188a1','#a6b3bd'],height=.62)
        ax.set_yticks([3,2,1,0],['z ≤ −1','−1 < z < 1','z ≥ 1','All matched'] if k=='delta' else [])
        ax.set_xlim(0,110)
        ax.set_xticks([0,25,50,75,100],['0','25','50','75','100%'])
        ax.set_title(title,color=ink,size=11,loc='left',weight='bold')
        ax.set_axisbelow(True)
        ax.grid(axis='x',color='#e2e8ed',lw=.75)
        ax.tick_params(length=0,labelcolor=ink,labelsize=10,pad=6)
        ax.spines[:].set_visible(False)
        for i,(n,m,v) in enumerate(zip(num,den,p)):
            ax.text(v+2,3-i,f'{n}/{m}',size=10,color=ink,va='center')
    fig.text(.03,.045,'2015–26   |   Atlanta Fed archive × ForexFactory   |   z uses prior surprises only. Concurrent data also move the model.',
             size=9,color='#425765')
    fig.savefig(D/'charts/t05_gdpnow.png',dpi=160)
    plt.close(fig)


def table(s,rows):
    out=[]
    for label,k,c,metric in rows:
        r=s.loc[(k,c,metric)]
        def one(p):
            val=r[p+'median']
            v=f'{val:+.3f}'.rstrip('0').rstrip('.') if abs(val)>1e-8 else '0'
            return f"{r[p+'lower']:,}/{r[p+'n']:,} · {v}"
        out.append('| '+label+' | '+one('')+' | '+one('all_')+' |')
    return '\n'.join(out)


def generate():
    u,g,q=run()
    assert u.cut.sum()==38 and len(u)==1791 and g.status.eq('matched').sum()==119
    verify_tape()
    s=read('summary').set_index(['event','condition','measure']).sort_index()
    assert s.loc[('linked','z <= -1','delta'),'lower']==26
    assert s.loc[('linked','z <= -1','one_point'),'lower']==6
    assert s.loc[('first GDP','any cut','gdp_surprise'),'lower']==13
    a=read('pre').query('condition=="cut" and measure=="US2_next" and field=="w21"')
    assert list(a.lower)==[13,3] and list(a.n)==[21,17]
    assert list(a.all_lower)==[381,330] and list(a.all_n)==[972,811]
    assert len(read('nearest'))==45
    chart(s)
    rows=[(c,'linked',c,'delta') for c in ['Miss','Meet or beat','z <= -1','-1 < z < 1','z >= 1']]
    rows+=[('z ≤ −1, net export contribution','linked','z <= -1','dnx'),
           ('z ≤ −1, inventory contribution','linked','z <= -1','dinv')]
    goods_table=table(s,rows)
    cuts_table=table(s,[(asset+' '+win,'updates','cut',asset+'_'+win)
                        for asset in ['US2','US10','DXY'] for win in ['D0','next']])
    intra_table=table(s,[(label,'intraday','Miss',key) for label,key in [
        ('TU 08:30 → 09:30','TU_0830_0930'),('TU 08:30 → close','TU_0830_close'),
        ('TY 08:30 → 09:30','TY_0830_0930'),('TY 08:30 → close','TY_0830_close'),
        ('10y TNX 08:20 → 09:20','TNX_0820_0920_bp'),('10y TNX 08:20 → final bar','TNX_0820_close_bp'),
        ('DXY 08:00 → 09:00','DXY_0800_0900'),('DXY 08:00 → close','DXY_0800_close')]])
    inv=[]
    for r in u[u.trade_led].itertuples():
        bea=f'{r.inv_to_bea:+.2f}' if r.complete else 'open'
        inv.append(f"| {r.date.date()} | {r.target.to_period('Q')} | {'advance' if r.aei else 'full'} | "
                   f"{r.delta:+.2f} | {r.dnx:+.2f} | {r.dinv:+.2f} | {r.inv_after:+.2f} | {bea} |")
    inv_table='\n'.join(inv)
    nearest=read('nearest')
    near='\n'.join(f'| {r.date} | {r.pre} | {r.model_change:+.2f} | {r.D0:+.0f} | {r.next_date} | {r.next:+.0f} |'
                   for r in nearest.query('event=="updates" and asset=="US2"').itertuples())
    section=f"""## 5. GDPNow often fell after a goods miss. A full point was rarer

**26/30** advance goods misses of at least one historical standard deviation saw the next same-quarter estimate fall, vs **72/108** matched releases. Only **6/30** lost ≥1 pp vs **7/108**. On 28 Dec, −$162.7bn vs TradingView’s earlier −$148bn is a provisional −$14.7bn miss. No verified survey or subsequent model observation. Last verified Q4 estimate **+0.78% on 23 Dec**, down 0.69 pp from 17 Dec.

| After any ≥1 pp model cut | Lower · median | All updates, lower · median |
| --- | --- | --- |
{cuts_table}

D0 is prior close → update close, next is that close → following close. Treasury yields in bp, DXY in %. Update times unknown. **If US2 had risen in the 21 sessions to the prior close**, it fell on the next leg in 13/21 vs 381/972. After flat/down runs, 3/17 vs 330/811. Co-releases matter. The first official GDP print missed in 13/22 affected quarters vs 26/48 overall. Later inventories covered the whole cut in 0/4 completed advance cases with net exports also cut ≥1 pp vs 4/13 large cuts with any net export downgrade (THIN).

[Case dates, intraday goods reactions, inventory offsets, pre-event splits and sources](t05.md)

![Frequency of lower GDPNow on the first update after advance goods](charts/t05_gdpnow.png)
"""
    (W/'section.md').write_text(section)
    notes=f"""# 5. Advance goods and GDPNow, 1 Jan 2015 through 28 Dec 2026

**A weaker goods number often reached the model but was a poor substitute for a GDP release forecast.** The quarterly comparison below counts each first print once, even if the model cut repeatedly. All times New York. Figures are annualised real US GDP growth or changes in its contributions in percentage points unless stated otherwise.

## The 28 Dec release

The signed goods balance was −$162.7bn. The 26 Dec TradingView forecast, still −$148bn in the [28 Dec pre-release file](https://github.com/worrawoot-git/economic-calendar/blob/9e365453584bfade99bc40d0ce903eaee9402d4d/data.json), implies −$14.7bn. The later file shows −$147.2bn, implying −$15.5bn. Survey provenance is unknown. Keep this print apart from historical z-scores. The latest verified Atlanta Fed workbook row is **23 Dec, Q4 +0.7758%**, from +1.4654% on 17 Dec. Inventories accounted for −0.330 pp of that −0.690 pp revision. A public GDPNOW mirror has the same level indexed to the target quarter. It cannot establish a 28 Dec release or rule one out.

## Goods surprise → first dated update

08:30 goods release → first dated model update on or after the release, measured against the preceding estimate for that same target quarter. Of 119 matched, 102 same-day, 16 one day later and one three days later. Limit four calendar days and no year crossing. Simultaneous releases and missing model timestamps preclude clean attribution. Negative surprise means a wider deficit.

| Condition | Lower · median change, pp | All comparable, lower · median |
| --- | --- | --- |
{goods_table}

Of these, 109 updates explicitly name the advance indicators report. In those rows 58/69 misses preceded a downgrade vs 73/109, and 26/30 at z ≤ −1 vs 72/107. For z ≤ −1, 6/30 had a cut ≥1 pp vs 7/108 across all z-matched releases, with 1/57 between −1 and +1 and 0/21 at +1 or higher. [All pairings and exclusions](t05_goods.csv) · [All comparisons](t05_summary.csv).

## Any cut ≥1 pp in one update

Use unrounded model levels and the same target, with no change computed across a quarterly reset or against a BEA estimate. This gives 38 cuts across 1,791 changes. Differencing displayed one-decimal levels would give 44. For these model dates, D0 is prior close → update date close and next is that close → next session close. Changes are bp for US2 and US10 and % for DXY. Daily marks include other news during the session. The archive has no model release clock.

| Window | Lower · median | All updates, lower · median |
| --- | --- | --- |
{cuts_table}

Removing 2020 leaves the 2y lower on D0 in 20/30 (−2 bp) vs 644/1,622 (0 bp) and on the next leg in 14/30 (0 bp) vs 655/1,630 (0 bp). [Daily paths](t05_paths.csv) · [Cut dates and sensitivity](t05_cuts.csv) · [Full model ledger](t05_updates.csv).

**Official GDP.** First BEA print for the forecast target minus its own archived consensus. Negative in 13/22 completed quarters with any qualifying cut (median −0.30 pp) vs 26/48 overall (−0.10 pp). For large co-occurring trade and headline cuts, 3/5 missed (−0.50 pp) vs 26/48 (−0.10 pp), THIN, roughly 58% chance of at least three under the ordinary hit rate. [First releases by quarter](t05_first_gdp.csv) include the 23 Dec 2025 first Q3 print under the vendor’s “Prelim” label, verified by the dated BEA row. Workbook first estimates round to all 48 archived prints. Q4 2026 remains open.

## Did inventories reverse trade?

Each line below requires a trade release and declines ≥1 pp in both headline and net export contribution. Some updates bundled other news. The first three changes are previous forecast → update. The last two compare inventory contribution at that update with the final model and the first BEA estimate for the **same target quarter**. The open row stops on 23 Dec.

| Update | Target | Report | GDP | Net exports | Inventory | Later model inventory Δ | To BEA inventory Δ |
| --- | --- | --- | --- | --- | --- | --- | --- |
{inv_table}

THIN. In the four completed advance cases, later model inventories covered the net export loss in 1/4 vs 6/13 large headline cuts with any net export decline (38% chance of ≤1), the full headline loss in 0/4 vs 4/13 (23% chance). By the BEA print the inventory gain covered the trade loss in 0/4 vs 5/13 (14%). The lone model offset was May 2020 when net exports explained only a fraction of the headline change. [Broader and majority-share definitions](t05_inventory.csv) keep 29 Jan 2026 full trade separate from advance results.

## Goods-day intraday check

Price changes in % for TU and TY futures proxies and DXY, yield changes in bp for Cboe TNX. [Exact dates and close clocks](t05_intraday.csv). TU/TY require a complete 08:30–09:30 tape and a same-source close, generally 15:00, shortened sessions per file. Brackets for TNX and DXY use hourly opens from 2025, starting 10 and 30 minutes early. TNX ends with the 14:20 bar, DXY at the daily close.

| NY window | Goods miss, lower · median | All goods, lower · median |
| --- | --- | --- |
{intra_table}

On 28 Dec alone DXY from the bar ending immediately before 08:30 moved +0.027% to 09:00, +0.026% to 09:30 and +0.040% to the daily close. No full earlier matched five-minute window in the feed. The short 27 Nov tape misses that interval. From 24 Dec close to 28 Dec close, both yields were flat and DXY rose 0.341%. The following session is pending. [Ordinary releases, misses and beats](t05_summary.csv) include daily fallback windows, the same D0 and next convention anchored to the goods release.
"""
    notes+=f"""
## Pre-event state

At 24 Dec close before the current release, 2y was up 22 bp in 21 sessions. In that rising regime, 2y fell between model cut close and following close in **13/21**, median −2 bp vs **381/972**, 0 bp. After a flat or falling month it fell in **3/17**, +2 bp vs **330/811**, 0 bp. The comparable D0 counts were 13/21 vs 397/966 and 10/17 vs 307/809. The current goods surprise is not a verified model cut.

[State on 24 Dec](t05_target.csv) · [Every pre-event split](t05_pre.csv) · [Nearest five per asset and event set, with both close changes](t05_nearest.csv). All measured through the last close **before** each event. C12 via common.py uses 5/21-session price or yield moves, distance to 50/200-session means, 5/21-session US 2y change, 20-return realised volatility divided by its trailing 252-session median and last released CFTC leveraged funds net TU, TY or dollar index contracts and three-year percentile. Above vs at/below zero, one for RV and 50 for percentile. Cash yields use bp. Intraday futures condition on their underlying yield state. Futures nets keep contract signs. Nearest matches minimise equal-block standardised distance, requiring three blocks and both subsequent marks. Below are the five nearest cut days for 2y.

| Cut | Prior close | GDPNow Δ, pp | Prior → cut close, bp | Following date | Cut close → following, bp |
| --- | --- | --- | --- | --- | --- |
{near}

## Event search and omissions

- [Release dates](t05_release_dates.csv), [model dates](t05_dates.csv) and [calendar audit](t05_audit.csv) were fixed before joining outcomes. For US goods we searched ForexFactoryScraper's USD series named “Goods Trade Balance”, separate from “Trade Balance”. 133 releases from 30 Jul 2015 through 27 Nov 2026 plus 28 Dec TradingView. No entries in Dec 2018, Jan/Mar/Apr 2019, Oct/Nov 2025. Double releases in May 2019 and Jan 2026. Delayed or combined reports and archive gaps are possible. Of five dates shared with full trade only 19 Feb 2026 has a forecast and explicit advance report. Of 133, six lack forecasts and eight encounter a model reset. No missing dates added after observing outcomes.
- Surprise = signed actual minus same-series archived forecast. Survey collection method unverified. z subtracts that series’ strictly prior average surprise and divides by its strictly prior sample standard deviation, requiring 12 prior values. GDP uses its own longer history. No standardisation of the Atlanta Fed model revision as a calendar surprise.
- Use the Atlanta Fed workbook’s ContribArchives, checked against TrackingArchives over 1,909 dated rows for completed quarters. Add Q4 2026 from Contributions. This restores five 2025 updates missing in that tab on 12 Aug, 3 and 10 Sep, 5 and 24 Nov. The resulting 1,839 model dates in the analysis include four same-target gaps over ten days, listed in the audit. A publication missing from both archives cannot be ruled out.
- [Market turns](t05_market_turns.csv) are separated from pooled close changes. Prior close → final December close (zero if equal), then final December close → first January close. [Model turns](t05_model_turns.csv) split later inventory and GDP changes at the last forecast known on 31 Dec. The GDP surprise compares two numbers for a single release.
- Control rows use all comparable matched releases, update dates or first prints, with the same state and horizon where relevant. Lower means strictly negative, keeping zeros in the denominator. In the summary, `one_point` is a negative flag for a ≥1 pp cut. THIN means 1–9 observations. Chance is the one-sided binomial tail at the control fraction, in the observed direction. Repeated target quarters and common news limit independence.

## Sources and rerun

[Dated source records](t05_sources.csv) · [Daily audit](t05_availability.csv) · [Bar audit](t05_tape_check.csv). US Treasury marks via common.py, DX-Y.NYB exchange date on the US equity grid via t03_sources.py, and Topic 1 TU/TY through 28 Dec. No Yahoo FX daily dating assumption. All four required closes on 22, 23, 24 and 28 Dec exist. Christmas and the weekend are excluded. The 24 Dec futures proxy close uses the daily feed with the intraday window unavailable. Hourly TNX and DXY and five-minute DXY end 28 Dec. Weekly positions last available 23 Dec. Last first GDP 29 Oct. A missing endpoint never shifts the horizon.

Run `python research/d15/code/t05_report.py` after the shared inputs and Topic 1 calendar and market marks. This rebuilds the event audit and checks hashes before joining outcomes. Public intraday feeds have rolling retention. Preserve receipts and distinguish an expired quote from a flat day.

### Sources wanted

Timestamped Atlanta Fed history and an independently dated estimate after 23 Dec, original survey medians including 28 Dec, and longer exact intraday yield and DXY coverage. Direct FRED GDPNOW download and a second public mirror returned HTTP 503. The Atlanta Fed site was outside the available source list. A direct early TradingView archive request also failed. The 26 Dec file supplies the comparator, checked against the pre-release snapshot from topic 4.
"""
    (D/'t05.md').write_text(notes)
    (W/'coverage.md').write_text("""| 5 | Goods event search, completeness and date freeze | done | [Year audit](t05_audit.csv), frozen date hashes. Missing months and duplicate months identified. |
| 5 | Advance goods surprise vs consensus, prior z | partial | 127 archived forecasts out of 133 goods entries from July 2015. Survey provenance uncertain. 28 Dec separate provisional comparator. |
| 5 | Next GDPNow update and latest dated level | partial | [119 same-target matches](t05_goods.csv). Latest verified 23 Dec +0.776%. No later estimate confirmed. |
| 5 | One-point cuts and close → next | done | [38 cuts](t05_cuts.csv), 2y, 10y and DXY prior → event → following close. Rounded threshold also shown. |
| 5 | Intraday and ordinary releases | partial | [TU/TY proxies, TNX and DXY](t05_intraday.csv) for goods. Hourly brackets start early. Model times unknown, daily fallback. |
| 5 | Official first GDP surprise | done | [All 48 first prints](t05_first_gdp.csv), own prior history. 22 affected completed quarters, Q4 2026 pending. |
| 5 | Same-quarter inventory reversal | done | [Offsets](t05_inventory.csv) at final model and first BEA print. Four completed advance cases with both cuts ≥1 pp. |
| 5 | Pre-event 5/21, 50/200, US2, RV, leveraged positioning | done | [Counts on both sides](t05_pre.csv) for all three assets at both daily horizons. |
| 5 | Nearest five | done | [Dated matches and outcomes](t05_nearest.csv) to 24 Dec state for model cuts, goods misses and z ≤ −1. |
| 5 | Bases and THIN | done | [Ordinary direction, median and small-group chance](t05_summary.csv), inventory table separately. |
| 5 | 22–28 Dec and year turns | done | [Marks](t05_availability.csv), [bar clocks](t05_tape_check.csv), [market](t05_market_turns.csv) and [model](t05_model_turns.csv) legs. |
| 5 | Chart | done | [Goods surprise to model change](charts/t05_gdpnow.png). |
""")
    (W/'bullet.md').write_text("""- **After a large GDPNow cut, 2y follow-through split by the prior month.** After a ≥1 pp cut, US 2y fell from update close to next in 13/21 after a rising month vs 381/972 ordinarily, but only 3/17 after a flat or falling month vs 330/811. The 28 Dec goods miss followed a +22 bp month. No fresh model cut verified. [5](t05.md)
""")
    (W/'candidate.md').write_text("""### 5. US 2y after a one-point GDPNow cut

Every unrounded Atlanta Fed update ≥1 pp below its same-quarter predecessor, excluding quarter resets. Split on 2y strictly up over 21 sessions to the prior close vs flat/down. Measure the 2y bp change and fraction strictly negative from that update close to the next Treasury close against all eligible same-state updates. Keep co-releases. Separate year turns. Check actual publication precedes the close. The scan found 13/21 vs 381/972 and 3/17 vs 330/811. Repeated target quarters and uncertain publication clocks are key limitations.
""")
    digest=dict(topic=5,headline="GDPNow fell on the first update after 26/30 advance goods misses of at least one historical standard deviation. Only 6/30 lost a full point.",
                n=30,base_rate="72/108 lower and 7/108 down at least 1 pp across matched releases with a surprise history",
                caveat="Concurrent data and uncertain survey provenance. Last verified Q4 estimate +0.78% on 23 Dec, before the 28 Dec release.",
                assets=['US 2y','US 10y','DXY','GDPNow'],as_of="2026-12-28",
                why_rejected="A one-point model cut did little to separate first GDP misses, 13/22 affected quarters against 26/48 overall.")
    (W/'digest.json').write_text(json.dumps(digest,indent=2)+'\n')


if __name__=='__main__':
    generate()
