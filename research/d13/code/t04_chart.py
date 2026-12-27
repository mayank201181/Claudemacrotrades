"""Two views of the latest trigger, with the anchor change reconciled."""
import os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache'/'t04'/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

INK='#122942'
TEAL='#087E7D'
ORANGE='#C45D27'
MUTED='#51677C'
RULE='#DCE4EC'


def chart():
    d=pd.read_csv(ROOT/'data'/'t04_december.csv',parse_dates=['date','anchor_date'])
    f=d.iloc[-1]
    a=d.iloc[0]
    fig=plt.figure(figsize=(12,5.1),facecolor='white')
    fig.text(.052,.91,'The 60-day gap shrank as September rolled out',fontsize=19,color=INK,weight='bold')
    fig.text(.052,.84,'WTI minus US 10-year yield   /   8 to 24 Dec 2026   /   12 joint US sessions after the trigger close',
             fontsize=11,color=MUTED)
    ax=fig.add_axes([.066,.22,.47,.47])
    ax.set_title('Gap in units of each market’s own history',loc='left',pad=16,fontsize=11,color=INK,weight='bold')
    x=np.arange(len(d))
    for col,label,color,dy in [('rolling_gap','Rolling',TEAL,0),('fixed_gap','Fixed',ORANGE,0)]:
        y=d[col]
        ax.plot(x,y,lw=2.7,color=color)
        ax.scatter([x[-1]],[y.iloc[-1]],color=color,s=34,zorder=3)
        ax.text(x[-1]+.37,y.iloc[-1]+dy,f'{label}  {y.iloc[-1]:+.2f}',fontsize=10,
                weight='bold',va='center',color=color)
    ax.set_xlim(-.12,16.2)
    ax.set_ylim(-1.98,.06)
    ax.set_yticks([-1.5,-1,-.5,0])
    ax.set_xticks([0,3,6,9,12],d.date.dt.strftime('%d %b').iloc[[0,3,6,9,12]])
    ax.tick_params(labelsize=9,colors=MUTED,length=0,pad=8)
    ax.set_axisbelow(True)
    ax.grid(axis='y',color=RULE,lw=.8)
    for s in ax.spines.values():
        s.set_visible(False)
    start=.603
    fig.text(start,.733,'What changed the rolling gap',fontsize=11,color=INK,weight='bold')
    labels=['WTI change','10y change','Start date moved','New mean and scale','Total change']
    nums=[f.oil_change,f.yield_change,f.roll_effect,f.recentering_and_scale,f.rolling_gap-a.rolling_gap]
    for i,(key,num) in enumerate(zip(labels,nums)):
        y=.631-.084*i
        if i==4:
            fig.add_artist(plt.Line2D([start,.948],[y+.054,y+.054],color=RULE,linewidth=1))
        fig.text(start,y,key,color=INK if i in [2,4] else MUTED,fontsize=11,weight='bold' if i in [2,4] else 'normal')
        fig.text(.945,y,f'{num:+.2f}',color=INK if i==4 else TEAL if num>0 else ORANGE,fontsize=12,
                 weight='bold',ha='right')
    fig.text(.052,.094,'Fixed holds the 8 Dec window start (10 Sep), past mean and scale constant. The rolling start moved to 28 Sep.',
             fontsize=9.3,color=INK)
    fig.text(.052,.043,'Source   Yahoo Finance CL=F and US Treasury par yields. Scales use prior 60-session changes over 756 joint closes. Rounded.',
             fontsize=8.7,color=MUTED)
    fig.savefig(ROOT/'charts'/'t04.png',dpi=150)
    plt.close(fig)


if __name__=='__main__':
    chart()
