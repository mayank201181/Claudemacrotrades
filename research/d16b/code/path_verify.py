"""Recompute path bounds from signed marks including the entry and no earlier bar."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def check():
    def read(stem):
        return pd.read_csv(ROOT/(stem+".csv"),index_col="date")
    j,u,o,g = map(read,["jgb_path","jobs_events","jobs_early","gold_paths"])
    tape = read("path_marks")
    assert tape.gross_close.between(tape.gross_low,tape.gross_high).all()
    assert tape.stamp.str[:4].tolist()==tape.index.str[:4].tolist()
    actual = set()
    for (date,asset),v in tape.groupby(["date","asset"]):
        assert v.seq.tolist()==list(range(len(v))) and v.cost.nunique()==1
        assert v.iloc[0][["gross_low","gross_high","gross_close"]].eq(0).all()
        if v.topic.iat[0]!=1:
            start = "08:30" if asset.startswith("TU") else "10:01" if asset=="XAU delayed" else "10:00"
            end = "09:30" if asset.startswith("TU") else "10:30"
            freq = "5min" if asset.startswith("TU") or asset=="GCZ26" else "min"
            assert v.stamp.tolist()==pd.date_range(date+" "+start,date+" "+end,freq=freq).strftime("%F %H:%M").tolist()

        def compare(tag,offset,row,columns):
            anchor = v.gross_close.iat[offset]
            future = v.iloc[offset+1:]
            gross = np.array([min(anchor,future.gross_low.min()),max(anchor,future.gross_high.max()),
                              future.gross_close.iat[-1]])-anchor
            if asset=="TU":
                # jobs.py expresses TU changes on a half-unit grid. The archived
                # decimal quotes round each endpoint to 1e-7 point on some dates.
                rounded = np.rint(2*gross)/2
                assert np.max(np.abs(gross-rounded)) <= 128*1e-7 + 1e-9
                gross = rounded
            pnl = gross-v.cost.iat[0]
            np.testing.assert_allclose(pnl,row[columns].astype(float),rtol=0,atol=1e-6,err_msg=str((date,asset,tag)))
            actual.add((date,tag))

        if asset in ("JGB","MOF"):
            suffix = "bp" if asset=="MOF" else "pts"
            compare(asset,0,j.loc[date],[k+suffix for k in ("worst_bound_","best_bound_","net_")])
            if asset=="JGB":
                assert len(v)==2+j.at[date,"intraday_marks"]
                if pd.notna(j.at[date,"straddle_pts"]):
                    # Gross close is a price decline. Recover the three quoted price changes.
                    q = v.set_index("stamp").gross_close
                    m = [0,q[date+" 10:00"],q[date+" 12:30"],q.iat[-1]]
                    np.testing.assert_allclose(-np.diff(m),j.loc[date,["pre_pts","straddle_pts","after_pts"]].astype(float),atol=1e-7)
        elif asset=="TU":
            for idx,key in enumerate(["full","delay"]):
                compare("TU "+key,idx,u.loc[date],[key+s for s in ["_mae_net","_mfe_net","_net"]])
        elif asset=="TU early":
            for idx,key in enumerate(["full","delayed"]):
                compare("early "+key,idx,o.loc[date],[key+s for s in ["_worst","_best","_net"]])
        else:
            assert asset in ("XAU","XAU delayed","GCZ26","GCG27")
            if asset!="XAU delayed":
                compare("gold pre",0,g.loc[date],["pre_worst_net","pre_best_net","pre_exit_net"])
            if asset!="GCZ26":
                compare("gold late",int(asset!="XAU delayed"),g.loc[date],["late_worst_net","late_best_net","late_exit_net"])
    expected = {(d,key) for table,keys in [
        (j,["MOF"]),(j[j.net_pts.notna()],["JGB"]),(u,["TU full","TU delay"]),
        (o[o.case & o.gross_128.notna()],["early full","early delayed"]),
        (g,["gold pre","gold late"])] for d in table.index for key in keys}
    assert actual==expected
    print(f"{len(actual)} net paths recomputed from {len(tape)} signed marks and bars.")


if __name__=="__main__":
    check()
