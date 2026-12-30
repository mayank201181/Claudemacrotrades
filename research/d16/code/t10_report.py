"""Render response tables and pre-announcement volatility chart."""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from t10_inputs import ROOT, OUT
from t10_scan import H, SECTIONS

s=pd.read_csv(OUT/'t10_stats.csv')
near=pd.read_csv(OUT/'t10_nearest.csv')
assert near.groupby('asset').size().eq(5).all() and near.asset.nunique()==11
core=s.loc[s.method.eq('core')].set_index(['asset','split','window'])
assets=['CSI300','SSE50','CSI1000','HSCEI','USDCNH','CGB10','SOE100/CSI1000','Central50/CSI1000','SSE50/CSI1000','SOE100','Central50']
t=pd.read_csv(OUT/'t10_target.csv').set_index('asset')
assert t.index.nunique()==11 and t.loc['USDCNH','date']=='2026-12-29'
assert (pd.read_csv(OUT/'t10_audit.csv').status!='blank').all()


def cell(q):
    desc=(f"{q.up}/{q.n} {q['median']:+.2f}" if q.n else '—')
    control=(f"{q.all_up}/{q.all_n} {q.all_median:+.2f}" if q.all_n else '—')
    flag=' THIN' if 0<q.n<10 else ''
    return desc+flag+' · '+control


def chart():
    fig,ax=plt.subplots(figsize=(9.2,4.4))
    fig.subplots_adjust(top=.74,bottom=.23,left=.07,right=.97)
    ink='#18364e'
    fig.text(.035,.91,'China support statements  |  The initial bounce was concentrated in volatile markets',
             color=ink,fontsize=13,fontweight='bold')
    fig.text(.035,.838,'CSI 300 up from the last pre-report close through the indicated close  •  Jan 2015 – 29 Dec 2026',fontsize=11,color=ink)
    for j,(label,title,col) in enumerate([('rv above','Above normal', '#126e74'),('rv below','Below normal (THIN)', '#b35b33')]):
        for i,h in enumerate(['D0','+1','+2']):
            q=core.loc[('CSI300',label,h)]
            x=3*i+1.05*j; y=100*q.up/q.n; base=100*q.all_up/q.all_n
            ax.bar(x,y,width=.91,color=col,label=title if i==0 else None,zorder=2)
            ax.text(x,y+1.6,f'{q.up}/{q.n}',color=ink,fontsize=10,ha='center',weight='bold')
            ax.plot([x-.46,x+.46],[base,base],lw=2.6,color='#a7bacb',zorder=3,
                    label='All similar days' if (i==j==0) else None)
            ax.text(x,-10,f'{q.all_up}/{q.all_n}',ha='center',color=ink,fontsize=9)
    ax.set_xticks([.525,3.525,6.525],['D0','D0 + 1 session','D0 + 2 sessions'],fontsize=10)
    ax.set_yticks([0,25,50,75,100],[f'{n}%' for n in [0,25,50,75,100]],color=ink)
    ax.set_ylim(-12,108)
    ax.tick_params(axis='both',length=0,colors=ink)
    ax.spines[:].set_visible(False)
    ax.grid(axis='y',color='#e7edf2')
    ax.set_axisbelow(True)
    fig.text(.035,.77,'Above normal',color='#126e74',weight='bold')
    fig.text(.235,.77,'Below normal (THIN)',color='#b35b33',weight='bold')
    fig.text(.519,.77,'Grey marks and bottom counts = all same-state days',fontsize=10,color=ink)
    fig.text(.035,.083,'D0 = first Shanghai close after the announcement. Compare 20-day realised volatility with its prior 252-session median.',fontsize=9,color=ink)
    fig.text(.035,.035,'29 Dec was below normal. Some windows overlap. Sources and dates in details/t10.md and t10_dates.csv.',fontsize=9,color=ink)
    fig.savefig(ROOT/'charts/t10.png',dpi=160)
    plt.close(fig)


def tables():
    lines=['# China share support | venue closes','',
           'All windows begin at the last venue close before the report. D0 is the next close. +1, +2 and +20 add that many sessions to D0. '
           'Background at +20 is **not caused by the event**. All periods Jan 2015 through 29 Dec 2026. '
           'For each cell read **positive / n, median move · all comparable positive / n, median move**. Price changes in %, CGB 10y in bp. '
           'A rising ratio means the numerator outperformed. Dashes mark empty cells. [Dates and THIN chance tails](t10_stats.csv) · '
           '[Year-end legs](t10_turn.csv) · [Methods](t10.md)','']
    for group in SECTIONS+['fall and low rv','fall and high rv','first in 2 sessions','first in 2 sessions low rv','first in 2 sessions high rv','first in 3 sessions','first in 21 sessions']:
        lines+=['## '+group,'','| Asset | D0 | +1 | +2 | +20, not caused by the event |','|---|---:|---:|---:|---:|']
        for asset in assets:
            lines.append('| '+asset+' | '+' | '.join(cell(core.loc[asset,group,h]) for h in H.values())+' |')
        lines+=['']
    for asset in assets:
        lines+=['## '+asset,'','**Standard step** · all cases in the indicated state against all dates in that state.','','| Pre-event split | D0 | +1 | +2 | +20, not caused by the event |','|---|---:|---:|---:|---:|']
        for group in core.loc[asset].index.get_level_values('split').unique():
            if group in SECTIONS or group.startswith(('first in','fall and')):
                continue
            lines.append('| '+group+' | '+' | '.join(cell(core.loc[asset,group,h]) for h in H.values())+' |')
        lines+=['','**Five nearest to the 29 Dec statement** · C12 distance, using the last eligible previous close for each market.','',
                '| D0 | Notices | Distance | D0 | +1 | +2 | +20, not caused by the event |','|---|---|---:|---:|---:|---:|---:|']
        for _,r in near.loc[near.asset==asset].iterrows():
            values=['—' if pd.isna(r[k]) else f'{r[k]:+.2f}' for k in ['r0','r1','r2',H[20]]]
            lines.append(f'| {r.date} | {r.ids} | {r.distance:.2f} | '+' | '.join(values)+' |')
        lines+=['']
    (OUT/'t10_tables.md').write_text('\n'.join(lines))


if __name__=='__main__':
    chart()
    tables()
