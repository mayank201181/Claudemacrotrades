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


if __name__ == "__main__":
    calendar()
