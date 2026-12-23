"""Private daily credit inputs for selecting dates only.

Never publish quotes, spread paths, scores, scale factors or credit statistics.
Only the selected dates may pass to the independent SPX display. No filling,
duration adjustment or extension of the rolling ICE history with another proxy.
"""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

from . import macro, rates


TABLE = "https://fred.stlouisfed.org/data/"
GRAPH = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
DAY = re.compile(r"\d{4}-\d\d-\d\d")
PREVIEW = 1000  # The table page stops at this many rows; the public CSV carries the rest.
NY = "America/New_York"
OAS = {"USIG": "BAMLC0A0CM", "USHY": "BAMLH0A0HYM2"}
GAPS = {"BAA10Y": "DGS10", "BAA20Y": "DGS20", "BAA_AAA": "DAAA"}
NAMES = {"USIG": "US investment-grade OAS", "USHY": "US high-yield OAS",
         "BAA10Y": "Baa minus US 10Y", "BAA20Y": "Baa minus US 20Y", "BAA_AAA": "Baa minus Aaa"}


def expected(symbol: str, now: pd.Timestamp) -> str:
    """Completed daily credit session, independently of the publication lag."""
    return rates._last("US", now, 17 * 60).isoformat()


def _fetch(url):
    response = requests.get(url, timeout=60, allow_redirects=False)
    if response.status_code != 200:
        raise requests.HTTPError(response=response)
    return response.content


def _pages(root, code, offline):
    """One public table, plus the full CSV when the table page is cut. Receipts keep both."""
    url = TABLE + code
    receipt = root / (code + ".json")
    if not offline and not receipt.exists():
        bodies = [_fetch(url)]
        shown = sum(bool(DAY.fullmatch(key)) for key, _ in _rows(bodies[0].decode("utf-8-sig")))
        if shown >= PREVIEW:
            bodies.append(_fetch(GRAPH + code))
        root.mkdir(parents=True, exist_ok=True)
        for i, body in enumerate(bodies):
            (root / f"{code}.{i}").write_bytes(body)
        receipt.write_text(json.dumps(dict(url=url, hashes=[sha256(b).hexdigest() for b in bodies])))
    meta = json.loads(receipt.read_text())
    if meta["url"] != url or not meta["hashes"]:
        raise ValueError("Wrong table")
    pages = []
    for i, digest in enumerate(meta["hashes"]):
        body = (root / f"{code}.{i}").read_bytes()
        if sha256(body).hexdigest() != digest:
            raise ValueError("Invalid table receipt")
        pages.append(body.decode("utf-8-sig"))
    return pages


def _rows(text):
    if text.startswith("observation_date,"):  # An empty CSV cell is the table's dot.
        for line in text.splitlines()[1:]:
            key, _, value = line.partition(",")
            yield key, value or "."
    elif re.search(r"<tr\b", text, re.I):
        for row in re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr>", text):
            cells = re.findall(r"(?is)<t[hd]\b[^>]*>(.*?)</t[hd]>", row)
            if len(cells) == 2:
                yield tuple(" ".join(unescape(re.sub("<[^>]*>", "", x)).split()) for x in cells)
    else:  # Archived public table text, retained outside the checkout.
        yield from re.findall(r"(?m)^\| ([^|\n]+) \| ([^|\n]+) \|", text)


def _table(code, pages):
    info, values = {}, {}
    for i, page in enumerate(pages):
        batch = {}
        for key, value in _rows(page):
            if DAY.fullmatch(key):
                if key in batch or values.get(key, value) != value:
                    raise ValueError("Conflicting observations")
                batch[key] = value
            elif not i:
                info[key.rstrip(":")] = value
        if not batch or (i and not batch.keys() & values.keys()):
            raise ValueError("Incomplete continuation")
        values.update(batch)
    if (info["Series ID"] != code or info["Units"] != "Percent"
            or info["Frequency"] not in ("Daily", "Daily, Close")):
        raise ValueError("Wrong corporate series or units")
    first, last = map(pd.Timestamp, info["Date Range"].split(" to "))
    x = pd.Series(values).sort_index()
    x.index = pd.to_datetime(x.index, format="%Y-%m-%d")
    if x.index[0] != first or x.index[-1] != last or len(pd.bdate_range(first, last).difference(x.index)):
        raise ValueError("Incomplete daily coverage")
    x = pd.to_numeric(x.mask(x.eq(".")), errors="raise").dropna()
    if x.empty or not np.isfinite(x).all():
        raise ValueError("Invalid levels")
    local, zone = info["Last Updated"].rsplit(" ", 1)
    if zone not in ("CST", "CDT", "CT"):
        raise ValueError("Unknown publication timezone")
    stamp = pd.Timestamp(datetime.strptime(local, "%Y-%m-%d %I:%M %p")).tz_localize("America/Chicago")
    return x.mul(100).round(8), stamp


def _released(code, x, issued, now):
    # The table timestamps only its latest update. Earlier observations use
    # next-weekday 17:00 NY. Cap all rows at the completed-session cutoff.
    closing = (x.index + pd.Timedelta(hours=17)).tz_localize(NY)
    available = (closing + pd.offsets.BDay()).to_series(index=x.index)
    available.iloc[-1] = max(closing[-1], issued.tz_convert(NY))
    weekends = x.index.weekday >= 5
    if weekends.any() and (code not in OAS.values() or not x.index[weekends].is_month_end.all()):
        raise ValueError("Unexpected weekend observation")
    return x[(available <= now) & ~weekends].loc[:pd.Timestamp(expected(code, now))]


def collect(cache: Path, now: pd.Timestamp, *, offline=False) -> dict[str, dict]:
    now = pd.Timestamp(now).tz_convert("UTC")
    root = Path(cache).resolve() / "credit" / now.strftime("%Y%m%dT%H%M%SZ")
    if root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep private credit inputs outside the checkout")
    data, issues = {}, {}
    stopped = ""
    for code in (*OAS.values(), "DBAA", "DAAA"):
        if stopped:
            issues[code] = stopped
            continue
        try:
            data[code] = _released(code, *_table(code, _pages(root, code, offline)), now)
        except requests.HTTPError as exc:
            stopped = issues[code] = f"FRED unavailable (HTTP {exc.response.status_code})"
        except (OSError, KeyError, TypeError, ValueError, IndexError):
            issues[code] = "Missing or invalid FRED table"
    if "DBAA" in data:
        yields = macro.treasury(now, cache, offline=offline)
        due = pd.Timestamp(rates._published("US", now))
        data.update({key: x.loc[:due] for key, x in yields.items()})
    empty = pd.Series(index=pd.DatetimeIndex([]), dtype=float)
    out = {}
    for a, name in NAMES.items():
        if a in OAS:
            legs = [OAS[a]]
            x = data.get(legs[0], empty)
            source = "ICE Data Indices via FRED"
        else:
            legs = ["DBAA", GAPS[a]]
            x = (data["DBAA"] - data[GAPS[a]]).dropna().round(8) if all(k in data for k in legs) else empty
            source = "Moody’s via FRED" + (" and Federal Reserve H.15" if GAPS[a] != "DAAA" else "")
        out[a] = dict(name=name, group="Credit", unit="bp", calendar="US",
                      expected=expected(a, now), series=x.rename(a), source=source, date_only=True)
        if x.empty:
            out[a]["issue"] = next((issues[k] for k in legs if k in issues), "No common released observations")
    return out
