"""Companion Dec/Jan legs for the 5/21-session C12 setup changes.

Use the existing calendars, events and original grids, including blank closes.
The window under review ends before the event. It is not an additional response.
"""
import pandas as pd
import numpy as np

from common import D, y2, y10

RATE=y2()
DAY=pd.Timedelta(days=1)


def frame(name):
    return pd.read_csv(D/(name+".csv"))


def split(series, end, k, bp, treasury=False):
    idx=series.index
    i=idx.searchsorted(end,side="right")-1
    if i<k or (not treasury and idx[i]!=end):
        return
    j=i-k
    if idx[i].year==idx[j].year:
        return
    cut=idx.searchsorted(pd.Timestamp(idx[i].year,1,1))-1
    assert j<=cut<i
    def leg(a,b):
        p=series.iloc[a:b+1]
        if p.isna().any():
            return np.nan
        return 100*(p.iloc[-1]-p.iloc[0] if bp else p.iloc[-1]/p.iloc[0]-1)
    x,y=leg(j,cut),leg(cut,i)
    lag=(end-idx[i]).days
    valid=pd.notna(x) and pd.notna(y)
    if treasury:
        valid=valid and lag<=5 and (idx[i]-idx[j]).days<=(12 if k==5 else 40)
    if valid:
        full=leg(j,i)
        assert np.isclose(x+y if bp else x+y+x*y/100, full,atol=1e-8)
    return dict(field=("y" if treasury else "w")+str(k),unit="bp" if bp else "%",
                start=idx[j],dec_close=idx[cut],end=idx[i],to_dec=x,from_dec=y,
                first_sessions=cut-j,second_sessions=i-cut,complete=valid)


def records():
    from t03_sources import checked_panel, grid, yahoo
    from t03_scan import prices, states
    from market import fx
    from t07_freeze import reference
    from t08_inputs import assemble, PCT, LOCAL
    from t11_sources import EAST, build_series
    from t12_market import quotes, market

    # Topics 1, 4, 9 and 10 already supply the asset legs. Add US2 legs
    # wherever the release panels use them separately.
    for r in frame("t01_paths").itertuples():
        yield 1,r.asset,r.date,r.pre,None,False,r.asset in ["Gold","TU","TY"]
    p,_=checked_panel()
    series,spot=prices(p)
    pre=states(series,spot,p.index)
    anchors=pd.to_datetime(frame("t03_dates").US_anchor)
    for asset,x in series.items():
        s=spot if asset=="JPYRV" else x
        if asset=="MOVE":
            # Reuse t03_scan.states' native bond-session convention.
            from pandas.tseries.holiday import USFederalHolidayCalendar
            closures=USFederalHolidayCalendar().holidays(start="1990-01-01",end="2026-12-28")
            holiday=s.index.isin(closures)&~s.index.isin(RATE.index)&~s.index.isin(y10().index)
            s=s.loc[~holiday]
        for d,stop in pre[asset].pre_mark.reindex(anchors).dropna().items():
            yield 3,asset,d,stop,s,False,asset in ["KOSPI","NKY"]
    for r in frame("t04_paths").query("sample!='ordinary'").itertuples():
        yield 4,r.asset,r.date,r.pre,None,False,r.asset not in ["DXY","US2Y"]
    panels={"US2":RATE,"US10":y10(),"DXY":yahoo("DXY").close.reindex(grid("XNYS"))}
    for r in frame("t05_paths").itertuples():
        yield 5,r.asset,r.date,r.pre,panels[r.asset],r.asset!="DXY",False
    for r in frame("t06_cases").itertuples():
        yield 6,r.code,r.date,r.pre,fx(r.code),False,True
    for r in frame("t07_months").query("qualifies=='yes'").itertuples():
        yield 7,r.code,r.date,r.date,reference(r.code),False,True
    china=assemble()
    for r in frame("t08_paths").drop_duplicates(["asset","day"]).itertuples():
        yield 8,r.asset,r.day,r.prior,china[r.asset],r.asset not in PCT,r.asset in LOCAL
    for r in frame("t10_states").itertuples():
        yield 10,r.asset,r.date,r.pre_date,None,False,r.asset!="EURUSD"
    series=build_series()
    # January's primary pre-state and the supplemental state just before
    # session five have separate clocks. A shared anchor appears only once.
    for r in frame("t11_january").itertuples():
        for stop in set([r.prior,r.before_last]):
            yield 11,r.asset,r.signal,stop,series[r.source],r.asset=="UST10",r.source in EAST and r.asset!="UST10"
    for r in frame("t12_reactions").drop_duplicates(["symbol","date"]).itertuples():
        yield 12,r.symbol,r.date,r.start,quotes(r.symbol)[0],False,market(r.symbol)!="XNYS"


def run():
    rows=[]
    for topic,name,event,stop,s,bp,early in records():
        if pd.isna(stop) or pd.isna(event):
            continue
        stop=pd.Timestamp(stop)
        if stop.month>2:
            continue
        for k in (5,21):
            for x,endpoint,units,treasury in [(s,stop,bp,False),(RATE,stop-DAY*int(early),True,True)]:
                if x is None:
                    continue
                part=split(x,endpoint,k,units,treasury)
                if part:
                    rows.append(dict(topic=topic,series=name,anchor=pd.Timestamp(event),state_as_of=stop,**part))
    z=pd.DataFrame(rows).drop_duplicates()
    z=z.sort_values(["topic","anchor","series","state_as_of","field"])
    z.to_csv(D/"pre_turns.csv",index=False,float_format="%.7f")
    print(z.groupby("topic").complete.agg(["size","sum"]))


if __name__=="__main__":
    run()
