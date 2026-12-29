"""Terminal cross-market direction, only where the two volatility changes disagree."""
from hashlib import sha256
import pandas as pd
from scipy.stats import binom

from t03_scan import BASE, FROZEN, JOINT, ALL, LATE, prices, outcomes
from t03_sources import inventory


def run():
    p,eligible,starts,_=inventory()
    assert sha256((BASE/"t03_dates.csv").read_bytes()).hexdigest()==FROZEN
    frames,_,ends=outcomes(prices(p)[0],p.index)
    rows=[]
    details=[]
    for h in [1,2,5,10]:
        f=frames[h]
        opposite=f.VIX.mul(f.MOVE).lt(0)
        for asset,sign in [("JPYRV",1),("HY",1),("NKY",-1),("KOSPI",-1)]:
            observed=opposite & f[asset].notna() & f[asset].ne(0) & eligible
            v=f[asset]*sign
            matches=v*f.VIX>0
            assert (matches[observed]==(v*f.MOVE<0)[observed]).all()
            for filter_name in JOINT:
                included=observed & starts[filter_name]
                for day,r in f.loc[included].iterrows():
                    details.append(dict(screen=filter_name,date=day,h=h,asset=asset,
                        US_end=ends[h,"VIX"].loc[day],local_end=ends[h,asset].loc[day],
                        VIX=r.VIX,MOVE=r.MOVE,asset_change=r[asset],
                        closer_to="VIX" if matches.at[day] else "MOVE"))
                for era,year in [(ALL,1990),(LATE,2016)]:
                    origin=observed & (p.index.year>=year)
                    dates=included & origin
                    n=int(dates.sum())
                    hits=int(matches[dates].sum())
                    pool_n=int(origin.sum())
                    base=int(matches[origin].sum())
                    prob=base/pool_n
                    thin=0<n<10
                    tail=binom.sf(hits-1,n,prob) if hits>prob*n else binom.cdf(hits,n,prob)
                    rows.append(dict(era=era,screen=filter_name,h=h,asset=asset,
                        n=n,VIX=hits,MOVE=n-hits,base_n=pool_n,base_VIX=base,base_MOVE=pool_n-base,
                        flag="THIN" if thin else "",chance_pct=100*tail if thin else None,
                        dates=" ".join(p.index[dates].strftime("%Y-%m-%d")) if thin else ""))
    summary=pd.DataFrame(rows)
    summary.to_csv(BASE/"t03_links.csv",index=False,float_format="%.6f")
    pd.DataFrame(details).to_csv(BASE/"t03_link_dates.csv",index=False,float_format="%.7f")
    print(summary[summary.era.eq(ALL)&summary.h.eq(5)].iloc[:,:10].to_string(index=False))


if __name__=="__main__":
    run()
