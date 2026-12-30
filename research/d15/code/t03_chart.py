"""One chart for the cross-asset volatility scan. Input is the saved episode table."""
import os
from t03_sources import BASE, WORK
os.environ.setdefault("MPLCONFIGDIR",str(WORK/'mpl'))
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def draw():
    table=pd.read_csv(BASE/'t03_summary.csv')
    q=table[(table.asset=='Size') & (table.h==5)].set_index(['screen','era'])
    rows=[('Low','VIX at a 63-close low'),('M1','MOVE up ≥5% in 1 session'),
          ('M5','MOVE up ≥5% in 5 sessions'),('Both1','VIX low + 1-session jump'),
          ('Both5','VIX low + 5-session jump'),('Prior1','Prior low + 1-session jump')]
    eras=['1990-2026','2016-2026']
    ink='#182E45'
    muted='#486070'
    teal='#00726B'
    clay='#AD481D'
    fig=plt.figure(figsize=(11,6.25),facecolor='#FCFDFE')
    ax=fig.add_axes([.04,.245,.92,.495])
    ax.set_xlim(0,100)
    ax.set_ylim(-.5,5.5)
    ax.set_axis_off()
    def txt(x,y,z,fs=11,color=ink,bold=False,align='left'):
        return fig.text(x,y,z,fontsize=fs,color=color,fontweight='bold' if bold else 'normal',
                        ha=align,va='center',family='DejaVu Sans')
    txt(.04,.93,'A VIX low alone captured much of the quieter equity tape',18,ink,True)
    txt(.04,.862,'S&P 500 daily move size below the period’s ordinary median, signal close to fifth US close',12,muted)
    def pos(p):
        return 32+(p-40)*1.04
    ax.axhspan(-.46,.46,color='#E8F3F2',lw=0)
    for y in [1.5,2.5,3.5,4.5]:
        ax.plot([0,100],[y,y],color='#E0E7EA',lw=.8,zorder=0)
    for value in [40,50,60,70,80]:
        ax.plot([pos(value)]*2,[-.35,5.45],color=ink if value==50 else '#DCE4E8',
                ls=(0,(3,3)) if value==50 else '-',lw=1.05,zorder=1)
        ax.text(pos(value),5.85,f'{value}%',ha='center',va='center',color=muted,fontsize=10)
    for x,label,color in [(84,'1990–26',teal),(96,'2016–26',clay)]:
        ax.text(x,5.85,label,color=color,fontsize=10.5,fontweight='bold',ha='center',va='center')
    for i,(key,label) in enumerate(rows):
        y=5-i
        ax.text(.5,y,label,fontsize=11.6,ha='left',va='center',color=ink,fontweight='bold' if i in [0,5] else 'normal')
        full,late=[q.loc[key,t] for t in eras]
        xs=[pos(full.rate_pct),pos(late.rate_pct)]
        ax.plot(xs,[y+.06,y-.06],lw=2,color='#A9B9C1',zorder=2)
        for z,r in enumerate([full,late]):
            c=[teal,clay][z]
            ax.scatter(xs[z],y+[.06,-.06][z],s=92,marker=['o','D'][z],color=c,
                       edgecolor='white',lw=.9,zorder=4)
            ax.text([84,96][z],y,f'{r.hits}/{r.n}',fontsize=11.5,color=c,fontweight='bold',ha='center',va='center')
    txt(.04,.188,'●  1990–2026',11,teal,True)
    txt(.198,.188,'◆  2016–2026',11,clay,True)
    txt(.37,.188,'Ordinary dates     4,392/8,785   ·   1,217/2,435     (both ≈50%)',10.7,muted)
    txt(.04,.124,'28 Dec fits only the final combination. The VIX low came on 24 Dec. THIN · The same-day 1-session test has five recent cases.',10.6,ink)
    txt(.04,.075,'Size = 1.2533 × mean absolute daily log move. First episode after ten clear closes. Year turns separate. Through 28 Dec 2026.',9.5,muted)
    txt(.04,.035,'Sources    Yahoo Finance, Global Macro Pulse and named MOVE snapshots   •   t03_summary.csv',9.5,muted)
    target=BASE/'charts'/'t03_volatility.png'
    target.parent.mkdir(exist_ok=True,parents=True)
    fig.savefig(target,dpi=155,facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__=='__main__':
    draw()
