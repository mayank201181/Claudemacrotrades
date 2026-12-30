"""January spread changes by reference rate and conditional frequencies."""
from pathlib import Path
import os
D=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(D/'.cache/t07/mpl'))
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


def draw():
    pat=pd.read_csv(D/'details/t07_paths.csv')
    mat=pd.read_csv(D/'details/t07_comparison.csv')
    x=pat[(pat.kind=='Jan') & pat.asset.isin(['LIB10','OIS10'])].copy()
    x['year']=x.month.str[:4].astype(int)
    core=mat[mat.h.eq(5)].set_index(['asset','split','bucket'])
    navy,gray,blue,amber='#132e47','#4f6476','#026c82','#ae5508'
    fig,(a,b)=plt.subplots(ncols=2,figsize=(13.5,6.5),dpi=150,gridspec_kw={'width_ratios':[1.15,1]})
    fig.patch.set_facecolor('#ffffff')
    fig.subplots_adjust(left=.063,right=.977,bottom=.213,top=.733,wspace=.21)
    fig.text(.035,.93,'January compression was concentrated in LIBOR swaps',fontsize=19,color=navy,fontweight='bold')
    fig.text(.036,.874,'10y USD swap rate less Treasury par   •   Final December close to January’s fifth US bond session, 2001–26',
             fontsize=11,color=gray)
    a.text(-.058,1.17,'Spread change by year, bp',transform=a.transAxes,color=navy,fontsize=12,fontweight='bold')
    a.axhline(0,color=gray,lw=.9)
    a.axvspan(2018.5,2023.5,color='#eef2f5',zorder=-2)
    for k,offset,c,label in [('LIB10',-.16,blue,'3m LIBOR'),('OIS10',.16,amber,'SOFR OIS')]:
        sample=x[(x.asset==k)&x.bp5.notna()]
        a.vlines(sample.year+offset,0,sample.bp5,linewidth=2,color=c)
        a.scatter(sample.year+offset,sample.bp5,s=29,c=c,lw=0,zorder=5,label=label)
    a.set_xticks([2001,2005,2010,2015,2020,2026])
    a.set_xlim(2000.15,2026.9)
    a.set_ylim(-20,8)
    a.set_yticks([-20,-15,-10,-5,0,5])
    a.legend(loc='lower left',bbox_to_anchor=(-.035,.988),ncol=2,frameon=False,fontsize=9.6,labelcolor=gray)
    a.text(2004.2,-17.95,'Jan 2001   −18 bp',fontsize=9.7,color=gray,va='center')
    a.grid(axis='y',color='#e0e6eb')
    b.text(0,1.17,'How often did the spread widen?',transform=b.transAxes,color=navy,fontsize=12,fontweight='bold')
    b.legend(handles=[Line2D([],[],ls='',marker='o',color=blue,label='January'),
                      Line2D([],[],ls='',marker='o',markerfacecolor='white',color=gray,label='All month opens')],
             loc='lower left',bbox_to_anchor=(-.025,.988),frameon=False,ncol=2,fontsize=9.6,handletextpad=.35,columnspacing=1.1)
    rows=[('F15_10','none','all','Fed LIBOR · 2001–16'),
          ('LIB10','none','all','LIBOR · 2001–23'),
          ('OIS10','none','all','SOFR · 2019–26'),
          ('Swap10','jobs5_and_10y','yes_above','Jobs + above mean · mixed'),
          ('OIS10','jobs5_and_10y','yes_above','Jobs + above mean · SOFR')]
    for j,(asset,col,sub,label) in enumerate(rows):
        z=core.loc[asset,col,sub]
        r,u=z.jan_up_rate*100,z.all_up_rate*100
        level=4-j
        b.text(0,level+.26,label,fontsize=9.8,color=navy)
        b.text(64,level+.26,f'{z.jan_up}/{z.jan_n} vs {z.all_up}/{z.all_n}',fontsize=9.8,ha='right',color=gray)
        b.plot([r,u],[level,level],lw=2.2,color='#97a7b9')
        b.scatter(u,level,facecolors='white',edgecolors=gray,linewidth=1.4,s=55,zorder=4)
        b.scatter(r,level,color=blue,s=61,zorder=5)
    b.set_ylim(-.41,4.65)
    b.set_xlim(-1,65)
    b.set_xticks([0,20,40,60],['0%','20%','40%','60%'])
    b.set_yticks([])
    b.grid(axis='x',color='#e0e6eb')
    for ax in (a,b):
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,labelsize=9.3,pad=6,colors=gray)
    fig.text(.036,.112,'THIN   •   Jobs by session five with 10y above its 50-close mean at the start. Mixed uses LIBOR through 2021 and SOFR from 2022.',fontsize=9.6,color=navy)
    fig.text(.036,.067,'Shading marks the two series’ overlap. Rates come from Fed H.15, US Treasury and the evirtz public archive. All-date controls include January.',fontsize=9.1,color=gray)
    fig.text(.036,.026,'Background only, not caused by the event. No eligible pre-January supply forecast was identified.',fontsize=9.1,color=gray)
    fig.savefig(D/'charts/t07_swaps.png')
    plt.close(fig)


if __name__=='__main__':
    draw()
