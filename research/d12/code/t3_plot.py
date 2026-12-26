"""Direction and unsigned size for the same USDTHB release windows."""
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

from sources import ROOT, TABLES


def chart():
    data = pd.read_csv(TABLES/'t3_summary.csv').set_index(['horizon','group'])
    ink, muted, teal, brick = '#142E42', '#4D6475', '#006F78', '#BC501B'
    grid = '#DCE5E9'
    fig = plt.figure(figsize=(11,6.9),facecolor='white')

    def label(x, y, msg, color=ink, size=10, bold=False, align='left'):
        fig.text(x, y, msg, color=color, fontsize=size, weight='bold' if bold else 'normal',
                 ha=align, va='center')

    label(.035,.946,'USDTHB moved further after large Thai deficit misses',size=18,bold=True)
    label(.035,.894,'First-hour direction was almost identical to ordinary releases. The size gap widened by the next close.',
          muted,11)
    label(.035,.830,'FROM JUST BEFORE RELEASE',muted,9,True)
    label(.313,.830,'n',muted,10,True,'right')
    label(.351,.830,'USDTHB up',ink,11,True)
    label(.674,.830,'Median absolute move',ink,11,True)
    limits = (.70,.50)
    axes=[]
    for i, (x, maximum) in enumerate(zip([.351,.674],limits)):
        ax=fig.add_axes([x,.213,.22,.579])
        axes.append(ax)
        ax.set(xlim=(0,maximum),ylim=(10.65,-.55),yticks=[])
        ax.set_xticks([0,.2,.4,.6] if not i else [0,.1,.2,.3,.4,.5])
        ax.xaxis.set_major_formatter(FuncFormatter(
            (lambda v,pos:f'{v:.0%}') if not i else (lambda v,pos:f'{v:.1f}%')))
        ax.tick_params(axis='x',colors=muted,length=0,pad=7,labelsize=9)
        ax.spines[:].set_visible(False)
        ax.grid(axis='x',color=grid,lw=.7)
        ax.axvline(0,color='#99ABB5',lw=.75)
        ax.set_axisbelow(True)
    windows = [('spot_1h','First hour'),('spot_d0','17:00 NY'),('spot_d1','Next 17:00 NY')]
    groups = [('Larger deficit','Larger deficit',brick),('Ordinary','Ordinary',teal),
              ('All','All prints',ink)]
    for i,(horizon,name) in enumerate(windows):
        for j,(group,g,c) in enumerate(groups):
            d = data.loc[(horizon,group)]
            k = 4*i+j
            y = .213 + .579 * (10.65-k)/11.2
            if j==0:
                label(.035,y,name,ink,10.2,True)
            label(.165,y,g,c,10.1,j==0)
            label(.313,y,str(int(d.n)),muted,10,False,'right')
            for m,v in enumerate((d.up_pct/100,d.median_abs_pct)):
                axes[m].barh(k,v,height=.45,color=c)
                label((.625,.968)[m],y,(f'{v:.1%}' if not m else f'{v:.3f}%'),c,10,j==0,'right')
    label(.035,.125,'Sep 2014–Dec 2026   ·   Larger deficit = negative balance at least one prior error SD below survey.',
          muted,9.8)
    label(.035,.089,'Last bar ending 0–10 min before release to last bar 30–60 min after, same or next FX close. All includes unscored prints.',
          muted,9.4)
    label(.035,.052,'Investing, TradingView, OANDA and Yahoo   ·   25 Dec 2026 contributes to the first hour only. Frozen afternoon quote.',
          muted,9.4)
    fig.savefig(ROOT/'charts/t3.png',dpi=160)
    plt.close(fig)


if __name__=='__main__':
    chart()
