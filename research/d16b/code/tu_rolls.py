"""Extend the independent delivery check to the observed TU next close and earlier cases."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    receipts = pd.read_csv(ROOT/"jobs_sources.csv").set_index("file")

    def path(name):
        p = ROOT/".cache"/"jobs"/name
        assert sha256(p.read_bytes()).hexdigest() == receipts.at[name,"sha256"]
        return p

    primary = pd.read_csv(ROOT/"jobs_events.csv",index_col="date",parse_dates=["date","intraday_next_date"])
    old = pd.read_csv(ROOT/"jobs_early.csv",index_col="date",parse_dates=["date"])
    a,b = [pd.read_csv(path(f),parse_dates=["DATETIME"],index_col="DATETIME")
           for f in ("US2.csv","US2_late.csv")]
    ids = pd.concat([a,b[b.index.normalize()>a.index.max().normalize()]])
    ids = ids.dropna(subset=["PRICE","PRICE_CONTRACT"]).sort_index().PRICE_CONTRACT.astype(int)
    ids.index = ids.index.normalize()

    target = primary.index.union(primary.intraday_next_date).strftime("%m/%d/%Y")
    q = pd.concat(x[x.Date.isin(target)] for x in pd.read_csv(path("TU.csv"),chunksize=100_000))
    q.index = pd.to_datetime(q.Date+" "+q.Time,format="%m/%d/%Y %H:%M")+pd.Timedelta(hours=1)
    prices = q.loc[(q.Volume.gt(0) | q.High.gt(q.Low)) & q.Close.between(q.Low,q.High),"Close"]
    prices = prices[~prices.index.duplicated(keep=False)]

    rows = []
    for day in old.index[old.case].union(primary.index):
        regular = day in primary.index
        end = primary.at[day,"intraday_next_date"] if regular else day
        period = ids.loc[day:end]
        labels = period.unique()
        assert day in period.index
        # Both contract archives omit 10 July 2017. Leave the delivery and
        # contribution unknown even though the original TU price is observed.
        observed = end in period.index
        assert observed == (end != pd.Timestamp("2017-07-10"))
        known = observed and len(labels)==1
        row = dict(date=day,sample="primary" if regular else "earlier",through=end,
                   first_id=period.iat[0],last_id=period.iat[-1] if observed else None,
                   unique_ids=len(labels),independent_roll_128=0 if known else None)
        if regular:
            assert period.iat[0]==primary.at[day,"TU_ID"]
            entry = prices.loc[day+pd.Timedelta("8h30min")]
            finish = prices.loc[end+pd.Timedelta("15h")]
            move = np.rint((finish-entry)*256)/2
            assert np.isclose(move,primary.at[day,"next"],rtol=0,atol=.0005)
            row.update(strip_next_128=move,strip_roll_128_assumed=0 if known else None)
        rows.append(row)
    pd.DataFrame(rows).to_csv(ROOT/"jobs_rolls.csv",index=False,date_format="%Y-%m-%d",float_format="%.10g")


if __name__=="__main__":
    main()
