"""Plot measured rate changes around the dated PBoC observations."""
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import pandas as pd
from sources import ROOT, TABLES

NAVY='#132D46'
TEAL='#007871'
RED='#AB4935'
BANNER='#EFF4F6'
GREY='#50657A'
WHITE='#FFFFFF'


def plot():
    x=pd.read_csv(TABLES/'t1_reactions.csv')
    s=pd.read_csv(TABLES/'t1_summary.csv')
    x=x[x.group!='Target']
    dates=x.event.unique()
    fig=plt.figure(figsize=(12,5.3),facecolor=WHITE)
    text=fig.text
    text(.045,.914,'China   /   Warnings and actions',size=17,weight='bold',color=NAVY)
    text(.045,.847,'Last pre-event close to each ChinaBond mark, cumulative bp. D0 is the report date, then one and two further closes.',
         color=GREY,size=10.5)
    panels=['CGB10','CGB30']
    horizons=['D0','D+1','D+2']
    for j,asset in enumerate(panels):
        ax=fig.add_axes([.047+j*.485,.225,.43,.49])
        panel=x[x.asset==asset]
        xs=range(3)
        for i,row in panel.iterrows():
            color=TEAL if row.group=='Words' else RED
            offset=(list(dates).index(row.event)-(len(dates)-1)/2)*.067
            ax.scatter([v+offset for v in xs],[row[h] for h in horizons],s=60,
                       color=color,edgecolors=WHITE,lw=.8,zorder=3)
        b=s[(s.asset==asset)&(s.group=='All')].set_index('horizon').loc[horizons]
        for k,val in enumerate(b.base_median):
            ax.plot([k-.24,k+.24],[val,val],color=NAVY,lw=2.4,zorder=2)
        ax.axhline(0,color='#9FADB8',lw=.85)
        ax.set_xlim(-.42,2.42)
        ax.set_ylim(-3.6,5.6)
        ax.set_title(('10-year' if j==0 else '30-year')+' government yield',loc='left',
                     color=NAVY,pad=9,weight='bold',size=12)
        ax.set_xticks(list(xs),[f'{h}   /   {int(n):,}' for h,n in zip(horizons,b.base_n)])
        ax.set_yticks([-3,-2,-1,0,1,2,3,4,5])
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p: f'{v:+.0f}' if v else '0'))
        ax.grid(axis='y',color=BANNER,lw=1.2)
        ax.set_axisbelow(True)
        ax.tick_params(colors=GREY,labelsize=9.5,length=0,pad=5)
        for spine in ax.spines.values():
            spine.set_visible(False)
    handles=[Line2D([],[],marker='o',ls='none',ms=7,color=c) for c in (TEAL,RED)]
    handles.append(Line2D([],[],color=NAVY,lw=2.4))
    fig.legend(handles,[f'Words   n={sum(panel.group=="Words")}',f'Actions   n={sum(panel.group=="Actions")}',
                        'All-date median   /   matching n below each column'],loc='center',
               bbox_to_anchor=(.46,.108),frameon=False,ncol=3,columnspacing=2.8,fontsize=10,labelcolor=NAVY)
    text(.045,.035,'2020–25 Dec 2026. Dated reports cluster in 2024–25. One dot per report. The 25 Dec statement came after local marks.',
         size=9,color=GREY)
    fig.savefig(ROOT/'charts/t1.png',dpi=160,facecolor=WHITE)
    plt.close(fig)


if __name__=='__main__':
    plot()
