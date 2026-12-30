"""Audit only the two remaining spot gaps, after grading. Never change the frozen votes."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ("https://raw.githubusercontent.com/marounnader993-coder/gym-market-data/"
        "16ee81c293acdc69b5c3f9f333938c8ac5ce2d43/histdata/xagusd/")
PINS = {2019: "f41f752ae8ea5aa57c19a3de7d103d1f3a2f6ee8bd49aae9682fd22698814324",
        2026: "f7a20f68b5ffec109f9e8315fa27484e93e8fa118542608b5ae785bcb731029b"}


def main():
    events = pd.read_csv(ROOT/"gold_cross.csv", parse_dates=["date"])
    gaps = events[events.silver_bp.isna() & events.silver_supplement_bp.isna()]
    assert gaps.date.dt.strftime("%F").tolist() == ["2019-02-01","2026-12-01"]
    rows = []
    for date in gaps.date:
        name = f"xagusd_{date.year}.csv.gz"
        path = ROOT/".cache"/"gold"/name
        url = BASE+name
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with urlopen(url,timeout=50) as f:
                path.write_bytes(f.read())
        assert sha256(path.read_bytes()).hexdigest() == PINS[date.year]
        bars = pd.read_csv(path)
        # Source metadata identifies UTC open labels. HistData bid candles supply no trade volume.
        ix = pd.DatetimeIndex(pd.to_datetime(bars.timestamp_ms_utc, unit="ms", utc=True))
        bars.index = ix.tz_convert("America/New_York").tz_localize(None) + pd.Timedelta(minutes=1)
        ok = (bars.low.gt(0) & bars.open.between(bars.low,bars.high)
              & bars.close.between(bars.low,bars.high) & ~bars.index.duplicated(keep=False))
        stamps = pd.date_range(date+pd.Timedelta(hours=10),periods=31,freq="min")
        px = bars.loc[ok,"close"].reindex(stamps)
        row = {"date":date, "last_bar_end_ny":bars.index.max(), "complete_marks":px.count(),
               "entry":px.iloc[0], "exit":px.iloc[-1],
               "xag_bp":(px.iloc[-1]/px.iloc[0]-1)*1e4 if px.notna().all() else None,
               "url":url, "sha256":PINS[date.year]}
        rows.append(row)
    pd.DataFrame(rows).to_csv(ROOT/"gold_silver_gaps.csv", index=False, float_format="%.8f")


if __name__ == "__main__":
    main()
