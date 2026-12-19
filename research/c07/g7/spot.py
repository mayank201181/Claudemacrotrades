"""python -m research.c07.g7.spot --out /tmp/cot (public Socrata, writes derived dashboard files only)."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from cftc_live import build as b


def weekly(df):
    return df.groupby(df.index.to_period("W-SUN")).tail(1)


def mid(a):
    return (a.rank(method="average").iloc[-1]-1)*100/(len(a)-1)


def verify(path, frames):
    data = json.loads((path/"cftc.json").read_text())
    hist = json.loads((path/"hist.json").read_text())
    latest = data["meta"]["report_date"]
    compared = ranks = shifts = leg_ranks = 0
    tables = {}
    for r in data["rows"]:
        def report(kind):
            x = frames[kind]
            x = x.loc[x[b.CODE] == r["code"]].copy()
            x.index = pd.to_datetime(x[b.DATE])
            return x.sort_index()
        base = report(r["report"])
        oi = base["open_interest_all"]
        w = weekly(base)
        assert w.index[-1].date().isoformat() == r["d"]
        assert hist[r["key"]]["d"] == list(w.index[-260:].strftime("%Y-%m-%d"))
        assert hist[r["key"]]["oi"] == list(w["open_interest_all"].iloc[-260:])
        joint = pd.DataFrame(index=w.index)
        for k,g in r["g"].items():
            rep, long, short, _ = b.GROUPS[k]
            x = report(rep).reindex(base.index)
            p = 100*(x[long]-x[short])/oi
            if k in ("lev","am","nc"):
                joint[k] = p.loc[w.index].where(x["open_interest_all"] == oi)
            for level in ("last","week"):
                a = g["attribution"].get(level)
                if not a:
                    continue
                old = pd.Timestamp(a["from"])
                if level == "week":
                    possible = [d for d in x.index if 4 <= (x.index[-1]-d).days <= 10]
                    assert old == min(reversed(possible), key=lambda d: abs((x.index[-1]-d).days-7))
                else:
                    assert old == x.index[-2]
                assert a["long"] == x[long].iloc[-1] - x.loc[old,long]
                assert a["short"] == x[short].iloc[-1] - x.loc[old,short]
                assert a["oi"] == oi.iloc[-1] - oi.loc[old]
                assert abs(p.iloc[-1] - p.loc[old] - a["net_pp"]) < .00006
                assert abs(a["net_pp"] - a["legs_pp"] - a["oi_pp"]) < .00011
                if k in b.SPREAD:
                    assert a["spread"] == x[b.SPREAD[k]].iloc[-1] - x.loc[old,b.SPREAD[k]]
                # Before the cadence switch there was exactly one release per week.
                # Recheck the two ranks directly from adjacent, complete weekly prints.
                tail = x.loc[w.index].iloc[-158:-1]
                if x.index[-1].date() >= b.SEMIWEEKLY_FROM:
                    if (x.index[-1] - old).days != 7:
                        assert a["long_p"] is None and a["short_p"] is None
                elif (len(tail) == 157 and
                        tail.index.to_series().diff().dropna().dt.days.between(6,8).all() and
                        tail[[long,short]].notna().all().all() and g["attribution"]["n"] == 156):
                    for name,col in (("long",long),("short",short)):
                        sample = pd.Series([*tail[col].diff().dropna(), a[name]])
                        assert abs(mid(sample) - a[name+"_p"]) < .051
                        leg_ranks += 1
                compared += 1
        if r["report"] == "tff":
            joint["oi"] = oi
            tables[r["key"]] = joint
            j = r["joint"]
            if j["n"] < 156:
                assert "gap" not in j
                continue
            assert r["d"] == latest and joint.iloc[-156:].notna().all().all()
            def scores(tab):
                return {k: mid(tab[k]) for k in ("lev","am","nc")}
            s = scores(joint.iloc[-156:])
            assert all(abs(s[k] - j["p"][k]) < .051 for k in s)
            gap = max(s.values()) - min(s.values())
            assert abs(gap - j["gap"]) < .00006
            ranks += 1
            if "chg4" in j:
                old = scores(joint.iloc[-160:-4])
                assert abs(gap - max(old.values()) + min(old.values()) - j["chg4"]) < .00016
                shifts += 1
    pair = data["meta"]["nikkei"]
    calendar = pd.period_range(end=latest, periods=156, freq="W-SUN")
    twins = [tables[k][["lev","oi"]] for k in ("NKY","NKY_JPY")]
    common = pd.concat(twins,axis=1,join="inner").dropna()
    common = common.loc[common.index.to_period("W-SUN").isin(calendar)]
    assert pair["n"] == len(common)
    for i,k in enumerate(("NKY","NKY_JPY")):
        c = pair["contracts"][k]
        assert c["d"] == twins[i].index[-1].date().isoformat()
        assert c["reports"] == twins[i].index.to_period("W-SUN").isin(calendar).sum()
        if len(common):
            assert c["median_oi"] == common.iloc[:,2*i+1].median()
        if len(common) < 125 or pair["last"] != latest:
            assert "lev_p" not in c and "oi_p" not in c
        else:
            assert abs(c["lev_p"] - mid(common.iloc[:,2*i])) < .051
    assert min(compared,ranks,shifts) > 0
    print(latest, "window reconciliations", compared, "joint ranks", ranks,
          "4-week comparisons", shifts, "leg ranks", leg_ranks, "common Nikkei weeks", len(common))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="optional local replay of tff, legacy and disagg CSVs")
    args = parser.parse_args()
    frames = {r: pd.read_csv(args.source/f"{r}.csv",dtype={b.CODE:str}) if args.source else
              b.fetch(r, {m[2] for m in b.MARKETS if r in (m[5],"legacy")}) for r in b.DS}
    with patch.object(b, "fetch", lambda name,codes: frames[name]):
        b.build(args.out)
    verify(args.out, frames)
