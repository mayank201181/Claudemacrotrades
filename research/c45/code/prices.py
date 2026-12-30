"""Build fixed, lagged, local-currency crude proxies, distinct from retail pump observations."""
import pandas as pd

from design import C, I, offset, save

FX = {"kr":"KRW","id":"IDR","ph":"PHP","th":"THB","au":"AUD"}


def build():
    rates = pd.read_csv(C/"exr.csv",usecols=["TIME_PERIOD","CURRENCY","OBS_VALUE"])
    rates = rates.pivot(index="TIME_PERIOD",columns="CURRENCY",values="OBS_VALUE")
    rates.index=pd.to_datetime(rates.index)
    brent = pd.read_excel(C/"brent.xls",sheet_name=1,skiprows=2,index_col=0).iloc[:,0]
    out=[]
    for k,ccy in FX.items():
        daily=(brent*rates[ccy]/rates.USD).dropna().sort_index()
        # Equal-length windows end on calendar day 17, eight further days for publication.
        daily=daily[(daily.index.day<=17)&(daily.index>="2005-01-01")]
        by_month={str(p):s for p,s in daily.groupby(daily.index.to_period("M"))}
        for p,x in by_month.items():
            old=by_month.get(offset(p,-1))
            if old is None or min(len(old),len(x))<6:continue
            t=pd.Timestamp(p+"-25T23:59:59Z")
            out.append(dict(series=k+"_oil",period=p,time_utc=t,actual=100*(x.mean()/old.mean()-1),
                            consensus=None,source=f"EIA RBRTED × ECB {ccy}/USD",vintage="proxy",
                            first_observation=x.index.min(),last_observation=x.index.max(),n=len(x),
                            prior_n=len(old),local_mean=x.mean(),prior_mean=old.mean()))
    save(pd.DataFrame(out),I/"oil.csv")


if __name__=="__main__":
    build()
