"""Exercise the shared post-fix hourly guard on the six release-day tapes.

Run with the audit-fixes checkout first on PYTHONPATH. Keep the raw archive local.
"""
import argparse
import copy
import csv
import gzip
import json
from datetime import datetime, time, timedelta
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from hybrid.transport import get_bytes
from scripts.trendlabels.trendlabels import NY, checked_overnight, completed_overnight, hourly_url


def read(cache, ticker, day):
    url = hourly_url(ticker, day)
    path = cache / f"{ticker}_{sha256(url.encode()).hexdigest()[:16]}.gz"
    if not path.exists():
        buf = get_bytes(url, timeout=15, headers={"User-Agent":"Mozilla/5.0"})
        path.write_bytes(gzip.compress(buf, mtime=0))
    return json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]


def run(root, release, overlap):
    raw = root/"native/raw/roll_guard"
    raw.mkdir(exist_ok=True, parents=True)
    day = pd.Timestamp(json.loads((release/"index.json").read_text())["as_of"]).date()
    now = datetime.combine(day, time(17), NY) + timedelta(minutes=15)
    contracts = pd.read_csv(overlap.with_name("futures_rolls.csv")).set_index("asset").vendor
    for row in csv.DictReader(overlap.open()):
        asset = row["asset"]
        symbol = contracts[asset]
        bars = pd.read_csv(root/"tech"/(asset+".csv"), index_col="date")
        h, l = bars.loc[row["overlap_day"],["high","low"]]
        prior = pd.Timestamp(row["overlap_day"]).date(), float(h), float(l)
        tape = read(raw,symbol,day)
        expected = row["last_hl_match"] == "True" and row["h1_legs"] == row["last_d1_leg"] + " x23"

        def dated(symbol):
            return read(raw, symbol, day)

        def wrong_slot(symbol):
            other = copy.deepcopy(dated(symbol))
            ts = int((now-timedelta(minutes=75)).timestamp())
            pos = other["timestamp"].index(ts)
            close = other["indicators"]["quote"][0]["close"]
            close[pos] = np.nextafter(close[pos], np.inf).item()
            return other

        unguarded = completed_overnight(tape, symbol, day, now)
        guarded, why = checked_overnight(tape, symbol, day, now, prior, dated)
        pre_cut = checked_overnight(tape, symbol, day, now-timedelta(minutes=16), prior, dated)[0]
        wrong = checked_overnight(tape, symbol, day, now, prior, wrong_slot)[0]
        assert not pre_cut and not wrong
        assert expected == bool(guarded)
        if guarded:
            assert guarded == unguarded
        yield dict(asset=asset, as_of=day, complete=bool(unguarded), expected=expected,
                   accepted=bool(guarded), before_close=bool(pre_cut),
                   wrong_slot=bool(wrong), guard_note=why)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("cache","release","overlap","out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    if args.cache.resolve().is_relative_to(Path.cwd().resolve()):
        p.error("Never store raw inputs in the checkout")
    pd.DataFrame(run(args.cache,args.release,args.overlap)).to_csv(args.out,index=False)
    print(args.out.read_text())
