"""Render item 2 from the saved, one-vote-per-month tables."""
import os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path.cwd()
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache'/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
from matplotlib.lines import Line2D


def plot():
    f = pd.read_csv('tables/2_fresh.csv').set_index('test')
    e = pd.read_csv('tables/2_years.csv').sort_values('month').reset_index(drop=True)
    m = pd.read_csv('tables/2_matches.csv')
    navy,teal,amber,grey = '#073b59','#138074','#c06323','#5b6478'
    bg,grid = '#f5f7fa','#d9dfe6'
    fig = plt.figure(figsize=(12,7.0),facecolor=bg)
    fig.text(.045,.918,'Year-end FX lows and the first five sessions',fontsize=19,weight='bold',color=navy)
    fig.text(.045,.864,'Down in December   •   Bottom tenth of the 252-close range   •   Final DXY above its 50-close mean',
             fontsize=11,color=grey)
    left = fig.add_axes([.10,.193,.395,.51])
    right = fig.add_axes([.702,.193,.224,.51])
    for ax in (left,right):
        ax.spines[:].set_visible(False)
        ax.set_facecolor('none')
        ax.tick_params(axis='both',length=0,labelsize=10,labelcolor=navy,pad=6)
        ax.set_axisbelow(True)
        ax.grid(axis='x',color=grid,lw=.65)
    fig.text(.045,.78,'FX basket vs inverse DXY, 1990–2025',fontsize=12,color=navy,weight='bold')
    fig.text(.55,.78,'Share of baskets that fell',fontsize=12,color=navy,weight='bold')
    idx = np.arange(len(e))[::-1]
    inv = 100/(1+e.dx_ret/100)-100
    left.hlines(idx,inv,e.ret,color='#b8c2ce',lw=2.3)
    left.scatter(inv,idx,color=amber,marker='D',s=33,zorder=2)
    left.scatter(e.ret,idx,color=teal,s=46,zorder=3,edgecolors=bg,linewidth=.6)
    left.axvline(0,color=grey,lw=.9)
    left.set_yticks(idx,e.month.str[:4])
    left.set_ylim(-.75,len(idx)-.25)
    left.xaxis.set_major_locator(mt.MaxNLocator(nbins=6))
    left.xaxis.set_major_formatter(mt.FuncFormatter(lambda v,i:f'{v:g}%'))
    fig.legend(handles=[Line2D([],[],color=cc,marker=mark,linestyle='',markersize=7,label=label)
                        for cc,mark,label in [(teal,'o','Equal-weight FX basket'),(amber,'D','Inverse DXY')]],
               loc='center left',bbox_to_anchor=(.046,.735),frameon=False,ncols=2,
               fontsize=9.5,labelcolor=grey,columnspacing=1.5,handletextpad=.4)
    checks = pd.read_csv('tables/2_h10_check.csv')
    checks = checks[(checks.calendar=='no H10 fixing') & (checks.universe=='original') &
                    (checks.clock=='closing')].set_index('test')
    labels = [('December','D14 December',teal),('Other months','D14 other',navy),('Matched¹',None,navy),
              ('Pre-1990 Dec','pre-1990 original',amber),('Pre-1990 other','pre-1990 other',navy),
              ('Restored Dec²','December',amber),('Restored other²','other',navy),
              ('June','June',navy),('September','September',navy)]
    pos = [9,8,7,5.7,4.7,3.5,2.5,1,0]
    for y,(label,key,color) in zip(pos,labels):
        if key is None:
            k,n = int(m.hit.sum()),len(m)
        elif key in checks.index:
            k,n = map(int,checks.loc[key,['hits','n']])
        else:
            k,n = map(int,f.loc[key,['hits','n']])
        value = k/n if n else 0
        right.barh(y,value,color=color,height=.55)
        right.text(value+.033,y,f'{k}/{n}' if n else 'No cases',va='center',fontsize=10,color=navy,weight='bold',
                   bbox=dict(facecolor=bg,edgecolor='none',pad=.7))
    right.set_yticks(pos,[r[0] for r in labels])
    right.set_xticks([0,.5,1],['0%','50%','100%'])
    right.set_ylim(-.75,9.75)
    right.set_xlim(0,1.18)
    right.axvline(.5,ls='--',color=grey,lw=.9,zorder=0)
    fig.text(.045,.087,'¹ Three matched months per year, with reuse.    ² Pre-1990 after removing 33 dates with no H.10 fixing in any currency.',
             color=grey,fontsize=9.4)
    fig.text(.045,.047,'Sources   D14, Fed H.10, ECB and Yahoo Finance. Reference fixes and DXY can differ in timing. The first year-end leg is zero.',
             color=grey,fontsize=9.4)
    fig.canvas.draw()
    for text in fig.findobj(matplotlib.text.Text):
        if text.get_visible() and text.get_text() and not text.get_clip_on():
            b = text.get_window_extent()
            assert b.x0>=-2 and b.y0>=-2 and b.x1<=fig.bbox.width+2 and b.y1<=fig.bbox.height+2,text.get_text()
    fig.savefig('charts/2.png',dpi=165)
    plt.close(fig)


if __name__=='__main__':
    plot()
