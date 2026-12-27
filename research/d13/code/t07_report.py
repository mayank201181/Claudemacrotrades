"""Tables, direct diagnostics and chart for the China release scan."""
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binom
from t07 import ASSETS, M, N, DETAIL, DATA, ROOT, FF, TV, INPUTS, WINDOWS

os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/mpl'))
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt

INK, TEAL, AMBER, SLATE = '#122942','#087E7D','#C45D27','#51667A'
D = pd.read_csv(DETAIL/'t07_marks.csv')
S = pd.read_csv(DETAIL/'t07_splits.csv').set_index(['survey','asset','metric','split'])
DISPLAY = {'Copper':'COMEX copper','Iron ore':'CME iron ore','DCE ore':'Dalian iron ore','SHFE copper':'Shanghai copper'}
LOW,HIGH='beat below 50','beat above 50'


def row(asset,field,group,survey=M):
    if (survey,asset,field,group) not in S.index:
        return None
    return S.loc[(survey,asset,field,group)]


def fmt(r,prefix='',absolute=True):
    if r is None or not r[prefix+'n']:
        return '—'
    s = f"{r[prefix+'above']}/{r[prefix+'n']} · {r[prefix+'median']:+.2f}"
    if absolute:
        s += f" · {r[prefix+'abs_median']:.2f}"
    return s


def headline():
    rows = []
    for asset,metric,label in [('AUDUSD','m30','AUDUSD +30m'),('AUDUSD','m60','AUDUSD +60m'),
                               ('USDCNH','m60','USDCNH +60m'),('HSCEI','d0','HSCEI D0'),
                               ('SHFE copper','d0','SHFE copper D0'),('Copper','d0','COMEX copper D0'),
                               ('DCE ore','d0','Dalian ore D0'),('Iron ore','d0','CME ore D0')]:
        a,b = row(asset,metric,LOW),row(asset,metric,HIGH)
        rows.append('| '+label+' | '+' | '.join([fmt(a),fmt(b),fmt(a,'ordinary_'),fmt(a,'base_')])+' |')
    return rows


def paired():
    m=D[D.survey==M]
    left = m[m.asset=='SHFE copper'].set_index('date')
    right = m[m.asset=='Copper'].set_index('date')
    q = left[['utc','pre','d0_date','actual','forecast','surprise','z','ordinary','d0']].rename(columns={'d0':'SHFE'})
    q = q.join(right[['pre','d0_date','d0']].rename(columns={'pre':'pre_US','d0_date':'d0_US','d0':'COMEX'}))
    q = q[q.SHFE.notna() & q.COMEX.notna() & q.d0_date.eq(q.d0_US)]
    for venue,src in [('SHFE',left),('COMEX',right)]:
        for key in ['d0_turn','d0_dec','d0_jan']:
            q[venue+'_'+key] = src[key]
    q['same_start_date']=q.pre.eq(q.pre_US)
    q['comparison']=np.select([(q.surprise>0)&(q.actual<50),(q.surprise>0)&(q.actual>50)],[LOW,HIGH],'other')
    q['SHFE_minus_COMEX_pp']=q.SHFE-q.COMEX
    q['window']='each prior local close to first post-release local close, same end date, ≤2 calendar days'
    q.to_csv(DETAIL/'t07_copper.csv',float_format='%.7g')
    result = []
    for pool in [q,q[q.same_start_date]]:
        def show(x):
            return f"{(x.SHFE>0).sum()}/{len(x)} · {(x.COMEX>0).sum()}/{len(x)} · {x.SHFE_minus_COMEX_pp.median():+.2f}"
        result.append('| '+('Same end' if pool is q else 'Same start and end')+' | '+
                      ' | '.join(show(x) for x in [pool[pool.comparison.eq(LOW)],pool[pool.comparison.eq(HIGH)],
                                                  pool[pool.ordinary],pool])+' |')
    return result


def chart():
    labels = [('AUDUSD','m60','AUDUSD   +60m'),('USDCNH','m60','USDCNH   +60m'),
              ('HSCEI','d0','HSCEI   D0'),('SHFE copper','d0','Shanghai Cu   D0'),
              ('Copper','d0','COMEX Cu   D0'),('DCE ore','d0','Dalian iron ore   D0'),
              ('Iron ore','d0','CME iron ore   D0')]
    fig,ax = plt.subplots(figsize=(11.5,6.5))
    fig.subplots_adjust(left=.205,right=.635,bottom=.196,top=.778)
    fig.text(.03,.915,'A manufacturing beat below 50 split the two copper closes',
             fontsize=17.5,weight='bold',color=INK)
    fig.text(.03,.85,'Share of positive moves  /  NBS releases, Jan 2012–Nov 2026.   Counts at right show up / observed.',
             fontsize=11,color=SLATE)
    for i,(a,m,label) in enumerate(labels):
        low,high = row(a,m,LOW),row(a,m,HIGH)
        y = 6-i
        nums=[(low.above,low.n),(high.above,high.n),(low.ordinary_above,low.ordinary_n),(low.base_above,low.base_n)]
        ax.plot([100*k/n for k,n in nums[:2]],[y,y],c='#b4c4cc',lw=1.5)
        for j,((k,n),color,marker) in enumerate(zip(nums,[AMBER,TEAL,SLATE,INK],['o','o','s','|'])):
            ax.scatter([k/n*100],[y],s=65 if j<2 else 44,c=color if j!=2 else 'white',
                       edgecolor=color if j!=3 else None,marker=marker,zorder=3+j)
            ax.text(105+20*j,y,f'{k}/{n}',fontsize=10.5,ha='center',va='center',color=color,fontfamily='DejaVu Sans Mono')
    for j,(h,c) in enumerate(zip(['Beat <50','Beat >50','Ordinary','All'],[AMBER,TEAL,SLATE,INK])):
        ax.text(105+20*j,6.72,h,fontsize=9.8,ha='center',va='bottom',weight='bold',color=c)
    ax.set(xlim=(0,100),ylim=(-.5,6.5),yticks=range(6,-1,-1),yticklabels=[a[-1] for a in labels])
    ax.set_xticks(range(0,101,20),[str(x)+'%' for x in range(0,101,20)])
    ax.grid(axis='x',color='#DEE7EB')
    ax.tick_params(length=0,pad=10,labelsize=10,colors=INK)
    for border in ax.spines.values():
        border.set_visible(False)
    fig.text(.03,.105,'●   Beat and print below 50',color=AMBER,fontsize=10)
    fig.text(.28,.105,'●   Beat and print above 50',color=TEAL,fontsize=10)
    fig.text(.54,.105,'□   Ordinary   |z| < 1',color=SLATE,fontsize=10)
    fig.text(.76,.105,'│   All releases',color=INK,fontsize=10)
    fig.text(.03,.060,'FX uses the last completed pre-release minute to +60m. D0 runs from the prior close to the first close within two calendar days.',color=SLATE,fontsize=9)
    fig.text(.03,.025,'Venues close at different times. A quote moving later in New York does not establish a reversal of the Shanghai reaction.',color=SLATE,fontsize=9)
    fig.savefig(ROOT/'charts/t07.png',dpi=160,facecolor='white',metadata={'Software':'D13'})
    plt.close(fig)


def report():
    paired_rows=paired()
    chart()
    r=row('Copper','d0','30–31 Dec')
    p=binom.cdf(r.above,r.n,r.base_above/r.base_n)
    text = ['## 7. China’s official PMI and the 50 threshold','',
            '**A beat below 50 looked different by copper venue.** On the 12 releases with the same D0 closing date, Shanghai rose 9 times and COMEX 3, versus 74/142 and 68/142 across paired releases. The ordinary-release counts were 64/128 and 60/128. Both contracts had different currencies and closing hours.',
            '', 'Manufacturing, Jan 2012–Nov 2026. Cells give **up/n · median % · median absolute %**. FX runs from the last completed pre-release minute. D0 runs from the prior close to the first local close within two calendar days. Ordinary means |z| < 1. The two beat columns exclude exactly 50.',
            '', '| Market and window | Beat below 50 | Beat above 50 | Ordinary | All releases |',
            '|---|---:|---:|---:|---:|', *headline(),'',
            f'**THIN, 30–31 Dec.** COMEX rose {r.above}/{r.n} at D0 versus {r.ordinary_above}/{r.ordinary_n} ordinary and {r.base_above}/{r.base_n} overall. The chance of at most one rise at that base is {p:.1%} under independent draws. The year-end story is unknown. Across all manufacturing dates, Shanghai copper rose at D0 on 43/91 after a positive five-session run-up and 39/67 otherwise, versus 72/144 ordinary and 82/158 overall.',
            '', 'The staged 26 Dec calendar lists **31 Dec, 09:30 Singapore**, manufacturing forecast 49.5. No non-manufacturing forecast is shown there. Forex Factory supplies the historical consensus. Its official non-manufacturing series includes construction. Pure services consensus is unavailable.',
            '', '[All release windows, ordinary days and year-end legs](detail/t07_tables.md) · [Surprise ledger](data/t07_calendar.csv) · [Pre-event splits](detail/t07_splits.csv) · [Five nearest](detail/t07_nearest.csv)',
            '', '![Manufacturing beats by threshold, local closes versus FX at 60 minutes](charts/t07.png)']
    (DETAIL/'t07.md').write_text('\n'.join(text)+'\n')
    obj = dict(topic=7,headline='After manufacturing PMI beat but stayed below 50, Shanghai copper rose on 9/12 paired D0 dates and COMEX on 3/12. Prior local close to first close within two calendar days, 2012–Nov 2026.',
               n=12,base_rate='Shanghai 74/142 and COMEX 68/142 across matched release dates, 64/128 and 60/128 for ordinary releases.',
               caveat='Different closing hours, contract rolls and currencies. All 12 surprises were under one historical standard deviation. No services-only survey.',
               assets=['AUDUSD','USDCNH','HSCEI','SHFE copper','COMEX copper','Dalian iron ore','CME iron ore'],
               as_of='2026-12-25',
               why_rejected='A bigger AUD response above 50 looked plausible. AUDUSD rose in 23/42 first hours above 50 versus 9/12 below, 59/111 ordinary and 65/120 all.')
    (DETAIL/'t07.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
    lines = ['# Chinese official PMI | intraday and close windows','',
         f'[ForexFactoryScraper archive]({FF}) · [Calendar check](https://github.com/mayank201181/Claudemacrotrades/blob/{INPUTS}/{TV}) · [Every observation](t07_marks.csv) · [Every split](t07_splits.csv) · [Current state](t07_state.csv).',
         '', '### Measurement','',
         '- All 180 manufacturing and 180 non-manufacturing dates from Jan 2012 through 30 Nov 2026. Forex Factory actual less that calendar’s own forecast, standardized after subtracting the mean of earlier surprises and dividing by their sample SD. Expanding history from 2007, minimum 12 prior nonmissing surprises. The first manufacturing survey in the file is in 2009. Non-manufacturing forecasts first appear on 31 Mar 2018 (105 scored raw surprises). Pre-survey dates have no surprise and remain in the all-release base. No private PMI is used.',
         '- Non-manufacturing combines services and construction. The two official releases often coincide. The archive clock can be the data vendor’s first update. The staged TradingView file agrees on all 12 June–November 2026 actuals and their timestamps. Its manufacturing forecasts differ for July, August and October. Its non-manufacturing forecasts are blank. Keep one forecast source throughout. The 31 Dec 2026 calendar entry has no outcome.',
         '- AUDUSD and USDCNH use OANDA completed minutes, endpoint no more than two minutes old and no intervening quote gap over five minutes. Price at t is the last minute ending by t. Closing marks use dealer 17:00 New York through September 2026 and the Yahoo hour ending at 17:00 NY after that. No daily Yahoo FX label is used. No weekend FX bar is substituted.',
         '- Hong Kong opens at many release times. Previous local close to 10:00 or 10:30 is a separate opening comparison. For COMEX, the 01:00–02:00 UTC overlap around a 01:30 release is distinct from a pre-tick response. Yahoo five-minute data cover only the latest weeks. CME iron ore has no intraday bars here. Its price indications often have zero volume. Calendar Sunday placeholders in TIO and Saturday shells in HSCEI are off-session. All weekday blanks remain. COMEX roll crossings are omitted with the C33 roll calendar.',
         '- The domestic contracts use the [Chinese futures archive](https://github.com/liuyan122/cn-market-history/tree/b5b1076d96ead1634c3290612aba16ff29a6dfed/futures), with earlier outright history by open interest. At 09:30 China time use the completed 09:00 bar versus 09:30 and 10:00 bar closes. The last price at 10:30 is from before the 10:15–10:30 break. Bars stamped 10:30 start after it. Available 30-minute records begin March 2024 for ore and November 2024 for copper. Night trading for 28 Dec is excluded. Local main contracts can roll.',
         '- D0 uses the first exchange session on or after the release. Same-date closes are also shown. Both D0 and the subsequent session are capped at release date +2 calendar days. A calendar blank never advances the counter. For year crossings the marked December and January legs appear separately. When 31 Dec is closed, the final December close is the boundary. A zero first leg means the start is that same close.',
         '- C12 states end at the prior market close. AUD leveraged-fund TFF uses 232741 with actual disclosure dates. No direct series on the other instruments. Nearest dates use the 24 or 25 Dec state, a published forecast and completed D0 and next observations. The current state is provisional until the release. [Dates and endpoints](../data/market_dates.csv).',
         '', '### Same dates across the two copper venues','',
         'Cells give Shanghai up/n · COMEX up/n · median Shanghai less COMEX return in percentage points, prior close to D0. The clocks still differ when both dates match. [Pairs](t07_copper.csv).',
         '', '| Alignment | Beat below 50 | Beat above 50 | Ordinary | All |','|---|---:|---:|---:|---:|',*paired_rows,
         '', '### Release comparisons','',
         'Cells show **up/n · median return % · median absolute return %** on the stated window. All uses every eligible release for that indicator. Ordinary has absolute standardized surprise below 1, including ordinary-sized beats and misses. THIN whenever n ≤ 10. Dates and directional binomial chances are in the split file. A dash means no observation. The number of common dates can differ across windows.']
    for survey in [M,N]:
        for h in ['m30','m60','release_close','release_next','day','d0','d1','broad30','hk_open30','hk_open60','d0_dec','d0_jan','d1_dec','d1_jan','release_next_dec','release_next_jan']:
            output=[]
            for a in ASSETS:
                allrow = row(a,h,'all dates',survey)
                if allrow is None:
                    continue
                choices = [LOW,HIGH,'miss','30–31 Dec'] if survey==M else ['beat','miss','in line','30–31 Dec']
                output.append('| '+DISPLAY.get(a,a)+' | '+' | '.join([fmt(row(a,h,j,survey)) for j in choices]+
                              [fmt(allrow,'ordinary_'),fmt(allrow,'base_')])+' |')
            if output:
                lines.extend(['','#### '+survey+' · '+WINDOWS[h],'','| Market | '+' | '.join(choices)+' | Ordinary | All |','|---|---:|---:|---:|---:|---:|---:|',*output])
    lines.extend(['','### Sources wanted','','A services-only NBS consensus history, time-stamped pre-release polls, historical HK cash auction data, continuous pre-release metals minutes and named-contract histories. CME TIO returned no intraday timestamps and the FEF symbol returned no usable history.'])
    (DETAIL/'t07_tables.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    report()
