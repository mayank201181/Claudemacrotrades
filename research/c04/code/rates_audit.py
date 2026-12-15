"""Validate only quote integrity, source receipts and availability metadata."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import html
import json
import re
import unicodedata

import numpy as np
import pandas as pd

import rates_source as rates


def _notice(raw, key, codec="utf-8"):
    path = raw / "probe" / key
    item = json.loads(path.with_suffix(".json").read_text())
    body = path.read_bytes()
    assert item["status"] == 200 and item["sha256"] == sha256(body).hexdigest()
    txt = html.unescape(re.sub("<.*?>", " ", body.decode(codec)))
    return " ".join(unicodedata.normalize("NFKC", txt).split())


def clocks(raw):
    """Optional cross-check on the original capture of the official notices."""
    launch = _notice(raw, "p220226")
    change = _notice(raw, "p230729", "cp932")
    extended = _notice(raw, "p220623")

    def dated(t, field):
        # These releases use the Heisei era.
        year = 1988 + int(re.search(r"平成(\d+)年", t).group(1))
        month, day = re.search(field, t).groups()
        return pd.Timestamp(year, int(month), int(day))

    assert dated(launch, r"本年(\d+)月(\d+)日") == rates.JP_LAUNCH
    assert dated(change, r"(\d+)月(\d+)日以降は午前") == rates.JP_NEW_TIME
    assert dated(extended, r"平成\d+年(\d+)月(\d+)日") == rates.JP_EARLIER_ARCHIVE
    assert "平成14年8月1日" in launch and "データを追加" in extended
    assert "翌営業日午前11時" in launch and "午前9時30分" in change
    uk = _notice(raw, "uk_methods")
    vintage = re.search("described in an article in the November ([0-9]{4})", uk)
    assert int(vintage[1]) + 1 == rates.UK_BOUNDARY.year and "all data have been re-estimated" in uk
    policy = _notice(raw, "uk_qa")
    assert "noon on the following business day" in policy
    assert "Friday 18 December" in policy and "4 January 2027" in policy
    assert "3:30 PM" in _notice(raw, "us_schedule")
    print("Dates and availability conventions checked against the archived official notices")


def audit(raw, target, cutoff, evidence=False):
    if evidence:
        clocks(raw)
    sources = pd.read_csv(target / "sources_rates.csv")
    for r in sources.itertuples():
        assert sha256((raw / r.path).read_bytes()).hexdigest() == r.sha256
    ledger = pd.read_csv(target / "coverage_rates.csv").set_index("asset")
    assert ledger.index.is_unique and set(ledger.index) == set(rates.NAMES)
    prices = {}
    for name, row in ledger.iterrows():
        bars = pd.read_csv(target / "bars" / f"{name}.csv", float_precision="round_trip",
                           parse_dates=["date", "cut_utc", "available_utc"], index_col="date")
        assert len(bars) == row.n and np.isfinite(bars.close).all()
        assert bars.index.is_unique and bars.index.is_monotonic_increasing
        assert bars[["open", "high", "low"]].isna().all().all()
        assert bars.index[0].date().isoformat() == row["first"]
        assert bars.index[-1].date().isoformat() == row["last"]
        missing = bars.available_utc.isna()
        assert (missing == ((name == "UK10Y") & (bars.index < rates.UK_BOUNDARY))).all()
        observed = bars.loc[~missing]
        assert (observed.cut_utc <= observed.available_utc).all() and (observed.available_utc <= cutoff).all()
        assert (bars.index.weekday < (6 if name == "JP10Y" else 5)).all()
        if name == "JP10Y":
            dates = bars.available_utc.dt.tz_convert("Asia/Tokyo").dt.tz_localize(None).dt.normalize()
            assert (dates[bars.index < rates.JP_ORIGINAL_START] == rates.JP_EARLIER_ARCHIVE).all()
            original = (bars.index >= rates.JP_ORIGINAL_START) & (bars.index < rates.JP_LAUNCH)
            assert (dates[original] == rates.JP_LAUNCH).all()
            print("MOF Saturday observations", (bars.index.weekday == 5).sum())
        prices[name] = bars.close
    assert (prices["US10Y"] - prices["US2Y"]).dropna().equals(prices["US2Y10Y"])
    print("Valid direct observations and simultaneous US slope on every common date")
    with TemporaryDirectory(dir=raw.parent) as tmp:
        twin = Path(tmp)
        with patch("socket.socket.connect", side_effect=AssertionError("HTTP during replay")):
            rates.build(raw, twin, cutoff, fetch=False)
        files = sorted(p.relative_to(twin) for p in twin.rglob("*.csv"))
        for path in files:
            assert (twin / path).read_bytes() == (target / path).read_bytes(), path
        checksum = sha256(b"".join((twin / path).read_bytes() for path in files)).hexdigest()
        print(f"Offline rebuild matched {len(files)} files, SHA256 {checksum}")


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--evidence", action="store_true")
    audit(**vars(p.parse_args()))
