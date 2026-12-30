"""Independent positional checks, turn ledger and legacy futures contract sensitivity.
Run after t12_state.py. If the common C12 tables exist, reconcile those independently.
"""
from t12 import *

def close(u,v):
    return np.isclose(u,v,atol=2e-7,rtol=2e-7,equal_nan=True)

def annual_turns(asset,w):
    """For ranges crossing one or two turns save both subranges at every turn."""
    first,last=w.index[0],w.index[-1]
    for year in range(first.year,last.year):
        split=w.index.searchsorted(pd.Timestamp(year+1,1,1))-1
        left,right=w.iloc[:split+1],w.iloc[split:]
        assert right.index[0]==left.index[-1]
        yield dict(asset=asset,date=last,start=first,dec_close=right.index[0],start_mark=w.iloc[0],turn_mark=right.iloc[0],end_mark=w.iloc[-1],
                   left_min=left.min(),left_max=left.max(),right_min=right.min(),right_max=right.max(),
                   to_dec=100*(right.iloc[0]/left.iloc[0]-1) if left.iloc[0]>0 else None,
                   from_dec=100*(right.iloc[-1]/right.iloc[0]-1) if right.iloc[0]>0 else None)

def contracts(asset,x):
    if asset.startswith('LEGACY_'):
        tag=MAP[asset.removeprefix('LEGACY_')]
    elif asset.startswith('EXTRA_'):
        tag=asset.removeprefix('EXTRA_')
    else:return None
    key=tag+'.csv'
    q=pd.read_csv(io.BytesIO(get(HISTORY+key,'historic_'+key,timeout=65)),parse_dates=['DATETIME'],index_col=0)
    q=q[(q.index.hour==23)&q.index.normalize().isin(x.index)].sort_index()
    if asset.startswith("EXTRA_"):
        q=q[(q.index.minute==0)&(q.index.second==0)]
    q.index=q.index.normalize()
    assert q.index.is_unique,asset
    q=q.reindex(x.index)
    assert np.array_equal(q.PRICE.to_numpy(),x.to_numpy(),equal_nan=True)
    return q.PRICE_CONTRACT.to_numpy()

def check():
    assert seal()==SHA
    f=pd.read_csv(T/'12_formation.csv',parse_dates=['date','range_start','prior','dx_date'])
    p=pd.read_csv(T/'12_paths.csv',parse_dates=['date','d5_date','d5_turn','d20_date','d20_turn'])
    m=pd.read_csv(T/'12_current.csv',parse_dates=['date','range_start','prior','dx_date'])
    s=pd.read_csv(T/'12_signal.csv',parse_dates=['date'])
    assert len(p)==len(f)==(s.low|s.dec).sum()
    assert not p.duplicated(['symbol','date']).any()
    e=pd.read_csv(T/'12_events.csv',parse_dates=['date'])
    assert set(zip(e.date,e.asset))==set(zip(p.date[p.dec&p.low],p.asset[p.dec&p.low]))
    check=p.merge(f,on=list(set(f.columns)&set(p.columns)),how='left',validate='one_to_one')
    assert check.range_start.notna().all()
    d=price('LIVE_DX-Y.NYB')
    turns=[];roll=[];unresolved=[]
    for a,g in pd.concat([check,m[m.status=='ok']],ignore_index=True).groupby('asset',sort=False):
        x=load(a).astype(float)
        c=contracts(a,x)
        idx=x.index
        vals=x.to_numpy()
        gaps=idx.to_series().diff().dt.days.to_numpy()
        for r in g.itertuples(index=False):
            j=idx.get_loc(r.date)
            assert idx[j]==idx[-1] or idx[j+1].month!=r.date.month
            assert close(r.mark,vals[j])
            lo=idx.get_loc(r.range_start)
            win=vals[lo:j+1]
            assert len(win)==(365 if r.symbol=='BTC' else 252) and np.isfinite(win).all()
            assert close(win.min(),r.range_lo) and close(win.max(),r.range_hi)
            assert r.low==(100*(win[-1]-win.min())/(win.max()-win.min())<=10)
            assert close(r.location,100*(win[-1]-win.min())/(win.max()-win.min()))
            if np.isfinite(r.move):
                assert close(r.move,100*(vals[j]/x.at[r.prior]-1))
            k=d.index.searchsorted(r.date)
            assert r.dx_date==d.index[k-1]
            assert close(r.dx,d.iloc[k-1]) and close(r.dx_ma50,d.iloc[k-50:k].to_numpy().mean())
            if r.range_start.year!=r.date.year:
                turns.extend(annual_turns(a,x.iloc[lo:j+1]))
            if r.month==str(END): continue
            row=dict(asset=a,symbol=r.symbol,date=r.date,dec=r.dec,low=r.low)
            if c is not None:
                row['contract']=c[j]
            for h in (5,20):
                returns=getattr(r,'d'+str(h))
                t=getattr(r,'d'+str(h)+'_date')
                turn=getattr(r,'d'+str(h)+'_turn')
                if j+h>=len(idx):
                    assert pd.isna(t) and pd.isna(returns)
                    unresolved.append(dict(asset=a,date=r.date,dec=r.dec,low=r.low,h=h,issue='right-censored',through=idx[-1]))
                    continue
                assert idx[j+h]==t
                valid=np.isfinite(vals[j:j+h+1]).all() and gaps[j+1:j+h+1].max()<=12 and vals[j+h]>0
                assert np.isfinite(returns)==valid
                if not valid:
                    missing=' '.join(str(v.date()) for v in idx[j:j+h+1][~np.isfinite(vals[j:j+h+1])])
                    issue='unresolved blank' if missing else ('gap over 12d' if gaps[j+1:j+h+1].max()>12 else 'nonpositive mark')
                    unresolved.append(dict(asset=a,date=r.date,dec=r.dec,low=r.low,h=h,issue=issue,through=t,missing=missing))
                    continue
                assert close(returns,100*(vals[j+h]/vals[j]-1))
                if t.year!=r.date.year:
                    assert turn==idx[idx.searchsorted(pd.Timestamp(t.year,1,1))-1]
                    assert close(getattr(r,'d'+str(h)+'_dec'),100*(x.at[turn]/vals[j]-1))
                    assert close(getattr(r,'d'+str(h)+'_jan'),100*(vals[j+h]/x.at[turn]-1))
                else:assert pd.isna(turn)
                if c is not None:
                    observed=pd.notna(c[j:j+h+1]).all()
                    row['same'+str(h)]=bool(np.all(c[j:j+h+1]==c[j])) if observed else None
                    row['d'+str(h)]=returns
            if c is not None:roll.append(row)
    write(pd.DataFrame(turns),'range_turns')
    write(pd.DataFrame(unresolved),'unknown')
    rows=pd.DataFrame(roll)
    write(rows,'contracts')
    tests=[]
    for cls,subset in [('all archived',rows),('commodity',rows[rows.symbol.isin(COMMODITY)]),
                       ('bond',rows[~rows.symbol.isin(COMMODITY)])]:
        for h in (5,20):
            tests.append(summarize(subset,cls,h,'archived'))
            tests.append(summarize(subset[subset['same'+str(h)].eq(True)],cls,h,'no change of front contract'))
    write(pd.DataFrame(tests),'roll')
    summaries=pd.read_csv(T/'12_summary.csv')
    for cls,g in masks(p):
        for h in (5,20):
            r=summaries[(summaries['class']==cls)&(summaries.h==h)].iloc[0]
            for field,selected in [('',g.low&g.dec),('other_',g.low&~g.dec),('base_',g.dec)]:
                y=g.loc[selected,'d'+str(h)].dropna().to_numpy()
                assert len(y)==r[field+'n']
                assert len(y[y>0])==r[field+'positive']
                if len(y):assert close(np.median(y),r[field+'median'])
    if (T/'12_state_paths.csv').exists():
        c=pd.read_csv(T/'12_state_paths.csv',parse_dates=['anchor'])
        a=p[p.dec&p.low].merge(c,left_on=['date','asset'],right_on=['anchor','asset'],validate='one_to_one')
        assert len(a)==len(e)==len(c)
        for h in ('d5','d20'):
            assert close(a[h+'_x'],a[h+'_y']).all()
        print('C12 aligned',len(a))
    print('Verified',len(p),'formations and paths,',len(m),'provisional,',len(turns),'annual range splits,',len(rows),'archive cases')
if __name__=='__main__':check()
