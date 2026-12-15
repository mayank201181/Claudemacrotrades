"""Cross-check equal dates on daily and hourly charts. Report counts, dates and relative errors only."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scripts.trendlabels import trendlabels as tl
from technicals import feeds

from clock_probe import call


def inspect(s, cut):
    checked = {"asset": s, "as_of": pd.Timestamp.now(tz="UTC").isoformat()}
    try:
        hours, _ = call(s, "60m", cut, days=9)
        daily, _ = call(s, "1d", cut, days=9)
        stamp = pd.to_datetime(hours.index, utc=True).astype("datetime64[ns, UTC]").asi8 // 10**9
        wire = dict(
            meta=dict(symbol=feeds.yahoo_ticker(s), dataGranularity="1h"),
            timestamp=stamp.tolist(),
            indicators={"quote": [hours.to_dict("list")]},
        )
        valid = daily.dropna().loc[lambda x: (x.index.weekday < 5) & (x.index.date < cut.date())]
        for day, row in valid.iloc[-4:].iterrows():
            actual = tl.completed_overnight(wire, feeds.yahoo_ticker(s), day.date(), cut)
            d = {"observed": actual is not None}
            if actual:
                d.update(
                    max_difference_bp=round(float(np.abs(row / actual - 1).max()) * 1e4, 5),
                    matches=dict(zip(feeds.OHLC, np.isclose(row, actual, rtol=1e-8, atol=1e-10).tolist())),
                )
            checked[str(day.date())] = d
    except Exception as exc:
        checked["error"] = type(exc).__name__
    return checked


if __name__ == "__main__":
    cut = (
        pd.Timestamp(json.loads(Path(sys.argv[1]).read_bytes())["snapshot_utc"])
        .tz_convert("America/New_York")
        .floor("h")
    )
    with ThreadPoolExecutor(3) as pool:
        print(json.dumps(list(pool.map(lambda s: inspect(s, cut), ["DXY", *feeds.FUTURES])), indent=2))
