"""Bounded public downloads for the frozen C09 questions. No user-supplied URLs."""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from functools import partial
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree.ElementTree import ParseError

import pandas as pd
from pypdf.errors import PyPdfError

if __package__:
    from . import markets, releases, signals
else:
    import markets
    import releases
    import signals

HOSTS = {"fred.stlouisfed.org", "alfred.stlouisfed.org", "www.federalreserve.gov",
         "home.treasury.gov", "query1.finance.yahoo.com", "query2.finance.yahoo.com",
         "www.eia.gov", "sdmx.oecd.org"}
MONTHLY = {"hours": ("AWHMAN", 35), "baa": ("BAA10YM", 7), "curve2": ("T10Y2YM", 7),
           "curve3m": ("T10Y3MM", 7), "GACDFSA066MSFRBPHI": ("GACDFSA066MSFRBPHI", 7),
           "NOCDFSA066MSFRBPHI": ("NOCDFSA066MSFRBPHI", 7)}
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
            "pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=")
DAY = timedelta(days=1)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, deadline):
    parts = urlsplit(url)
    if parts.scheme != "https" or (parts.netloc not in HOSTS and url != releases.ISM):
        raise ValueError("Unapproved source")
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Download budget exhausted")
    # FRED/ALFRED stall browser-like agents from cloud runners (both timed out in the first job run on 18 Dec 2026)
    # and answer a plain library agent, as drivers_live/build.py already does; FRED CSVs can take 10+ s.
    fred = parts.netloc.endswith("stlouisfed.org")
    agent = "python-requests/2.32.3" if fred else "Mozilla/5.0 (compatible; C09 daily refresh)"
    request = Request(url, headers={"User-Agent": agent})
    with build_opener(NoRedirect).open(request, timeout=min(40 if fred else 15, remaining)) as response:
        return response.read()


def prices(get, name, day, now):
    end = int(datetime.combine(day + DAY, datetime.min.time(), UTC).timestamp())
    best = None
    for host in ("query1", "query2"):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{quote(markets.TICKERS[name])}"
               f"?interval=1d&period1=0&period2={end}")
        try:
            result = json.loads(get(url))["chart"]["result"][0]
            x = markets.yahoo(result, name, day, now)
            if not len(x) or (name == "SPX" and x.index[0].year > 1970):
                raise ValueError("Truncated index history")
            if best is None or best.index[-1] < x.index[-1]:
                best = x
            if (day - x.index[-1].date()).days <= int(name == "DXY"):
                return x
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            if host == "query2" and best is None:
                raise
    return best


def fed_phase(data, day):
    """FRED upper target bound. A missing or stale backdrop does not supply a signal."""
    dates = sorted(d for d in data if d <= day)
    if not dates or (day - dates[-1]).days > 3:
        return "unknown"
    for i in range(len(dates)-1, 0, -1):
        change = data[dates[i]] - data[dates[i-1]]
        if change:
            if pd.Timestamp(day) >= dates[i] + pd.DateOffset(months=6):
                return "pause"
            return "hiking" if change > 0 else "cutting"
    return "pause" if pd.Timestamp(day) >= dates[0] + pd.DateOffset(months=6) else "unknown"


def phase(data, spx, day):
    """C08 cycle priority, with one full day of separation for the matching label."""
    for key, label in (("CLI", "CLI"), ("IP_USA", "IP"), ("PMI", "PMI")):
        series = data.get(key, {})
        valid = [(t, ref) for ref, (t, _) in series.items() if t <= day]
        if valid:
            stamp, m = max(valid)
            if (day - stamp).days <= 75 and m-3 in series and series[m-3][0] <= day:
                delta = series[m][1] - series[m-3][1]
                if delta:
                    return label + ("+" if delta > 0 else "-")
    x = spx.loc[:str(day)]
    if (len(x) >= 127 and (day - x.index[-1].date()).days <= 10
            and (x.index[-1] - x.index[-127]).days <= 220 and x.iloc[-1] != x.iloc[-127]):
        return "EQ+" if x.iloc[-1] > x.iloc[-127] else "EQ-"
    policy = fed_phase(data.get("Fed", {}), day)
    return "" if policy == "unknown" else "CB_" + policy


def load(jobs):
    def fetch(item):
        name, fn = item
        try:
            result = fn()
            if not len(result):
                raise ValueError("Empty response")
            return name, result
        except (OSError, KeyError, ValueError, IndexError, TypeError, PyPdfError, ParseError) as exc:
            # Never print response bodies, raw observations or request parameters.
            reason = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
            print(f"Unavailable: {name} ({reason})", file=sys.stderr)
            return name, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        return {k: v for k, v in pool.map(fetch, jobs.items()) if v is not None}


def update(questions, days, now, tapes, states, get=None):
    get = get or partial(download, deadline=time.monotonic() + 420)
    day = days[-1]
    # Repair a missing month-end input on the next successful run. A transient
    # outage there could otherwise turn a continuation into a new onset.
    needed = [d for d in days if d == day or d not in states or None in states[d].values()]
    month = pd.Period(day, "M")
    specs = signals.definitions(questions)
    last = {specs[k][0]: pd.Period(t[-1].month, "M") for k, t in tapes.items()}
    jobs = {s: partial(prices, get, s, day, now) for s in markets.TICKERS}
    for year in range((needed[0] - 10 * DAY).year, day.year + 1):
        jobs[year] = lambda y=year: markets.treasury(get(TREASURY + str(y)))
    jobs.update({
        "CLI": partial(releases.oecd, get, True),
        "IP_USA": partial(releases.production, get, day),
        "Fed": partial(releases.fred, get, "DFEDTARU", needed[0] - 200 * DAY, day),
        "ISM": partial(releases.subindices, get),
    })
    # Pull each scheduled release only when a new assessment could have arrived.
    for name, (code, lag) in MONTHLY.items():
        if (last[name] + 1).end_time.date() + lag * DAY <= day:
            jobs[name] = partial(releases.monthly, get, code, lag, day)
    if last["BCI_USA"] + 5 <= month:
        jobs["BCI_USA"] = partial(releases.oecd, get, False)
    if last["permits"] < month - 1:
        jobs["permits"] = partial(releases.first_months, get, "PERMIT", 27, last["permits"] - 5, day)
    if last["sahm"] < month - 1:
        jobs["sahm"] = partial(releases.sahm, get, last["sahm"] - 5, day)
    start = min(last["claims"], last["continuing"])
    # C09 cut_coverage: September and October 2025 have no complete advance
    # series. October 2026's missing YoY base also breaks the next six windows.
    gap = pd.Period("2025-10", "M")
    if start < month - 1 and month > gap + 19:
        jobs["UI"] = partial(releases.claims, get, max(start - 17, gap + 1), day)
    if last["petroleum"] < month - 1:
        jobs["EIA"] = partial(releases.energy, get, last["petroleum"] - 17, day)
    data = load(jobs)
    if "SPX" not in data:
        raise ValueError("Cannot establish the completed SPX session")
    data.update(data.pop("ISM", {}))
    for name, records in data.pop("UI", {}).items():
        data[name] = signals.weekly(records, day)
    if "EIA" in data:
        data["petroleum"] = signals.weekly(data.pop("EIA"), day)
    for name in ("DXY", "NDX"):
        key = next(k for k in last if k.startswith("joint_") and name in k)
        if (name in data and last[key] < month - 1
                and data[name].index[0].year <= (1971 if name == "DXY" else 1985)):
            data[key] = markets.joint(data["SPX"], data[name], name, last[key] - 5, day)
    for k, spec in specs.items():
        if spec[0] in data:
            tapes[k].extend(signals.assessments(tapes[k], spec, data[spec[0]], day))

    slopes = {d: v for year in jobs if isinstance(year, int) for d, v in data.get(year, {}).items()}
    for d in needed:
        row = markets.flags(data, slopes, d)
        row["prior_day_phase"] = phase(data, data["SPX"], d - DAY)
        row["fed_phase"] = fed_phase(data.get("Fed", {}), d)
        if d in states and d != day:
            # Backfill gaps only. Keep the original clocks on a completed month-end.
            row = markets.keep_best(row, states[d].copy())
        else:
            row = markets.keep_best(states.get(d), row)
        states[d] = markets.checked(d, row)
