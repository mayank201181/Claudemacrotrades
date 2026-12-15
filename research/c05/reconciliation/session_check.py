"""Independent session coverage and close-slot diagnostics. No source levels emitted."""
import argparse
import datetime as dt
import json
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import numpy as np
import pandas as pd

from collect_tl1 import load_publisher
from tl1_check import NY, expected, read_bars

MARKETS = dict(SPX="XNYS", NDX="XNYS", AS51="XASX", NKY="XTKS", TWSE="XTAI", SX5E="XETR",
               KOSPI="XKRX", HSI="XHKG", HSCEI="XHKG", NIFTY="XBOM", CSI300="XSHG",
               BRENT="CMES", DXY="ICE", WTI="CMES", NATGAS="CMES", GOLD="CMES", SILVER="CMES", COPPER="CMES")


def hourly(raw, frame):
    t = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert(NY)
    q = pd.DataFrame(raw["indicators"]["quote"][0], index=t).sort_index()
    q = q.loc[q.close.gt(0) & np.isfinite(q.close)].copy()
    ny = q.index.tz_localize(None)
    sessions = (ny + pd.Timedelta(hours=7)).normalize()
    # The baseline moves weekend prints into Monday.
    sessions += pd.to_timedelta(np.maximum(0, 7 - sessions.weekday) * (sessions.weekday >= 5), unit="D")
    q["d"] = sessions.strftime("%Y-%m-%d")
    q["full"] = (ny.hour == 16) & (ny.minute == 0) & (ny.weekday < 5)
    q["weekend"] = (ny.weekday == 5) | ((ny.weekday == 6) & (ny.hour < 17)) | ((ny.weekday == 4) & (ny.hour >= 17))
    q["high"] = q.high.where(q.high.gt(0), q.close)
    q["low"] = q.low.where(q.low.gt(0), q.close)
    candles = q.groupby("d").agg(dict(high="max", low="min", close="last", full="max", weekend="max"))
    grouped = candles.loc[frame.index]
    strict = q[~q.weekend].groupby("d").agg(dict(high="max", low="min", close="last")).reindex(frame.index)
    last = q[q.d == frame.index[-1]].index.max()
    valid = q.loc[q.d.isin(frame.index)]
    counts = valid.index.hour[~valid.d.duplicated(keep="last")]
    cols = ["high", "low", "close"]
    return dict(no_final_hour=int((~grouped.full).sum()), weekend_print=int(grouped.weekend.sum()),
                latest_complete=bool(grouped.full.iloc[-1]), min_valid_hours=int(q.groupby("d").size().loc[frame.index].min()),
                last_hour=last.strftime("%H:%M"), earliest_last_hour=int(counts.min()),
                weekend_hlc_changes=int((strict != grouped[cols]).any(axis=1).sum()),
                independent_hlc_diffs=int((grouped[cols] != frame[cols]).any(axis=1).sum()))


def exchange(a, x):
    cal = MARKETS[a["id"]]
    start, end = [pd.Timestamp(d) for d in [x.index[0], x.index[-1]]]
    schedule = xc.get_calendar(cal, start=start - pd.Timedelta(days=10), end=end + pd.Timedelta(days=10)).sessions
    days = pd.bdate_range(start, end)
    tz = ZoneInfo(a["tz"])
    check = [d for d in days if expected(a, d.to_pydatetime().replace(hour=20, tzinfo=tz), d.date().isoformat())[0] == d.date().isoformat()]
    return dict(calendar=cal, open_skipped=len(days.intersection(schedule).difference(check)),
                closed_expected=len(pd.DatetimeIndex(check).difference(schedule)))


def run(repo, cache, out):
    tl = load_publisher(repo)
    raw = {}
    for file in (cache/"raw").glob("*.json"):
        params = urllib.parse.urlsplit(json.loads(file.read_text())["url"])
        if "/chart/" in params.path:
            raw[urllib.parse.unquote(params.path.split("/")[-1])] = file.with_suffix("")
    rows = []
    for a in tl.ASSETS:
        name = a["id"]
        frame = read_bars(cache / f"{name}.csv").tail(60)
        assert len(frame) == 60
        details = dict(asset=name, first=frame.index[0], last=frame.index[-1], n=len(frame),
                       outside_close=int(((frame.close > frame.high) | (frame.close < frame.low)).sum()))
        if name in MARKETS:
            details.update(exchange(a, frame))
        if a["sym"] in raw:
            r = json.loads(raw[a["sym"]].read_text())["chart"]["result"][0]
            if a["src"] == "yahoo_fx":
                details.update(hourly(r, frame))
            else:
                zone = ZoneInfo(r["meta"].get("exchangeTimezoneName") or a["tz"])
                stamp = dt.datetime.fromtimestamp(r["meta"]["regularMarketTime"], zone)
                latest = r["indicators"]["quote"][0]["close"][-1]
                details.update(quote_local=stamp.isoformat(timespec="minutes"),
                               latest_close_missing=latest is None,
                               meta_used=latest is None and frame.index[-1] == stamp.date().isoformat())
        rows.append(details)
    pd.DataFrame(rows).to_csv(out/"sessions.csv", index=False, float_format="%d")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "cache", "out"]:
        p.add_argument("--" + key, required=True, type=Path)
    run(**vars(p.parse_args()))
