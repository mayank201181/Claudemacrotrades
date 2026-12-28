"""Dated response scan, run only after the text ledger and gap check."""
from common import ROOT, CUT
from t10_freeze import joined,T,ASSETS
from t10_rates import yields
from markets import price
from states import panel, conditions, nearest
from condition import TFF,prelegs
from event_stats import summarize
from paths import paths
import numpy as np,pandas as pd,hashlib
from scipy.stats import binom
import json
def write(df,name):
    df.to_csv(T/('10_'+name+'.csv'),index=False,float_format='%.9g',date_format='%Y-%m-%d')
def screen():
    assert hashlib.sha256((T/'10_screen.csv').read_bytes()).hexdigest()=='f9fa2d171b7dfc89c0c0b70bfde80af5d1648483d36a7a7a33e716ab556f7303'
    f=pd.read_csv(T/'10_screen.csv',parse_dates=['date']).query('paired').copy()
    all_decisions=joined()
    all_decisions.date=pd.to_datetime(all_decisions.date)
    actions=all_decisions.loc[all_decisions.delivered_bp!=0]
    out=[]
    for bank,g in f.groupby('bank'):
        z=actions[actions.bank==bank].set_index('date').delivered_bp
        g=g.copy()
        g['last_hike']=z.index[z.index.searchsorted(g.date)-1]
        g['next_date']=pd.Series(z.index,index=z.index).reindex(g.date+pd.Timedelta(days=1),method='bfill').values
        g['next_bp']=g.next_date.map(z)
        g['next_hike']=(g.next_bp>0).astype(float).where(g.next_bp.notna())
        g['months']=(g.next_date-g.date).dt.days/(365.25/12)
        g['legs_days']=[json.dumps({str(y):(min(b,pd.Timestamp(y,12,31))-max(a,pd.Timestamp(y-1,12,31))).days for y in range(a.year,b.year+1)}) if pd.notna(b) else '' for a,b in zip(g.date,g.next_date)]
        out.append(g)
    f=pd.concat(out)
    f['type']=np.where(f.delivered_bp==0,'hold','hike day')
    write(f,'decisions')
    return f
def data(f):
    yy=yields()
    rows=[];near=[];targets=[];turn=[];coverage=[];korea={}
    for bank,g in f.groupby('bank'):
        for leg,a in zip(['FX','index','yield'],[*ASSETS[bank],bank]):
            rate=leg=='yield'
            if rate and bank not in yy: continue
            x=yy[bank] if rate else price(a)
            if not rate and a in ('KRW=X','AUD=X','GBP=X','INR=X','CADREF'): x=1/x
            x=x.astype(float)
            unit='bp' if rate else 'pct'
            coverage.append({'bank':bank,'market':leg,'asset':a,'first':x.first_valid_index(),'last':x.last_valid_index(),'nulls':x.isna().sum(),
                             **{str(t.date()):x[t] if t in x.index else 'absent' for t in pd.date_range('2026-12-22','2026-12-25')}})
            p=paths(x,unit=unit)
            st=panel(x,TFF.get('2y' if a=='Fed' else a),early=bank not in ['Fed','BoC'])
            if rate:
                for key,n in [('week',5),('month',21)]:
                    st[key]=(100*x.diff(n)).where(x.rolling(n+1).count()==n+1)
                vol=x.diff().rolling(20).std()
                st['rv']=vol/vol.shift().rolling(252).median().replace(0,np.nan)
                st['y2w']=st.week
                st['y2m']=st.month
                st['yield_date']=st.index
            if not rate:
                st['y2w']=np.nan
                st['y2m']=np.nan
                st['yield_date']=pd.NaT
                if bank in yy:
                    loc=yy[bank]
                    for key,n in [('y2w',5),('y2m',21)]:
                        b=(100*loc.diff(n)).where(loc.rolling(n+1).count()==n+1)
                        st[key]=b.reindex(st.index,method='ffill',tolerance=pd.Timedelta(days=5))
                    st['yield_date']=loc.index.to_series().reindex(st.index,method='ffill',tolerance=pd.Timedelta(days=5))
            if bank=='BoK': korea[leg]=st.loc[x.last_valid_index()]
            p=p.join(st.shift())
            # ECB AAA estimate is a midday curve. First post-ECB observation is next day's.
            effective=g.date+pd.Timedelta(days=int(rate and bank=='ECB'))
            key=pd.Series(p.index,index=p.index).reindex(effective,method='bfill',tolerance=pd.Timedelta(days=5)).values
            h=g[['bank','date','type','group','uncertain','next_hike','months']].copy()
            h['anchor']=key;h['asset']=a;h['leg']=leg
            h=h.join(p,on='anchor').set_index('date')
            for v,s in h.iterrows():
                if pd.isna(s.pre): continue
                for name,n in [('week',5),('month',21),('y2w',5),('y2m',21)]:
                    y=name.startswith('y')
                    when=s.yield_date if y else s.pre
                    if pd.isna(when):continue
                    turn.extend(prelegs(dict(bank=bank,date=v,leg=leg),s,yy[bank] if y else x,name,when,n,'bp' if y else unit))
            rows.append(h)
            if rate:
                target=st.loc[x.last_valid_index()]
                targets.append(dict(bank=bank,as_of=target.name,**target.to_dict()))
                for typ,hist in h.groupby('type'):
                    q=nearest(hist[hist.d2.notna()],target)
                    if len(q):near.append(q.reset_index().assign(rank=np.arange(1,len(q)+1),as_of=target.name))
    write(pd.DataFrame(coverage),'marks')
    write(pd.DataFrame(turn),'local_turns')
    write(pd.concat(near),'rate_nearest')
    write(pd.DataFrame(targets),'rate_targets')
    out=pd.concat(rows).sort_index()
    ks=[]
    for leg,tgt in korea.items():
        g=out[(out.leg==leg)&(out.type=='hold')&out.d2.notna()]
        for comparison,pool in [('all BoK holds',g[g.bank=='BoK']),('all dropped language holds',g[g.group=='hold']),('all comparable holds',g)]:
            m=nearest(pool,tgt)
            if len(m): ks.append(m.reset_index().assign(as_of=tgt.name,comparison=comparison,rank=np.arange(1,len(m)+1)))
    write(pd.concat(ks),'korea_nearest')
    write(pd.DataFrame([dict(leg=k,as_of=t.name,**t.to_dict()) for k,t in korea.items()]),'korea_setup')
    write(out.reset_index(),'responses')
    return out
def report(x):
    allrows=[]
    for (typ,leg),g in x.groupby(['type','leg']):
        test=g.group.ne('ordinary')
        for label,mask in [('all',pd.Series(True,index=g.index)),('strict',~g.uncertain),*conditions(g)]:
            for key in ['d0','d1','d2']:
                y=g[test & mask]; base=g if label=='strict' else g[mask]
                rec=summarize(y,base,key,'prior close to first responsive mark +'+key[-1]+' local sessions',label,leg)
                ordinary=base[base.group=='ordinary'][key].dropna()
                rec.update(type=typ,ordinary_n=len(ordinary),ordinary_above=(ordinary>0).sum(),ordinary_median=ordinary.median() if len(ordinary) else np.nan)
                yval=y[key].dropna();bval=base[key].dropna()
                rec.update(below=(yval<0).sum(),base_below=(bval<0).sum(),ordinary_below=(ordinary<0).sum())
                if len(bval) and len(yval):
                    p=(bval<0).mean();k=(yval<0).sum()
                    rec['iid_tail_below']=binom.sf(k-1,len(yval),p) if k>=len(yval)*p else binom.cdf(k,len(yval),p)
                allrows.append(rec)
    stats=pd.DataFrame(allrows)
    write(stats,'matched')
    print(stats.query("split=='all'")[['type','asset','metric','n','above','median','base_n','base_above','base_median']].to_string(index=False))
def direction(f):
    out=[]
    for typ,g in f.groupby('type'):
        base=g.dropna(subset=['next_hike'])
        for group,mask in [('all',g.group.ne('ordinary')),('strict',g.group.ne('ordinary')&~g.uncertain),('ordinary',g.group.eq('ordinary'))]:
            y=g[mask].dropna(subset=['next_hike'])
            k=int(y.next_hike.sum());p=base.next_hike.mean()
            out.append(dict(type=typ,group=group,known=len(y),hikes=k,censored=mask.sum()-len(y),months=y.months.median(),base_known=len(base),
                            base_hikes=base.next_hike.sum(),base_months=base.months.median(),iid_tail=binom.cdf(k,len(y),p) if k<=len(y)*p else binom.sf(k-1,len(y),p)))
    write(pd.DataFrame(out),'next')
    print(pd.DataFrame(out).to_string(index=False))
if __name__=='__main__':
    f=screen();direction(f);x=data(f);report(x)
