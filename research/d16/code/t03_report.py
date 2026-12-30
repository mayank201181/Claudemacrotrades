"""Reproduce comparison tables, short-case audit and chart from the frozen ledgers."""
import os
from math import comb
from itertools import product
from pathlib import Path
import numpy as np
import pandas as pd

from t03_events import D, OUT, SIGNS
from t03_inputs import CACHE
from t03_markets import WINDOWS, UNITS, START, CLOSE, frozen
from t03_state import AXES

os.environ.setdefault('MPLCONFIGDIR', str(CACHE/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

PACKETS = {'opposed':['+-','-+'],'same':['++','--'],'paired':SIGNS,
           **{s:[s] for s in SIGNS}}


def stats(x):
    q = x[np.isfinite(x)]
    if not len(q):
        return (0,0,0,0,np.nan,np.nan,np.nan)
    up, down = np.count_nonzero(q>0),np.count_nonzero(q<0)
    return (len(q),up,down,len(q)-up-down,100*up/len(q),np.median(q),np.median(np.abs(q)))


def summarize(p):
    fields = ['n','up','down','flat','up_pct','median','median_abs']
    stats_names = fields + ['all_'+x for x in fields]
    base_fields = ['asset','unit','window','start','local_close','packet','split','bucket']
    rows = []
    for asset,g in p.groupby('asset'):
        flags = {label:g.packet.isin(sides).values for label,sides in PACKETS.items()}
        flags['all incl. no core'] = np.ones(len(g),dtype=bool)
        countries = {'countries':g.country,'same as headline':g.prior_triple,
                     'annual only':g.country.mask(g.fr_monthly,'unknown')}
        states = {k:np.select([g[k].isna(),g[k].gt(t)],['unknown','>'+str(t)],default='<='+str(t))
                  for k,t in AXES.items() if k not in ['pos','pctile'] or asset=='EURUSD'}
        for w in WINDOWS:
            a = g[w].to_numpy()
            base = stats(a[flags['paired']])
            desc = [asset,UNITS[asset],w,'day close' if w=='close_to_next' else
                    START.get(asset,'pre-release'),CLOSE[asset]]
            for tag,sel in flags.items():
                rows.append([*desc,tag,'overall','all',*stats(a[sel]),*base])
                if tag not in ['++','--','+-','-+','paired','opposed','same'] or not base[0]:
                    continue
                for name,labels in countries.items():
                    for label in pd.unique(labels):
                        use = sel & (np.array(labels)==label)
                        if use.any():
                            rows.append([*desc,tag,name,label,*stats(a[use]),*base])
                if tag not in ['opposed','paired','+-','-+','same']:
                    continue
                for k,v in states.items():
                    # Every binary split and its missing bucket share a complete
                    # reconciliation denominator, including zero-observation splits.
                    for label in ['>'+str(AXES[k]),'<='+str(AXES[k]),'unknown']:
                        rows.append([*desc,tag,k,label,*stats(a[sel & (v==label)]),*base])
    q = pd.DataFrame(rows,columns=base_fields+stats_names)
    assert (q.n==q.up+q.down+q.flat).all()
    assert (q.n<=q.all_n).where(q.packet!='all incl. no core',True).all()
    key = ['asset','packet','window']
    expected = q.loc[q.split=='overall'].set_index(key).n
    total = q.loc[q.split!='overall'].groupby(key+['split']).n.sum().reset_index().set_index(key)
    assert total.n.eq(expected.reindex(total.index)).all()
    q1 = q.loc[~q.split.isin(AXES)]
    q2 = q.loc[q.split.isin(AXES)]
    q1.to_csv(OUT/'t03_reactions.csv',index=False,float_format='%.6g')
    # Drop repeated units and clock columns here; join on asset + window in reactions.
    q2.drop(columns=['unit','start','local_close']).to_csv(OUT/'t03_splits.csv',index=False,float_format='%.6g')
    return q


def exact(p):
    base = p.loc[p.packet.isin(SIGNS)]
    rows = []
    for w in ('m60','close','next'):
        x = base.pivot(index=['date','packet'],columns='asset',values=w)
        x = x[['FGBL','FGBS','ER','EURUSD']].dropna()
        basket = x[['FGBL','FGBS','ER']].gt(0).all(axis=1)
        for criterion,y in [('all three futures up',basket),('all three up and EUR down',basket & x.EURUSD.lt(0))]:
            for tag in ['+-','-+','opposed','++','--']:
                sel = x.index.get_level_values('packet').isin(PACKETS[tag])
                r, n, u, b = int(y[sel].sum()),int(sel.sum()),int(y.sum()),len(y)
                chance = sum(comb(u,i)*comb(b-u,n-i) for i in range(r,n+1))/comb(b,n)
                rows.append(dict(window=w,criterion=criterion,packet=tag,hits=r,n=n,base_hits=u,base_n=b,
                                 chance_ge=chance,dates=' '.join(x.index.get_level_values('date')[sel])))
    z = base[base.asset=='EURUSD']
    sel = z.packet.isin(['-+','+-'])
    y = z.pos.lt(0)
    assert z.pos.notna().all() and y[sel].all()
    rows.append(dict(window='D-1',criterion='CME EUR LF net short',packet='opposed',
                     hits=int(y[sel].sum()),n=int(sel.sum()),base_hits=int(y.sum()),base_n=len(y),
                     chance_ge=comb(int(y.sum()),int(sel.sum()))/comb(len(y),int(sel.sum())),
                     dates=' '.join(z.date[sel])))
    out = pd.DataFrame(rows)
    out.to_csv(OUT/'t03_joint.csv',index=False,float_format='%.7g')
    return out


def draw(p,stats_table):
    # Separate axes keep the local closes legible beside the first hour.
    fx = p.loc[p.asset.eq('EURUSD') & p.packet.isin(SIGNS)].copy()
    cases = fx.loc[fx.packet.isin(['+-','-+'])].sort_values(['packet','date']).reset_index(drop=True)
    assert len(cases)==7
    blue,red,ink,slate,rule = '#006D77','#BC4A2E','#132F46','#4D6474','#D4E0E4'
    fig = plt.figure(figsize=(11.6,5.95),facecolor='white')
    fig.text(.042,.935,'EURO AREA    /    FLASH INFLATION                                  AUG 2013 – DEC 2026',fontsize=9,
             weight='bold',color=blue)
    fig.text(.04,.851,'Seven split prints. The bigger moves came later.',fontsize=21,weight='bold',color=ink)
    fig.text(.042,.798,'EUR/USD change in pips from the last completed bar before the flash. All seven also had US news before the close.',
             fontsize=10.3,color=slate)
    labelax = fig.add_axes([.04,.225,.208,.47])
    labelax.axis('off')
    labelax.set_xlim(0,1)
    labelax.set_ylim(6.5,-.5)
    labelax.text(.01,-1.0,'Release date',fontsize=10,weight='bold',color=ink)
    labelax.text(.63,-1.0,'H / C',fontsize=10,weight='bold',color=ink)
    marks = ['m30','m60','close']
    for j,(w,title,limit) in enumerate(zip(marks,['First 30 min','First 60 min','17:00 New York'],[10,10,160])):
        ax = fig.add_axes([.255+j*.247,.225,.212,.47])
        ax.set_xlim(-limit,limit)
        ax.set_ylim(6.5,-.5)
        ax.set_xticks([-limit,-limit/2,0,limit/2,limit])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x:+.0f}' if x else '0'))
        ax.set_yticks([])
        ax.tick_params(length=0,labelsize=8.5,colors=slate,pad=7)
        ax.set_title(title,color=ink,fontsize=11,weight='bold',pad=13)
        for edge in ax.spines.values():
            edge.set_visible(False)
        ax.grid(axis='x',color=rule,lw=.65)
        ax.axvline(0,color=slate,lw=.9)
        ax.axhline(2.5,color=rule,lw=1.3)
        for i,row in cases.iterrows():
            if j==0:
                labelax.text(.01,i,pd.Timestamp(row.date).strftime('%d %b %Y'),va='center',fontsize=10,color=ink)
                labelax.text(.63,i,'+ / −' if row.packet=='+-' else '− / +',va='center',fontsize=10,weight='bold',color=ink)
            v = row[w]
            col = blue if v>0 else red
            ax.barh(i,v,height=.24,color=col,zorder=3)
            anchor = v + (1 if v>0 else -1)*limit*.055
            align = 'left' if v>0 else 'right'
            if abs(v)>limit*.7:
                anchor = 0 - np.sign(v)*limit*.06
                align = 'right' if v>0 else 'left'
            ax.text(anchor,i,f'{v:+.1f}',va='center',ha=align,color=col,fontsize=9.5,weight='bold')
        med = fx[w].median()
        ax.text(.5,-.205,f'All {len(fx)} paired prints   {med:+.2f} median',ha='center',transform=ax.transAxes,color=slate,fontsize=8.7)
    fig.text(.042,.084,'H / C = headline / core versus their own polls.   + beat     − miss.    Each row is one date. The close panel uses a wider scale.',
             fontsize=9,color=ink)
    fig.text(.042,.041,'C45 calendars and C58 OANDA marks • Five-minute bars • US events from ForexFactory • Scan through 29 Dec 2026 • THIN',
             fontsize=8.6,color=slate)
    fig.savefig(D/'charts/t03.png',dpi=160)
    plt.close(fig)


def run():
    frozen()
    p = pd.read_csv(OUT/'t03_windows.csv')
    states = pd.read_csv(OUT/'t03_state.csv')
    p = p.merge(states,on=['date','asset'],validate='one_to_one')
    q = summarize(p)
    j = exact(p)
    draw(p,q)
    print(j[j.packet.isin(['+-','opposed'])].to_string(index=False))
    print(q[(q.asset=='EURUSD') & (q.window=='m60') & (q.packet=='opposed')].to_string(index=False))


if __name__=='__main__':
    run()
