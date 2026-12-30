"""T11. Tables, date checks, hypergeometric illustration and figure."""
from math import comb
import os
import numpy as np
import pandas as pd
from t11_roster import D,OUT,CACHE
from t11_windows import stats, save
os.environ.setdefault('MPLCONFIGDIR',str(CACHE/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

s=pd.read_csv(OUT/'t11_summary.csv')
w=pd.read_csv(OUT/'t11_windows.csv',parse_dates=['date'])
y=w.query("market=='yield'")
assert len(y)==478 and y.date.is_unique
assert len(w)==3*len(y) and w.query("jan").D0.notna().all()
assert w.loc[w.turn.notna(),'pre5'].isna().all()
assert np.allclose((y.D0+y.D1+y.D2),y.through_D2)
assert (y.query("jan and tenor==10").d2.isin(y.query("jan and tenor==30").date.dt.strftime('%Y-%m-%d'))).sum()==9


def chance(k,n,K,N):
    return sum(comb(K,i)*comb(N-K,n-i) for i in range(k,n+1))/comb(N,n)


def check(t,days,expected):
    base=y[y.tenor==t]
    a=base[base.hike_2m.eq(1)]
    z=stats(a[days])
    b=stats(base[days])
    assert (z['up'],z['n'],round(z['median'],3),b['up'],b['n'],round(b['median'],3))==expected
    return chance(z['up'],z['n'],b['up'],b['n'])


assert .00743<check(10,'D0',(14,16,1.7,149,264,.4))<.00744
check(10,'through_D2',(9,16,.25,137,264,.1))
check(30,'D0',(4,13,-2.1,92,214,-.35))
check(30,'through_D2',(6,13,-.9,92,214,-.25))


def show(n,z=3):
    if pd.isna(n):
        return '—'
    return f'{n:+.{z}f}'.rstrip('0').rstrip('.') if n else '0'


def table(g,detailed=False):
    h=g.pivot(index=['tenor','scope','split','bucket','events'],columns='window',values=['n','median','up'])
    rows=[]
    for (t,scope,split,bucket,n),r in h.iterrows():
        def cell(k):
            if not r['n',k]:
                return '—'
            sign = '' if k in ['tail_sen','tail_bp','cover'] else f"{int(r['up',k])}/"
            return f"{sign}{int(r['n',k])} · {show(r['median',k])}"
        row=[f'{t}y',scope,split if split!='none' else 'all',bucket if split!='none' else '',n]
        if detailed:
            row.extend(cell(k) for k in ['tail_sen','tail_bp','cover'])
        row.extend(cell(k) for k in ['D0','D1','D2','through_D2','pre5'])
        rows.append(row)
    cols=['Sale','Dates','Split','Group','n']+(['Tail sen','Tail bp','Cover ×'] if detailed else [])+['−1→0','0→+1','+1→+2','−1→+2','−6→−1¹']
    return pd.DataFrame(rows,columns=cols).to_markdown(index=False)


def write_tables():
    out=['# T11 · Japan auction windows',
         'All regular 10y and 30y auction dates from January 2005 through December 2026. Each market uses its own prior, auction-day and next two closes. The columns are session offsets relative to the auction date. The same-tenor **All** row is the base for each split. January and February–December are disjoint. Cells show up / observed n · signed median. Auction results show observed n · median. A flat observation remains in n.',
         '¹ Five full sessions before the sale, D−6 close → D−1 close, **same calendar year only**. [Across the turn](t11_turn_comps.csv) gives the two legs separately with length-matched other-month and all comparable dates. [Event ledger](t11_windows.csv) gives the actual December and January cutoffs for each auction, each market and all daily moves.',
         'High means D−1 at the trailing 756-session maximum in the auction tenor. High5 means at least one such high over D−5 through D−1. Hike means a BoJ hike in the preceding two calendar months. [Full table](t11_summary.csv) includes all, yes, no and unknown buckets, weekly and monthly changes, both trend splits, local 2y, volatility, positioning and D−1 → D+1. Each row contains its matched base. [Five nearest](t11_nearest.csv) · [Sources and method](t11_notes.md).']
    for m,name in [('yield','Own-tenor constant-maturity yields · bp'),('future','10y JGB futures · price points'),('USDJPY','USD/JPY · percent')]:
        g=s[s.market.eq(m)]
        out+=['## '+name,table(g[g.split.eq('none') | (g.scope.ne('Feb-Dec') & g.split.isin(['high','hike_2m']))],m=='yield')]
    out+=['## After BoJ hikes · every case across all months',
          'All 29 auctions. Yield changes in bp from the previous Japanese close. D+1 and D+2 are daily increments. Through +2 is cumulative. Dates overlap across tenors. See full bases above.',
          y[y.hike_2m.eq(1)][['date','tenor','high','tail_sen','tail_bp','cover','D0','D1','D2','through_D2']].assign(date=lambda a:a.date.dt.date).to_markdown(index=False,floatfmt='.2f')]
    (OUT/'t11_tables.md').write_text('\n\n'.join(out)+'\n')


def chart():
    teal,red,ink,grey='#00776e','#b64729','#112f42','#536a7b'
    fig,axs=plt.subplots(1,2,figsize=(12,6.6),sharex=True)
    fig.subplots_adjust(left=.106,right=.972,bottom=.20,top=.756,wspace=.38)
    fig.text(.036,.93,'After a BoJ hike, the 10y sell-off often faded by day two',size=18,weight='bold',color=ink)
    fig.text(.036,.876,'Japanese auction dates   /   January 2005 – December 2026   /   own-tenor yield change in bp from the previous Tokyo close',size=10.8,color=grey)
    for t,ax in zip([10,30],axs):
        b=y[y.tenor.eq(t)]
        g=b[b.hike_2m.eq(1)].sort_values('date',ascending=False).reset_index(drop=True)
        n=len(g)
        ax.axvline(0,color=ink,lw=1,alpha=.65)
        for i,r in g.iterrows():
            if r.date.month==1:
                ax.axhspan(i-.46,i+.46,color='#f4e9bf',zorder=-5)
            ax.plot([r.D0,r.through_D2],[i,i],color='#bacad0',lw=1.7)
        ax.scatter(g.D0,range(n),color=red,s=42,zorder=3,marker='o',edgecolors='white',linewidths=.45)
        ax.scatter(g.through_D2,range(n),color=teal,s=27,zorder=4,marker='D',edgecolors='white',linewidths=.45)
        ax.set_yticks(range(n),g.date.dt.strftime('%d %b %y'),size=8.5)
        ax.set_ylim(-.7,15.7)
        ax.set_xlim(-16.3,16.3)
        ax.set_xticks(np.arange(-15,16,5))
        ax.tick_params(length=0,pad=5,colors=ink,labelsize=8.5)
        ax.grid(axis='x',color='#b7c6ce',alpha=.28)
        ax.spines[:].set_visible(False)
        ax.set_title(f'{t}y    •    {n} auctions within two months of a hike',loc='left',fontsize=11.2,weight='bold',color=ink,pad=11)
        for j,k in enumerate(['D0','through_D2']):
            text = ('D0' if j==0 else 'D+2')+f" higher   {(g[k]>0).sum()}/{n}    vs   {(b[k]>0).sum()}/{len(b)} all"
            ax.text(.005,-.125-j*.064,text,transform=ax.transAxes,color=[red,teal][j],size=10,weight='bold')
    fig.text(.036,.812,'●  Auction close',size=10.5,color=red,weight='bold')
    fig.text(.211,.812,'◆  Second close after auction',size=10.5,color=teal,weight='bold')
    fig.text(.515,.812,'Shaded rows mark the sole January in each sample.',size=10.5,color=grey)
    fig.text(.036,.025,'Sources   Japan MOF auction records and constant maturities, C12 and BIS policy dates. Eight hike episodes. Overlapping windows.',color=grey,size=9)
    fig.savefig(D/'charts'/'t11.png',dpi=160,facecolor='white')
    plt.close(fig)


if __name__=='__main__':
    write_tables()
    chart()
