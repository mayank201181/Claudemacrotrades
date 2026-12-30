"""Show ranking uncertainty at two allocations, separate from the activity range."""
import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd
from common import D
from t06_inputs import O

INK='#19354c'
BUY='#007b72'
SELL='#b65330'
GREY='#597184'
mpl.rcParams.update({'font.size':11,'text.color':INK,'axes.labelcolor':INK,
                     'ytick.color':INK,'xtick.color':GREY,'font.family':'DejaVu Sans'})
r=pd.read_csv(O/'t06_rank.csv').dropna(subset=['pct_oi'])
r=pd.concat([r.head(6),r.tail(4)]).reset_index(drop=True)
fig,ax=plt.subplots(figsize=(10.2,5.7))
fig.subplots_adjust(left=.20,right=.96,top=.76,bottom=.19)
fig.text(.035,.92,'Silver and hogs lead on open interest',fontsize=18,weight='bold')
fig.text(.035,.855,'Net lots as % of 21 Dec US futures OI   •   29 Dec 2026 delivery prices   •   10 of 20 ranked markets',color=GREY)
fig.text(.035,.797,'●   68% BCOM share       ━   43–72% participation at that mix       ◇   50% BCOM share at 55% participation',fontsize=10)
ax.set_axisbelow(True)
ax.grid(axis='x',color='#e1e8ee')
ax.axvline(0,color=INK,lw=1)
for i,s in r.iterrows():
    v=s.pct_oi
    color=BUY if v>0 else SELL
    ax.plot([s.pct_oi_43,s.pct_oi_72],[i,i],lw=3.4,color=color,alpha=.66,solid_capstyle='round')
    ax.scatter([v],[i],s=62,color=color,zorder=4)
    ax.scatter([s.pct_oi_B50],[i],marker='D',s=32,color='white',edgecolor=INK,lw=1.1,zorder=5)
    ax.text(s.pct_oi_72+(.19 if v>0 else -.19),i,f'{v:+.2f}',color=color,
            va='center',ha='left' if v>0 else 'right',fontweight='bold',fontsize=10)
ax.set_yticks(range(len(r)),r.name.str.replace(' (COMEX)','',regex=False))
ax.set_xlim(-3.4,9.0)
ax.set_ylim(len(r)-.5,-.5)
ax.set_xticks([-2,0,2,4,6,8],['−2%','0','+2%','+4%','+6%','+8%'])
ax.tick_params(length=0,pad=6)
for s in ax.spines.values():s.set_visible(False)
fig.text(.035,.081,'2027 GSCI   7 Jan close → 14 Jan close      |      BCOM   8 Jan close → 15 Jan close      |      Five index sessions each',fontsize=10)
fig.text(.035,.033,'BMR transcription and CFTC futures-only OI. Scenarios assume constant prices. Positive means modeled net purchases.',fontsize=9,color=GREY)
fig.savefig(D/'charts/t06.png',dpi=170,facecolor='white')
