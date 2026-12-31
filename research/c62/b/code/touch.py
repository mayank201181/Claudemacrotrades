"""Summarize registered and descriptive paths by state, class and time period.

Run from pack/ with work/state.pkl and work/match.npy built locally. No raw
price data are exported. The historical control retains the signal date's
state, direction, period and calendar-week weight. Donors use their own U.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from paths import paths, BARRIERS, BASE_FIELDS, EDGE_FIELDS, PATH_FIELDS
sys.path.insert(0,str(Path('a_out/code').resolve()))
from states import read
from data_A import G10
from calendar_shifts import BASE

OUT = Path(__file__).resolve().parents[1]
ASIAN = 'HSI KOSPI N225 NIFTY STI TAIEX'.split()
ROTATE = np.arange(len(PATH_FIELDS))
for _, tag in BARRIERS:
    for stem in ('','first_','close_'):
        a,b = [PATH_FIELDS.index(stem+side+tag) for side in ('up','down')]
        ROTATE[a],ROTATE[b] = b,a
OUTPUT_EDGE = ('weekly','other','first_weekly','first_other','tie','both',
               'neither','close_weekly','close_other','first_session')


def groups(s):
    yield 'all',np.ones(len(s),bool)
    for cls in sorted(s['class'].unique()):
        yield cls,s['class'].eq(cls).to_numpy()
    yield 'asian_indices',s.market.isin(ASIAN).to_numpy()
    yield 'g10_fx',(s.market.isin(G10) | s['class'].eq('crosses')).to_numpy()
    yield 'g10_dollar',s.market.isin(G10).to_numpy()


def donors(x,match):
    """Average each field across five prior dates, excluding incomplete sets."""
    ok = np.flatnonzero((match>=0).all(axis=1))
    y = np.full_like(x,np.nan)
    for off in range(0,len(ok),8192):
        i = ok[off:off+8192]
        y[i] = x[match[i]].mean(axis=1)
    return y


def weekly(w):
    counts = np.bincount(w)
    n = np.count_nonzero(counts)
    return n,1./(counts[w]*n)


def summarize(x,ix,weights,neg,w):
    """Rotate up/down for negative judges, then average within weeks first."""
    m = np.zeros(x.shape[1])
    for ori in (False,True):
        active = neg==ori
        part = np.einsum('i,ij->j',weights[active],x[ix[active]])
        m += part[ROTATE] if ori else part
    # Rare flat 21-day fixing ranges can leave ratios undefined despite U>0.
    missing = np.flatnonzero(~np.isfinite(m))
    for j in missing:
        assert PATH_FIELDS[j] in ('range_ratio','range_scaled')
        v = x[ix,j]
        valid = np.isfinite(v)
        if valid.any():
            _,wt = weekly(w[valid])
            m[j] = np.dot(wt,v[valid])
    return m


def unpack(m):
    base = dict(zip(BASE_FIELDS,m))
    for r,(k,_) in enumerate(BARRIERS):
        a = len(BASE_FIELDS)+r*len(EDGE_FIELDS)
        u = m[a:a+len(EDGE_FIELDS)]
        assert np.isclose(u[2]+u[3]+u[4]+u[6],1.,atol=1e-10,rtol=0)
        assert np.isclose(u[0]+u[1]-u[5]+u[6],1.,atol=1e-10,rtol=0)
        assert u[0]+1e-10>=u[7] and u[1]+1e-10>=u[8]
        assert u[0]+1e-10>=u[2]+u[4] and u[1]+1e-10>=u[3]+u[4]
        edge = dict(zip(OUTPUT_EDGE,u))
        # Average first encounter day conditional on at least one encounter.
        p = u[2]+u[3]+u[4]
        edge['first_session'] = u[9]/p if p>0 else np.nan
        yield dict(k=k,**base,**edge)


def group_rows(s,h,match,p,pclose):
    assert tuple(p.columns)==PATH_FIELDS
    x = p.to_numpy()
    c = pclose.to_numpy()
    y = donors(x,match)
    valid = np.isfinite(x[:,0])
    hl = p.high_low.to_numpy()==1
    assert np.allclose(p.close_range_u,pclose.range_u,equal_nan=True)
    for _,tag in BARRIERS:
        for side in ('up','down'):
            assert np.allclose(p['close_'+side+tag],pclose[side+tag],equal_nan=True)
    common = valid & np.isfinite(y[:,0])
    dates = s.index.to_numpy(dtype='datetime64[D]')
    weeks = np.asarray((s.index-pd.Timestamp(BASE)).days//7)
    markets = pd.factorize(s.market)[0]
    old = np.asarray(s.index.year<=2018)
    subjects = [(name,period,np.flatnonzero(sel&era&valid))
                for name,sel in groups(s)
                for period,era in [('all',np.ones(len(x),bool)),
                                    ('through_2018',old),('2019_2026',~old)]]
    fresh = s.turn_mom.to_numpy()!=0
    dm = s.D_mom_sign.to_numpy()
    for frame in ('W_last','W_now'):
        for judge in ('trend','mom'):
            j = np.sign(s[frame+'_'+judge].to_numpy())
            conflict = (dm*j)<0
            agreement = (dm*j)>0
            for state,mask in [
                    ('conflict',conflict),('agreement',agreement),
                    ('fresh_conflict',fresh&conflict),
                    ('fresh_agreement',fresh&agreement),
                    ('fresh',fresh&(conflict|agreement))]:
                for name,period,ids in subjects:
                    obs = ids[mask[ids]]
                    for ix,choices in [
                            (obs,[('observed',x),('observed_closes',c)]),
                            (obs[common[obs]],[('paired',x),('matched',y)]),
                            (obs[hl[obs]],[('observed_hl',x)])]:
                        if not len(ix):
                            continue
                        w = weeks[ix]
                        nweek,wt = weekly(w)
                        neg = j[ix]<0
                        labels = dict(period=period,frame=frame,judge=judge,
                                      group=name,h=h,state=state,n=len(ix),
                                      weeks=nweek,markets=len(np.unique(markets[ix])),
                                      start=dates[ix].min(),end=dates[ix].max())
                        for sample,paths_x in choices:
                            m = summarize(paths_x,ix,wt,neg,w)
                            for row in unpack(m):
                                yield dict(**labels,sample=sample,**row)


def main():
    s = pd.read_pickle('work/state.pkl')
    bars = read()
    closes = bars.assign(high=bars.close,low=bars.close,basis='close')
    match = np.load('work/match.npy',allow_pickle=False)
    assert match.shape==(len(s),5)
    keep = (match>=0).all(axis=1)
    assert np.all((match<0).all(axis=1)|keep)
    assert np.all(np.flatnonzero(keep)[:,None]-match[keep]>=61)
    seg = s.segment.to_numpy()
    assert np.all(seg[match[keep]]==seg[keep,None])
    assert np.all(np.diff(np.sort(match[keep],axis=1),axis=1)>0)
    rows=[]
    for h in (5,20,60):
        print('Computing descriptive options paths',h,flush=True)
        p = paths(bars,s,h)
        pclose = paths(closes,s,h)
        rows.extend(group_rows(s,h,match,p,pclose))
        del p,pclose
    df = pd.DataFrame(rows)
    order = ['period','frame','judge','group','h','state','sample','k']
    assert not df.duplicated(order).any()
    assert np.allclose(df.high_low+df.close_only+df.mixed,1.)
    assert (df.range_u+1e-9>=df.close_range_u).all()
    assert (df.end_1u<=df.end_sqrt_u+1e-9).all()
    assert ((df.first_session.isna())|df.first_session.between(1-1e-9,df.h+1e-9)).all()
    df[order+list(df.columns.drop(order))].to_csv(
        OUT/'touch.csv',index=False,float_format='%.10g')
    print('touch.csv rows',len(df),flush=True)


if __name__=='__main__':
    main()
