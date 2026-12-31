"""Charts are drawn solely from the delivered analytical tables."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator,StrMethodFormatter
import numpy as np
import pandas as pd
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
INK='#152F40'; GRAY='#526B78';GREEN='#007568';RED='#BA4A24';LIGHT='#D4DEE1';BG='#FBFCFA'
def axesstyle(ax):
    ax.set_facecolor(BG)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=8,colors=GRAY,labelsize=10)
    ax.set_axisbelow(True)
    ax.grid(axis='x',color=LIGHT,lw=.6)
def head(fig,tag,title,sub):
    fig.set_facecolor(BG)
    fig.text(.045,.95,tag,fontsize=10,fontweight='bold',color=GREEN)
    fig.text(.045,.886,title,fontsize=21,fontweight='bold',color=INK)
    fig.text(.045,.841,sub,fontsize=11,color=GRAY)
def finish(fig,file,note):
    fig.text(.045,.048,note,fontsize=9.5,linespacing=1.5,color=GRAY)
    fig.savefig(ROOT/file,dpi=180,facecolor=BG)
    plt.close(fig)

def charts():
    data=pd.read_csv(ROOT/'tests_A.csv')
    ctrl=pd.read_csv(ROOT/'controls.csv')
    labels=['Momentum vs trend','Momentum vs momentum','Vote vs vote']
    fig,ax=plt.subplots(figsize=(12,7))
    fig.subplots_adjust(left=.32,right=.94,bottom=.20,top=.735)
    head(fig,'C62    /    DIRECTION                                      01','Does a daily turn pay more with the weekly signal?',
         'Gross WITH minus AGAINST, in prior daily move units. Positive values favour agreement.')
    axesstyle(ax)
    ax.axvline(0,color=INK,lw=1)
    y=np.arange(9)[::-1].astype(float);y[:3]+=.8;y[3:6]+=.4
    for group,c,marker,label,offset in [('all',INK,'o','Pooled with 95% interval',0),('through_2018',GREEN,'s','Through 2018',.20),('2019_2026',RED,'D','2019–2026',-.20)]:
        d=data[data.period==group].sort_values('test')
        if group=='all':
            ax.errorbar(d.gross_gap,y,xerr=1.96*d.se,fmt=marker,ms=5,color=c,linewidth=1.6,capsize=3,label=label)
        else: ax.scatter(d.gross_gap,y+offset,marker=marker,s=27,color=c,label=label,zorder=5)
    ax.set_ylim(-.6,y[0]+.6);ax.set_yticks(y,[f'P{i+1}    {h:>2}d' for i,h in enumerate([5,20,60]*3)])
    for j,t in enumerate(labels):
        ax.text(-.38,y[j*3+1],t,ha='left',va='center',fontsize=10,fontweight='bold',color=INK,transform=ax.get_yaxis_transform())
        if j:ax.axhline(y[j*3]+.7,color=LIGHT,lw=.8)
    ax.legend(loc='lower left',bbox_to_anchor=(-.395,1.03),frameon=False,ncol=3,labelcolor=INK,fontsize=10)
    ax.xaxis.set_major_locator(MaxNLocator(7));ax.xaxis.set_major_formatter(StrMethodFormatter('{x:+.2f}'))
    ax.margins(x=.08)
    finish(fig,'direction.png','Each active week has equal weight within each arm. Entries are at the next close. Intervals allow for overlapping horizons.\nThe family decision uses synchronized placebo shifts. See tests_A.csv for grades and costs.')
    path=pd.read_csv(ROOT/'path.csv')
    d=path[(path.turn=='mom')&(path.judge=='trend')&(path.period=='2019_2026')]
    order=['all','dollar_pairs','crosses','asian_fx','indices','yields','energy','metals']
    names=['All markets','Dollar pairs','FX crosses','Asian FX','Equities','Yields','Energy','Metals']
    fig,aa=plt.subplots(1,2,figsize=(12,7))
    fig.subplots_adjust(left=.178,right=.95,bottom=.20,top=.69,wspace=.16)
    head(fig,'C62    /    ADVERSE PATHS                       02','How far did the market move against the turn?',
         'Daily momentum vs completed weekly trend, 2019–2026. Maximum adverse excursion in the 20 sessions after entry.')
    y=np.arange(len(order))[::-1]
    for ax,q,title in zip(aa,['mae50','mae90'],['Median loss along the path','90th percentile loss']):
        axesstyle(ax)
        ax.set_ylim(-.55,len(y)-.45)
        ax.set_title(title,fontsize=12,loc='left',color=INK,pad=12,fontweight='bold')
        ax.set_yticks(y,names if ax is aa[0] else ['']*len(y))
        for offset,sign,col in [(.16,'WITH',GREEN),(-.16,'AGAINST',RED)]:
            v=d[d.alignment==sign].set_index('group').loc[order,q].to_numpy()
            ax.hlines(y+offset,0,v,lw=1.8,color=col,alpha=.6)
            ax.scatter(v,y+offset,color=col,s=25,label=sign,zorder=3)
            for j,x in enumerate(v):ax.annotate(f'{x:.2f}',(x,y[j]+offset),xytext=(6,0),textcoords='offset points',va='center',color=col,fontsize=9)
        ax.set_xlim(0,ax.get_xlim()[1]*1.14)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.set_xlabel('Daily move units',fontsize=10,labelpad=10,color=GRAY)
    aa[0].legend(loc='lower left',bbox_to_anchor=(-.40,1.12),frameon=False,ncol=2,labelcolor=INK,fontsize=10)
    finish(fig,'adverse_path.png','Descriptive, equal weight per active week. Loss is floored at zero. Closing marks can miss intraday extremes, especially in rates and energy.\nThe two arms can differ in price coverage. See path.csv for range availability and separate full-range estimates.')
if __name__=='__main__':charts()
