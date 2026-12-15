"""Compare the overlapping strip on the vendor's hourly and daily cadences."""
import argparse
import csv
import gzip
import json
from datetime import datetime, time, timedelta
from pathlib import Path
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from hybrid.transport import get_bytes
from hybrid.market_sources import YAHOO
from itertools import groupby

NY = ZoneInfo("America/New_York")


def read(cache, ticker, start, end):
    path = cache / f"{ticker}_{start}_{end}.gz"
    if not path.exists():
        params = {"period1": int(datetime.combine(start, time(18), NY).timestamp()),
                  "period2": int(datetime.combine(end, time(17), NY).timestamp()),
                  "interval":"60m"}
        url = YAHOO+quote(ticker, safe="")+"?"+urlencode(params)
        try:
            buf = get_bytes(url, timeout=15, headers={"User-Agent":"Mozilla/5.0"})
        except (OSError, RuntimeError) as exc:
            if getattr(exc, "code", None) != 404:
                raise
            buf = b"null"
        path.write_bytes(gzip.compress(buf, mtime=0))
    body = json.loads(gzip.decompress(path.read_bytes()))
    if not body:
        return {}
    result = body["chart"]["result"][0]
    assert result["meta"]["symbol"] == ticker
    quotes = pd.DataFrame(result["indicators"]["quote"][0], index=result["timestamp"])
    assert not quotes.index.has_duplicates
    return {stamp:values for stamp, *values in quotes[["open","high","low","close"]].itertuples()}


def stamps(day):
    end = int(datetime.combine(day, time(17), NY).timestamp())
    return range(end-23*3600, end, 3600)


def signature(front, dated, day):
    """Exact matches on hourly OHLC, in order, compacted by run length."""
    def label(stamp):
        matches = [k for k,obs in dated.items() if obs.get(stamp) == front[stamp]]
        return "/".join(matches) or "?"
    return " | ".join(f"{key} x{len(list(run))}" for key,run in groupby(map(label, stamps(day))))


def candle(series, day):
    needed = stamps(day)
    slots = np.array([series.get(t, [np.nan]*4) for t in needed], dtype=float)
    valid = np.isfinite(slots).all(axis=1)
    if valid.sum() < 23:
        return None, int(valid.sum())
    o,h,l,c = slots.T
    assert ((h >= np.maximum(o,c)) & (l <= np.minimum(o,c))).all()
    return np.array([o[0],h.max(),l.min(),c[-1]]), 23


def run(root, release, table):
    raw = root/"native/raw/roll_hourly"
    raw.mkdir(exist_ok=True, parents=True)
    cutoff = pd.Timestamp(json.loads((release/"index.json").read_text())["as_of"]).date()
    for row in csv.DictReader(table.open()):
        symbol = row["vendor"]
        asset = row["asset"]
        bars = pd.read_csv(root/"tech"/(asset+".csv"), index_col="date", parse_dates=["date"])
        days = sorted(set(bars.tail(60).index.date) | {cutoff})
        begin = days[0]-timedelta(days=1)
        front = read(raw,symbol,begin,cutoff)
        prior = bars.close.shift()
        scale = np.maximum(bars.high, prior) - np.minimum(bars.low, prior)
        support = {}
        for path in sorted((root/"native/raw/futures_check").glob(symbol[:2]+"*.json.gz")):
            rec = json.loads(gzip.decompress(path.read_bytes()))
            if "error" in rec:
                continue
            leg = rec["meta"]["symbol"]
            series = read(raw,leg,begin,cutoff)
            if series:
                support[leg] = series
        for day in days:
            prev_atr = scale[scale.index.date < day].tail(20).mean()
            tail, n = candle(front,day)
            record = {"asset":asset, "day":str(day), "H1":n, "D1":day in bars.index.date}
            if tail is not None:
                if record["D1"]:
                    daily = bars.loc[str(day),["open","high","low","close"]].to_numpy()
                    diffs = (tail - daily) / prev_atr
                    record["close_delta_atr"] = diffs[-1]
                    record["max_ohlc_delta_atr"] = abs(diffs).max()
                    record["max_hl_delta_atr"] = abs(diffs[1:3]).max()
                    match = np.isclose(tail, daily, rtol=1e-8, atol=1e-10)
                    record["match_hl"] = bool(match[1:3].all())
                    record["match_ohlc"] = bool(match.all())
                record["trace"] = signature(front,support,day)
                record["D1_leg"] = row.get("leg","")
            yield record


def summarize(records):
    for asset, group in records.groupby("asset", sort=False):
        observed = group[group.D1]
        overlap = observed[observed.H1 == 23]
        last, current = observed.iloc[-1], group.iloc[-1]
        yield dict(asset=asset, daily=len(observed), complete=len(overlap),
                   matching_hl=int(overlap.match_hl.sum()), matching_ohlc=int(overlap.match_ohlc.sum()),
                   max_ohlc_delta_atr=overlap.max_ohlc_delta_atr.max(),
                   median_abs_close_delta_atr=overlap.close_delta_atr.abs().median(),
                   overlap_day=last.day, last_close_delta_atr=last.close_delta_atr,
                   last_hl_match=last.match_hl, last_d1_leg=last.D1_leg, last_h1_legs=last.trace,
                   as_of=current.day, h1_legs=current.trace)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("cache","release","roll_table","out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    if args.cache.resolve().is_relative_to(Path.cwd().resolve()):
        p.error("Never store raw inputs in the checkout")
    checks = pd.DataFrame(run(args.cache,args.release,args.roll_table))
    pd.DataFrame(summarize(checks)).to_csv(args.out,index=False,float_format="%.6g")
    print(args.out.read_text())
