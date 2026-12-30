"""Dated evidence behind the two credit/volatility questions."""
from pathlib import Path
import os
HOME=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(HOME/'.cache/t05/mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

def draw():
    file=HOME/'details'
    raw=pd.read_csv(file/'t05_layers.csv')
    x=raw.query('era=="all" and layer=="joint" and regime=="all" and h==5').set_index('asset')
    r=pd.read_csv(file/'t05_paths.csv',parse_dates=['signal']).query('layer=="joint" and h==5')
    navy,gray,blue,amber='#132e47','#4f6476','#026c82','#ae5508'
    muted='#97a7b9'
    fig,axes=plt.subplots(ncols=2,figsize=(13.2,6.7),dpi=150)
    fig.subplots_adjust(left=.135,right=.963,bottom=.18,top=.738,wspace=.54)
    fig.text(.035,.935,'Small caps rose on ten of twelve starts',fontsize=19,color=navy,fontweight='bold')
    fig.text(.036,.879,'HY spread at or above its 85th percentile with VIX below its median   •   First joint close to five NYSE sessions later',
             fontsize=11,color=gray)
    a,b=axes
    a.text(-.30,1.165,'How often did each move occur?',transform=a.transAxes,color=navy,fontsize=12,fontweight='bold')
    a.legend(handles=[Line2D([],[],ls='',marker='o',color=blue,label='Episode   (count at right)'),
                      Line2D([],[],ls='',marker='o',markerfacecolor='white',color=gray,label='All eligible dates')],
             loc='lower left',bbox_to_anchor=(-.315,1.008),frameon=False,ncol=2,fontsize=9.3,handletextpad=.3,columnspacing=.9)
    assets=['RUT','BKX','SPX','USDJPY','AUDJPY','Y10','HY','VIX']
    labels=['Russell 2000 up','Banks up','S&P 500 up','USDJPY up','AUDJPY up','10y yield up','HY tighter','VIX up']
    ys=np.arange(len(assets))[::-1]
    for i,k in zip(ys,assets):
        z=x.loc[k]
        v,u=z.rate*100,z.all_rate*100
        a.plot([v,u],[i,i],lw=2.3,color=muted)
        a.scatter(u,i,facecolors='white',edgecolors=gray,linewidth=1.6,s=57,zorder=4)
        a.scatter(v,i,color=blue,s=71,zorder=5)
        a.text(101,i,f'{int(z.hits)}/{int(z.n)}',ha='right',va='center',fontsize=10,fontweight='bold',color=blue)
    a.set_yticks(ys,labels)
    a.set_xticks([20,40,60,80],['20%','40%','60%','80%'])
    a.set_xlim(18,103)
    a.set_ylim(-.55,7.55)
    b.text(-.23,1.165,'Russell 2000 price return by start',transform=b.transAxes,color=navy,fontsize=12,fontweight='bold')
    b.text(-.23,1.05,f'Median   +{x.loc["RUT","median"]:.2f}% on 12 starts   •   +{x.loc["RUT","all_median"]:.2f}% on {int(x.loc["RUT","all_n"]):,} dates',
            transform=b.transAxes,color=gray,fontsize=10)
    n=len(r)
    dates=r.signal.dt.strftime('%d %b %Y')
    b.set_yticks(range(n),dates)
    b.set_ylim(n-.4,-.6)
    b.set_xlim(-5.7,8.8)
    b.set_xticks(range(-4,9,2),[str(v)+'%' for v in range(-4,9,2)])
    b.axvline(0,color=gray,lw=.8,zorder=2)
    for i,v in enumerate(r.RUT):
        c=blue if v>0 else amber
        b.barh(i,v,color=c,height=.52)
        b.text(v+(.2 if v>0 else -.2),i,f'{v:+.2f}',fontsize=9,color=c,ha='left' if v>0 else 'right',va='center')
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis='x',color='#e2e8ef')
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,labelsize=9.3,pad=6,colors=gray)
    fig.text(.036,.075,'THIN   •   20 prior non-signal sessions required. Only two starts since 2015. All-date bases vary by market (6,465–6,565).',
             fontsize=10,color=navy)
    fig.text(.036,.035,'1997–29 Dec 2026   •   ICE BofA via dated FRED snapshots, Yahoo, Treasury, Pepperstone, FXCM and OANDA. Background only, not caused by the event.',
             fontsize=8.8,color=gray)
    fig.savefig(HOME/'charts/t05_credit.png',facecolor='white')
    plt.close(fig)


if __name__=='__main__':
    draw()
