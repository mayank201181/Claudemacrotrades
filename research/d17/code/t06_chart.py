"""A paired decomposition with fixed-denominator robustness, from recorded cases."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pandas as pd
from common import D

C = D/'cases'
z = pd.read_csv(C/'t06_summary.csv').query("rule=='52w' and group=='episode'").set_index('h')
f = pd.read_csv(C/'t06_fixed_sample.csv').query("rule=='52w' and subset=='same_complete'").set_index('h')
navy = '#142A41'
muted = '#50657C'
blue = '#195FAE'
green = '#00766C'
amber = '#CD7426'
pale = '#EAF1F7'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':navy})
fig = plt.figure(figsize=(14,7.6),dpi=150,facecolor='white')
ax = fig.add_axes([0,0,1,1],xlim=(0,1),ylim=(0,1))
ax.axis('off')


def txt(x,y,s,sz=12.1,weight='normal',color=navy,ha='left'):
    ax.text(x,y,s,fontsize=sz,ha=ha,va='center',fontweight=weight,color=color)


def rect(x,y,w,h,c):
    ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor='none'))


txt(.032,.955,'06    /    EUROPE AND EURUSD      •      52-WEEK EXTREMES WITHIN FIVE FX SESSIONS',10.8,'bold',blue)
txt(.032,.888,'Equity declines accounted for most first-week convergence',22.2,'bold')
txt(.032,.824,'EURUSD from 17:00 New York on the later signal vs European shares in EUR from the next open. Exit on the stated US session.',12.0,color=muted)
txt(.032,.744,'Where the gap narrowed',14.3,'bold')
txt(.713,.744,'Same 15 complete episodes',14.3,'bold')
rect(.033,.684,.014,.022,amber)
txt(.055,.695,'Equities contributed more',11.3,color=muted)
rect(.284,.684,.014,.022,green)
txt(.307,.695,'EURUSD contributed more',11.3,color=muted)
txt(.639,.695,'Total',11.3,'bold',ha='right')
txt(.713,.695,'Episode count',11,color=muted)
txt(.966,.695,'All dates',11,color=muted,ha='right')
rect(.677,.219,.001,.532,'#C8D6E3')
for j,h in enumerate([5,21,63]):
    y = .608 - j*.158
    t = z.loc[h]
    txt(.032,y-.029,f'+{h}',14.2,'bold',blue)
    for n,(pref,label) in enumerate([('','Episode'),('base_','All dates')]):
        yy = y-.060*n
        txt(.095,yy,label,11.3,'bold' if not n else 'normal',navy if not n else muted)
        start = .190
        width = .280
        height = .042
        rect(start,yy-height/2,width,height,pale)
        for k,c in [('eq_driven',amber),('fx_driven',green)]:
            w = t[pref+k+'_pct']*.01*width
            rect(start,yy-height/2,w,height,c)
            start += w
        count,total = int(t[pref+'converged_k']),int(t[pref+'n'])
        txt(.639,yy,f'{count:,}/{total:,}  ·  {100*count/total:.1f}%',11.1,'bold' if not n else 'normal',navy if not n else muted,'right')
    s = f.loc[h]
    txt(.713,y-.029,f'{int(s.converged_k)}/{int(s.n)}',16,'bold',blue)
    txt(.966,y-.029,f'{int(s.base_converged_k):,}/{int(s.base_n):,}',13.5,'bold',navy,'right')
    if j<2:
        rect(.032,y-.109,.611,.0015,'#D5DEE7')
        rect(.713,y-.109,.253,.0015,'#D5DEE7')
rect(.032,.149,.934,.054,'#EEF4FA')
txt(.046,.176,'The gap narrows when EURUSD outperforms shares in EUR. At +5, shares contributed more in 9/18 vs 1,831/5,942.',11.4,'bold')
txt(.032,.097,'First joint episode every 40 FX sessions. At +5, year-block p = .046 before and 1.00 after adjustment. +63 can overlap.',11.0,color=muted)
txt(.032,.048,'Sources   Yahoo indices, OANDA, archived minute FX and Yahoo hourly FX. January 1999 to 30 December 2026. Gross portfolio marks.',10.1,color=muted)
fig.savefig(D/'charts/t06_gap.png',dpi=150)
