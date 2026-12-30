"""Plot only the published item 3 ledgers. Does not select observations."""
import os
from pathlib import Path

os.environ.setdefault('MPLCONFIGDIR',str(Path('.cache/mpl').resolve()))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

NAVY,TEAL,AMBER,SLATE,GRID = '#073b59','#138074','#b8571c','#53637a','#d7dfe8'


def draw():
    rows = pd.read_csv('tables/3_minutes.csv',parse_dates=['date'])
    h = rows.loc[rows.asset.eq('TU') & rows.action_bp.gt(0) & rows.hit.notna()].sort_values('date')
    h[['date','meeting','p0','p30','p60','hit','second_bars','adr20_points','cost_points',
       'worst_price_bp','best_price_bp','end_price_bp','worst_adr','best_adr','end_adr',
       'next_date','next_hit','next_points','next_regular_bars','next_worst_price_bp',
       'next_best_price_bp','next_end_price_bp','next_worst_adr','next_best_adr','next_end_adr',
       'proxy_roll_points','roll_watch']].to_csv('tables/3_hike_paths.csv',index=False,
                                                  float_format='%.10g',date_format='%Y-%m-%d')
    comp = pd.read_csv('tables/3_comparisons.csv')
    comp = comp.loc[comp.asset.eq('TU')].set_index(['sample','outcome'])
    fig=plt.figure(figsize=(12.0,6.65),facecolor='#f5f7fa')
    fig.text(.052,.91,'Fed minutes after a hike   /   Two-year futures',fontsize=19,
             weight='bold',color=NAVY)
    fig.text(.052,.853,'The first half-hour fixes the sign. Only a further move in that direction counts as continuation.',
             fontsize=11,color=SLATE)
    a,b=fig.subplots(1,2,gridspec_kw={'width_ratios':[1,1.27]})
    fig.subplots_adjust(top=.71,bottom=.255,left=.18,right=.954,wspace=.34)
    for ax in [a,b]:
        ax.spines[:].set_visible(False)
        ax.set_facecolor('none')
        ax.tick_params(axis='both',length=0,labelsize=9.5,labelcolor=NAVY)
        ax.set_axisbelow(True)
    a.set_title('Gross sign agreement',loc='left',fontsize=12,weight='bold',color=NAVY,pad=18)
    specs=[('Scan overlap¹','available in D14 hikes','overlap_hit',SLATE),
           ('Same dates, disjoint','available in D14 hikes','hit',NAVY),
           ('Hikes, all exact marks','hikes','hit',TEAL),
           ('15:00 to next 15:00','hikes','next_hit',SLATE),
           ('Holds','holds','hit',NAVY),('Cuts','cuts','hit',NAVY),
           ('Beige Book','Beige Book','hit',NAVY)]
    for j,(label,sample,field,color) in enumerate(specs):
        data=comp.loc[(sample,field)]
        rate=data.fraction if data.n else 0.
        y=len(specs)-1-j
        a.barh(y,rate,color=color,height=.54)
        text=f'{int(data.hits)}/{int(data.n)}' if data.n else 'No data'
        a.text(rate+.025,y,text,va='center',ha='left',color=NAVY,fontsize=9.5,
               bbox=dict(facecolor='#f5f7fa',edgecolor='none',pad=.6))
    a.set_yticks(range(len(specs)-1,-1,-1),[s[0] for s in specs])
    a.set_xticks([0,.5,1],['0%','50%','100%'])
    a.set_xlim(0,1.25)
    a.axvline(.5,lw=1,color=SLATE,ls='--',zorder=0)
    a.grid(axis='x',color=GRID,lw=.6)
    a.set_ylim(-.55,len(specs)-.4)
    b.set_title('14:30–15:00 net path   /   price bp',loc='left',fontsize=12,weight='bold',
                color=NAVY,pad=18)
    idx=np.arange(len(h))
    b.vlines(idx,h.worst_price_bp,h.best_price_bp,color='#97adbf',lw=2,zorder=1)
    b.scatter(idx,h.end_price_bp,s=30,c=np.where(h.end_price_bp.gt(0),TEAL,AMBER),
              edgecolor='white',lw=.6,zorder=3)
    b.axhline(0,color=NAVY,lw=.9,zorder=2)
    b.grid(axis='y',color=GRID,lw=.6)
    b.set_xlim(-.75,len(h)-.25)
    positions=np.arange(0,len(h),3)
    b.set_xticks(positions,h.date.iloc[positions].dt.strftime('%b ’%y'),rotation=38,ha='right')
    b.legend(handles=[Line2D([0],[0],lw=2,color='#97adbf',label='Observed range'),
                      Line2D([0],[0],marker='o',lw=0,color=TEAL,label='Net gain'),
                      Line2D([0],[0],marker='o',lw=0,color=AMBER,label='Flat or loss')],
             ncol=3,loc='lower center',bbox_to_anchor=(.5,-.34),frameon=False,
             fontsize=8.5,labelcolor=SLATE,handlelength=1.2,columnspacing=1.3)
    fig.text(.052,.079,'¹ Scan compares 14:00–14:30 with 14:00–15:00. A flat first move has no sign. A flat second move misses.',
             fontsize=9,color=SLATE)
    fig.text(.052,.042,'New York time. Each dot is one release after a hike, net of 1/128 point. One price bp equals 0.01% of the futures price at entry.',
             fontsize=9,color=SLATE)
    fig.savefig('charts/3.png',dpi=170)
    plt.close(fig)


if __name__=='__main__':
    draw()
