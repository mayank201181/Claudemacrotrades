"""Decompose the simultaneous payroll packet using same-issue ALFRED changes."""
import numpy as np
import pandas as pd
from events import prior_month
from sources import T,D,save


def revision_tape():
    v=pd.read_csv(D/'alfred.csv')
    v=v[v.series.eq('PAYEMS')&~v['query'].str.startswith('final')].set_index(['period','vintage']).value.to_dict()
    p=pd.read_csv(D/'events.csv')
    p=p[p.release.eq('NFP')&p.actual.notna()].copy()
    d=p.set_index('period').time_utc.str[:10].to_dict()
    out=[]
    for r in p[p.time_utc>='2010'].itertuples():
        def delta(i,issue):
            def read(k):
                return v.get((prior_month(r.period,k)+'-01',issue),np.nan)
            return read(i)-read(i+1)
        prev=d.get(prior_month(r.period))
        rev1=delta(1,d[r.period])-delta(1,prev)
        rev2=delta(2,d[r.period])-delta(2,prev)
        out.append(dict(time_utc=r.time_utc,period=r.period,prior_issue=prev,first=r.actual,
             surprise=r.surprise,ff_revision=r.revision,prior_revision_alfred=rev1,
             second_month_revision=rev2,two_month_revision=rev1+rev2,with_one=r.surprise+r.revision,
             with_both=r.surprise+rev1+rev2))
    return pd.DataFrame(out)


def split_table():
    x=pd.read_csv(T/'joint_dates.csv').merge(revision_tape(),on='time_utc',validate='1:1')
    assert np.allclose(x.NFP,x.surprise)
    return x


def strata(g):
    for name,mask in [('all',g.year>=2010),('2010-18',g.year<=2018),('2019-26',g.year>=2019)]:
        opposed=(g.NFP*g.U3>0)&mask
        for key in ['with_one','with_both']:
            for same in [True,False]:
                unit=('intact' if same else 'offset')+'_'+key
                keep=opposed & ((g[key]*g.NFP>0) if same else (g[key]*g.NFP<=0))
                yield name,unit,keep


def report():
    x=split_table()
    save(revision_tape(),'revision_packet')
    # Hold the original eight events fixed. Check robustness of the amount
    # of offset to an alternative dated poll, without adding a new screen.
    alt=pd.read_csv(T/'crosscheck.csv')
    alt=alt[(alt.source_alt=='WSCN')&(alt.minutes==0)&(alt.delta_actual==0)&(alt.release=='NFP')]
    eight=x[(x.year>=2019)&(x.NFP*x.U3>0)&(x.with_both*x.NFP<=0)].copy()
    eight=eight.merge(alt[['time_utc','consensus','consensus_alt']],on='time_utc',how='left',validate='1:1')
    eight['alt_net']=eight['first']-eight.consensus_alt+eight.two_month_revision
    assert len(eight)==8 and eight.alt_net.notna().all()
    save(eight[['period','time_utc','first','consensus','consensus_alt','NFP','U3','AHE',
         'prior_revision_alfred','second_month_revision','two_month_revision','with_both','alt_net',
         'TU_m30','TU_m60','TY_m60','CMT2_close','CMT10_close','other_60']],'offset_dates')
    rows=[]
    for part,case,cond in strata(x):
        for col in ['TU_m30','TY_m30','TU_m60','TY_m60','CMT2_close','CMT10_close']:
            g=x[cond&x[col].notna()]
            v=g.NFP*g[col]
            rows.append(dict(part=part,case=case,asset_window=col,n=len(g),NFP=(v>0).sum(),U3=(v<0).sum(),
                flat=(v==0).sum(),dates='|'.join(g.time_utc.str[:10]) if len(g)<=15 else ''))
    save(pd.DataFrame(rows),'packet_sensitivity')


if __name__=='__main__':
    report()
