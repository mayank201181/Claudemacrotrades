"""Verify the curated public release estimate ledger. No ISM outcomes.

Run with --refresh to replay each selected row and each logged conflict by its
one-based line in the original pinned public file. The offline path reproduces
the resolution policy. The calendar, not a repost, dates every primary print.
"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from regional import KEY, TABLES, _pinned

PRIORITY = ["TE consensus", "LiveSquawk", "FirstSquawk", "MKTNews", "wallstreetcn",
            "jin10", "cls.cn", "fastbull", "Sina"]
CN_LABEL = {
    "堪萨斯联储制造业综合指数": ("M", "KC"),
    "达拉斯联储商业活动指数": ("M", "DAL"),
    "达拉斯联储制造业指数": ("M", "DAL"),
    "费城联储非制造业指数": ("S", "PHL"),
}
NUMBER = r"(-?\d+(?:\.\d+)?)"


def _chinese(row, line):
    text = line.replace(" ", "")
    name = re.search(r"美国(\d+)月(" + "|".join(CN_LABEL) + r")(.*)", text)
    assert name and CN_LABEL[name[2]] == (row.target, row.region)
    assert int(name[1]) == int(row.month[-2:])
    # Use this index only. Reports can contain several other components.
    tail = name[3].split("美国")[0]
    poll = re.search(r"预期[为值：]*" + NUMBER, tail)
    actual = re.search(r"^(?:公布|录得|为|报|：)?" + NUMBER, tail) or re.search(r"公布：?" + NUMBER, tail)
    assert actual and poll and float(actual[1]) == row.wire_actual and float(poll[1]) == row.estimate
    if row.provider == "Sina":
        assert row.source.endswith("/daily/" + row.article_day + ".txt")
        assert re.match(r"^\d{2}:\d{2}:\d{2}\|", text)
    else:
        assert row.provider in line
    return len(re.findall(r"美国\d+月" + name[2], text)) == 1


def _check_source(row):
    assert row.source.startswith("https://raw.githubusercontent.com/")
    body = _pinned("wires/" + row.sha256, row.source, row.sha256).decode("utf-8-sig")
    line = body.splitlines()[row.row - 1]
    if row.provider == "TE consensus":
        assert "Dallas Fed Manufacturing Index" in line
        entry = json.loads(body)
        [event] = [x for x in entry["sheets"]["Recent"] if x["Event"] == "Dallas Fed Manufacturing Index"]
        assert pd.Timestamp(entry["generatedAt"]) < row.release_utc and event["Actual"] == ""
        assert float(event["Consensus"]) == row.estimate and float(event["Forecast"]) != row.estimate
        assert pd.Timestamp(event["Date"] + " " + event["Time"], tz="UTC") == row.release_utc
    elif row.provider in ["FirstSquawk", "LiveSquawk"]:
        assert "@" + row.provider in line
        phrase = "NY FED SERVICES BUSINESS ACTIVITY INDEX" if row.region == "NY" else "DALLAS FED MANUFACTURING ACTIVITY"
        match = re.search(phrase + r" [A-Z]{3}: " + NUMBER + r" \(EST " + NUMBER, line.upper())
        assert match and float(match[1]) == row.wire_actual and float(match[2]) == row.estimate
    elif row.provider == "MKTNews":
        match = re.search("Kansas City Fed manufacturing composite index: " + NUMBER +
                          r" vs\. " + NUMBER + " expected", line)
        assert match and float(match[1]) == row.wire_actual and float(match[2]) == row.estimate
    else:
        assert _chinese(row, line) == (row.action != "ambiguous period")


def verify(refresh=False):
    records = pd.read_csv(TABLES / "regional_wires.csv")
    records["release_utc"] = pd.to_datetime(records.release_utc, utc=True)
    assert pd.to_datetime(records.commit_utc, utc=True).max() <= pd.Timestamp("2026-12-26 03:45Z")
    offset = pd.to_datetime(records.article_day, utc=True) - records.release_utc.dt.floor("D")
    assert offset.dt.days.isin([0, 1]).all()
    assert records.source.str.match(r"^https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/").all()
    assert records.sha256.str.fullmatch("[a-f0-9]{64}").all()
    assert records.wire_actual.isna().equals(records.provider.eq("TE consensus"))
    # Wire releases other than the retrospective Sina source have genuine
    # same-day commit times, in contrast to the embedded calendar timestamp.
    lag = pd.to_datetime(records.commit_utc, utc=True) - records.release_utc
    immediate = ~records.provider.isin(["Sina", "TE consensus"])
    assert lag[immediate].dt.total_seconds().between(0, 3 * 3600).all()
    if refresh:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(_check_source, records.itertuples(index=False)))
    records["rank"] = records.provider.map(PRIORITY.index)
    records = records.sort_values(KEY + ["rank", "commit_utc", "row"])
    result = pd.Series("alternate wire", index=records.index)
    result.loc[records.calendar_poll.notna()] = "calendar priority"
    result.loc[records.wire_actual.notna() & records.wire_actual.ne(records.calendar_actual)] = "different actual"
    # Two period labels in one dispatch, neither usable as independent evidence.
    result.loc[(records.provider == "Sina") & (records.article_day == "2016-01-26")] = "ambiguous period"
    chosen = records[result.eq("alternate wire")].drop_duplicates(KEY)
    result.loc[chosen.index] = "fill"
    assert records.action.eq(result).all()
    print(records.groupby(["target", "region", "action"]).size().to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    verify(parser.parse_args().refresh)
