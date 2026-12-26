"""Three fixed descriptive figures. Read only the non-price output tables."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import PercentFormatter

from study import TABLES

INK, GRAY, LINE = '#132f42', '#466172', '#cfdae1'
TEAL, RUST, GOLD, FOG = '#087969', '#ae4230', '#c18a29', '#e1ebee'
LABEL = dict(N225='Nikkei 225', HSI='Hang Seng', NIFTY='Nifty 50', ASX200='ASX 200',
             CSI300='CSI 300', US10Y='US 10Y', BUND_F='Bund¹', SPX='S&P 500²',
             COPPER='Copper¹', AUD='USD/AUD', JGB_F='JGB¹')
plt.rcParams.update({'font.size':11, 'text.color':INK, 'axes.labelcolor':GRAY, 'axes.edgecolor':LINE,
                     'xtick.color':GRAY, 'ytick.color':INK, 'font.family':'DejaVu Sans',
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.spines.left': False})


def label(k):
    if len(k) == 3 and k not in ('STI', 'HSI', 'DXY', 'SPX'):
        return 'USD/'+k
    return LABEL.get(k,k)


def page(num, title, subtitle, height=8):
    f = plt.figure(figsize=(13,height), facecolor='white')
    f.text(.055,.948, f'C26    /    {num:02}         CROSS-MARKET TRANSMISSION', color=TEAL,
           fontsize=10, weight='bold', va='top')
    f.text(.945,.948, '26 DEC 2026     •     SINGAPORE', fontsize=10, color=GRAY, ha='right', va='top')
    f.text(.055,.899,title,fontsize=21,weight='bold',va='top')
    f.text(.055,.834,subtitle,fontsize=11.8,color=GRAY,va='top')
    return f


def save(f, filename, note):
    f.text(.055,.063,note,fontsize=10,linespacing=1.5,color=GRAY,va='center')
    f.savefig(TABLES/filename,dpi=155,facecolor='white',metadata={'Software':'C26'})
    plt.close(f)


def absorption():
    d = pd.read_csv(TABLES/'late.csv')
    d = d.loc[(d.pool=='direct') & (d.state=='all') & (d['sample']=='all')].sort_values('gap_z',ascending=False)
    d = d.loc[d.dates >= 20]
    f = page(1, 'What the opening price already contains',
             'Average response in normal target days, signed by the prior beta. Each date has one vote per target.', 9.4)
    ax = f.add_axes([.17,.17,.59,.56])
    y = np.arange(len(d))[::-1]
    for i, row in zip(y,d.itertuples()):
        color = TEAL if row.after_z >= 0 else RUST
        ax.plot([row.gap_z,row.five],[i,i],lw=2.7,c=color,zorder=2)
        ax.scatter([row.gap_z],[i],s=76,c=INK,zorder=3,edgecolor='white',lw=.6)
        ax.scatter([row.five],[i],s=75,c=color,marker='D',zorder=4,edgecolor='white',lw=.6)
        ax.text(1.12,i, f'{row.after_z:+.2f}',ha='right',va='center',color=color,transform=ax.get_yaxis_transform())
        ax.text(1.30,i, f'{row.dates:,}',ha='right',va='center',transform=ax.get_yaxis_transform())
    ax.set_yticks(y, [label(x) for x in d.target])
    ax.set_ylim(-.6,len(d)-.4)
    ax.grid(axis='x',color=FOG,zorder=-1)
    ax.axvline(0,color=GRAY,lw=.9)
    ax.tick_params(axis='y',length=0,pad=11)
    ax.set_xlabel('Normal days relative to the preceding local close',labelpad=8)
    for k,c,pos in [('●   First open',INK,.17), ('◆   Fifth close, further',TEAL,.36), ('◆   Fifth close, back',RUST,.6)]:
        f.text(pos,.76,k,color=c,weight='bold',fontsize=10.5)
    for p,s in [(1.12,'After open'),(1.30,'Dates')]:
        ax.text(p,1.05,s,ha='right',transform=ax.transAxes,weight='bold',fontsize=10.5)
    save(f,'01_absorption.png', 'Direct intraday observations only. The fifth close counts the receiving day as day one. Figures are gross of costs.\nSources include exchange OHLC, Dukascopy, national interbank data and the six-leg dollar index. See markets.csv and late.csv.')


def decomposition():
    d = pd.read_csv(TABLES/'gap_pools.csv')
    x = d.loc[(d.pool=='direct') & (d.state=='all') & (d['sample']=='all')].set_index('group')
    groups = ['under','over','broken','opposite','news','quiet']
    x = x.reindex(groups)
    f = page(2,'Which market closed the gap?',
             'First observed crossing by the fifth following Asian close. Each date has one vote within its group.',7.6)
    ax = f.add_axes([.235,.205,.62,.49])
    y = np.array([6.5,5.5,4.,3.,1.5,.5])
    left = np.zeros(len(y))
    for pos,col,desc,color in zip([.235,.435,.675],['target_first','source_first','still_open'],
                                  ['Asian market','Original mover','Still open'],[TEAL,'#426393',FOG]):
        val = x[col].to_numpy()
        f.text(pos,.749,'■  '+desc,fontsize=11,weight='bold',color=color if color!=FOG else GRAY)
        ax.barh(y,val,left=left,color=color,height=.73,edgecolor='white',lw=1)
        for i, a, b in zip(y,left,val):
            if b > .065:
                ax.text(a+b/2,i,f'{b:.0%}',color=INK if color==FOG else 'white',ha='center',va='center',weight='bold')
        left += val
    ax.set_yticks(y,['Large undershoot','Large overshoot','Broken link','Opposite sign','Broken · local news','Broken · no flag'])
    ax.set_xticks(np.arange(6)/5)
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.tick_params(axis='y',length=0,pad=12)
    ax.set_xlim(0,1)
    for a,n in zip(y,x.resolved_n):
        ax.text(1.115,a,f'{n:,.0f}',ha='right',va='center',color=GRAY)
    ax.text(1.115,1.11,'Dates',ha='right',weight='bold',transform=ax.transAxes)
    save(f,'02_convergence.png','Direct clocks only. Alternating closes identify the crossing print. A crossing can involve moves from both sides.\nMissing paths are censored. Local news refers to the archived event day. No flag means monitored with no listed release. Source • gap_pools.csv.')


def west():
    t = pd.read_csv(TABLES/'tests.csv')
    t = t.loc[(t.direction == 'west') & t.lane.isin(['direct','proxy']) & (t.state=='all') & (t.kind!='pool')]
    src = ['N225','KOSPI','HSI','CNH','JPY','JGB_F']
    dst = ['BUND_F','US10Y','SPX','DXY','AUD','COPPER']
    f = page(3,'What followed a large Asian session',
             'Net response in normal session units. Positive values follow the sign of the rolling beta. Negative values oppose it or miss costs.',7.8)
    cmap = LinearSegmentedColormap.from_list('signed',[RUST,'#fbfbf8',TEAL])
    cmap.set_bad('#edf2f5')
    for region, x0, labeltext in [('EU',.164,'Europe'),('NY',.572,'New York')]:
        r = t.loc[t.measure == region]
        m = r.pivot(index='source', columns='target', values='net').reindex(index=src,columns=dst)
        n = r.pivot(index='source', columns='target', values='n').reindex(index=src,columns=dst)
        m = m.where(n>=10)
        ax=f.add_axes([x0,.22,.37,.46])
        ax.imshow(m,aspect='auto',norm=TwoSlopeNorm(0,-.3,.3),cmap=cmap)
        ax.set_yticks(range(len(src)), [label(x) for x in src] if region=='EU' else ['']*len(src))
        ax.set_xticks(range(len(dst)), [label(x) for x in dst],fontsize=9.2)
        ax.xaxis.tick_top()
        ax.tick_params(axis='both',length=0,pad=9)
        ax.set_xticks(np.arange(-.5,6),minor=True)
        ax.set_yticks(np.arange(-.5,6),minor=True)
        ax.grid(which='minor',color='white',lw=2.5)
        ax.tick_params(which='minor',left=False,bottom=False)
        for a in range(len(src)):
            for b in range(len(dst)):
                v=m.iloc[a,b]
                ax.text(b,a,f'{v:+.2f}' if np.isfinite(v) else '—',color='white' if abs(v)>.185 else INK,
                        fontsize=10.3,va='center',ha='center',weight='bold')
        f.text(x0,.758,labeltext,weight='bold',fontsize=14)
    f.text(.055,.724,'Asian source',fontsize=10,color=GRAY,weight='bold')
    save(f,'03_west.png','¹ JGB uses futures. Bund and copper use CFDs. ² S&P 500 uses a CFD in Europe and cash in New York. Dashes mark fewer than ten dates.\nCells use different histories. Colour saturates at ±0.30. The matrix shows magnitudes, with multiplicity and period checks in tests.csv.')


if __name__ == '__main__':
    absorption()
    decomposition()
    west()
