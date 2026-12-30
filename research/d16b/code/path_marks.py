"""Export only the observed signed moves needed to reproduce the published path bounds."""
from pathlib import Path

import numpy as np
import pandas as pd

from gold_inputs import dukascopy, spot, yahoo

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/".cache"


def ledger(name):
    return pd.read_csv(ROOT/(name+".csv"), parse_dates=["date"], index_col="date")


def japan():
    tape = pd.read_csv(CACHE/"jgb/ose.csv", parse_dates=["DATETIME"],index_col="DATETIME").sort_index()
    for d,r in ledger("jgb_path").iterrows():
        for seq, (stamp, delta) in enumerate([(r.prior,0.),(str(d.date()),r.yield_bp)]):
            yield [1,d,"MOF","yield bp",r.cost_bp,seq,stamp,"Tokyo close",delta,delta,delta]
        if pd.isna(r.contract):
            continue
        # Vendor daily labels are not interpreted as the time of the Osaka close.
        start = pd.Timestamp(r.prior)+pd.Timedelta("6h30min")
        end = d+pd.Timedelta("6h")
        intraday = tape.loc[start:end]
        quotes = intraday.loc[(intraday.PRICE_CONTRACT==r.contract) &
                              (intraday.index.strftime("%H:%M")!="23:00"), "PRICE"].dropna()
        assert len(quotes)==r.intraday_marks
        marks = [(r.prior,"vendor daily",r.entry)]
        for time,value in quotes.items():
            stamp = time.tz_localize("UTC").tz_convert("Asia/Tokyo").strftime("%F %H:%M")
            marks.append((stamp,"Tokyo start assumed",value))
        marks.append((str(d.date()),"vendor daily",r.close))
        for seq,(stamp,kind,px) in enumerate(marks):
            delta = r.entry-px
            yield [1,d,"JGB","points",r.cost_pts,seq,stamp,kind,delta,delta,delta]


def window(d,asset,unit,cost,scale,v):
    """A single feed per leg. Never include a high or low from before entry."""
    assert v.index.is_unique and v.index.is_monotonic_increasing
    assert v.close.between(v.low,v.high).all() and v.low.gt(0).all()
    topic = 2 if asset.startswith("TU") else 3
    for seq,bar in enumerate(v.itertuples()):
        signed = scale*(np.array([bar.low,bar.high,bar.close])-v.close.iloc[0]) if seq else np.zeros(3)
        yield [topic,d,asset,unit,cost,seq,bar.Index.strftime("%F %H:%M"),"New York end",
               signed.min(),signed.max(),signed[2]]


def jobs():
    current = ledger("jobs_events")
    old = ledger("jobs_early")
    old = old[old.case & old.gross_128.notna()]
    target = current.index.union(old.index).strftime("%m/%d/%Y")
    # Restrict the re-read to the selected dates before parsing timestamps.
    frames = [x[x.Date.isin(target)] for x in pd.read_csv(CACHE/"jobs/TU.csv", chunksize=100_000)]
    q = pd.concat(frames)
    q.index = pd.to_datetime(q.Date+" "+q.Time,format="%m/%d/%Y %H:%M")+pd.Timedelta("1h")
    q.columns = q.columns.str.lower()
    q = q[(q.volume.gt(0) | q.high.gt(q.low)) & q.close.between(q.low,q.high)]
    q = q[~q.index.duplicated(keep=False)]
    for table,asset,field in [(old,"TU early","payroll_k"),(current,"TU","jobs")]:
        for d,r in table.iterrows():
            stamps = pd.date_range(d+pd.Timedelta("8h30min"), periods=13, freq="5min")
            yield from window(d,asset,"1/128",r.cost_128,128*np.sign(r[field]),q.reindex(stamps))


def metals():
    xau = spot()
    aux = dukascopy("goldduk.csv",1)
    dec = yahoo("GCG27.CMX.1m.json")
    nov = yahoo("GC5m.json")
    for v,step in [(dec,1),(nov,5)]:
        v.index += pd.Timedelta(minutes=step)
    for d,r in ledger("gold_paths").iterrows():
        asset = "XAU" if pd.isna(r.contract) else r.contract
        source = {"XAU":xau,"GCZ26":nov,"GCG27":dec}[asset]
        stamps = pd.date_range(d+pd.Timedelta("10h"), periods=31, freq="min")
        quotes = source.reindex(stamps[::int(r.bar_minutes)])
        if asset!="XAU":
            assert (quotes.volume>0).all()
        assert np.isclose(quotes.close.iat[0],r.pre_entry,rtol=0,atol=.000001)
        yield from window(d,asset,"USD/oz",.30,-1,quotes)
        if asset=="GCZ26":
            yield from window(d,"XAU delayed","USD/oz",.30,-1,aux.reindex(stamps[1:]))


if __name__=="__main__":
    cols = ["topic","date","asset","unit","cost","seq","stamp","label","gross_low","gross_high","gross_close"]
    pd.DataFrame([*japan(),*jobs(),*metals()],columns=cols).to_csv(
        ROOT/"path_marks.csv",index=False,float_format="%.9f",date_format="%Y-%m-%d")
