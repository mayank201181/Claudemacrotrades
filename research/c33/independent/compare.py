"""Compare the independent raw calculations with the price-free observations.

The independent scripts never use moves.csv. Only this reconciliation step reads it.
"""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def check(work):
    out=work/'recheck'
    out.mkdir(exist_ok=True)
    for script,name,extra in [('verify_fx_h1','independent',[]),('verify_first_close','first_close',[]),
                              ('verify_first_close','reconciled',['--reconcile'])]:
        subprocess.run([sys.executable,str(HERE/(script+'.py')),'--events',str(BASE/'events.csv'),
                        '--work',str(work),'--out',str(out/(name+'.csv')),*extra],check=True)
    moves=pd.read_csv(BASE/'moves.csv')
    def compare(name):
        other=pd.read_csv(out/(name+'.csv')).rename(columns={'symbol':'market'})
        joint=moves.merge(other,on=['kind','market','date','time_utc'],how='inner',validate='one_to_one')
        assert len(joint)==len(other)
        return joint
    fx=compare('independent')
    assert (fx.status.eq('paired') == fx.h1_matched_z.notna()).all()
    assert (fx.status.eq('endpoint_missing') == fx.h1_z.isna()).all()
    np.testing.assert_allclose(fx.aligned_z,fx.h1_z*fx.expected,atol=1e-9,equal_nan=True)
    np.testing.assert_allclose(fx.control_hit,fx.h1_base_hit,atol=1e-9,equal_nan=True)
    reg=compare('first_close')
    fit=compare('reconciled')
    np.testing.assert_allclose(fit.raw_z,fit.close_z,atol=1e-9,equal_nan=True)
    changed=reg[~np.isclose(reg.raw_z,reg.close_z,equal_nan=True)]
    assert set(changed.id)=={'09-2009-12-31','09-2026-07-24'}
    result=[]
    def add(m,k,window,period,n,metric,study,first,recheck):
        result.append(dict(market=m,kind=k,window=window,period=period,n=n,metric=metric,
                           study=study,blind=first,difference=first-study,
                           after_clock_and_range_check=recheck,residual=recheck-study))
    for (m,k),a in fx[fx.status.eq('paired')].groupby(['market','kind']):
        for period,g in [('all',a),('early',a[a.date<'2019']),('late',a[a.date>='2019'])]:
            f=g.hit.mean()
            add(m,k,'paired h1',period,len(g),'expected hit rate',(g.expected*g.h1_z>0).mean(),f,f)
            f=g.control_hit.mean()
            add(m,k,'paired h1',period,len(g),'matched hit rate',g.h1_base_hit.mean(),f,f)
            f=g.aligned_z.median()
            add(m,k,'paired h1',period,len(g),'aligned median z',(g.expected*g.h1_z).median(),f,f)
    for (m,k),a in reg[reg.status.eq('ok')].groupby(['market','kind']):
        for period,g in [('all',a),('early',a[a.date<'2019']),('late',a[a.date>='2019'])]:
            f=fit[(fit.market==m)&(fit.date.isin(g.date))]
            assert len(f)==len(g)
            add(m,k,'observed close',period,len(g),'lower rate',(g.close_z<0).mean(),g.lower.mean(),f.lower.mean())
            add(m,k,'observed close',period,len(g),'quoted median z',g.close_z.median(),g.raw_z.median(),f.raw_z.median())
    df=pd.DataFrame(result).sort_values(['window','kind','market','period','metric'])
    assert df.residual.abs().max()<1e-9
    df.to_csv(HERE/'comparison.csv',index=False,float_format='%.12g')
    print(len(fx), 'FX and',len(reg),'close observations checked')


if __name__=='__main__':
    check(Path(os.environ['C33_WORK']).resolve())
