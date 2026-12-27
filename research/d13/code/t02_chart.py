"""First leg up, at least half given back by D0 +2. Matched up-days alongside."""
from pathlib import Path
import os
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'.cache'/'t02'/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

INK, TEAL, ORANGE = '#122942', '#087E7D', '#C45D27'
MUTE, RULE = '#4B6175', '#D3E0E5'
data = pd.read_csv(ROOT/'data'/'t02_fades.csv')
q = data[(data.d0_sign=='up')&(data.prior_month=='all')].set_index(['asset','period','timing'])
rows = [
    ('CSI 300', 'all','primary','CSI 300'),
    ('CSI 300', 'reform','primary','    2015–18'),
    ('CSI 300', 'recent','primary','    2024–26'),
    ('CSI 300', 'all','alternate','    Alternate dates'),
    ('Rebar', 'all','primary','Rebar'),
    ('AUDUSD', 'all','primary','AUDUSD'),
]
fig = plt.figure(figsize=(10.5,5.1),facecolor='white')
ax = fig.add_axes([.269,.245,.424,.523])
fig.text(.04,.908,'Capacity statements  |  How often did a first-day gain fade?',fontsize=16,weight='bold',color=INK)
fig.text(.04,.839,'At least half of the gain from the last pre-event close to D0 gone by the close two sessions later.',fontsize=10.5,color=MUTE)
ax.set(xlim=(0,.82),ylim=(-.43,len(rows)-.57))
ax.set_xticks([0,.2,.4,.6,.8])
ax.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
ax.set_yticks([])
ax.grid(axis='x',color=RULE,linewidth=.8)
ax.tick_params(axis='x',labelsize=9,colors=MUTE,length=0,pad=5)
for side in ax.spines.values():
    side.set_visible(False)
fig.text(.719,.771,'Statements',color=TEAL,weight='bold',fontsize=10)
fig.text(.849,.771,'All up-days',color=ORANGE,weight='bold',fontsize=10)
for i,(asset,period,timing,label) in enumerate(rows):
    x = q.loc[(asset,period,timing)]
    a,b = x.above/x.n,x.base_above/x.base_n
    y = len(rows)-i-1
    ax.plot([a,b],[y,y],color='#9DB2BB',lw=2.5,zorder=2)
    ax.scatter([a],[y],s=80,c=TEAL,marker='o',zorder=4,edgecolor='white')
    ax.scatter([b],[y],s=68,c=ORANGE,marker='D',zorder=4,edgecolor='white')
    pos = ax.get_position()
    h = pos.y0+pos.height*(y+.43)/(len(rows)-.14)
    strong = label==asset
    fig.text(.04,h,label,va='center',color=INK if strong else MUTE,weight='bold' if strong else 'regular',fontsize=11)
    fig.text(.719,h,f'{x.above}/{x.n}  {a:.0%}',va='center',color=TEAL,fontsize=10.2,weight='bold')
    fig.text(.849,h,f'{x.base_above}/{x.base_n}  {b:.0%}',va='center',color=ORANGE,fontsize=10.1)
fig.text(.04,.105,'2015 to 25 Dec 2026 in China, to 24 Dec in New York. D0 is the first eligible close after the dated report.',fontsize=9.4,color=MUTE)
fig.text(.04,.058,'Alternate dates use the CCTV calendar day and delay date-only reports by one day. Source ledger and baselines in data/t02_*.csv.',fontsize=8.6,color=MUTE)
fig.savefig(ROOT/'charts'/'t02.png',dpi=170,facecolor='white')
