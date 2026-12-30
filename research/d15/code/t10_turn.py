"""Fixed year-end comparison and all Spanish close-to-second-close observations."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from t01_scan import read
from t10_marks import D,FXNAME
from t10_scan import stats,STATS
from math import comb


def annual(p):
    x=read(FXNAME).state_c
    rows=[]
    for year in range(2007,2026):
        start=pd.Timestamp(year,12,30)
        i=x.index.searchsorted(start,side='right')-1
        dates=x.index[i:i+3]
        final=dates[dates.year==year][-1]
        assert dates[-1].year==year+1
        a=x.loc[dates]
        def leg(q):
            return 1e4*np.log(q.iloc[-1]/q.iloc[0]) if q.notna().all() else np.nan
        rows.append(dict(date=dates[0],C1_date=dates[1],final=final,C2_date=dates[-1],
                         first_bp=leg(a.loc[:final]),second_bp=leg(a.loc[final:]),
                         C0_C2=leg(a),dec_sessions=int((dates.year==year).sum()-1)))
    out=pd.DataFrame(rows).set_index('date').join(p[['period','solo','first','gap','holiday','m60','C0','C2']])
    event=out.dropna(subset=['period','C0_C2'])
    assert np.allclose(event.C2-event.C0,event.C0_C2,atol=1e-4)
    assert len(p[p.solo&p.holiday])==out.solo.eq(True).sum()
    out.to_csv(D/'t10_turn.csv',float_format='%.5f')
    return out


def table(a,p):
    p['C0_C2']=p.C2-p.C0
    rows=[]
    for label,g in [('all releases',p),('solo',p[p.solo]),('solo regular',p[p.solo&~p.holiday]),
                    ('solo holiday',p[p.solo&p.holiday]),('first',p[p['first']]),
                    ('first holiday',p[p['first']&p.holiday]),
                    ('first and both calendars',p[p['first']&p.both_covered]),
                    ('first holiday and both calendars',p[p['first']&p.both_covered&p.holiday])]:
        for group,h in [('all',g),('ordinary',g[g.ordinary]),('hot',g[g.gap.ge(.2)]),
                        ('cold',g[g.gap.le(-.2)]),('above',g[g.gap.gt(0)]),('below',g[g.gap.lt(0)])]:
            for leg in ['m60','C0','C0_C1','C1_C2','C0_C2']:
                rows.append([label,group,leg,*stats(h[leg]),*stats(g[leg]),*stats(p[leg])])
    for key,g in [('December 2007–25',a),('December 2011–25',a[a.index.year>=2011]),
                  ('other December',a[~a.solo.eq(True)]),('solo holiday',a[a.solo.eq(True)]),
                  ('first holiday',a[a['first'].eq(True)])]:
        for leg in ['first_bp','second_bp','C0_C2']:
            z=g[g.C0_C2.notna()]
            v=a[a.C0_C2.notna()]
            if leg=='first_bp':
                z=z[z.dec_sessions.gt(0)]
                v=v[v.dec_sessions.gt(0)]
            rows.append([key,'calendar',leg,*stats(z[leg]),*stats(v[leg]),*stats(v[leg])])
    result=pd.DataFrame(rows,columns=['sample','group','leg']+[a+b for a in ('','pool_','all_') for b in STATS])
    result.to_csv(D/'t10_calendar_base.csv',index=False,float_format='%.5f')
    print(result[((result.group=='all') & result.leg.eq('C0_C2'))|result.group.eq('calendar')].iloc[:,:8].to_string(index=False))


def plot(a):
    g=a[a.solo.eq(True)].copy()
    fig,(left,right)=plt.subplots(1,2,figsize=(10.6,5.8),sharey=True,gridspec_kw={'wspace':.12})
    fig.subplots_adjust(top=.77,bottom=.22,left=.15,right=.96)
    ink='#192f49'
    teal='#16756d'
    rust='#b9562d'
    for ax,key,txt in [(left,'first_bp','C0 to final December close'),(right,'second_bp','Final December close to C2')]:
        ax.axvline(0,color='#a0afbd',lw=.9)
        for j,r in enumerate(g.itertuples()):
            m=getattr(r,key)
            if key=='first_bp' and not r.dec_sessions:
                ax.text(3,j,'C0 was final',fontsize=8,color='#687c8b',va='center')
            elif pd.isna(m):
                ax.text(3,j,'Gap on 2 Jan',fontsize=8,color='#687c8b',va='center')
            else:
                ax.barh(j,m,height=.49,color=teal if m>0 else rust)
                ax.text(m+(3 if m>0 else -3),j,f'{m:+.1f}',ha='left' if m>0 else 'right',
                        va='center',fontsize=8.5,color=ink)
        ax.set_xlim(-170,112)
        ax.set_xticks([-150,-100,-50,0,50,100])
        ax.set_title(txt,loc='left',fontsize=11,color=ink,pad=12,weight='bold')
        ax.tick_params(length=0,pad=6,labelsize=9,colors=ink)
        for sp in ax.spines.values():sp.set_visible(False)
    left.set_yticks(np.arange(len(g)),g.index.strftime('%d %b %Y'))
    left.invert_yaxis()
    fig.text(.047,.93,'The euro weakness came after the release day',fontsize=18,weight='bold',color=ink)
    fig.text(.047,.875,'EURUSD log bp    /    Spanish CPI dates without French or German CPI, 24 Dec–2 Jan    /    17:00 New York close labels',fontsize=10,color=ink)
    fig.text(.047,.11,'C0 to second following close (C2)     ·     EURUSD lower in 9/10 holiday cases, 31/61 solo prints and 104/186 all prints.',fontsize=10,color=ink,weight='bold')
    fig.text(.047,.06,'Calendar control     ·     Lower in 14/18 years from 30 Dec or prior weekday to C2, 2007–25.  OANDA and Forex Factory.',fontsize=9,color='#47657a')
    fig.savefig(D/'charts/t10_spain.png',dpi=155)


if __name__=='__main__':
    q=pd.read_csv(D/'t10_paths.csv',index_col='date',parse_dates=True)
    p=q[q.asset.eq(FXNAME)].copy()
    a=annual(p)
    table(a,p)
    plot(a)
