"""December drawdown and recovery. Run from research/d17 with common dependencies."""
from __future__ import annotations

from io import StringIO
from urllib.parse import quote
import json

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

from common import AUDIT, CACHE, D, END, NY, READ, YAHOO, daily, fetch, states
from t08_stocks import baskets

CASES = D / "cases"
RULES = ("peak_any", "peak_half", "nov_any", "nov_half", "peak_back_to_nov")
SPLITS = ("trend", "w5", "w21", "vix", "fed", "era")
HORIZONS = ("J5","J10","J5_J10","Jan14")
FRENCH = ("https://raw.githubusercontent.com/SimonKurono/robust-portfolio-optimization/"
          "e04c398f341a37a000deae610533c14bf3cd4eaa/data/")


def save(df,name):
    df.to_csv(CASES/f"t08_{name}.csv",index=False,float_format="%.9f",date_format="%Y-%m-%d")


def factor(filename,col):
    data = fetch("t08_"+filename,FRENCH+filename).read_text()
    raw = data[data.index("Date,"):].split("Copyright")[0]
    x = pd.read_csv(StringIO(raw),parse_dates=["Date"],index_col="Date")[col].replace([-99.99,-999],np.nan)
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x.loc[:END]


def price(ticker,field="close"):
    path = fetch("t08_"+ticker+"_day.json",YAHOO+quote(ticker,safe="")+
                 "?interval=1d&period1=-2208988800&period2=1798675200")
    y, = json.loads(path.read_bytes())["chart"]["result"]
    assert y["meta"]["symbol"]==ticker and y["meta"]["exchangeTimezoneName"]==NY
    t = pd.to_datetime(y["timestamp"],unit="s",utc=True).tz_convert(NY).tz_localize(None).normalize()
    assert t.is_unique and t.is_monotonic_increasing
    vals = y["indicators"]["quote" if field=="close" else field][0][field]
    return pd.Series(vals,index=t).loc[:END]


def inputs():
    return {
        "SPX":daily("^GSPC").close, "VIX":daily("^VIX").close,
        "RUT":price("^RUT"),"RUI":price("^RUI"),"SP600":price("^SP600"),
        "SPXEW":price("^SPXEW"),
        "RSP_adj":price("RSP","adjclose"),"SPY_adj":price("SPY","adjclose"),
        "SMB":factor("F-F_Research_Data_Factors_daily.csv","SMB"),
        "Mom":factor("F-F_Momentum_Factor_daily.csv","Mom"),
    }


def audit(prices):
    calendar = prices["SPX"].index
    rows = []
    for asset,values in prices.items():
        row = dict(asset=asset, first=values.first_valid_index(),last=values.last_valid_index())
        for day in AUDIT:
            value=values.get(day,np.nan)
            if day not in calendar:
                value="closed"
            elif pd.isna(value):
                value="unknown" if day<=row["last"] else "unavailable"
            else:
                value=f"{value:.6f}"
            row[day.date().isoformat()]=value
        rows.append(row)
    save(pd.DataFrame(rows),"audit")
    save(pd.DataFrame([json.loads((CACHE/(name+".meta")).read_text()) for name in sorted(READ)]),"sources")


def calendar_frame(sp):
    rows=[]
    regime=states(sp)
    for yr in range(1950,2027):
        anchor=sp.loc[f"{yr}-11"].index[-1]
        month=sp.loc[f"{yr}-12"]
        d=month.index[-1]
        partial=yr==2026
        path=sp.loc[anchor:d]
        assert path.notna().all() and len(month)>10
        dd=month/path.cummax().loc[month.index]-1
        low=dd.idxmin()
        peak=path.loc[:low].idxmax()
        loss=sp.at[peak]-sp.at[low]
        low0=month.idxmin()
        loss0=sp.at[anchor]-sp.at[low0]
        frac=(sp.at[d]-sp.at[low])/loss if loss>0 else np.nan
        frac0=(sp.at[d]-sp.at[low0])/loss0 if loss0>0 else np.nan
        peak_any=dd.at[low]<=-.05 and frac>0
        nov_any=sp.at[low0]/sp.at[anchor]-1<=-.05 and frac0>0
        row=dict(year=yr,status="pending" if partial else "closed",nov=anchor,as_of=d,
                 signal_date=pd.NaT if partial or not peak_any else d,
                 nov_px=sp.at[anchor],peak=peak,peak_px=sp.at[peak],low=low,low_px=sp.at[low],
                 yearend_or_monitor_px=sp.at[d],drawdown_pct=100*dd.at[low],
                 bounce_pct=100*(sp.at[d]/sp.at[low]-1),recovery_pct=100*frac,
                 dec_pct=100*(sp.at[d]/sp.at[anchor]-1),nov_low=low0,
                 nov_loss_pct=100*(sp.at[low0]/sp.at[anchor]-1),nov_recovery_pct=100*frac0,
                 peak_any=peak_any,peak_half=peak_any and frac>=.5,nov_any=nov_any,
                 nov_half=nov_any and frac0>=.5,peak_back_to_nov=peak_any and sp.at[d]>=sp.at[anchor],
                 **regime.loc[d].to_dict())
        if not partial:
            jan=sp.loc[f"{yr+1}-01"]
            assert jan.notna().all() and len(jan)>10
            row.update(j5=jan.index[4],j10=jan.index[9],jan14=jan.index[jan.index.day<=14][-1])
        rows.append(row)
    return pd.DataFrame(rows)


def measure(s,clock,begin,finish,kind):
    if s is None or pd.isna(begin) or pd.isna(finish):
        return np.nan
    # Match every expected S&P session. Daily factors also include any old
    # Saturday returns stamped strictly after the first mark and through exit.
    dates=clock[(clock>=begin)&(clock<=finish)]
    if kind=="sum":
        dates=dates[dates>begin].union(s.loc[begin:finish].index[s.loc[begin:finish].index>begin])
        x=s.reindex(dates)
        return x.sum() if x.notna().all() else np.nan
    x=s.reindex(dates)
    if x.isna().any():
        return np.nan
    if kind=="point":
        return x.iloc[-1]-x.iloc[0]
    return (x.iloc[-1]/x.iloc[0]-1)*100


def paths(prices,annual,roster):
    sp=prices["SPX"]
    rows=[]
    for r in annual.itertuples():
        # Two equal dollar baskets. Coverage is determined at formation.
        low,high=roster.get(r.year,(None,None))
        definitions={
            "SPX":(prices["SPX"],None,"price","%"),
            "VIX":(prices["VIX"],None,"point","vol pts"),
            "Russell 2000 - 1000":(prices["RUT"],prices["RUI"],"price","pp"),
            "SP600 - SPX":(prices["SP600"],sp,"price","pp"),
            "Equal - cap":(prices["SPXEW"],sp,"price","pp"),
            "RSP - SPY":(prices["RSP_adj"],prices["SPY_adj"],"price","pp"),
            "SMB":(prices["SMB"],None,"sum","pp"),
            "Low - high momentum":(-prices["Mom"],None,"sum","pp"),
            "Calendar losers - winners":(low,high,"price","pp"),
        }
        for name,(a,b,kind,unit) in definitions.items():
            def leg(start,end):
                left=measure(a,sp.index,start,end,kind)
                right=measure(b,sp.index,start,end,kind) if b is not None else 0.
                return left,right,left-right
            dec_end=r.as_of
            if kind=="sum" and r.status=="closed":
                # Dec 1950 has a native Saturday after the final S&P weekday.
                # Keep it on its own side of 31 December.
                dec_end=max(dec_end, a.loc[f"{r.year}-12"].index[-1])
            dec=leg(r.nov,dec_end)
            for horizon,start,end in (("J5",dec_end,r.j5),("J10",dec_end,r.j10),
                                      ("J5_J10",r.j5,r.j10),("Jan14",dec_end,r.jan14)):
                jan=leg(start,end)
                rows.append(dict(year=r.year,signal_date=r.signal_date,status=r.status,asset=name,unit=unit,
                                 horizon=horizon,dec_start=r.nov,dec_end=dec_end,dec=dec[2],
                                 jan_start=start if r.status=="closed" else pd.NaT,jan_end=end,result=jan[2],
                                 n_sessions=np.nan if pd.isna(end) else sp.index.searchsorted(end,side="right")-sp.index.searchsorted(start,side="right"),
                                 dec_long=dec[0],dec_short=dec[1] if b is not None else np.nan,
                                 jan_long=jan[0],jan_short=jan[1] if b is not None else np.nan,
                                 **{k:getattr(r,k) for k in RULES+SPLITS}))
    return pd.DataFrame(rows)


def summary(block,rule):
    x=block.loc[block.result.notna()]
    values=x.loc[x[rule],"result"]
    n,N=len(values),len(x)
    h,H=int((values>0).sum()),int((x.result>0).sum())
    p=fisher_exact([[h,n-h],[H-h,N-n-H+h]],alternative="two-sided").pvalue if 0<n<N else np.nan
    return dict(n=n,hits=h,rate=h/n if n else np.nan,mean=values.mean(),median=values.median(),
                base_n=N,base_hits=H,base_rate=H/N if N else np.nan,base_mean=x.result.mean(),
                base_median=x.result.median(),p_two_sided=p,
                support="unknown" if n==0 else "THIN" if n<10 else "scan",
                years=" ".join(x.loc[x[rule],"year"].astype(str)),
                unscored=" ".join(block.loc[block[rule]&block.result.isna(),"year"].astype(str)))


def tests(panel):
    records=[]
    splits=[]
    for (asset,horizon),block in panel.loc[panel.status.eq("closed")].groupby(["asset","horizon"]):
        keys=dict(asset=asset,horizon=horizon,unit=block.unit.iloc[0])
        for rule in RULES:
            records.append(dict(**keys,rule=rule,**summary(block,rule)))
        for key in SPLITS:
            for val,sub in block.groupby(key):
                splits.append(dict(**keys,split=key,value=val,**summary(sub,"peak_any")))
    results=pd.DataFrame(records)
    results["tested_cells"]=len(results)
    results["p_bonferroni"]=(results.p_two_sided*len(results)).clip(upper=1)
    save(results,"tests")
    save(pd.DataFrame(splits),"splits")
    return results


def prospective():
    import exchange_calendars as xc
    cal=xc.get_calendar("XNYS",start="2026-12-30",end="2027-03-31").sessions
    yearend=cal[cal.year==END.year][-1]
    jan=cal[(cal.year==END.year+1)&(cal.month==1)]
    rows=[]
    for label,start,end in [("J5",yearend,jan[4]),("J10",yearend,jan[9]),("J5_J10",jan[4],jan[9]),
                            ("Jan14",yearend,jan[jan.day<=14][-1])]:
        rows.append(dict(horizon=label,monitor=END,decision_close=yearend,jan_start=start,jan_end=end,
                         jan_sessions=cal.get_loc(end)-cal.get_loc(start),calendar=f"XNYS {xc.__version__}",
                         status="scheduled only"))
    save(pd.DataFrame(rows),"prospective")


def main():
    prospective()
    prices=inputs()
    sp=prices["SPX"]
    annual=calendar_frame(sp)
    save(annual,"calendar")
    roster=baskets(sp)
    audit(prices)
    panel=paths(prices,annual,roster)
    save(panel,"paths")
    save(panel.loc[panel.peak_any],"events")
    result=tests(panel)
    print(result.loc[(result.horizon=="J10") & (result.rule=="peak_any")].to_string(index=False))
    print(result.nsmallest(5,"p_two_sided").to_string(index=False))


if __name__=="__main__":
    main()
