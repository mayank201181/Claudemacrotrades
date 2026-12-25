"""Cross-check all unrestricted SPX winners with the optional end-year index."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd


def run(phase1):
    d=pd.read_parquet(phase1/"year_windows.parquet")
    a=pd.read_parquet(phase1/"wide/windows/matches_O_T.parquet",
                      filters=[("asset","=","SPX"),("rank","=",1)])
    joined=d[d.rank_all.eq(1)].merge(a,on=["method","window"],validate="one_to_one",
                                    suffixes=["_year","_global"])
    assert len(joined)==len(a)==len(d[d.rank_all.eq(1)])==3*(756-5+1)
    for key in ("start","end"):
        assert (pd.to_datetime(joined[key+"_year"])==pd.to_datetime(joined[key+"_global"])).all()
    np.testing.assert_array_equal(joined.distance_year.astype(np.float32),joined.distance_global)
    print(len(joined),"unrestricted SPX winners match in dates and float32 distances")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase1",type=Path,nargs="?",default=Path(__file__).resolve().parents[1]/"phase1")
    run(parser.parse_args().phase1)
