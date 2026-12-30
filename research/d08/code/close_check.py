"""Check the final published marks and CFTC coverage against independently dated records.

Run from research/d08. The resulting small audit lists observations, not executable quotes.
"""

import numpy as np
import pandas as pd

from sources import CACHE, CODE, WORK, OUTPUT, END, NY, SPOT, DAILY, verify
from markets import quote, final_minute

DATE = END.date().isoformat()


def check():
    verify()
    origin = pd.read_csv(CODE / "market_coverage.csv").set_index("asset")
    rows = []
    for name in ("DXY", "ES", "Gold", "Brent"):
        # A previous close read in the new session can differ from the last hour of the old one.
        g = quote(name, "_ny")
        clock = pd.to_datetime(g["timestamp"], unit="s", utc=True).tz_convert(NY)
        px = pd.Series(g["indicators"]["quote"][0]["close"], index=clock).dropna()
        at = END.tz_localize(NY) + pd.Timedelta(hours=16)
        assert at in px.index and g["meta"]["dataGranularity"] == "1h"
        m = quote(name, "_cut_1d")["meta"]
        assert pd.Timestamp(m["regularMarketTime"], unit="s", tz="UTC").tz_convert(NY) >= at + pd.Timedelta(hours=1)
        assert np.isclose(origin.at[name, "last"], m["chartPreviousClose"], atol=.00001, rtol=0)
        rows.append(dict(asset=name, symbol=DAILY[name], date=DATE, mark=origin.at[name, "last"],
                         convention="Prior close in new session", compare=px.at[at],
                         comparison="16:00–17:00 NY bar close, active ticker"))
    for name in SPOT:
        q, stamp = final_minute(name)
        compare = None
        note = ""
        if name in {"USDIDR", "USDINR"}:
            # A missing last hour does not establish that the earlier quote was a 17:00 fix.
            end = quote(name, "_last")
            seq = end.get("timestamp", [])
            values = end["indicators"]["quote"][0].get("close", [])
            valid = [v for t, v in zip(seq, values)
                     if v is not None and END.tz_localize(NY)
                     <= pd.Timestamp(t, unit="s", tz="UTC") < (END + pd.Timedelta(hours=17)).tz_localize(NY)]
            assert not valid and stamp == "14:49"
            if name == "USDIDR":
                compare, note = q, "Yahoo 14:49 NY minute, different closing convention"
                rows.append(dict(asset=name, symbol="ECB", date=DATE, mark=origin.at[name, "last"],
                                 convention="ECB cross at European fixing", compare=compare, comparison=note))
                continue
        stored = origin.at[name, "last"]
        assert abs(q / stored - 1) < 1e-9, name
        rows.append(dict(asset=name, symbol=SPOT[name], date=DATE, mark=stored,
                         convention="Last minute starting " + stamp + " NY before 17:00",
                         compare=compare, comparison=note))
    for name in ("KOSPI", "TAIEX", "Nikkei", "Nifty", "JCI", "STI", "HSI"):
        m = quote(name, "_last")["meta"]
        snap = pd.Timestamp(m["regularMarketTime"], unit="s", tz="UTC").tz_convert(m["exchangeTimezoneName"])
        field = "previousClose" if snap.date() > END.date() else "regularMarketPrice"
        assert abs(m[field] - origin.at[name, "last"]) < .02
        rows.append(dict(asset=name, symbol=DAILY[name], date=DATE, mark=origin.at[name, "last"],
                         convention="Local close", compare=m[field], comparison="Yahoo " + field))
    for name in ("US2Y", "US10Y"):
        us = pd.read_csv(CACHE / "tsy2026.csv").set_index("Date")
        vals = us.loc["12/21/2026", name[2:-1] + " Yr"]
        assert vals == origin.at[name, "last"] and origin.at[name, "end"] == DATE
        rows.append(dict(asset=name, symbol="US Treasury", date=DATE, mark=vals,
                         convention="CMT, %", compare=us.loc["12/18/2026", name[2:-1] + " Yr"],
                         comparison="Previous Treasury observation, 18 Dec 2026"))
    audit = pd.DataFrame(rows)
    detail = pd.read_csv(OUTPUT / "positions.csv", dtype={"contract": str}, parse_dates=["report", "released"])
    assert (detail.net == detail.long - detail.short).all()
    assert (detail[["long", "short"]].max(axis=1) <= detail.oi).all()
    assert (detail.report < detail.released).all() and (detail.released <= END).all()
    assert (detail.pctile.notna() == detail.rank_n.ge(52)).all()
    assert not detail.duplicated(["asset", "released"]).any()
    last = detail.sort_values("released").groupby("asset").tail(1).copy()
    last["age_days"] = (END - last.report).dt.days
    last = last.sort_values("asset")
    # The most recent Wednesday replaced Monday only for a weekly comparison, after publication.
    for name in ("SPX", "DXY", "EURUSD", "USDJPY", "US2Y", "US10Y"):
        x = detail[detail.asset == name].set_index("report").sort_index()
        r = x.iloc[-1]
        assert r.name == pd.Timestamp("2026-12-16") and r.released == pd.Timestamp("2026-12-18")
        pool = x.net.loc[x.index > r.name - pd.DateOffset(years=3)].drop(pd.Timestamp("2026-12-14"))
        assert len(pool) == r.rank_n
        assert r.change == r.net - pool.iat[-2]
        assert abs(r.z3 - (r.net - pool.mean()) / pool.std()) < 1e-9
        assert r.pctile == round(100 * ((pool < r.net).sum() + .5 * (pool == r.net).sum()) / len(pool), 6)
    for file, frame in (("close_check.csv", audit), ("position_check.csv", last)):
        target = WORK / file
        frame.to_csv(target, index=False, float_format="%.12g", date_format="%Y-%m-%d")
        if (CODE / file).is_file():
            assert target.read_bytes() == (CODE / file).read_bytes(), file
    print(f"{len(audit)} close checks and {len(last)} futures mappings")


if __name__ == "__main__":
    check()
