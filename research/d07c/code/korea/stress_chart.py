"""Build the current-stress comparison entirely from the posted opportunity ledger."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INK, SUB, GREEN, ALERT = '#142f46', '#4c6880', '#008476', '#bc4626'
PALE, PAPER = '#dae3e9', '#ffffff'


def labels(ax):
    ax.set_axisbelow(True)
    ax.grid(axis='x', color=PALE, lw=.75)
    ax.tick_params(length=0, labelcolor=SUB, labelsize=10, pad=7)
    for edge in ax.spines.values():
        edge.set_visible(False)


def chart():
    ref = pd.read_csv(ROOT/'korea/stress.csv')
    x = pd.read_csv(ROOT/'korea/stress_pool.csv.gz')
    obs = x[x.age.eq(10)].copy()
    obs['depth'] = -obs.gap200
    past, held, signal = obs.iloc[:-7], obs.iloc[-7:-1], obs.iloc[-1]
    assert signal.date == '2026-12-17' and held.date.tolist() == ref.date.iloc[:-1].tolist()
    assert list(past[past.depth.gt(signal.depth) & past.rv20.gt(signal.rv20)].date) == ['2008-10-28']
    assert held.depth.max() < signal.depth and held.rv20.max() < signal.rv20
    fig = plt.figure(figsize=(13.8,7.5), facecolor=PAPER)
    fig.text(.043,.941,'KOREA     /     STRESS AT THE TENTH SALE', color=GREEN, fontsize=12, weight='bold')
    fig.text(.955,.941,'21 DEC 2026', ha='right', color=SUB, fontsize=10.5, weight='bold')
    fig.text(.043,.867,'Only October 2008 was deeper and more volatile', fontsize=24, weight='bold', color=INK)
    fig.text(.043,.812,'The 17 December trigger sat outside the six held episodes on both measures. All comparisons use the previous close.',
             fontsize=12.3, color=SUB)
    fig.add_artist(Line2D([.043,.957],[.767,.767], color=PALE, lw=1.2, transform=fig.transFigure))
    fig.text(.043,.703,'How far below trend?', fontsize=15.5, weight='bold', color=INK)
    fig.text(.043,.66,'20-session realized volatility, annualized', fontsize=11.2, color=SUB)
    fig.text(.555,.703,'Did the rebound beat other weak markets?', fontsize=15.5, weight='bold', color=INK)
    fig.text(.555,.66,'60-session net return from the next close', fontsize=11.2, color=SUB)
    ax = fig.add_axes([.09,.228,.391,.392])
    labels(ax)
    ax.grid(axis='y',color=PALE,lw=.75)
    ax.fill_between([0,held.depth.max()],0,held.rv20.max(),color='#ebf6f3',zorder=0)
    for panel,col in ((past,SUB),(held,GREEN)):
        ax.scatter(panel.depth,panel.rv20,s=75,color=col,edgecolor='white',lw=1,zorder=3)
    ax.scatter([signal.depth],[signal.rv20],s=120,marker='D',edgecolor='white',lw=1,color=ALERT,zorder=5)
    for day,txt,off,just,col in [
            ('2008-10-28','Oct 2008',(-10,-3),'right',INK),
            ('2020-03-18','Mar 2020',(-3,-18),'center',GREEN),
            ('2025-04-24','Apr 2025',(10,5),'left',GREEN),
            ('2026-12-17','Dec 2026',(11,-3),'left',ALERT)]:
        pt = obs[obs.date.eq(day)].iloc[0]
        ax.annotate(txt,(pt.depth,pt.rv20),xytext=off,textcoords='offset points',color=col,
                    fontsize=10.5,ha=just,weight='bold')
    ax.set_xlim(0,45)
    ax.set_xticks(range(0,41,10))
    ax.set_yticks(range(0,71,20))
    ax.set_ylim(0,77)
    for axis in [ax.xaxis,ax.yaxis]:
        axis.set_major_formatter(PercentFormatter(100,decimals=0))
    ax.set_xlabel('Distance below the 200-session mean',labelpad=10,fontsize=10.8,color=SUB)
    ax = fig.add_axes([.644,.228,.303,.392])
    labels(ax)
    seen = ref.iloc[:-1]
    y = np.arange(len(seen))
    ax.hlines(y,seen.matched1,seen.actual1,color='#9eb3bf',lw=1.8,zorder=2)
    ax.scatter(seen.matched1,y,color=SUB,s=63,zorder=3,edgecolor=PAPER)
    ax.scatter(seen.actual1,y,color=GREEN,s=76,zorder=3,edgecolor=PAPER)
    ax.set_yticks(y,pd.to_datetime(seen.date).dt.strftime('%b %Y'))
    ax.set_xticks(range(0,51,10))
    ax.set_xlim(-2,52)
    ax.set_ylim(5.6,-.6)
    for j,v in enumerate(seen.actual1):
        ax.annotate(f'{v:.1f}',(v,j),xytext=(7,0),textcoords='offset points',ha='left',va='center',
                    color=GREEN,weight='bold',fontsize=10.2)
    ax.xaxis.set_major_formatter(PercentFormatter(100,decimals=0))
    for a,col,text in [(.095,SUB,'Training'),(.205,GREEN,'Held'),(.307,ALERT,'Open signal'),
                       (.56,SUB,'Five earlier matches, mean'),(.836,GREEN,'Held trade')]:
        fig.add_artist(Line2D([a],[.111],linestyle='',marker='D' if col==ALERT else 'o',markersize=7,
                              color=col,transform=fig.transFigure))
        fig.text(a+.013,.104,text,fontsize=10.4,color=INK)
    fig.add_artist(Line2D([.043,.957],[.081,.081], color=PALE, lw=1.2, transform=fig.transFigure))
    fig.text(.043,.034,'KRX cash flows and Naver closes, 2005–26. Each match sets aside prior signal windows. Shading shows the held maxima.',
             fontsize=9.7,color=SUB)
    fig.savefig(ROOT/'charts/korea_stress.png',dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    chart()
