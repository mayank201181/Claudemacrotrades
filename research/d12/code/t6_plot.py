"""WTI January roll calendars, one paired observation per January."""
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

from sources import ROOT, TABLES


def chart():
    obs = pd.read_csv(TABLES/'t6_windows.csv')
    data = obs.loc[obs.asset.eq('WTI')].pivot(
        index=['year','prior_year_pct'],columns='index',values='roll_pct'
    ).reset_index().sort_values('prior_year_pct',ascending=False,ignore_index=True)
    assert len(data) == 19
    ink, muted, teal, gold = '#142E42', '#4D6475', '#006F78', '#BC501B'
    fig = plt.figure(figsize=(11, 7.1), facecolor='white')
    fig.text(.04,.933,'WTI across two overlapping January rolls',fontsize=19,weight='bold',color=ink)
    fig.text(.04,.887,'Last futures close before the window to its fifth index close, %   ·   2008–26   ·   19 paired years',
             color=muted,fontsize=11.4)
    fig.text(.04,.818,'JAN',color=muted,weight='bold',fontsize=10)
    fig.text(.185,.818,'PRIOR YEAR¹',ha='right',color=muted,weight='bold',fontsize=10)
    fig.text(.22,.818,'●   GSCI   ·   business days 5–9',color=teal,weight='bold',fontsize=11)
    fig.text(.505,.818,'◆   BCOM   ·   business days 6–10',color=gold,weight='bold',fontsize=11)
    fig.text(.895,.818,'GSCI',ha='right',color=teal,weight='bold',fontsize=10)
    fig.text(.97,.818,'BCOM',ha='right',color=gold,weight='bold',fontsize=10)
    ax=fig.add_axes([.22,.155,.59,.633])
    ax.set(xlim=(-16.8,11.8),ylim=(18.6,-.62))
    ax.set_xticks([-15,-10,-5,0,5,10])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v:.0f}%'.replace('-', '−')))
    ax.tick_params(axis='x', colors=muted,length=0,pad=7,labelsize=10)
    ax.set_yticks([])
    ax.spines[:].set_visible(False)
    ax.grid(axis='x',color='#DCE5E9',lw=.7)
    ax.axvline(0,color='#75909E',lw=1.05)
    for i,d in data.iterrows():
        a,b=d.GSCI,d.BCOM
        if i%2==0:
            ax.axhspan(i-.48,i+.48,xmin=-.317,xmax=1.278,color='#F3F7F8',zorder=-1,clip_on=False)
        def label(u,s,c,ha='right'):
            ax.text((u-.22)/.59,i,s.replace('-','−'),ha=ha,va='center',
                    transform=ax.get_yaxis_transform(),fontsize=10.2,color=c)
        label(.04,str(int(d.year)),ink,'left')
        label(.185,f'{d.prior_year_pct:+.1f}%',muted)
        label(.895,f'{a:+.2f}',teal)
        label(.97,f'{b:+.2f}',gold)
        ax.plot([a,b],[i,i],c='#9CB0BB',lw=1.8,zorder=2)
        ax.scatter(a,i,s=47,c=teal,zorder=3,edgecolors='white',linewidths=.65)
        ax.scatter(b,i,s=36,c=gold,marker='D',zorder=4,edgecolors='white',linewidths=.65)
    ax.axhline(data.prior_year_pct.gt(0).sum()-.5,xmin=-.317,xmax=1.278,
               color='#9CB0BB',lw=1,clip_on=False)
    fig.text(.04,.062,'¹ Nearby WTI, previous December close vs one year earlier. Lines join dates in the same January.',
             color=muted,fontsize=10)
    fig.text(.04,.031,'Sources   CL1 archive, observed index dates and standard roll rules. Annual disruption notices unverified.',
             color=muted,fontsize=9.6)
    fig.savefig(ROOT/'charts/t6.png',dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    chart()
