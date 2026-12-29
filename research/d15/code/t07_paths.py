"""D15 §7. Examine the two Asian pairs passing the provisional screen together."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import D
from market import tape
from t07_freeze import reference


def path_test():
    x = pd.read_csv(D/'t07_months.csv',parse_dates=['date','end20'])
    names = x[x.year_end & x.live & x.qualifies.eq('yes')].code.tolist()
    # The two Asian passes are a retrospective subset, not an independent hypothesis.
    assert names == ['PHP','IDR','MXN','TRY']
    x = x[x.code.isin(['PHP','IDR']) & x.qualifies.ne('unknown') & x.next20.notna()].copy()
    tests, tracks, output = [], [], []
    for code,group in x.groupby('code'):
        ref = reference(code)
        alt = tape(code+'=X').copy()
        alt.index -= pd.offsets.BDay()
        for r in group.itertuples():
            prices = ref.loc[r.date:r.end20]
            assert len(prices)==21 and prices.notna().all()
            path = 100*(prices/prices.iloc[0]-1)
            for clock,source in [('BIS / ECB',prices), ('Yahoo previous weekday',alt.reindex(prices.index))]:
                if source.isna().any():
                    continue
                a,b = [100*(source.iloc[i]/source.iloc[0]-1) for i in (5,20)]
                for hurdle in (0,.1):
                    tests.append(dict(code=code,anchor=r.date,dec=r.year_end,state=r.qualifies=='yes',
                                      clock=clock,threshold_pct=hurdle,r5=a,r20=b,path=a< -hurdle and b>hurdle))
            if r.qualifies=='yes':
                tracks.append(dict(code=code,anchor=r.date,dec=r.year_end,
                                   **{'s'+str(i):v for i,v in enumerate(path.values)}))
    t = pd.DataFrame(tests)
    t[t.state & t.dec].to_csv(D/'t07_clock_cases.csv',index=False,float_format='%.6f')
    p = pd.DataFrame(tracks)
    p.to_csv(D/'t07_paths.csv',index=False,float_format='%.6f')
    for (clock,hurdle),g in t.groupby(['clock','threshold_pct']):
        for name,z in [('Both',g),('PHP',g[g.code.eq('PHP')]),('IDR',g[g.code.eq('IDR')])]:
            row = dict(clock=clock,threshold_pct=hurdle,code=name)
            for scope,subset in [('jan',z[z.dec & z.state]),('matched',z[~z.dec & z.state]),
                                 ('all_jan',z[z.dec]),('all_other',z[~z.dec])]:
                row[scope+'_n'] = len(subset)
                row[scope+'_hits'] = int(subset.path.sum())
            output.append(row)
    a = pd.DataFrame(output)
    a.to_csv(D/'t07_path_test.csv',index=False)
    print(a.to_string(index=False))
    return p


def plot(p):
    fig, axes = plt.subplots(1,3,figsize=(11.3,4.1),sharey=True)
    samples = p[p.dec].sort_values('anchor')
    cols = ['s'+str(i) for i in range(21)]
    actual, base, ink = '#175d74', '#c7822b', '#273c52'
    for i,(axis,(_,case)) in enumerate(zip(axes,samples.iterrows())):
        controls = p[~p.dec & p.code.eq(case.code)]
        med = controls[cols].median()
        path = case[cols].astype(float).to_numpy()
        axis.axhline(0,color='#bbc5cd',lw=1.2)
        axis.axvspan(0,5,color='#eff3f6')
        axis.plot(range(21),med.values,ls='--',lw=1.8,color=base)
        axis.plot(range(21),path,lw=2.5,color=actual)
        for j in (5,20):
            axis.scatter(j,path[j],s=37,color=actual,zorder=5)
            axis.annotate(f'{path[j]:+.2f}%',(j,path[j]),xytext=(2,-17) if j==5 else (2,9),
                          textcoords='offset points',ha='center' if j==5 else 'right',
                          color=actual,fontsize=10,fontweight='bold')
        axis.set_xlim(-.4,21)
        axis.set_xticks([0,5,10,15,20])
        axis.set_title(f'USD{case.code} • {case.anchor:%d %b %Y}',loc='left',fontsize=11,
                       fontweight='bold',color=ink,pad=10)
        axis.text(.02,.03,f'Other qualifying month-ends  n={len(controls)}',
                  transform=axis.transAxes,fontsize=9,color='#945818')
        axis.tick_params(length=0,labelsize=9,colors=ink)
        axis.spines[:].set_visible(False)
    lo = samples[cols].min().min()
    hi = samples[cols].max().max()
    axes[0].set_ylim(min(-1.7,lo-.48),max(1.5,hi+.32))
    axes[0].set_ylabel('Change in USD pair (%)',fontsize=10,color=ink)
    fig.text(.066,.94,'PHP and IDR gained first. Neither kept the gain at the January reference fix on day 20.',
             fontsize=13,weight='bold',color=ink)
    fig.text(.066,.872,'From the last December fix (0) through the first 20 January reference sessions   •   Negative = local currency stronger',fontsize=10,color=ink)
    fig.text(.066,.096,'━  Each qualifying December, n=1 per panel',color=actual,weight='bold',fontsize=9.4)
    fig.text(.46,.096,'╌  Same pair, same screen at other month-ends, median path',color='#945818',fontsize=9.4)
    fig.text(.066,.032,'1995–28 Dec 2026   •   BIS / ECB   •   THIN, three paths   •   The IDR reversal was just 0.04% above the start and changes sign on a different clock.',color=ink,fontsize=9.2)
    fig.subplots_adjust(left=.075,right=.985,top=.72,bottom=.22,wspace=.08)
    fig.savefig(D/'charts/t07_paths.png',dpi=160)
    plt.close(fig)


if __name__=='__main__':
    paths = path_test()
    plot(paths)
