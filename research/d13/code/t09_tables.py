"""Build the budget chart and dated comparisons after t09.py."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/'data'
INK,TEAL,ORANGE,MUTED = '#122942','#087E7D','#C45D27','#54687A'
ASSETS = {'IndiaVIX':'India VIX (%)', 'Nifty':'Nifty 50 (%)','USDINR':'USDINR (%)','India10y':'India 10y yield (bp)'}
PRETTY = {'ordinary':'full','interim':'interim','post-election':'July'}


def chart(p):
    v=p.loc[(p.asset=='IndiaVIX') & p.d0.notna()]
    f=pd.read_csv(D/'t09_february.csv',parse_dates=['anchor']).query("asset=='IndiaVIX'")
    fig=plt.figure(figsize=(12,7.2),facecolor='white')
    fig.text(.055,.947,'India VIX rose on just one budget day',weight='bold',color=INK,fontsize=20)
    fig.text(.055,.906,'The exception came in the special Sunday session on 1 February 2026. By Tuesday the rise had reversed.',
             color=MUTED,fontsize=11.9)
    fig.text(.055,.84,'Budget eve to D0 close  ·  one NSE session',weight='bold',fontsize=13,color=INK)
    fig.text(.97,.84,'Up 1/22   vs   2,181/4,646 all sessions',ha='right',fontsize=11.5,color=MUTED)
    fig.text(.055,.441,'First to last January close  ·  18–22 NSE sessions',weight='bold',fontsize=13,color=INK)
    fig.text(.97,.441,'Up 10/10 since 2017 (THIN)   vs   16/17 all complete years',ha='right',fontsize=11,color=MUTED)
    for j,(y,labels,ylim,ticks) in enumerate([
        (v.d0,[str(t.year)+('\nJul' if t.month==7 else '\nInt' if rec.stage=='interim' else '')
               for t,rec in zip(v.budget,v.itertuples())],(-22,14),[-20,-10,0,10]),
        (f.run,f.anchor.dt.year.tolist(),(-24,57),[-20,0,20,40])]):
        ax=fig.add_axes([.082,.545 if j==0 else .155,.89,.265])
        x=np.arange(len(y))
        if j:
            ax.axvspan(7.5,len(y)-.5,fc='#ECF6F6',ec='none')
            ax.text(7.78,46,'1 Feb budgets',color=TEAL,weight='bold',fontsize=10)
            ax.text(0,-6,'n/a',ha='center',color=MUTED,fontsize=9)
        ax.bar(x,y,width=.67,color=np.where(y>0,TEAL,ORANGE),zorder=3)
        ax.set(xticks=x,xticklabels=labels,xlim=(-.6,len(x)-.4),yticks=ticks,ylim=ylim)
        ax.yaxis.set_major_formatter(PercentFormatter(100,decimals=0))
        ax.tick_params(axis='both',length=0,labelcolor=INK,labelsize=9,pad=5)
        ax.grid(axis='y',color='#D9E1E8',lw=.7,zorder=0)
        ax.axhline(0,color=INK,lw=.8)
        ax.spines[:].set_visible(False)
    fig.text(.055,.062,'Int = interim budget. Jul = post-election budget. A missing January 2009 close prevents a full-month comparison.',
             color=INK,fontsize=10.2)
    fig.text(.055,.029,'Source  ·  NSE sessions and compiled India VIX history through 24 Dec 2026. January is background, not caused by the event.',
             color=MUTED,fontsize=10)
    fig.savefig(ROOT/'charts'/'t09.png',dpi=170,facecolor='white')
    plt.close(fig)


def show(v):
    return '—' if pd.isna(v) else f'{v:+.2f}'.replace('-','−')


def stamp(d):
    return '—' if pd.isna(d) else d[5:]


def tables(p):
    stats=pd.read_csv(D/'t09_splits.csv')
    near=pd.read_csv(D/'t09_nearest.csv')
    out=['# The Indian Union Budget, 2005–26','',
        'Each row starts with the announcement date. Election years have an interim budget and a post-election budget in July. FPI is the preceding calendar month’s total net foreign portfolio investment in ₹ crore. The [dated events and fiscal evidence](../data/t09_budgets.csv) also give the equity component and gross borrowing forecast coverage.','',
        '**Dates are MM-DD in the year shown.** January background is the first venue close on or after 1 January through the eve, with the number of session intervals in brackets. It is **not caused by the event**. D0 is the first dated market close or reference mark on or after the speech. D+1 and D+2 are the following market sessions. All three changes are cumulative from the same eve. A dash means unknown. The [full paths](../data/t09_paths.csv) include levels, standalone daily changes and D0 to D+2.','',
        'Each summary cell gives rises / observations and median, followed by the same figures for the base. For D0 through D+2 the base is every eligible venue date. January uses the same month/day anchors across the sample. [Methods, controls and sources](t09_extra.md) explain missing marks.','']
    for a,name in ASSETS.items():
        g=p.loc[p.asset==a]
        out+=['## '+name,'','| Window | Budget rises · median | Base rises · median |',
              '|---|---:|---:|']
        for m,label in [('d0','Eve → D0 · 1 session'),('d1','Eve → +1 · 2'),('d2','Eve → +2 · 3'),
                       ('next','D0 → +1 · 1'),('second','+1 → +2 · 1'),('after','D0 → +2 · 2'),
                       ('run','January start → eve · variable')]:
            q=stats[(stats.asset==a)&(stats.split=='all')&(stats.metric==m)].iloc[0]
            out.append(f'| {label} | {q.above}/{q.n} · {show(q["median"])} | {q.base_above:,}/{q.base_n:,} · {show(q.base_median)} |')
        out+=['','| Budget | Stage | FPI | Start [n] | To eve | Eve | D0 | Δ | +1 | Δ | +2 | Δ |',
             '|---|---|---:|---:|---:|---|---|---:|---|---:|---|---:|']
        for r in g.itertuples():
            n='—' if pd.isna(r.run_n) else f'{stamp(r.jan_start)} [{int(r.run_n)}]'
            out.append(f'| {r.budget.date()} | {PRETTY[r.stage]} | {r.total_net_INR_crore:+,} | {n} | {show(r.run)} | {stamp(r.pre)} | {stamp(r.d0_date)} | {show(r.d0)} | {stamp(r.d1_date)} | {show(r.d1)} | {stamp(r.d2_date)} | {show(r.d2)} |')
        out+=['','**Closest five** to 24 Dec 2026 on the available pre-event variables. Changes from the eve to the first, second and third closes are in the same units as above.','',
            '| Rank | Budget | Distance | Blocks | D0 | +1 | +2 |','|---:|---|---:|---:|---:|---:|---:|']
        for r in near.loc[near.asset==a].itertuples():
            out.append(f'| {r.rank} | {r.budget} | {r.distance:.2f} | {r.blocks} | {show(r.d0)} | {show(r.d1)} | {show(r.d2)} |')
        out.append('')
    (ROOT/'detail'/'t09_tape.md').write_text('\n'.join(out))


if __name__=='__main__':
    p=pd.read_csv(D/'t09_paths.csv',parse_dates=['budget'])
    chart(p)
    tables(p)
