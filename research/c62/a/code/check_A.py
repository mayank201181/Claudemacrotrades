"""Independent consistency checks for the saved Part A tables. No state-cache dependency."""
import pandas as pd
import numpy as np
import hashlib
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[1]
def get(file):return pd.read_csv(root/file)
def close(a,b):
    np.testing.assert_allclose(a,b,atol=3e-7,rtol=1e-7,equal_nan=True)
def main():
    checks=[]
    def ok(k,n):
        print(k,n,flush=True)
        checks.append([k,int(n),'passed'])
    for manifest in ['code_pre.sha256','freeze.sha256']:
        lines=(root/manifest).read_text().splitlines()
        for r in lines:
            hexd,name=r.split('  ')
            assert hexd==hashlib.sha256((root/name).read_bytes()).hexdigest(),name
        ok(manifest,len(lines))
    b=get('panel/bars.csv.gz')
    cov=get('panel/coverage.csv').set_index('market')
    today=get('states_today.csv').set_index('market')
    assert not b.duplicated(['market','date']).any()
    assert b.market.nunique()==len(cov)==len(today)==53
    assert sum(f.stat().st_size for f in (root/'panel').iterdir())<7000000
    assert (b.low<=b[['open','close']].min(axis=1)).all() and (b.high>=b[['open','close']].max(axis=1)).all()
    assert b.loc[b.basis=='close','high'].eq(b.loc[b.basis=='close','low']).all()
    assert b.groupby('market').size().eq(cov.sessions).all()
    assert b.groupby('market').date.max().eq(cov['last']).all()
    assert today.date.eq(cov['last']).all()
    ok('panel bounds, dates, unique keys and snapshot reconciliation',len(b))
    fx=get('fx_checks.csv').set_index('market')
    for m,g in b[b.market.isin(fx.index)].groupby('market'):
        assert sum(g.clock.str.contains('unknown'))==fx.at[m,'vendor_close_n']
        assert sum(g.clock.str.endswith('cross'))==fx.at[m,'cross_close_n']
        assert sum(g.basis=='high_low')==fx.at[m,'full_NY_n']
    ok('FX clock and high-low counts',len(fx))
    q=get('lookahead.csv')
    assert len(q)==q.cut.nunique()==25 and q.prefix_changes.sum()==q.weekly_field_differences.sum()==0
    ok('prefix replay fields',q.sessions.dot(q.fields_per_session))
    e=get('events_A.csv.gz')
    match=get('matches.csv.gz')
    assert not match.duplicated(['market','date']).any()
    n=0
    for m,d in b.groupby('market'):
        d=d.set_index('date')
        ix=pd.to_datetime(d.index)
        seg=(ix.to_series().diff().dt.days>30).cumsum().to_numpy()
        scale=100 if m.endswith('Y') and cov.at[m,'class']=='yields' else 1
        c=d.close*scale
        unit=c.diff().abs().rolling(21).mean().shift()*1.2533
        u=e[e.market==m]
        ind=d.index.get_indexer(u.date)
        assert (ind>=0).all()
        close(u.unit,unit.iloc[ind])
        for col in ['turn_mom','turn_vote']:
            j=ind[u[col].to_numpy()!=0]
            assert (np.diff(j)>=5).all()
        for h in [5,20,60]:
            entry=ind+1;end=entry+h
            v=(end<len(d))
            v[v]&=seg[ind[v]]==seg[end[v]]
            v[v]&=(ix.year[ind[v]]<=2018)==(ix.year[end[v]]<=2018)
            assert np.array_equal(v,u[f'y{h}'].notna())
            j=ind[v]
            close(u.loc[v,f'y{h}'],(c.to_numpy()[j+1+h]-c.to_numpy()[j+1])/unit.iloc[j])
            assert np.array_equal(d.index[j+1],u.loc[v,'entry_date'])
            assert np.array_equal(d.index[j+1+h],u.loc[v,f'exit_{h}'])
            n+=len(j)
            if h==20:
                for col,sign in [('low',1),('high',-1)]:
                    positions=j[:,None]+np.arange(2,22)
                    adverse=sign*(c.to_numpy()[j+1,None]-scale*d[col].to_numpy()[positions])
                    close(u.loc[v,'mae'+str(sign)],np.maximum(adverse.max(axis=1),0)/unit.iloc[j])
        r=match[match.market==m]
        ii=d.index.get_indexer(r.date)
        ids=d.index.get_indexer(r.iloc[:,2:].to_numpy().ravel()).reshape(-1,5)
        assert (ids>=0).all() and ((ii[:,None]-ids)>=61).all()
        assert (seg[ii,None]==seg[ids]).all()
        assert (np.diff(np.sort(ids,axis=1),axis=1)>0).all()
        trend=np.sign((d.close.rolling(5).mean()-d.close.rolling(35).mean()).round(11)).to_numpy()
        assert (trend[ii,None]==trend[ids]).all()
    ok('recomputed unsigned returns, dates and censoring',n)
    ok('recomputed adverse paths in both directions',2*e.y20.count())
    ok('same-trend and earlier-session matching',len(match))
    t=get('tests_A.csv')
    assert len(t)==27 and len(get('controls.csv'))==108
    pl=get('placebos_A.csv');sch=get('shifts.csv')
    e['week']=pd.to_datetime(e.date).dt.to_period('W-FRI')
    for r in t.itertuples():
        turn=e['turn_'+r.turn]
        g=turn*np.sign(e[r.judge])
        y=e['y'+str(r.h)]*turn
        era=np.ones(len(e),bool) if r.period=='all' else (e.date.ge('2019-01-01')==(r.period=='2019_2026'))
        for label,s in [('with',1),('against',-1)]:
            v=era&(g==s)&y.notna()
            p=y[v].groupby(e.week[v]).mean()
            c=e.cost[v].groupby(e.week[v]).mean()
            assert len(p)==getattr(r,label+'_weeks') and v.sum()==getattr(r,label+'_events')
            close([p.mean(),c.mean(),(p-c).mean()],[getattr(r,label+'_'+k) for k in ['gross','cost','net']])
        q=pl[pl.period==r.period]
        assert len(q)==2000 and np.array_equal(q.shift_weeks,sch.shift_weeks)
        close(r.placebo_p,(1+sum(abs(q[r.test])>=abs(r.gross_gap)))/2001)
    ok('equal-week arm estimates, costs and shift p-values',len(t))
    for fname in ['direction.png','adverse_path.png']:
        with Image.open(root/fname) as im:im.verify()
    lines=(root/'verdict_A.md').read_text().splitlines()
    assert 5<len(lines)<=150 and all(lines[:5])
    ok('verdict line limit',len(lines))
    pd.DataFrame(checks,columns=['check','count','status']).to_csv(root/'validation_A.csv',index=False)
if __name__=='__main__':main()
