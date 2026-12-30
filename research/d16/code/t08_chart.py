"""Effective-date SOFR premium, in bp. Split the December and January legs."""
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from common import D
from t08_inputs import O

ink='#16334b'
grey='#526c80'
red='#a13e22'
teal='#006f68'
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':ink})
x=pd.read_csv(O/'t08_turns.csv')
dec=x[x.group=='year']
other=x[x.complete & x.week_eff_high]
assert len(dec)==9 and len(other)==4
fig,ax=plt.subplots(figsize=(10.2,6.9))
fig.subplots_adjust(left=.025,bottom=.05,right=.975,top=.90)
ax.axis('off')
ax.set_xlim(0,10.5)
ax.set_ylim(16.5,-1.4)
fig.text(.034,.94,'No earlier December was above +5bp a week out',fontsize=18,weight='bold')
fig.text(.034,.897,'SOFR less IOER / IORB, bp on effective dates   •   Final funding session D0   •   104 completed turns since April 2018',fontsize=10,color=grey)
cols=['anchor_bp','week_eff_bp','minus5_bp','minus3_bp','gap_previous','last_bp','gap_after1','gap_after2']
caption=['D−10','Week','D−5','D−3','D−1','D0','+1','+2']
positions=[2,3,4,5,6,7,8.2,9.2]
ax.text(.09,-.25,'Funding date',weight='bold')
for name,p in zip(caption,positions):
    ax.text(p,-.25,name,ha='center',fontweight='bold')
ax.text(10.13,-.25,'Back',ha='center',weight='bold')
ax.text(.09,.34,'DECEMBER TURNS',fontsize=9,color=grey,fontweight='bold')
ax.text(.09,9.03,'FOUR EARLIER TURNS ABOVE +5 bp ONE WEEK OUT',fontsize=9,color=grey,fontweight='bold')


def mark(v):
    if pd.isna(v):return '—'
    return f'{v:+.0f}'.replace('-','−') if v else '0'


def render(g,origin):
    for j,(_,r) in enumerate(g.iterrows()):
        y=origin+j*.88
        current=r.period=='2026-12'
        ax.text(.09,y,r.day,va='center',fontsize=10,
                fontweight='bold' if current else 'normal',color=ink)
        for key,p in zip(cols,positions):
            v=r[key]
            if pd.isna(v):face='#f3f5f7'
            elif v>5:face='#f2c9b3' if v<=15 else '#e89772' if v<=35 else '#ab452a'
            elif v<0:face='#d7eceb' if v>-8 else '#abdad4'
            else:face='#edf1f4'
            ax.add_patch(Rectangle((p-.47,y-.395),.94,.79,facecolor=face,lw=0))
            ax.text(p,y,mark(v),ha='center',va='center',color='white' if v>35 else ink,
                    fontweight='bold' if current or key in ['week_eff_bp','last_bp'] else 'normal')
        ax.text(10.13,y,str(int(r.back_sessions)) if not current else '—',va='center',ha='center',weight='bold')
    ax.plot([7.6,7.6],[origin-.4,y+.4],color=ink,lw=1)


render(dec,1.00)
render(other,9.75)
ax.text(.09,13.70,'Week = last effective fixing on or before D−7 calendar days. D offsets count funding sessions.',color=grey,fontsize=10)
ax.text(.09,14.41,'Back = first session at or below D−10, zero if already there. The vertical line separates D0 from the next two fixes.',color=grey,fontsize=9.3)
ax.text(.09,15.12,'The 24 Dec 2026 fixing was published on 28 Dec. On 24 Dec the latest known gap was +4bp. Future cells are blank.',color=grey,fontsize=9.3)
ax.text(.09,15.93,'Source   NY Fed and FRED archives, Federal Reserve Board. Latest effective date 28 Dec 2026, released 29 Dec.',color=grey,fontsize=9)
fig.savefig(D/'charts/t08.png',dpi=165,facecolor='white')
