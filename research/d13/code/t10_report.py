"""Render a case-level audit and a concise MYR panel from t10.py outputs."""
import json
import os
import numpy as np
import pandas as pd
from t10 import ROOT, OUT, MGS, KEYS

os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/mpl'))
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

P=ROOT/'detail'
E=pd.read_csv(OUT/'t10_events.csv').set_index('id')
D=pd.read_csv(OUT/'t10_decomposition.csv').set_index(['id','metric'])
S=pd.read_csv(OUT/'t10_splits.csv').set_index(['timing','asset','split','metric'])
V=pd.read_csv(OUT/'t10_paths.csv').set_index(['timing','asset','id'])
N=pd.read_csv(OUT/'t10_nearest.csv')
CHOSEN=E[E.core].index
INK,TEAL,OCHRE,SLATE='#142d45','#087e7d','#c25b29','#506579'
LABELS=['Ruling party loses partner','Election loss','Mahathir resigns','UMNO pulls support','Muhyiddin resigns','Hung parliament','BN pulls support']
ASSETS=['USDMYR','SGDMYR','CNHMYR','MYR vs region','MYR vs G10','KLCI','MGS 10y']


def signed(x,digits=2):
    if pd.isna(x): return '—'
    return f'{x:+.{digits}f}'.replace('-','−')


def get(asset,k,split='core',timing='primary'):
    return S.loc[timing,asset,split,k]


def odds(r,p=''):
    return f"{r[p+'above']:,}/{r[p+'n']:,}"


def base_cell(asset,k):
    r=get(asset,k)
    return f"{odds(r)} · {signed(r['median'])} / {odds(r,'base_')} · {signed(r.base_median)}"


def chart():
    fig,ax=plt.subplots(figsize=(11.5,6.35))
    fig.subplots_adjust(left=.325,right=.928,top=.797,bottom=.225)
    fig.text(.03,.924,'The dollar and regional crosses tell different stories by +2',
             fontsize=16.2,weight='bold',color=INK)
    fig.text(.03,.861,'Prior reference to D0 +2, three marks  /  cumulative log %     •     Positive means a weaker ringgit',fontsize=11,color=SLATE)
    a=[D.loc[(key,'d2')] for key in CHOSEN]
    yy=np.arange(len(a))[::-1]
    for i,(item,y) in enumerate(zip(a,yy)):
        u,r=item.USDMYR,item.ex_region
        if i==len(a)-1: ax.axhspan(-.48,.48,color='#eaf6f4',zorder=-3)
        if pd.notna(r):
            ax.plot([u,r],[y,y],color='#b1c3cf',lw=2,zorder=1)
            ax.scatter([r],[y],color=TEAL,s=100,edgecolor='white',lw=1,zorder=4)
            ax.text(r+(.054 if r>=u else -.054),y,signed(r),va='center',ha='left' if r>=u else 'right',color=TEAL,fontsize=9.7)
        else:
            ax.text(-.95,y,'No offshore quote',va='center',color=SLATE,fontsize=9.3)
        ax.scatter([u],[y],marker='D',color=OCHRE,s=64,edgecolor='white',lw=1,zorder=4)
        ax.text(u+(.054 if pd.isna(r) or u>r else -.054),y,signed(u),va='center',ha='left' if pd.isna(r) or u>r else 'right',color=OCHRE,fontsize=9.7)
    ax.set_xlim(-1.18,1.27)
    ax.set_ylim(-.53,len(yy)-.47)
    ax.set_xticks([-1,-.5,0,.5,1])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_: f'{x:g}%'))
    ax.set_yticks(yy,[f"{V.loc[('primary','USDMYR',key)].d0_date}   {label}" for key,label in zip(CHOSEN,LABELS)])
    ax.spines[:].set_visible(False)
    ax.grid(axis='x',color='#d7e1e6',lw=.7)
    ax.axvline(0,color=INK,lw=.85)
    ax.tick_params(axis='both',length=0,labelsize=9.6,labelcolor=INK,pad=8)
    ax.set_axisbelow(True)
    fig.text(.03,.115,'◆   USDMYR rose in 5/7 vs 2,479/4,819',color=OCHRE,weight='bold',fontsize=10)
    fig.text(.402,.115,'●   Against equal SGD and CNH, 2/6 vs 1,573/3,033',color=TEAL,weight='bold',fontsize=10)
    fig.text(.03,.068,'D0 dates at left. ECB reference crosses, CNH at 14:00 Berlin. THIN  /  seven events, including two related shocks in 2021.',color=SLATE,fontsize=9.3)
    fig.text(.03,.029,'Controls use every complete three-mark window since 2008 for USDMYR and from offshore data availability in 2011 for the regional comparison.',color=SLATE,fontsize=8.85)
    fig.savefig(ROOT/'charts/t10.png',dpi=160,facecolor='white')
    plt.close(fig)


def detailed():
    t=['# Ringgit | government departures and changes of control','',
       '[Events and source IDs](../data/t10_events.csv) · [21–25 Dec developments](../data/t10_updates.csv) · [Paths](../data/t10_paths.csv) · [FX attribution](../data/t10_decomposition.csv) · [All bases and pre-event splits](../data/t10_splits.csv)','',
       '## Which news counted','',
       'Seven federal episodes enter the comparison. A governing partner withdraws, a sitting prime minister abruptly leaves, or an election costs the incumbents control or yields no majority. A minister, party official, former premier or monarch can resign without a change of government. Those cases, claims without a verified transfer, and a preannounced succession are shown separately. State governments are outside the federal study. Related headlines that first trade on the same day count once. July and August 2021 are two marks in one crisis.','',
       'Search covered the dated Reuters headline archive and the two Current Events archives described in [the source note](oil_sources.md). The ledger records publication time where available, with date assumptions otherwise. For the 2008 reports the wire time can trail the original announcement. A moved-clock version uses the alternative shifts in the ledger. The 2018 election is first reflected in European crosses during a Malaysian closure. Its local cash and bond observations both start at the 8 May close and end at the 14 May reopening for D0.','',
       '### D0 dates and outcomes by event','',
       'Each cell starts with the first responsive date. The three numbers are cumulative simple % from the previous mark to D0, +1 and +2, or bp for MGS. A dash is unobserved. Post-election markets may reopen on different dates. The last row is context for the same December episode.','',
       '| Report · * = pooled | USDMYR | MYR per SGD | MYR per CNH | KLCI | MGS 10y |','|---|---|---|---|---|---|']
    def path(asset,key):
        row=V.loc[('primary',asset,key)]
        if pd.isna(row.d0_date): return '—'
        return str(row.d0_date)[5:]+' · '+' / '.join(signed(row[k],0 if asset=='MGS 10y' else 2) for k in KEYS)
    for key,item in E.iterrows():
        t.append('| '+('**•** ' if item.core else '')+f'[{item.report}]({item.source}) {item.description} | '+' | '.join(path(asset,key) for asset in ['USDMYR','SGDMYR','CNHMYR','KLCI','MGS 10y'])+' |')
    t=[s.replace('Report · * = pooled','Report · • = pooled') for s in t]
    t+=['','### Where the dollar stopped explaining the move','',
       'Log returns add exactly. Each line is the prior ECB date to the third reference date (D0 +2), in log %. The broad dollar basket equally weights USD against the nine other G10 currencies. The regional pair averages log USDSGD and log USDCNH changes. Each residual subtracts one benchmark from USDMYR. Positive means MYR underperformance. Neither residual identifies a political cause.','',
       '| Start → end | USDMYR | USD vs G10 | Remainder | USD vs region | Remainder | USD beta × G10 | Beta-adjusted remainder |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for key in CHOSEN:
        r=D.loc[key,'d2']
        t.append(f'| {r.pre} → {r.end} | '+' | '.join(signed(r[k],3) for k in ['USDMYR','broad','ex_broad','regional','ex_region','beta_USD','ex_beta'])+' |')
    t+=['',
       'Dollar beta is the trailing slope of daily log USDMYR on the broad dollar through the prior mark, requiring 63 complete returns. The contribution uses only the slope. The raw unit-beta comparison is available on all seven dates. A residual may reflect Asia, liquidity, other policy news or the timing of the reference rate. [Every leg at all three horizons](../data/t10_decomposition.csv).','',
       'On 18–23 Dec, the [same-hour check](../data/t10_local_hour.csv) using the last hour to 17:00 Kuala Lumpur gives −0.216% USDMYR, −0.009% common SGD/CNH and −0.207% left over. The European references put more of the appreciation in the ringgit. The 21 Dec withdrawal was public before either mark. The 23 Dec evening report of submitted letters is after both marks.','',
       '### How fragile are the directions?','',
       'THIN throughout. Entries show positive moves/n and the unconditional equivalent on the same dates available for the series. Alternate timing moves the two date-only government rows (24 Feb 2020 to the following day and 8 Jul 2021 to the previous day). All the thin dates and one-sided independent binomial tails, including for the small-move thresholds, are in the [split file](../data/t10_splits.csv).','',
       '| Window from pre-news close | D0 | +1 | +2 |','|---|---:|---:|---:|']
    for a,split,clock in [('USDMYR','core','primary'),('USDMYR','core > 0.1%','primary'),('USDMYR','core > 0.25%','primary'),('USDMYR','core','shifted'),('KLCI','core','primary'),('KLCI','core','shifted'),('MYR vs region','core','primary'),('MYR vs region','core','shifted')]:
        cells=[]
        for k in KEYS:
            r=get(a,k,split,clock)
            cells.append(odds(r)+' vs '+odds(r,'base_'))
        t+=['| '+a+' '+split.replace('core','')+' · '+clock+' | '+' | '.join(cells)+' |']
    t+=['','### Five nearest USDMYR states','',
       'Setup measured to 24 Dec 2026, matched to the final close before the indicated D0. Outcomes in simple %. The [full file](../data/t10_nearest.csv) also includes the setup on 18 Dec, ahead of the withdrawal.','',
       '| D0 | Prior 5 | Prior 21 | Distance | D0 | +1 | +2 |','|---|---:|---:|---:|---:|---:|---:|']
    for r in N[(N.asset=='USDMYR')&(N.setup=='latest available')].itertuples():
        t.append(f'| {r.d0_date} | {signed(r.week)} | {signed(r.month)} | {r.distance:.2f} | {signed(r.d0)} | {signed(r.d1)} | {signed(r.d2)} |')
    t+=['','### Price clocks and limits','',
        '- [ECB EXR](../data/market_dates.csv) gives same-date USD, SGD and MYR legs. CNH is the OANDA minute ending at 14:00 Berlin through Sep 2026, then the Yahoo hour ending then. This is only approximately synchronous. No Yahoo daily FX date shifts. Each regional comparison requires every ECB-date mark in the window. FX and KLCI finish 24 Dec. The Kuala Lumpur Yahoo index uses local dates.',
        '- [Traded MGS](%s) uses the workbook’s RAW DATA sheet, ten-year row, positive volume, close inside range, following the repository’s [benchmark convention](../../../history/malaysia_benchmarks.py). The calendar includes every day with any Malaysian bond in the sheet. A missing ten-year observation remains blank. Benchmark changes can alter the yield. The sheet ends 16 Dec, stale by eight days. The missing 14 Dec observation also prevents a complete current setup. MGS has insufficient common state blocks for nearest matches.' % MGS,
        '- [C12 state](../data/t10_state.csv) uses 5/21 sessions, 50/200 means, previous US date for the US two-year, and 20-day log volatility relative to its preceding 252-session median. Yield paths are in bp. Yield state uses proportional changes for prior direction. No direct leveraged-fund TFF contract identified for the requested Malaysian instruments.',
        '','### Sources wanted','',
        'The direct BNM benchmark file, Bursa notices, cabinet statements, component-party and parliamentary letters, and a full timestamped local wire archive. Direct Malaysian government hosts are outside the public allowlist. Party departures and intermediate claims of lost support, especially in 2020–21, are incompletely covered. No source for the precise August 2021 count of MPs was verified. No late December 2026 MGS mark was inferred from Islamic debt, dealer indications or the exchange rate.']
    (P/'t10_extra.md').write_text('\n'.join(t)+'\n')


def main():
    assert odds(get('USDMYR','d0'))=='6/7' and odds(get('MYR vs region','d2'))=='2/6'
    t=['## 10. The ringgit weakened against regional peers in two of six cases by +2','',
       '**THIN.** USDMYR rose on 6/7 government shocks at D0 versus 2,486/4,847 all dates. Only 4/7 moved above +0.10% versus 1,760/4,847. Two sessions later MYR was weaker against equal SGD and CNH in only **2/6** versus **1,573/3,033**. Two events belong to the same 2021 crisis. Six or more D0 rises have a 7.1% independent-draw probability at that base.','',
       'Prior mark to first responsive close D0 and through one and two more sessions, 2008–24 Dec 2026. Cells give **up/n · median % / all dates up/n · median %**, MGS in bp. A rising cross means MYR weakens.','',
       '| Market | D0 | +1 | +2 |','|---|---:|---:|---:|']
    for asset in ASSETS:
        t.append('| '+{'MYR vs region':'MYR per SGD/CNH basket','MYR vs G10':'MYR per G10 basket'}.get(asset,asset)+' | '+' | '.join(base_cell(asset,k) for k in KEYS)+' |')
    t+=['',
        '**21 Dec withdrawal.** From 18 to 23 Dec (D0 +2), USDMYR moved −0.384 log %. Broad USD accounted for −0.164 at unit beta, leaving −0.220. The regional basket moved −0.009, leaving −0.375. At 17:00 Kuala Lumpur the regional residual was −0.207. These are accounting comparisons. On 25 Dec Anwar still claimed support. The last MGS observation was 16 Dec.',
        '',
        'After an up week USDMYR rose at D0 in 5/6 versus 1,290/2,473 comparable dates. After a flat or down week, 1/1 versus 1,171/2,309. [Cases, residuals and clocks](detail/t10_extra.md) · [21–25 Dec reports](data/t10_updates.csv) · [Splits](data/t10_splits.csv) · [Nearest five](data/t10_nearest.csv)',
        '', '![Ringgit against dollar and neighbours over three reference marks](charts/t10.png)']
    (P/'t10.md').write_text('\n'.join(t)+'\n')
    payload=dict(topic=10,headline='USDMYR rose at the first reference mark on 6/7 Malaysian government shocks. MYR lagged equal SGD and CNH on only 2/6 through the third mark.',
                 n=7,base_rate='USDMYR 2,486/4,847 on D0. MYR weaker against the region 1,573/3,033 from prior mark through +2.',
                 caveat='THIN. Two linked 2021 dates, uneven coverage and approximate clocks. December MGS reaction unknown.',
                 assets=['USDMYR','USDSGD','USDCNH','KLCI','MGS 10y'],as_of='2026-12-24',
                 why_rejected='Six initial USDMYR rises looked persistent. Only 4/7 cleared 0.10% versus 1,760/4,847, and the ringgit lagged its neighbours in 2/6 cases by +2.')
    (P/'t10.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n')
    detailed()
    chart()


if __name__=='__main__':
    main()
