"""All-market release transition. Report only calendars and aggregate test results.

Run from the CFTC fixes checkout, pointing to this script in the audit checkout.
The default switches historical official observations into two synthetic dates.
--actual instead requests reports only after their scheduled publication time.
"""
import argparse
import contextlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path.cwd()))
from cftc_live import build as builder
import recompute as independent

HERE = Path(__file__).resolve().parent
FIRST = builder.SEMIWEEKLY_FROM
SECOND = FIRST + timedelta(days=2)
PIN = independent.AS_OF


def official(cut):
    with patch.object(independent, "AS_OF", cut):
        with ThreadPoolExecutor(max_workers=3) as pool:
            book = dict(zip(independent.DATA, pool.map(independent.pull, independent.DATA)))
    for family, frames in book.items():
        assert frames, "source_blocked " + family
        mapped = {r["code"] for r in independent.TABLE["rows"] if family in ("legacy", r["report"])}
        assert set(frames) == mapped
    return book


def move(source, mark, offset):
    for frames in source.values():
        for frame in frames.values():
            # Dates are synthetic. Reuse prior public observations without assuming
            # an unreported change or creating artificial market levels.
            row = frame.loc[:PIN].iloc[offset].copy()
            frame.loc[pd.Timestamp(mark)] = row


def replay(frames, cut):
    end = cut.isoformat()
    dates = {}
    clipped = {}
    for family, values in frames.items():
        clipped[family] = {code:f.loc[:end] for code,f in values.items()}
        dates[family] = sum(t.index[-1] == pd.Timestamp(cut) for t in clipped[family].values())
    result = dict(report=end, released=builder.release_utc(cut).isoformat(), dated_contracts=dates)
    if not all(dates.values()):
        return {**result, "state":"not available in all three feeds"}

    def fetch(report, codes):
        frame = pd.concat([clipped[report][code] for code in sorted(codes)]).reset_index()
        frame[builder.DATE] = frame[builder.DATE].dt.strftime("%Y-%m-%d")
        return frame

    with TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()), patch.object(builder,"fetch",fetch):
        builder.build(out)
        table, hist = (json.loads((Path(out)/name).read_text()) for name in ("cftc.json","hist.json"))
    assert table["meta"]["report_date"] == end and table["meta"]["cadence"] == "semiweekly"
    for row in table["rows"]:
        days = pd.DatetimeIndex(hist[row["key"]]["d"])
        assert days.to_period("W-SUN").is_unique and days[-1] == pd.Timestamp(row["d"])
    # The independent calculation includes separate gross, net, OI, percentile,
    # last-report change, seven-day change, z, flow z and all 260 history slots.
    with contextlib.redirect_stdout(io.StringIO()), patch.multiple(independent, TABLE=table, HIST=hist,
            AS_OF=end, pull=lambda family:clipped[family]):
        checked, wrong = independent.main()
    groups = [g for row in table["rows"] for g in row["g"].values()]
    assert not wrong, dict(wrong)
    return {**result, "state":"checked", "checks":sum(checked.values()), "mismatches":sum(wrong.values()),
            "markets":len(hist), "groups":len(groups), "distinct_week_and_last":sum(
                g["chg"] != g["chg_last"] and g["chg"] is not None for g in groups),
            "separate_previous_date":sum(r["prev"] != r["wk_ago"] for r in table["rows"] if r["wk_ago"]),
            "retained_first_date":sum(FIRST.isoformat() in t["d"] for t in hist.values()),
            "latest_observation_count":sum(t["d"][-1] == end for t in hist.values()),
            "lagging_markets":len(table["meta"]["lagging"])}


def main(actual):
    now = datetime.now(timezone.utc)
    released = [d for d in (FIRST, SECOND) if builder.release_utc(d) <= now]
    book = official(released[-1].isoformat() if actual and released else PIN)
    result = dict(checked_utc=now.isoformat(timespec="seconds"), history_cut=PIN,
                  mode="published" if actual else "synthetic dates, historical observations", results=[])
    for i, cut in enumerate((FIRST, SECOND)):
        if actual and cut not in released:
            result["results"].append(dict(report=cut.isoformat(),state="not due",released=builder.release_utc(cut).isoformat()))
            continue
        if not actual:
            move(book, cut, -3+i)
        item = replay(book, cut)
        if not actual:
            assert item["latest_observation_count"] == len(builder.MARKETS)
            assert item["retained_first_date"] == (len(builder.MARKETS) if i==0 else 0)
            assert item["groups"] == 5*len(builder.MARKETS)
            assert item["separate_previous_date"] == (0 if i==0 else len(builder.MARKETS))
        result["results"].append(item)
    print(json.dumps(result, indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--actual", action="store_true")
    main(parser.parse_args().actual)
