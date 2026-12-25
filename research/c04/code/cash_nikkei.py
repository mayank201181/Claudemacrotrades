"""Nikkei's own daily archive, dated observations in exchange-local time."""
from __future__ import annotations
import argparse
import re
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd

INDEX = "https://indexes.nikkei.co.jp/en/nkave/archives/data"
HISTORY = "https://indexes.nikkei.co.jp/en/nkave/statistics/dataload?"


def nikkei(archive, fetch, end):
    from cash_source import request

    listing, _ = request(archive, "nikkei_index", INDEX, fetch)
    years = [int(y) for y in re.findall(rb'<option value="(\d{4})"', listing)]
    if not years:
        raise ValueError("Cannot date the Nikkei archive")
    months = pd.period_range(str(min(years)), pd.Timestamp(end), freq="M")
    frames = []
    for month in months:
        url = HISTORY + urlencode(dict(list="daily", year=month.year, month=month.month))
        body, _ = request(archive, "nikkei_" + month.strftime("%Y%m"), url, fetch)
        table = re.findall(r"<tr>(.*?)</tr>", body.decode(), flags=re.S)
        rows = [re.findall(r"<td>(.*?)</td>", row, flags=re.S) for row in table]
        df = pd.DataFrame([r for r in rows if len(r) == 5], columns=["date", "open", "high", "low", "close"])
        if df.empty:
            if month.year == min(years) and not frames:
                continue
            raise ValueError("Nikkei archive missing " + str(month))
        df.index = pd.to_datetime(df.pop("date"), format="%b/%d/%Y")
        if not (df.index.to_period("M") == month).all():
            raise ValueError("Nikkei archive month mismatch")
        frames.append(df.replace(",", "", regex=True).apply(pd.to_numeric, errors="coerce"))
    result = pd.concat(frames).sort_index()
    if not result.index.is_unique or result.close.isna().any():
        raise ValueError("Invalid Nikkei archive")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("end", type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    frame = nikkei(**vars(p.parse_args()))
    print(frame.index.min(), frame.index.max(), len(frame), "weekend sessions", (frame.index.weekday >= 5).sum())
