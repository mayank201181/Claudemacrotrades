"""Overlap with other US events during a measured ISM response.

This post-freeze diagnostic uses the pinned FF calendar only. It is a reporting
split on already issued first-print calls and never enters a forecast.
"""
from io import BytesIO
import pandas as pd
from inputs import public, TABLES, FF, write
from engine import KEY
from details import SIGNS


def events():
    ff = pd.read_csv(BytesIO(public("ff.csv")), header=None, dtype=str,
                     names=["utc","ccy","impact","event","actual","consensus","prior"])
    ff["line"] = ff.index+1
    ff["utc"] = pd.to_datetime(ff.utc,utc=True)
    t = pd.read_csv(TABLES/"target_history.csv").query("2010<=year<=2026")[KEY+["release_utc"]].copy()
    t["release_utc"] = pd.to_datetime(t.release_utc, utc=True)
    assert len(t)==408 and ff.utc.max() > t.release_utc.max()+pd.Timedelta(hours=1)
    # Explicitly keep ISM's own co-published prices component inside the report.
    other = ff[(ff.ccy=="USD") & ~ff.event.isin([FF["M"],FF["S"],FF["prices"]])].copy()
    t["day"] = t.release_utc.dt.date
    other["day"] = other.utc.dt.date
    rows = t.merge(other, on="day")
    rows["minutes"] = (rows.utc-rows.release_utc).dt.total_seconds()/60
    rows = rows[rows.minutes.between(0,60,inclusive="left")].copy()
    assert not rows.event.str.startswith("ISM ").any()
    # With bar-open timestamps a +30 release falls outside [0,30).
    rows["high_or_medium"] = rows.impact.str.startswith(("High ", "Medium "))
    cols = KEY+["release_utc","minutes","event","utc","impact","high_or_medium","line"]
    return rows.sort_values(KEY+["utc","line"])[cols]


def aggregate(overlap, calls):
    out = []
    for horizon in [30,60]:
        dated = overlap[overlap.minutes<horizon]
        for (t,gate),frame in calls.groupby(["target","gate"]):
            affected = dated[dated.target==t]
            for period, months in [("all",frame),("late",frame[frame.year>=2019])]:
                simultaneous = months.month.isin(affected[affected.minutes==0].month)
                medium = months.month.isin(affected[affected.high_or_medium].month)
                other = months.month.isin(affected.month)
                for name, mask in [("all",months.month.notna()), ("no_same_time",~simultaneous),
                                   ("no_medium_or_high",~medium), ("no_other_USD",~other),
                                   ("another_USD",other)]:
                    h = months[mask]
                    for asset in SIGNS:
                        z = h[asset+"_m"+str(horizon)].dropna()
                        out.append(dict(target=t,gate=gate,period=period,asset=asset,
                                        vintage="first",model="ridge",minutes=horizon,
                                        filter=name,calls=len(h),n=len(z),
                                        right=int(h.loc[z.index,"result"].eq("right").sum()),
                                        unit="yield bp" if asset=="US10Y" else "price bp",
                                        positive=int((z>0).sum()),mean=z.mean(),median=z.median()))
    return pd.DataFrame(out)


if __name__=="__main__":
    news = events()
    calls = pd.read_csv(TABLES/"ridge_dates.csv")
    results = aggregate(news,calls)
    write(news,"market_overlap_events")
    write(results,"market_overlap")
