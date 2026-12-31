"""Path versus terminal mark, with each December split shown on the chart."""
import os
from pathlib import Path

D = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR', str(D/'.cache/t03_mpl'))
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd


def chart():
    def data(name):
        frame = pd.read_csv(D/f'cases/t03_{name}.csv')
        return frame.query('mode_id=="archive_eom" and horizon==63')
    cases = data('cases').query('rule=="ratio_10" and status=="complete"').sort_values('entry')
    comp = data('tests').query('rule=="ratio_10"').iloc[0]
    legs = data('legs')
    n = len(cases)
    ink, dim, grid = '#152d40', '#4e6473', '#d6e1e5'
    teal, orange = '#007963', '#b65128'
    fig = plt.figure(figsize=(13.0, 7.45), dpi=150, facecolor='white')
    fig.text(.032,.932,'Margin debt / M2    •    A weak sell signal at 63 sessions',
             color=ink,weight='bold',size=18)
    fig.text(.032,.878,'First 10% fall from a trailing 12-month high   ·   next month-end close to +63 sessions   ·   S&P 500 price returns',
             color=dim,size=11.7)
    bottom, height = .234, .545
    ax = fig.add_axes([.242, bottom, .456, height])
    ax.set_xlim(-26,14)
    ax.set_ylim(n-.5,-.5)
    ax.set_xticks([-25,-20,-15,-10,-5,0,5,10])
    ax.set_xticklabels(['−25%','−20%','−15%','−10%','−5%','0','+5%','+10%'])
    ax.grid(axis='x',color=grid,lw=.8,zorder=0)
    ax.axvline(0,color='#8195a3',lw=1.25)
    ax.spines[:].set_visible(False)
    ax.set_yticks([])
    ax.tick_params(axis='x',colors=dim,labelsize=10,length=0,pad=6)
    for x,y,t,c,ha in [(.032,.80,'ENTRY → EXIT',dim,'left'),(.243,.80,'●  Worst fall from entry',orange,'left'),
                         (.479,.80,'●  Exit after 5 bp',teal,'left'),(.738,.80,'LOW',dim,'center'),
                         (.81,.80,'EXIT',dim,'center'),(.922,.80,'DEC 31 LEGS¹',dim,'center')]:
        fig.text(x,y,t,color=c,weight='bold',size=10.3,ha=ha)
    for i,q in enumerate(cases.itertuples()):
        fy = bottom+height*(1-(i+.5)/n)
        t = pd.Timestamp(q.entry).strftime('%d %b %y')+' → '+pd.Timestamp(q.exit).strftime('%d %b %y')
        fig.text(.032,fy,t,ha='left',va='center',size=10.6,color=ink)
        lo, end = q.worst_from_entry_pct, q.long_net_pct
        ax.plot([lo,end],[i,i],color='#a8bbc5',lw=2.3,zorder=2)
        ax.scatter([lo,end],[i,i],s=57,c=[orange,teal],zorder=3,edgecolor='white',linewidth=.7)
        for x,r,c in [(.738,lo,orange),(.81,end,teal)]:
            fig.text(x,fy,f'{r:+.1f}%'.replace('-','−').replace('−0.0%','0.0%').replace('+0.0%','0.0%'),
                     ha='center',va='center',color=c,weight='bold',size=10.8)
        window = legs[legs.month.eq(q.month)]
        if len(window)>1:
            label = ' / '.join(f'{v:+.1f}%' for v in window.gross_pct).replace('-','−')
            fig.text(.922,fy,label,ha='center',va='center',size=10.1,color=dim)
    fig.text(.032,.132,f'Mean low {comp.mean_worst_pct:+.2f}% vs {comp.matched_mean_worst_pct:+.2f}% price-matched'
             f'    ·    Mean exit {comp.mean_net_pct:+.2f}% vs {comp.matched_mean_net_pct:+.2f}%'
             f'    ·    {n} events, {int(comp.n_nonoverlap)} non-overlapping (THIN), {int(comp.matched_n)} matched dates',
             color=ink,weight='bold',size=11)
    fig.text(.032,.082,'¹ Gross legs to the last December close, then from that close to exit. November 2026 awaits the 31 December close under the lag proxy.',
             color=dim,size=9.8)
    fig.text(.032,.041,'FINRA monthly debits and Fed H.6 release vintages through November 2026   ·   Yahoo S&P 500 through 30 December 2026',
             color=dim,size=9.8)
    fig.savefig(D/'charts/t03_margin.png',facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    chart()
