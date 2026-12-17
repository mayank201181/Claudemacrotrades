"""Optional public-source checks. Run from the repository root with C07_CACHE
pointing to the unpacked technicals-data and technicals-h4-data branches in
technicals/ and technicals-h4/ respectively. Hourly inputs stay in memory.
"""
from datetime import timedelta
import json
import os
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from technicals import h4

CACHE = Path(os.environ["C07_CACHE"])
INDEX = json.loads((CACHE / "technicals/indicators.json").read_bytes())
H4 = json.loads((CACHE / "technicals-h4/h4.json").read_bytes())


def calendar():
    # Independent cut at the NY roll, Tokyo bell and US cash close.
    cut = pd.Timestamp(H4["generated_utc"])
    print("G1-12", cut.isoformat())
    for asset_id, zone, hour, minute in (("EURUSD", "America/New_York", 17, 0),
                                         ("SPX", "America/New_York", 16, 0),
                                         ("N225", "Asia/Tokyo", 15, 30)):
        asset = next(a for a in INDEX["assets"] if a["id"] == asset_id)
        sym = h4.ticker(asset_id)
        tape, last, name = h4.hourly(sym)
        with patch.object(h4, "hourly", return_value=(tape, last, name)):
            row = h4.one(asset, cut)
        y = row["calendar_year"]
        grid_end = pd.Timestamp(row["last_bar_end_utc"])
        end = tape.index[tape.index + timedelta(hours=1) <= grid_end][-1].tz_convert(zone)
        day = end.normalize().tz_localize(None)
        if hour == 17 and end.hour >= 17:
            day += timedelta(days=1)
        target = day - pd.DateOffset(years=1)
        # Standard bells only: explicitly fail if the pinned cut has changed
        # to a holiday, an early close or an unverified anchor.
        bell = pd.offsets.BDay().rollback(target).tz_localize(zone).replace(hour=hour, minute=minute)
        assert y["start"] == str(bell.date()) and y["days"] == (day.date() - bell.date()).days
        left = tape.loc[tape.index < bell].iloc[-1]
        assert left.name + timedelta(hours=1) >= bell
        move = tape.loc[end, "close"] - left["close"]
        assert y["direction"] == ("bull" if move > 0 else "bear" if move < 0 else "neutral")
        assert (row["bars"] > 1512) == (y["fixed"] is not None)
        print(asset_id, y["start"], y["end"], y["observed"], "/", y["scheduled"], "disagreement", y["disagrees"])


def sensitivity():
    # Reconstruct every dropped-family score from directional states only.
    from scripts.deskpack import deskpack
    from technicals import feeds, indicator_publish as pub
    from technicals.publish import encoded

    studies = INDEX["studies"]
    shards = {s["id"]:json.loads((CACHE / "technicals/indicator-studies" / (s["id"]+".json")).read_bytes())
              for s in studies}
    assert all(row["build_id"] == INDEX["build_id"] for row in shards.values())
    checks = 0
    for a in INDEX["assets"]:
        asset = a["id"]
        a["underlying"] = feeds.YAHOO.get(asset, asset)
        cells = {k:doc["rows"][asset] for k,doc in shards.items()}
        for tf in ("D", "W"):
            result = pub.confluence(cells, tf)
            assert all(result[k] == value for k,value in INDEX["confluence"][tf][asset].items())
            for name, pair in result["without_family"].items():
                states = [cells[s["id"]][tf][1] for s in studies if s["family"] != name]
                total = states.count("bull") + states.count("bear")
                net = states.count("bull") - states.count("bear")
                assert pair == ([net, round(net * 100 / total, 1)] if total else None)
                checks += 1
            INDEX["confluence"][tf][asset] = result
    assert len(encoded(INDEX)) < pub.LIMIT
    when = pd.Timestamp(INDEX["snapshot_utc"]).tz_convert("Asia/Singapore").date()
    with patch.object(deskpack, "get", return_value=INDEX):
        digest = deskpack.technical_checks(when)
    assert "D " in digest and "W " in digest and len(digest) < 256
    print("G1-13", checks, "scores verified", digest)
    current = {k:r for k,r in H4["assets"].items() if r["current"] and k not in {"USDTRY","USDHKD"}}
    for left, right in (("GOLD_FUT","XAUUSD"),("SILVER_FUT","XAGUSD")):
        assert current[left]["source"] == current[right]["source"]
        assert current[left]["confluence"] == current[right]["confluence"]
        assert current[left]["last_bar_end_utc"] == current[right]["last_bar_end_utc"]
        assert feeds.YAHOO.get(left, left) != feeds.YAHOO.get(right, right)
    print(H4["generated_utc"], len(current), "rows", len({r["source"] for r in current.values()}), "distinct 4H sources")


if __name__ == "__main__":
    calendar()
    sensitivity()
