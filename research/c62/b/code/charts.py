import os
os.environ.setdefault("MPLCONFIGDIR",str(__import__("pathlib").Path("work/mpl").resolve()))
from state_B import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D

ink='#142f45'; note='#516678'; teal='#007b75'; orange='#bd4a20'; grid='#d8e0e7'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
    'axes.spines.left':False,'axes.spines.right':False,'axes.spines.bottom':False,
    'axes.labelcolor':ink,'xtick.color':note,'ytick.color':note,'text.color':ink,
    'xtick.major.size':0,'ytick.major.size':0,'axes.axisbelow':True})
def canvas(label,headline,subtitle):
    fig=plt.figure(figsize=(11,6.25),facecolor='white')
    fig.text(.052,.932,'C62   /   '+label,weight='bold',fontsize=11,color=teal)
    fig.text(.052,.852,headline,weight='bold',fontsize=20)
    fig.text(.052,.796,subtitle,fontsize=11.5,color=note)
    return fig
def clock_plot():
    d=pd.read_csv(OUT/'lag_events.csv.gz')
    d=d[(d.frame=='W_last')&(d.h==60)&(d.weekly_mom*d.turn<0)]
    rows=[]
    for period in PERIODS:
        a=d if period=='all' else d[d.period==period]
        wt=1./a.groupby('week').week.transform('size')
        for target in ['mom','trend']:
            for clock in ['sign','running_same_dates']:
                x=a[clock+'_'+target+'_sessions']
                hit=x.notna()
                cdf=np.bincount(x[hit].astype(int),weights=wt[hit],minlength=61).cumsum()/wt.sum()
                rows.extend(dict(period=period,frame='W_last' if clock=='sign' else 'W_now',
                    target=target,events=len(a),weeks=a.week.nunique(),session=t,cumulative=y) for t,y in enumerate(cdf))
    save('lag_curve.csv',rows)
    z=pd.DataFrame(rows)
    fig=canvas('01    WEEKLY CONFIRMATION','Weekly momentum follows well before trend',
        'Share ever aligned with the daily turn  •  Both weekly signs opposed at the start  •  2019–2026')
    ax=fig.add_axes([.104,.225,.68,.505])
    ax.set_xlim(0,60)
    ax.set_ylim(0,1)
    ax.set_yticks(np.arange(0,1.01,.2))
    ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    ax.grid(axis='y',color=grid)
    ax.axvline(20,ls=':',color=note,lw=1.2)
    ax.set_xlabel('Sessions since the daily turn',labelpad=9)
    a=z[z.period==PERIODS[-1]]
    for key,color,label in [('mom',teal,'Momentum'),('trend',orange,'Trend')]:
        for frame,style,tag in [('W_last','-','closed'),('W_now','--','running')]:
            q=a[(a.frame==frame)&(a.target==key)]
            v=q.cumulative.iloc[-1]
            ax.step(q.session,q.cumulative,where='post',color=color,ls=style,lw=2.6)
            ax.annotate(f'{v:.0%}  {label}\n          {tag}',(60,v),xytext=(9,8 if tag=='running' else -10),
                        textcoords='offset points',va='center',color=color,weight='bold',fontsize=10)
            ax.scatter([20],[q.iloc[20].cumulative],s=42,facecolor=color,ec='white',zorder=5)
    fig.text(.052,.056,f'Fixed sample of {int(a.events.iloc[0]):,} turns across {int(a.weeks.iloc[0]):,} weeks with 60 sessions available. Running signals can align on day zero or disappear.',fontsize=10,color=note)
    fig.savefig(OUT/'confirmation.png',dpi=175)
    plt.close(fig)
def contrast():
    z=pd.read_csv(OUT/'matched_sensitivity.csv')
    fig=canvas('02    REALISED PATHS','Conflict looks different on the day of a turn',
          'Conflict minus agreement over 20 sessions  •  Common matched dates  •  Descriptive 95% intervals')
    for j,(key,title,mult) in enumerate([('range_u','High minus low  /  daily move units',1),('weekly','Weekly-side touch  /  percentage points',100)]):
        ax=fig.add_axes([.167+j*.409,.258,.358,.385])
        ax.set_title(title,fontsize=11,weight='bold',loc='left',pad=15,color=ink)
        ax.set_ylim(-.55,4.55)
        ax.set_yticks([4,3,1,0],['Through 2018','2019–2026']*2 if j==0 else [])
        ax.axhline(2,color=grid,lw=.8)
        ax.grid(axis='x',color=grid)
        ax.axvline(0,color=note,lw=1.1)
        for sample,period,y in [('all',PERIODS[1],4),('all',PERIODS[2],3),('fresh',PERIODS[1],1),('fresh',PERIODS[2],0)]:
            a=z[(z.period==period)&(z['sample']==sample)&(z.measure==key)].iloc[0]
            for val,se,color,dy,marker in [('gap','se',teal,.14,'o'),('residual','se_residual',orange,-.14,'s')]:
                ax.errorbar(mult*a[val],y+dy,xerr=mult*1.96*a[se],marker=marker,color=color,ms=6,lw=1.7,capsize=3)
        ax.margins(x=.09)
    for y,label in [(.655,'ALL DAYS'),(.431,'FRESH TURNS')]:
        fig.text(.052,y,label,color=ink,weight='bold',fontsize=10)
    fig.legend([Line2D([],[],color=c,marker=m,lw=1.8) for c,m in [(teal,'o'),(orange,'s')]],
        ['Observed gap','Gap less five-date benchmark'],loc='lower center',bbox_to_anchor=(.54,.106),ncol=2,frameon=False)
    fig.text(.052,.054,'The barrier is twice √20 daily move units from the next close. Historical matches use prior volatility rank and distance from the 20-day mean.',fontsize=9.6,color=note)
    fig.savefig(OUT/'paths.png',dpi=175)
    plt.close(fig)
if __name__=='__main__':
    clock_plot()
    contrast()
