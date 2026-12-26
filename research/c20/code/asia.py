"""Dated Japan production and retail inputs plus China's weekly logistics survey.

This module constructs ex-ante inputs only. No target outcomes enter their values.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from krin import get_investing

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
MOT_COMMIT = "cf5e3652886ab5afa852f9a3b3fcbb39a0e1df76"
MOT_URL = ("https://raw.githubusercontent.com/chengxdadp/china-logistics-pulse/"
           + MOT_COMMIT + "/data/logistics.db")
MOT_SHA = "0d357558c4b53dd0914a73c4cc29fdd016d18bcc6f7fcc980c495860ec3cae21"
METRICS = ("rail", "trucks", "port", "containers")
COLUMNS = ["series", "time_utc", "period", "actual", "consensus", "source"]


def _jp() -> pd.DataFrame:
    """The plan released with month t−1 output targets t, even in old labels."""
    raw = get_investing()
    ff = pd.read_csv(CACHE / "ff.csv", header=None, usecols=[0, 1, 3])
    ff = ff[ff[1] == "JPY"].copy()
    ff[0] = pd.to_datetime(ff[0], utc=True)
    parts = []
    for name, label, joint, shift in [
        ("jp_meti1", "Industrial Production forecast 1m ahead", "Prelim Industrial Production m/m", 0),
        ("jp_exports", "Exports (YoY)", "Trade Balance", 1),
    ]:
        a = raw.loc[(raw.Currency == "JPY") & raw.Event.str.startswith(label, na=False)].copy()
        release = pd.to_datetime(a.DateTime, utc=True) + pd.Timedelta(hours=4)
        # Use the later of the two recorded times. No comparison of outcomes.
        joint_times = pd.DatetimeIndex(ff.loc[ff[3] == joint, 0])
        idx = joint_times.get_indexer(release, method="nearest", tolerance=pd.Timedelta(minutes=15))
        if (idx < 0).any():
            raise ValueError(f"Unverified {name} calendar date")
        checked = pd.Series(joint_times[idx], index=a.index)
        a["time_utc"] = release.where(release >= checked, checked)
        local = a.time_utc.dt.tz_convert("Asia/Tokyo").dt.tz_localize(None)
        a["period"] = (local.dt.to_period("M") - shift).astype(str)
        a["series"] = name
        a["actual"] = a.Actual.str.rstrip("%").astype(float)
        a["consensus"] = a.Forecast.str.rstrip("%").astype(float)
        a["source"] = "Investing 6e6b463 • " + ("METI" if shift == 0 else "MoF")
        parts.append(a[COLUMNS])
    staged = pd.read_csv(CACHE / "nonus.csv")
    names = {"Industrial Production Forecast 1 Month Ahead": "jp_meti1",
             "Exports YoY": "jp_exports", "Chain Store Sales YoY": "jp_chain"}
    b = staged.loc[(staged.country == "JP") & staged.title.isin(names) & staged.actual.notna()].copy()
    b["series"] = b.title.map(names)
    b["time_utc"] = pd.to_datetime(b.date, utc=True)
    b["period"] = pd.to_datetime(b.period.str.replace(".", "", regex=False),
                                 format="%b %Y").dt.strftime("%Y-%m")
    b["consensus"] = b.forecast.astype(float)
    b["source"] = "TV 456d79b • " + b.source
    return pd.concat(parts + [b[COLUMNS]], ignore_index=True)


def _pinned(name, url, sha) -> bytes:
    path = CACHE / "asia" / name
    if path.exists():
        data = path.read_bytes()
    else:
        session = requests.Session()
        retry = Retry(total=4, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
        session.mount("https://", HTTPAdapter(max_retries=retry))
        res = session.get(url, timeout=45)
        res.raise_for_status()
        data = res.content
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"Unexpected digest for {name}")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


def _weekly_records(data: bytes):
    """Read a pinned public binary archive as bytes. No database engine or queries.

    The weekly records occupy the children of page 2, each wholly on a leaf.
    File format, sections 1.6 & 2.1 at https://sqlite.org/fileformat.html.
    """
    def uint(buf, pos, length):
        return int.from_bytes(buf[pos:pos + length], "big")

    def cell(page, offset):
        def varint():
            nonlocal offset
            v = 0
            while True:
                byte = page[offset]
                offset += 1
                v = (v << 7) + (byte & 127)
                if byte < 128:
                    return v

        size = varint()
        varint()  # row identifier
        end = offset + size
        header_end = offset + varint()
        kinds = []
        while offset < header_end:
            kinds.append(varint())
        fields = []
        for kind in kinds:
            if kind in (0, 8, 9):
                val = {0: None, 8: 0, 9: 1}[kind]
            elif 1 <= kind <= 6:
                width = (1, 2, 3, 4, 6, 8)[kind - 1]
                val = int.from_bytes(page[offset:offset + width], "big", signed=True)
                offset += width
            elif kind == 7:
                val = struct.unpack_from(">d", page, offset)[0]
                offset += 8
            elif kind >= 13 and kind % 2:
                width = (kind - 13) // 2
                val = page[offset:offset + width].decode("utf-8")
                offset += width
            else:
                raise ValueError("Unknown data type")
            fields.append(val)
        if offset != end or len(fields) != 26:
            raise ValueError("Unexpected layout in weekly archive")
        return fields

    size = uint(data, 16, 2)
    root = data[size:2 * size]
    pointers = struct.unpack_from(f">{uint(root, 3, 2)}H", root, 12)
    for number in [uint(root, off, 4) for off in pointers] + [uint(root, 8, 4)]:
        page = data[(number - 1) * size:number * size]
        if page[0] != 13:
            raise ValueError("Expected a leaf")
        for offset in struct.unpack_from(f">{uint(page, 3, 2)}H", page, 8):
            yield cell(page, offset)


def _cn() -> pd.DataFrame:
    weeks = {}
    for r in _weekly_records(_pinned("logistics.db", MOT_URL, MOT_SHA)):
        start, end = pd.Timestamp(r[1]), pd.Timestamp(r[2])
        if start.weekday() != 0 or end - start != pd.Timedelta(days=6):
            continue
        if end in weeks:
            raise ValueError("Duplicate reporting week")
        stamps = [pd.Timestamp(d) for d in re.findall(r"/t(\d{8})_", r[24])]
        if not stamps or not r[6]:
            continue
        published = max(pd.Timestamp(r[6]), *stamps)
        available = (published + pd.Timedelta(days=1)).tz_localize("Asia/Shanghai")
        weeks[end] = (available, np.asarray(r[7:11], dtype=float), r[24])
    # Independent examples in the pinned README and examples/report.html.
    for date, levels in [("2026-03-08", [7654.2, 4601.4, 23389.4, 603.8]),
                         ("2026-12-20", [7918.8, 5142.2, 24034.7, 659.8])]:
        np.testing.assert_allclose(weeks[pd.Timestamp(date)][1], levels)
    audit = []
    for end, (available, vals, url) in sorted(weeks.items()):
        if not 7 <= end.day <= 20:
            continue
        base = end - pd.Timedelta(weeks=52)
        limit = end.replace(day=26).tz_localize("Asia/Shanghai")
        if base not in weeks or available > limit or weeks[base][0] > limit:
            continue
        _, prior, prior_url = weeks[base]
        if not ((prior > 0).all() and (vals > 0).all()):
            continue
        yoy = 100 * (vals / prior - 1)
        row = {"period": end.strftime("%Y-%m"), "week_end": end.date(),
               "base_end": base.date(), "time_utc": available.tz_convert("UTC"),
               "actual": yoy.mean(), "url": url, "base_url": prior_url}
        for name, change, level in zip(METRICS, yoy, vals):
            row[name + "_yoy_pct"] = change
            if row["period"] == "2026-12":
                row[name + "_10k"] = level
        audit.append(row)
    audit = pd.DataFrame(audit)
    (ROOT / "tables").mkdir(exist_ok=True)
    audit.to_csv(ROOT / "tables" / "asia_logistics.csv", index=False, float_format="%.6f")
    result = audit.groupby("period", as_index=False).agg(time_utc=("time_utc", "max"),
                                                         actual=("actual", "mean"))
    result["source"] = "China MoT • china-logistics-pulse cf5e365"
    result["series"] = "cn_logistics"
    result["consensus"] = np.nan
    return result[COLUMNS]


def _flash() -> pd.DataFrame:
    """Supplement the missing US flash manufacturing print with timestamped news."""
    url = ("https://raw.githubusercontent.com/448776129/news-aggregator/"
           "55db39372964ca02da1e4af91f8e8fb916b96576/data/2026-12-16/finance.json")
    raw = _pinned("2026-12-16_finance.json", url,
                  "54ac13475adada23c430f81c62e464bacfb6bedd0925a089e8b1a6c490025e8c")
    tape = {d["id"]: d for d in json.loads(raw)["items"]}
    flash = tape["jin10:20261216224502151800"]
    when = pd.Timestamp(flash["published_at"]).tz_convert("UTC")
    actual, consensus, previous = map(float, re.findall(r"\d+(?:\.\d+)?", flash["title"])[-3:])
    if (actual, consensus, previous) != (52.2, 54.0, 53.8):
        raise ValueError("US flash release failed the second-source check")
    return pd.DataFrame([["flash", when, "2026-12", actual, consensus,
                          "Jin10 20261216224502151800 • 55db393"]], columns=COLUMNS)


def build() -> pd.DataFrame:
    data = pd.concat([_jp(), _cn(), _flash()], ignore_index=True)
    if data.duplicated(["series", "period"]).any() or data.actual.isna().any():
        raise ValueError("Duplicate or missing supplementary input")
    return data.sort_values(["series", "time_utc"]).reset_index(drop=True)


if __name__ == "__main__":
    inputs = build()
    print(inputs.groupby("series").period.agg(["min", "max", "count"]))
    print(inputs.groupby("series").tail(1).to_string(index=False))
