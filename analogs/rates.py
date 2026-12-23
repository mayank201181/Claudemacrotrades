"""Weekly official yield curves. Observation dates are local, levels are bp.

The expected date tracks completed sessions. A second, conservative
publication cutoff limits the observations we can actually show. Backfilled
histories are descriptive. No interpolation or re-dating across missing prints.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path
from urllib.error import HTTPError
from zipfile import BadZipFile

import holidays
import numpy as np
import pandas as pd
import requests
import xlrd

from history.curves import _boe_archive
from history.release_clock import BOE_LAST, BOE_RETURN
from hybrid import transport
from hybrid.market_sources import MOF, RBA, TREASURY


FED = ("https://www.federalreserve.gov/datadownload/Output.aspx?"
       "filetype=csv&label=include&lastObs=&layout=seriescolumn&rel=H15"
       "&series=bf17364827e38702b42a58cf8eaa3f78&type=package")
BOE = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/"
BOE_FILES = (BOE + "glcnominalddata.zip", BOE + "latest-yield-curve-data.zip")
BUND = ("https://api.statistiken.bundesbank.de/rest/data/BBSIS/"
        "D.I.ZST.ZI.EUR.S1311.B.A604.R{:02d}XX.R.A.A._Z._Z.A?format=csv")
AU_ARCHIVE = "https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls"
TENORS = (2, 5, 10, 30)
FLIES = ((2, 5, 10), (5, 10, 30))
DAY = timedelta(days=1)
CLOSE = {"US": ("America/New_York", 15 * 60 + 30), "JP": ("Asia/Tokyo", 15 * 60),
         "AU": ("Australia/Sydney", 17 * 60), "UK": ("Europe/London", 16 * 60 + 30),
         "DE": ("Europe/Berlin", 17 * 60 + 30)}
SOURCES = {"US": "US Treasury par curve, Federal Reserve H.15 before 1990",
           "JP": "Japan Ministry of Finance JGB constant maturities",
           "AU": "Reserve Bank of Australia F2, weekly publication",
           "UK": "Bank of England nominal spot curve · 10Y par calculated from it",
           "DE": "Bundesbank daily Svensson spot curve, listed Federal securities"}


@lru_cache(maxsize=64)
def _closed(cc, year):
    if cc == "US":
        return holidays.financial_holidays("XSIF", years=year)
    closed = set(holidays.country_holidays(cc, years=year,
                 subdiv={"AU": "NSW", "UK": "England"}.get(cc)))
    if cc == "JP":
        closed.update((date(year, 1, 2), date(year, 1, 3), date(year, 12, 31)))
    return closed


def _business(cc, day):
    while day.weekday() >= 5 or day in _closed(cc, day.year):
        day -= DAY
    return day


def _last(cc, now, minute):
    local = pd.Timestamp(now).tz_convert(CLOSE[cc][0])
    day = local.date()
    if local.hour * 60 + local.minute < minute:
        day -= DAY
    return _business(cc, day)


def expected(symbol: str, now: pd.Timestamp) -> str:
    """Last completed market fixing, including holidays and local clock changes."""
    cc = symbol[:2]
    return _last(cc, now, CLOSE[cc][1]).isoformat()


def _published(cc, now):
    if cc == "US":  # Indicative bids around 15:30 NY, publication by 18:00.
        return _last(cc, now, 18 * 60)
    if cc == "AU":
        # RBA frequency-statistical-releases. Allow one hour after the
        # Friday release, through two NSW business days before that Friday.
        d = _last(cc, now, 15 * 60)
        friday = d - ((d.weekday() - 4) % 7) * DAY
        d = _business(cc, friday)
        return _business(cc, _business(cc, d - DAY) - DAY)
    # See history/release_times.md. Add 30 minutes to Japan's 09:30 target
    # and one hour to the Bank of England's noon target on the next bank day.
    release = _last(cc, now, (10 if cc == "JP" else 13) * 60)
    if cc == "DE":  # The file itself shows what has been released, often the same evening.
        return _last(cc, now, CLOSE[cc][1])
    if cc == "UK" and BOE_LAST < release < BOE_RETURN:
        release = BOE_LAST
    return _business(cc, release - DAY)


class SourceError(RuntimeError):
    pass


def _read(root, url, offline):
    """Each UTC capture has its own URL-addressed, digest-checked private cache."""
    path = root / "files" / sha256(url.encode()).hexdigest()
    receipt = path.with_suffix(".json")
    if not receipt.exists() and not offline:
        if url.startswith(BOE):  # The History job reads the same public files through this client.
            try:
                body = transport.get_bytes(url, timeout=90)
            except HTTPError as exc:
                raise SourceError(f"HTTP {exc.code}") from None
        else:
            reply = requests.get(url, timeout=60, allow_redirects=False)
            if reply.status_code != 200:
                raise SourceError(f"HTTP {reply.status_code}")
            body = reply.content
        if not body or body.lstrip().startswith(b"<"):
            raise SourceError("Unexpected publisher response")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        receipt.write_text(json.dumps(dict(url=url, sha256=sha256(body).hexdigest())))
    info = json.loads(receipt.read_text())
    body = path.read_bytes()
    if info["url"] != url or info["sha256"] != sha256(body).hexdigest():
        raise SourceError("Cache digest mismatch")
    return BytesIO(body)


def _dated(df, label, fmt, columns):
    values = df.set_index(label)[list(columns)].rename(columns=columns).dropna(how="all")
    values.index = pd.to_datetime(values.index, format=fmt)
    if values.index.hasnans or values.index.has_duplicates:
        raise SourceError("Invalid publisher dates")
    return values.astype(float).sort_index()


def _merge(parts):
    """Prefer later files at overlapping dates, independently by maturity."""
    out = {}
    for n in parts[0]:
        x = pd.concat([p[n].dropna() for p in parts])
        out[n] = x[~x.index.duplicated(keep="last")].sort_index()
    return out


def _us(get, end):
    fed = _dated(pd.read_csv(get(FED), skiprows=5, na_values=["ND"]), "Time Period", "%Y-%m-%d",
                 {f"RIFLGFCY{n:02d}_N.B": n for n in TENORS})
    parts = []
    for period in ["1990-2023", *range(2024, end.year + 1)]:
        df = pd.read_csv(get(TREASURY + f"par-yield-curve-rates-{period}.csv"), na_values=["N/A", "NA"])
        df.columns = df.columns.str.lower()
        parts.append(_dated(df, "date", "%m/%d/%Y", {f"{n} yr": n for n in TENORS}))
    par = pd.concat(parts, verify_integrity=True)
    agreement = (fed - par).abs().median()
    if agreement.isna().any() or (agreement > 1e-10).any():
        raise SourceError("Treasury and H.15 overlap disagrees")
    return _merge([fed[fed.index.year < 1990], par])


def _jp(get, end):
    parts = []
    for name in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        df = pd.read_csv(get(MOF + name), skiprows=1, encoding="cp932", na_values=["-"])
        parts.append(_dated(df, "Date", "%Y/%m/%d", {f"{n}Y": n for n in TENORS}))
    return _merge(parts)


def _au(get, end):
    cols = {f"FCMYGBAG{n}D": n for n in TENORS[:-1]}
    archive = xlrd.open_workbook(file_contents=get(AU_ARCHIVE).read())
    sheet = archive.sheet_by_name("Data")
    header = next(i for i in range(20) if sheet.cell_value(i, 0) == "Mnemonic")
    nodes = {n: sheet.row_values(header).index(name) for name, n in cols.items()}
    old = {}
    for n, col in nodes.items():
        rows = [(xlrd.xldate_as_datetime(sheet.cell_value(i, 0), archive.datemode), sheet.cell_value(i, col))
                for i in range(header + 1, sheet.nrows)
                if sheet.cell_type(i, col) == xlrd.XL_CELL_NUMBER
                and sheet.cell_type(i, 0) in (xlrd.XL_CELL_DATE, xlrd.XL_CELL_NUMBER)]
        old[n] = pd.Series([v for _, v in rows], index=pd.DatetimeIndex([d for d, _ in rows]), dtype=float)
    raw = get(RBA + "f2-data.csv").read()
    skip = next(i for i, line in enumerate(raw.splitlines()) if line.startswith(b"Series ID,"))
    new = _dated(pd.read_csv(BytesIO(raw), skiprows=skip), "Series ID", "%d-%b-%Y", cols)
    return {n: pd.concat([old[n][old[n].index < new[n].first_valid_index()], new[n].dropna()],
                         verify_integrity=True).sort_index() for n in nodes}


def _uk(get, end):
    """Published continuously compounded spot nodes, plus the 10Y par yield they imply."""
    nodes = {}
    for url in BOE_FILES:  # The current-month file wins where the two overlap.
        for tenor, points in _boe_archive(get(url).read(), "GOV").items():
            nodes.setdefault(tenor, {}).update(points)
    half_years = [k / 2 for k in range(1, 21)]
    if any(t not in nodes for t in (*half_years, *TENORS)):
        raise SourceError("Unexpected Bank of England maturities")
    spot = pd.DataFrame({t: pd.Series(nodes[t], dtype=float) for t in {*half_years, *TENORS}})
    spot.index = pd.to_datetime(spot.index, format="%Y-%m-%d")
    spot = spot.sort_index()
    curve = {n: spot[n].dropna() for n in TENORS}
    # Semiannual unit coupons: the par coupon is 2(1-D10)/sum(D).
    # The publisher often leaves out the six-month node. Using the one-year
    # rate for that single coupon moves the 10Y par yield by under 0.1 bp.
    full = spot[half_years].copy()
    full[.5] = full[.5].fillna(full[1.0])
    full = full.dropna()
    discount = np.exp(-full * half_years / 100)
    curve["par"] = 200 * (1 - discount[10.0]) / discount.sum(axis=1)
    return curve


def _de(get, end):
    """The publisher's own fitted nodes. A dot marks a day without a value."""
    curve = {}
    for n in TENORS:
        rows = {}
        for line in get(BUND.format(n)).read().decode("utf-8-sig").splitlines():
            cell = line.split(";")
            if len(cell) > 1 and len(cell[0]) == 10 and cell[0][4:8:3] == "--" and cell[1] != ".":
                if cell[0] in rows:
                    raise SourceError("Repeated Bundesbank date")
                rows[cell[0]] = float(cell[1].replace(",", "."))
        if not rows:
            raise SourceError("Empty Bundesbank series")
        curve[n] = pd.Series(rows, dtype=float).rename(index=pd.Timestamp).sort_index()
    return curve


def collect(cache: Path, now: pd.Timestamp, *, offline=False) -> dict[str, dict]:
    """Use a private working directory. A refused source stops that country's load."""
    now = pd.Timestamp(now).tz_convert("UTC")
    root = Path(cache).resolve() / "rates" / now.strftime("%Y%m%dT%H%M%SZ")
    if root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep the raw rates cache outside the checkout")
    result = {}
    empty = pd.Series(index=pd.DatetimeIndex([]), dtype=float)
    for cc, load in (("US", _us), ("JP", _jp), ("AU", _au), ("UK", _uk), ("DE", _de)):
        last = expected(cc, now)
        issue, curve = "", {}
        try:
            due = _published(cc, now)
            end = due if cc == "US" else date.fromisoformat(last)
            raw = load(lambda url: _read(root, url, offline), end)
            curve = {n: x.loc[:pd.Timestamp(due)].mul(100) for n, x in raw.items()}
            if any(not np.isfinite(x).all() for x in curve.values()):
                raise SourceError("Non-finite publisher observation")
        except (OSError, ValueError, KeyError, IndexError, TypeError,
                StopIteration, SourceError, BadZipFile, xlrd.XLRDError) as exc:
            issue = str(exc) if isinstance(exc, SourceError) else type(exc).__name__
            curve = {}

        def record(legs, suffix=""):
            code = cc + "".join(f"{n}Y" for n in legs) + suffix
            tag = f"{legs[0]}Y" if len(legs) == 1 else "".join(f"{n}s" for n in legs)
            source = SOURCES[cc]
            missing = issue
            par = cc == "UK" and not suffix
            if suffix:
                source = "Bank of England nominal spot curve"
            elif cc == "AU" and 30 in legs:
                missing = "No 30Y constant maturity in RBA F2"
            if len(legs) == 2:
                source += " · Long minus short"
            elif len(legs) == 3:
                source += " · Twice the middle yield minus both wings"
            x = empty
            if not missing:
                v = [curve["par" if par else n] for n in legs]
                x = v[0]
                if len(v) == 2:
                    x = (v[1] - v[0]).dropna()
                elif len(v) == 3:
                    x = (2 * v[1] - v[0] - v[2]).dropna()
                if x.empty:
                    missing = "No published common observations"
            result[code] = dict(name=f"{cc} {tag}" + (" zero" if suffix or cc == "DE" else ""),
                                group="Rates", unit="bp", calendar=cc, expected=last,
                                source=source, series=x.rename(code))
            if missing:
                result[code]["issue"] = missing

        if cc == "UK":
            record((10,))
        for legs in [*((n,) for n in TENORS), *combinations(TENORS, 2), *FLIES]:
            record(legs, "_ZC" if cc == "UK" else "")
    return result
