"""Monthly cross-sectional formation only. Preserve explicit null slots on each local grid."""
from common import ROOT
from markets import price
import pandas as pd,numpy as np,hashlib
T=ROOT/'tables'
CC='KRW TWD THB SGD MYR IDR PHP INR'.split()
AS={c:('TWDREF' if c=='TWD' else c+'=X') for c in CC}
def write(f,name):
    f.to_csv(T/('06_'+name+'.csv'),index=False,float_format='%.10g',date_format='%Y-%m-%d')
def digest():
    return hashlib.sha256((T/'06_roster.csv').read_bytes()).hexdigest()
def freeze():
    paper=pd.period_range('2005-01','2026-12',freq='M')
    audit=[];ledger=[];now=[]
    for c,a in AS.items():
        x=price(a).loc[:'2026-12-24']
        t=x.loc['2004-12':].index.to_series()
        stamps=t.groupby(t.dt.to_period('M')).max()
        assert set(paper)-set(stamps.index)==set()
        for m in paper:
            start=stamps.at[m-1];end=stamps.at[m]
            z=x.loc[start:end]
            assert start<end and len(z)>14
            holes=z[z.isna()].index
            ok=len(holes)==0
            audit.append(dict(month=str(m),ccy=c,start=start,date=end,marks=len(z),missing=len(holes),blanks=' '.join(holes.strftime('%Y-%m-%d'))))
            ledger.append(dict(month=str(m),ccy=c,asset=a,start=start,date=end,start_px=z.iloc[0],end_px=z.iloc[-1],
                         local_pct=100*(z.iloc[0]/z.iloc[-1]-1) if ok else np.nan))
        y=x.loc['2005':]
        def usd(n):return 100*(y.iloc[-1]/y.iloc[-n-1]-1) if y.tail(n+1).notna().all() else np.nan
        now.append(dict(ccy=c,asset=a,first=x.first_valid_index(),last=y.index[-1],latest=y.iloc[-1],observed_max=x.max(),peak=x.idxmax(),
                        max_2005=y.max(),peak_2005=y.idxmax(),mtd_start=stamps.at[paper[-2]],mtd_usd_pct=100*(y.iloc[-1]/y.loc[stamps.at[paper[-2]]]-1) if ok else np.nan,
                        w21_start=y.index[-22],w21_usd_pct=usd(21),**{str(d.date()):y[d] if d in y.index else 'absent' for d in pd.date_range('2026-12-22','2026-12-25')}))
    audit=pd.DataFrame(audit)
    write(audit,'audit')
    assert len(audit)==8*len(paper) and not audit.duplicated(['month','ccy']).any()
    print('missing monthly paths',audit.loc[audit.missing>0,['month','ccy','blanks']].to_dict('records'))
    f=pd.DataFrame(ledger)
    valid=f.groupby('month').local_pct.count().eq(8)
    f['valid']=f.month.map(valid)
    f['rank']=f.groupby('month').local_pct.rank(ascending=False,method='first').where(f.valid)
    f['group']=np.select([f['rank'].le(3),f['rank'].ge(6),f.valid],['strong','weak','middle'],'unknown')
    b=f.pivot_table(index='month',columns='group',values='local_pct',aggfunc='mean')
    b['gap']=b.strong-b.weak
    b['asof']=f.groupby('month').date.max()
    b['valid']=valid
    b['provisional']=b.index=='2026-12'
    cut=b.loc[~b.provisional,'gap'].quantile(.90)
    b['cut']=cut
    b['selected']=b.gap.ge(cut)&~b.provisional
    b['percentile']=b.gap.map(lambda x:100*(b.gap.dropna().iloc[:-1]<=x).mean() if pd.notna(x) else np.nan)
    f['selected']=f.month.map(b.selected)
    write(b.drop(columns='unknown',errors='ignore').reset_index(),'roster')
    write(f,'formation')
    write(pd.DataFrame(now),'current')
    write(f[f.selected&f.group.isin(['strong','weak'])][['date','group','asset','month','ccy']],'events')
    print(b.tail(3).to_string()); print('eligible',valid.sum()-1,'selected',b[b.selected].index.tolist(),digest())
if __name__=='__main__': freeze()
