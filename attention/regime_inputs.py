"""C15 market states on the observation clock, using only earlier dates.

The morning scanner supplies completed US indices. Only matching --feeds
comparisons request the ECB EXR fixings (16:00 Frankfurt, TARGET calendar)
or US Treasury daily par yield archives (18:00 New York, bond holidays).
Both providers share a six-second deadline without retries or redirects.
Reject a missed expected close or an input older than seven calendar days.
The --root mirror uses ecb/exr.csv and the original Treasury filenames
under treasury/. No quotes are exported.
"""
from bisect import bisect_left, bisect_right
import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache
from http.client import HTTPException
from io import StringIO
from itertools import pairwise
import json
import math
from pathlib import Path
import re
from statistics import median, stdev
from threading import Thread
from time import monotonic
from urllib.request import HTTPRedirectHandler, build_opener
from zoneinfo import ZoneInfo

from altdata.holidays import easter
from scripts.trendlabels.trendlabels import us_holidays
from .score import TOP

# Single-symbol scanner caches only (^VIX, DX-Y.NYB, ^GSPC).
SYMBOL = {"vix": "VIX", "vix_med": "VIX", "usd": "DXY", "drawdown": "SPX"}
FIX = ("USD", "JPY", "GBP", "CHF", "CAD", "AUD", "NZD", "NOK", "SEK")
EXR = "https://data-api.ecb.europa.eu/service/data/EXR/D." + "+".join(FIX) + ".EUR.SP00.A"
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
            "daily-treasury-rate-archives/")
MAX_ECB, TIMEOUT = 3_000_000, 6
NY, SGT = ZoneInfo("America/New_York"), ZoneInfo("Asia/Singapore")
DAY = timedelta(days=1)
BAD = (HTTPException, OSError, ValueError, KeyError, TypeError, AttributeError,
       ArithmeticError, RuntimeError, csv.Error)


def _read(path, limit):
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("Missing local file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Oversize local file")
    return raw


def _edition(scanner, now):
    # morning.prepare promotes attention.json only when the scanner completes.
    doc = json.loads(_read(scanner / "attention.json", 2_000_000))
    built = datetime.fromisoformat(doc["built_at"])
    if (not built.tzinfo or not now.tzinfo or not timedelta() <= now - built <= timedelta(hours=20)
            or doc["as_of"] != built.astimezone(SGT).date().isoformat()
            or type(doc["count"]) is not int or not isinstance(doc["rows"], list)
            or len(doc["rows"]) != min(TOP, doc["count"])
            or any(r["tab"] != "scanner" for r in doc["rows"])):
        raise ValueError("Unverified scanner edition")
    return built.astimezone(NY)


def _tape(scanner, symbol, built):
    raw = _read(scanner / "history" / (symbol + ".csv"), 500_000)
    rows = csv.reader(StringIO(raw.decode("ascii")), strict=True)
    if next(rows, None) != ["date", "close", "high", "low"]:
        raise ValueError("Unexpected scanner header")
    days, closes = [], []
    for stamp, *quotes in rows:
        day = date.fromisoformat(stamp)
        if (stamp != day.isoformat() or day.weekday() >= 5 or days and day <= days[-1]
                or any(not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,6})?", s) for s in quotes)):
            raise ValueError("Invalid scanner bar")
        close, high, low = map(Decimal, quotes)
        if not 0 < low <= close <= high:
            raise ValueError("Invalid scanner range")
        days.append(day)
        value = close.quantize(Decimal(".01")) if symbol == "VIX" else close
        if not value:
            raise ValueError("Invalid index close")
        closes.append(value)
    # yahoo_bars checks the vendor's regular session end before writing today's
    # close. Independently reject a future bar or one before the NY close.
    bell = {"VIX": time(16, 15), "SPX": time(16), "DXY": time(17)}[symbol]
    if not days or datetime.combine(days[-1], bell, NY) > built:
        raise ValueError("Unfinished scanner bar")
    return days, closes


@lru_cache(maxsize=32)
def _holidays(year, bonds=False):
    # Minimum expected US index sessions. Keep any actual additional VIX or
    # DXY observations on exchange holidays in the same way as the replay.
    holidays = us_holidays(year, equity=not bonds)
    if year < 2022:
        holidays = {d for d in holidays if d.month != 6}
    if bonds:
        # Expect a print on SIFMA's short payroll Good Fridays, and on
        # November 10 when Veterans Day falls on a Saturday.
        holidays.discard(date(year, 11, 10))
        friday = easter(year) - 2*DAY
        if friday.month == 4 and friday.day <= 7:
            holidays.discard(friday)
        return holidays | {date(2012, 10, 30), date(2018, 12, 5)}
    return holidays | {date(2007, 1, 2), date(2012, 10, 29), date(2012, 10, 30),
                       date(2018, 12, 5), date(2025, 1, 9)}


def _year(day, shift):
    try:
        return day.replace(year=day.year + shift)
    except ValueError:  # 29 February
        return day.replace(year=day.year + shift, day=28)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _download(url, limit, deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("Market history deadline")
    with build_opener(_NoRedirect).open(url, timeout=remaining) as stream:
        if stream.status != 200:
            raise OSError("Market history unavailable")
        raw = stream.read(limit + 1)
    if len(raw) > limit or monotonic() > deadline:
        raise ValueError("Market history exceeded the request budget")
    return raw


def _volatility(days, values):
    # Sample SD of 21 changes. Break the entire window on a long gap.
    changes = [b-a if y-x <= 7*DAY else None for (x, y), (a, b) in zip(pairwise(days), pairwise(values))]
    rv = []
    for i in range(21, len(values)):
        window = changes[i-21:i]
        rv.append(None if None in window else round(stdev(window), 12))
    first = next((i for i, x in enumerate(rv) if x is not None), len(rv))
    return days[21+first:], rv[first:]


def _fx(root, now, deadline):
    # ECB rates are published around 16:00 Frankfurt time on TARGET days.
    local = now.astimezone(ZoneInfo("Europe/Berlin"))
    last = local.date() - int(local.hour < 16) * DAY
    first = _year(last, -4)
    url = f"{EXR}?startPeriod={first}&endPeriod={last}&format=csvdata"
    raw = (_read(Path(root) / "ecb" / "exr.csv", MAX_ECB) if root is not None
           else _download(url, MAX_ECB, deadline))
    panel = {}
    rows = csv.DictReader(StringIO(raw.decode("utf-8-sig")), strict=True)
    if not rows.fieldnames or len(rows.fieldnames) != len(set(rows.fieldnames)):
        raise ValueError("Unexpected ECB header")
    for row in rows:
        day, ccy = date.fromisoformat(row["TIME_PERIOD"]), row["CURRENCY"]
        fix = panel.setdefault(day, {})
        if (day.isoformat() != row["TIME_PERIOD"] or not first <= day <= last or ccy not in FIX
                or ccy in fix or row["UNIT_MULT"] != "0" or row["KEY"] != f"EXR.D.{ccy}.EUR.SP00.A"):
            raise ValueError("Unexpected ECB fixing")
        if row["OBS_STATUS"] == "H" and not row["OBS_VALUE"]:
            fix[ccy] = None
            continue
        value = float(row["OBS_VALUE"])
        if (row["OBS_STATUS"] != "A" or not math.isfinite(value) or value <= 0
                or day.weekday() >= 5 or day in _target(day.year)):
            raise ValueError("Invalid ECB fixing")
        fix[ccy] = value
    # Log USD value of an equally weighted EUR+eight-currency basket.
    # Require all nine spot rates on the same date. Never carry a missing leg.
    days = sorted(d for d, r in panel.items() if len(r) == len(FIX) and all(r.values()))
    basket = [math.log(panel[d]["USD"]) - math.fsum(math.log(panel[d][c]) for c in FIX[1:]) / 9
              for d in days]
    return _volatility(days, basket)


@lru_cache(maxsize=16)
def _target(year):
    return {date(year, 1, 1), easter(year) - 2*DAY, easter(year) + DAY, date(year, 5, 1),
            date(year, 12, 25), date(year, 12, 26)}


def _treasury(root, now, wanted, deadline):
    # Only the official same-row 2y and 10y par yields. No ^TNX or FRED proxy.
    ny = now.astimezone(NY)
    last = ny.date() - int(ny.hour < 18) * DAY
    while last.weekday() >= 5 or last in _holidays(last.year, bonds=True):
        last -= DAY
    first = _year(last, -4) if "ratesvol" in wanted else last - 45*DAY
    years = (["1990-2023"] if first.year <= 2023 else []) + list(range(max(2024, first.year), last.year+1))
    ten, spread = {}, {}
    for year in reversed(years):
        name = f"par-yield-curve-rates-{year}.csv"
        limit = 800_000 if year == "1990-2023" else 100_000
        raw = (_read(Path(root) / "treasury" / name, limit) if root is not None
               else _download(TREASURY + name, limit, deadline))
        rows = csv.DictReader(StringIO(raw.decode("utf-8-sig")), strict=True)
        rows.fieldnames = [k.strip().lower() for k in rows.fieldnames]
        fields = set(rows.fieldnames)
        if len(fields) != len(rows.fieldnames) or not {"date", "2 yr", "10 yr"} <= fields:
            raise ValueError("Unexpected Treasury header")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError("Truncated or misaligned Treasury record")
            day = datetime.strptime(row["date"], "%m/%d/%Y").date()
            if (year == "1990-2023" and not 1990 <= day.year <= 2023
                    or year != "1990-2023" and day.year != year):
                raise ValueError("Mixed Treasury archives")
            if not first <= day <= last:
                continue
            if day.weekday() >= 5 or day in ten:
                raise ValueError("Unexpected Treasury date")
            if not row["10 yr"] and not row["2 yr"] and day in _holidays(day.year, bonds=True):
                continue
            quotes = row["2 yr"], row["10 yr"]
            if any(not re.fullmatch(r"-?[0-9]{1,3}(?:\.[0-9]{1,6})?", x) for x in quotes):
                raise ValueError("Invalid Treasury tenor")
            two, ten[day] = (100 * float(x) for x in quotes)
            spread[day] = round(ten[day] - two, 6)
    days = sorted(ten)
    out = {}
    if "ratesvol" in wanted:
        out["ratesvol"] = _volatility(days, [ten[d] for d in days])
    if "curve" in wanted:
        out["curve"] = days, [spread[d] for d in days]
    return out


def _official(root, wanted, now):
    # A per-socket timeout alone does not bound DNS, a slow body or a series
    # of files. Run at most two providers concurrently. Stop a provider on
    # the first failed request and discard anything past the shared cutoff.
    deadline = monotonic() + TIMEOUT
    finished, workers = {}, []

    def run(job):
        try:
            data = job()
            if root is not None or monotonic() <= deadline:
                finished.update(data)
        except BAD:
            pass

    jobs = []
    if "fxvol" in wanted:
        jobs.append(lambda: {"fxvol": _fx(root, now, deadline)})
    if {"ratesvol", "curve"} & wanted:
        jobs.append(lambda: _treasury(root, now, wanted, deadline))
    for job in jobs:
        if root is not None:
            run(job)
        else:
            worker = Thread(target=run, args=(job,), daemon=True)
            try:
                worker.start()
            except RuntimeError:
                continue
            workers.append(worker)
    for worker in workers:
        worker.join(max(0, deadline - monotonic()))
    return finished.copy()


def _tercile(x, prior):
    # Linear interpolation, with equality at either boundary assigned to middle.
    ordered = sorted(v for v in prior if v is not None)
    if x is None or len(ordered) < 660:
        return None

    def boundary(k):
        j, rem = divmod((len(ordered) - 1) * k, 3)
        return ordered[j] + (ordered[j+1] - ordered[j]) * rem / 3

    return "bottom" if x < boundary(1) else "top" if x > boundary(2) else "middle"


def _classify(family, known, days, values):
    i = bisect_left(days, known) - 1  # strict for all observations, including H4
    if i < 0 or known - days[i] > 7 * DAY:
        return None
    d = days[i] + DAY
    while d < known:
        closed = _target(d.year) if family == "fxvol" else _holidays(d.year, family in ("ratesvol", "curve"))
        if d.weekday() < 5 and d not in closed:
            return None  # missing expected close, never substitute the preceding one
        d += DAY
    x = values[i]
    if family == "curve":
        return "inverted" if x < 0 else "normal"
    if family in ("fxvol", "ratesvol"):
        if days[i] < _year(days[0], 3):
            return None
        return _tercile(x, values[bisect_left(days, _year(days[i], -3)):i])
    if family == "vix":
        return "lt15" if x < 15 else "gt25" if x > 25 else "15to25"
    if family == "usd":
        if i < 199 or any(b - a > 7 * DAY for a, b in pairwise(days[i-199:i+1])):
            return None
        return "below" if 200 * x < sum(values[i-199:i+1]) else "above"
    if _year(days[0], 1) > days[i]:
        return None
    edge = _year(days[i], -1)
    start = bisect_left(days, edge)
    if any(b - a > 7 * DAY for a, b in pairwise(days[max(start-1, 0):i+1])):
        return None
    if family == "vix_med":  # [anniversary, selected session)
        prior = values[start:i]
        if len(prior) >= 220:
            return "below" if x < median(prior) else "above"
    if family == "drawdown":  # (anniversary, selected session]
        window = values[bisect_right(days, edge):i+1]
        if len(window) >= 220:
            return "gt10" if 10 * x < 9 * max(window) else "le10"
    return None


def load(root, feeds, families, now):
    """Return lookup(family, known_date) for one build. No I/O on lookup."""
    tapes = {}
    wanted = set(families)
    directory = root if root is not None else feeds
    if directory is None or not now.tzinfo:
        return lambda family, known_date: None
    symbols = {SYMBOL[f] for f in wanted & SYMBOL.keys()}
    if symbols:
        scanner = Path(directory) / "scanner"
        try:
            built = _edition(scanner, now)
            for symbol in symbols:
                try:
                    tapes[symbol] = _tape(scanner, symbol, built)
                except BAD:
                    continue
        except BAD:
            pass
    tapes.update(_official(root, wanted, now))

    def lookup(family: str, known_date: date) -> str | None:
        if (type(family) is str and family in wanted and type(known_date) is date
                and known_date <= now.astimezone(SGT).date()):
            key = SYMBOL.get(family, family)
            if key in tapes:
                return _classify(family, known_date, *tapes[key])
        return None

    return lookup
