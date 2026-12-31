"""Full prefix replays and independent as-of weekly reference checks."""
from states import *
import sys,time
def audit(bars,s,target=OUT):
    cuts=sorted(np.random.default_rng(62025).choice(bars.index.unique().sort_values(),25,replace=False))
    rows=[]
    groups=dict(tuple(bars.groupby('segment',sort=False)))
    ref={i:z.drop(columns=['market','class','segment','clock','basis']) for i,z in s.groupby('segment',sort=False)}
    for n,t in enumerate(cuts):
        date=pd.Timestamp(t);nrows=changed=weeklychecks=wdiff=0
        seen=set()
        for i,d in groups.items():
            d=d.loc[:date]
            if not len(d):continue
            seen.add(d.market.iat[0])
            a=engine(d)
            z=ref[i].loc[:date]
            pd.testing.assert_index_equal(a.index,z.index)
            u=z[a.columns].to_numpy()
            v=a.to_numpy()
            changed+=int((~((u==v)|(np.isnan(u)&np.isnan(v)))).sum())
            nrows+=len(a)
            # Compare branch against fresh W evaluation after truncation.
            if len(d)>1000:
                w=d.groupby(d.index.to_period('W-FRI')).agg(dict(open='first',high='max',low='min',close='last'))
                r,_,_=evaluated(w,'W',.5 if d['class'].iat[0] in FX else .25)
                cmp=np.isclose(a[['W_now_'+key for key in FIELDS]].iloc[-1].to_numpy(),r[-1],equal_nan=True)
                wdiff+=int((~cmp).sum())
                weeklychecks+=1
        rows.append([date.date(),len(seen),nrows,a.shape[1],changed,weeklychecks,wdiff])
        print(rows[-1],flush=True)
        pd.DataFrame(rows,columns='cut markets sessions fields_per_session prefix_changes weekly_checks weekly_field_differences'.split()).to_csv(target/'lookahead.csv',index=False)
    assert not sum(r[4] for r in rows)
if __name__=='__main__':
    import pathlib
    cache=pathlib.Path(sys.argv[1])
    bars=read()
    if not cache.exists():
        s=build(bars)
        s.to_pickle(cache)
    else:s=pd.read_pickle(cache)
    print('state table ready',s.shape,flush=True)
    audit(bars,s)
