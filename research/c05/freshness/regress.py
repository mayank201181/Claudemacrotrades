"""Offline normalized fixtures for the baseline and corrected clocks. Never output prices."""

import csv
import datetime as dt
import gzip
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import exchange_calendars as xc
import pandas as pd
from scripts.trendlabels import trendlabels as tl
from technicals import feeds


def sessions(path, assets, cache):
    rows = []
    with path.open() as f:
        for entry in csv.DictReader(f):
            if not entry["calendar"]:
                continue
            a = assets[entry["asset"]]
            start, end = pd.Timestamp(entry["first"]), pd.Timestamp(entry["last"])
            bdays = pd.bdate_range(start, end)
            cal = xc.get_calendar(
                entry["calendar"], start=start - pd.Timedelta(days=10), end=end + pd.Timedelta(days=10)
            )
            actual = bdays.intersection(cal.sessions)
            model = bdays[bdays.map(lambda d: tl.is_session(a, d.date()))]
            with (cache / (a["id"] + ".csv")).open() as bars:
                dates = {r["date"] for r in csv.DictReader(bars)}
            skipped = actual.difference(model).strftime("%Y-%m-%d").tolist()
            rows.append(
                dict(
                    asset=a["id"],
                    calendar=entry["calendar"],
                    opens_skipped=len(actual.difference(model)),
                    closures_expected=len(model.difference(actual)),
                    skipped=skipped,
                    skipped_with_bar=sorted(set(skipped) & dates),
                    expected=model.difference(actual).strftime("%Y-%m-%d").tolist(),
                )
            )
    return rows


def test_rate_clock(assets, when):
    sample = [assets["UST10Y"], assets["JGB10Y"]]
    marker = "synthetic-sensitive-provider-value"

    def fetch(a, *args):
        if a == sample[-1]:
            raise ValueError(marker)
        # Deliberately include a future observation. Keep the generated shape scale-free.
        return (
            [(when.date() - dt.timedelta(days=i), 200 - i, None, None) for i in range(170, -2, -1)],
            "fixture",
            None,
        )

    with patch.object(tl, "ASSETS", sample), patch.object(tl, "fetch", fetch):
        out = tl.public_view(tl.build(when))
        assert len(out["rows"]) == 1
        r = out["rows"][0]
        return dict(
            expected=r["expected"],
            last=r["last_date"],
            future_and_fresh=not r["stale"] and r["last_date"] > r["expected"],
            exception_detail_leaked=marker in json.dumps(out),
        )


def cache_check(when):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        path = root / "raw" / "yahoo_hour" / "EURUSD" / "fixture.json.gz"
        path.parent.mkdir(parents=True)
        times = [int(when.floor("h").timestamp()) + i * 3600 for i in (-1, 0)]
        body = dict(
            timestamp=times,
            indicators=dict(quote=[dict.fromkeys(feeds.OHLC, [1, 1])]),
            meta=dict(symbol="EURUSD=X", exchangeTimezoneName="Europe/London"),
        )
        path.write_bytes(gzip.compress(json.dumps({"chart": {"result": [body]}}).encode()))
        path.with_suffix("").with_suffix(".fetched").write_text(str(int(when.timestamp())))
        frame, _ = feeds.yahoo_frame("EURUSD", root, True)
        return dict(validated=len(frame), forming_in_cache=frame.index[-1] + pd.Timedelta(hours=1) > when)


def fx_cut(assets, when):
    ticks = [int(when.floor("h").timestamp()) + i * 3600 for i in range(-24, 0)]
    body = dict(
        timestamp=ticks,
        indicators=dict(quote=[dict.fromkeys(feeds.OHLC, [1] * 24)]),
        meta=dict(symbol="EURUSD=X", exchangeTimezoneName="Europe/London", dataGranularity="1h"),
    )
    with patch.object(tl, "http", return_value=json.dumps({"chart": {"result": [body]}}).encode()):
        hour = tl.yahoo_fx_ny("EURUSD=X", when)[0][-1][0]
        exp = tl.expected_session(assets["EURUSD"], when)
        return dict(expected=str(exp), accepted=str(hour), ahead_of_expected=hour > exp)


if __name__ == "__main__":
    stamp = pd.Timestamp(json.loads(Path(sys.argv[1]).read_bytes())["snapshot_utc"])
    assets = {a["id"]: a for a in tl.ASSETS}
    print(
        json.dumps(
            dict(
                as_of=stamp.isoformat(),
                calendar=sessions(Path(sys.argv[2]), assets, Path(sys.argv[3])),
                rates=test_rate_clock(assets, stamp),
                fx=fx_cut(assets, stamp),
                cache=cache_check(stamp),
            ),
            indent=2,
        )
    )
