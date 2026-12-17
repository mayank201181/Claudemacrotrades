"""Generate COT reports around the cutover, check independently and compare missing-leg behavior."""
import contextlib
from datetime import timedelta
import io
import json
from pathlib import Path
import random
from statistics import mean, stdev
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

sys.path[:0] = [str(Path.cwd()), str(Path(__file__).resolve().parent.parent)]
from cftc_live import build as b
from snapshot import get

RNG = random.Random(20261216)
SWITCH = b.SEMIWEEKLY_FROM
SOURCE = get("cftc","hist.json")
TUESDAYS = SOURCE["EUR"]["d"]
DATES = TUESDAYS + [(SWITCH + timedelta(weeks=i, days=d)).isoformat() for i in range(5) for d in (0,2)]
MARKETS = [m for m in b.MARKETS if m[0] in ("EUR", "GOLD")]
SYNTH = {k:{d:RNG.randrange(-5000, 5000) for d in DATES} for k in b.GROUPS}


def run(days, missing="", legacy_gap=None):
    def fake(rep, codes):
        records = []
        for code in codes:
            for d in days:
                if rep == "legacy" and d == legacy_gap:
                    continue
                oi = None if missing=="oi" and d==days[-1] else 100000
                row = {b.CODE:code,b.DATE:d,"open_interest_all":oi}
                for g,(family,long,short,_) in b.GROUPS.items():
                    if rep==family:
                        row[long] = None if missing==g and d==days[-1] else 10000 + SYNTH[g][d]
                        row[short] = 10000
                records.append(row)
        return pd.DataFrame(records)
    with TemporaryDirectory() as out, patch.object(b,"MARKETS",MARKETS), patch.object(b,"fetch",fake), contextlib.redirect_stdout(io.StringIO()):
        b.build(out)
        return json.loads((Path(out)/"cftc.json").read_text())["rows"],json.loads((Path(out)/"hist.json").read_text())


def main():
    verified = 0
    for end in range(len(TUESDAYS),len(DATES)+1):
        days = DATES[:end]
        rows,hist = run(days)
        week = pd.Series(days).groupby(pd.to_datetime(days).to_period("W-SUN")).last().tail(260).tolist()
        near = min(days[:-1], key=lambda d: abs((pd.Timestamp(days[-1])-pd.Timestamp(d)).days-7))
        for row in rows:
            h = hist[row["key"]]
            assert week == h["d"] and row["wk_ago"] == near and row["prev"] == days[-2]
            for k,g in row["g"].items():
                s = [SYNTH[k][d] for d in week]
                assert s==h[k] and g["net"]==s[-1]==g["long"]-g["short"]
                assert g["chg_last"]==s[-1]-SYNTH[k][days[-2]] and g["chg"]==s[-1]-SYNTH[k][near]
                for size in (1,3,5):
                    tail = s[-52*size:]
                    rank = pd.Series(tail).rank().iloc[-1]
                    assert g[f"p{size}y"]==round(float((rank-1)*100/(len(tail)-1)),1)
                    assert g[f"z{size}y"]==round((s[-1]-mean(tail))/stdev(tail),2)
                changes = [v-u for u,v in zip(s,s[1:])][-156:]
                assert g["fz"]==round((g["chg"]-mean(changes))/stdev(changes),2)
                verified += 1
    print("independent category-vintage checks", verified, "cutover", SWITCH, "through", DATES[-1])
    fields = ["p1y","p3y","p5y","z1y","z3y","z5y","poi_p3y"]
    for missing in ["legacy", "lev", "mm"]:
        rows,h = run(DATES, missing=missing, legacy_gap=DATES[-1] if missing=="legacy" else None)
        g = [g for row in rows for g in row["g"].values() if g["net"] is None]
        print("missing", missing, "nets",len(g),"old stats still shown", sum(v[k] is not None for v in g for k in fields))
    rows,h = run(DATES[:-1],legacy_gap=DATES[-3])
    print("prior Legacy gap: missing Δ last", sum(r["g"]["nc"]["chg_last"] is None for r in rows),
          "valid Δ wk",sum(r["g"]["nc"]["chg"] is not None for r in rows),
          "reported span",rows[0]["g"]["nc"].get("spans",{}).get("3y"))
    rows,h = run(DATES,missing="oi")
    print("missing OI shown as zero",sum(r["oi"]==0 for r in rows),"OI percentile shown",sum(r["oi_p3y"] is not None for r in rows),
          "old %OI ranks shown",sum(g["poi_p3y"] is not None for r in rows for g in r["g"].values()))
    rows,h = run(TUESDAYS[:-40]+TUESDAYS[-1:])
    print("sparse synthetic market", "week change missing",rows[0]["wk_ago"] is None,
          "spans",rows[0].get("spans"), "3y rank retained", rows[0]["g"]["nc"]["p3y"] is not None)


if __name__ == "__main__":
    main()
