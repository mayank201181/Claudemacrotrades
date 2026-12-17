"""Replay the public Countries edition. No private archive or release payloads.

Histories contain the page's transformed readings in the *current* vintage.
Prefix dates enforce the scoring clock. An explicit publication allowance
separates reference periods from the close used to measure returns.
"""
from __future__ import annotations

from bisect import bisect_right
from calendar import monthrange
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from io import StringIO
import json
import re
from urllib.parse import urlsplit

import numpy as np
import requests

from countries import attention_scan as scan, comparisons, fetch_all as feeds
from countries.market_history import audit, histories, slug
from research.c11.check_countries import matches, vintage
from .screen import candidates as screen


# Local currency against USD. For US releases the dollar index replaces USD/USD.
# A common EUR outcome is deliberately retained across the euro-area countries.
MARKETS = {
    "Australia": ("AUDUSD", "ASX200", "AU10Y"),
    "Brazil": ("BRLUSD", "BOVESPA", "BR10Y"),
    "Canada": ("CADUSD", "TSX", "CA10Y"),
    "China": ("CNYUSD", "SHCOMP", "CN10Y"),
    "Euro area": ("EURUSD", "SX5E", "EU10Y"),
    "France": ("EURUSD", "CAC", "FR10Y"),
    "Germany": ("EURUSD", "DAX", "DE10Y"),
    "India": ("INRUSD", "NIFTY", "IN10Y"),
    "Indonesia": ("IDRUSD", "JKSE", "ID10Y"),
    "Italy": ("EURUSD", "FTSEMIB", "IT10Y"),
    "Japan": ("JPYUSD", "NKY", "JP10Y"),
    "Malaysia": ("MYRUSD", "KLSE", "MY10Y"),
    "Mexico": ("MXNUSD", "MXX", "MX10Y"),
    "New Zealand": ("NZDUSD", "NZX50", "NZ10Y"),
    "Philippines": ("PHPUSD", "PSEI", "PH10Y"),
    "Singapore": ("SGDUSD", "STI", "SG10Y"),
    "South Africa": ("ZARUSD", "JSE40", "ZA10Y"),
    "South Korea": ("KRWUSD", "KOSPI", "KR10Y"),
    "Spain": ("EURUSD", "IBEX", "ES10Y"),
    "Switzerland": ("CHFUSD", "SMI", "CH10Y"),
    "Taiwan": ("TWDUSD", "TAIEX", "TW10Y"),
    "Thailand": ("THBUSD", "SET", "TH10Y"),
    "United Kingdom": ("GBPUSD", "FTSE", "UK10Y"),
    "United States": ("DXY", "SPX", "US10Y"),
}
RATES = {"consumer_credit", "credit_spread", "mortgage_approvals", "mortgage_credit_stock",
         "mortgage_rate", "curve_2s10s", "y2_less_policy", "spread_10y_bund", "spread_10y_ust"}
SUPPLEMENT = {"PSEI": "PSEI.PS", "SET": "^SET.BK", "DBA": "DBA"}


def targets(row):
    if row["i"] == "fao_food_price_index":
        yield "commodity", "DBA", "Global FAO line, broad agriculture ETF"
        return
    fx, equity, y10 = MARKETS[row["c"]]
    label = "US dollar index" if fx == "DXY" else "Local FX vs USD"
    yield "fx", fx, label
    yield "equity", equity, "Local index"
    if (row["b"] in ("policy", "rates_curve", "money_banking", "credit")
            or row["i"] in RATES or row["i"].startswith("yield_")):
        yield "yield", y10, "10y government yield, bp"


def clock(row):
    """Approximate availability conservatively when release vintages are absent.

    Each horizon starts on the first actual trading close on or after this
    date. The delay is measured from the end of the period, even on feeds
    that label a month/quarter with its first day.
    """
    f = row["f"].lower()
    i = row["i"]
    if f.startswith("daily"):
        if "annual disclosure" in f:
            return "year", 365
        # Derived daily curves inherit the publication clock of the slower
        # leg, even when their own frequency label omits the qualifier.
        batch = (row.get("c") in {"Australia", "Switzerland"}
                 and (i.startswith("yield_") or i in {"curve_2s10s", "y2_less_policy", "spread_10y_ust"}))
        if batch or "periodic batch" in f or "monthly publication" in f:
            return "month", 60
        if "week" in f or i in {"y2_less_policy", "overnight_less_policy"}:
            return "week", 14
        if i == "neer_daily":
            return "day", 14
        if (row.get("c") == "Euro area" and
                (i.startswith("yield_") or i in {"curve_2s10s", "spread_10y_ust"})):
            return "XECB", 1
        # A European fix or US close can be later than a local equity close.
        if i in {"fx_fix", "fx_usd", "spread_10y_ust", "spread_10y_bund"}:
            return "day", 1
        if i == "equity_volatility" or i.startswith(("yield_", "breakeven_", "real_yield_")):
            return "day", 1
        return "day", 7
    if "quarter" in f:
        return "quarter", 270 if row["b"] == "credit" else 180
    if "month" in f and "semimonth" not in f:
        # GDP denominators can arrive later than the money observations.
        # The checked-in EA building-permit schedule allows over 90 days.
        slow = "gdp" in i or i in {"credit_impulse", "building_permits"}
        return "month", 120 if slow else 75
    return "day", 21  # weekly and semimonthly


def available(stamp, rule):
    day = date.fromisoformat(stamp)
    period, lag = rule
    if period == "XECB":
        # EUR/USD can trade through a TARGET holiday before YC is released.
        from .analogs import _published
        return _published("EU", day)
    if period == "week":
        day += timedelta(days=6 - day.weekday())
    elif period != "day":
        end_month = {"month": day.month, "quarter": 3 * ((day.month + 2) // 3), "year": 12}[period]
        day = date(day.year, end_month, monthrange(day.year, end_month)[1])
    return (day + timedelta(days=lag)).isoformat()


@lru_cache(maxsize=65536)
def _starts(day):
    return tuple(feeds.shift_months(day, -12 * years) for years in (10, 5, 2, 1))


def _daily(row, history, spec, points, visible):
    """Same windows as fetch_all.metrics, with one shared pass over daily dates.

    Three-month changes are computed once by the tab's moves(). Each uses a
    backward-only anchor no more than seven days before its target. Its first
    eligible endpoint is strictly after the print window's left boundary.
    """
    freq = row["f"].lower().split(";")[0]
    tape = [(date.fromisoformat(d), v) for d, v in points]
    dates = [d for d, v in tape]
    windows = {}
    for pos, day in enumerate(dates):
        for years, start in zip((10, 5, 2, 1), _starts(day)):
            if ((dates[0] - start).days <= 10
                    and pos + 1 - bisect_right(dates, start) >= 175 * years):
                windows[day] = (years, start)
                break

    def selected(series, metric):
        days = [d for d, v in series]
        values = [v for d, v in series]
        # A delta needs a valid anchor, so its calendar can differ from the
        # print calendar. The print still selects both windows.
        widths = np.array([j - bisect_right(days, windows[d][1]) if d in windows else 0
                           for j, d in enumerate(days)], dtype=np.int64)
        # scan.slots() selects calendar vs business lags by local density.
        # Gaps can disable further changes. Every survivor is rescored below.
        dense = np.array([w + 1 > .9 * (d - days[j-w]).days
                          for j, (d, w) in enumerate(zip(days, widths))], dtype=bool)
        keep = np.zeros(len(days), dtype=bool)
        for mask, lags in ((dense, (7, 30)), (~dense, (5, 21))):
            if mask.any():
                keep |= mask & screen(values, widths, lags)
        for j in np.flatnonzero(keep):
            obs = days[j]
            if obs.isoformat() not in visible:
                continue
            slim = dict(row, rate_context=None)
            if row["c"] != "India" and (row["i"].startswith(("yield_", "real_yield_", "breakeven_", "ois_meeting_"))
                                         or row["i"] in ("overnight_fix", "interbank_3m")):
                start = bisect_right(dates, obs)
                data = dict(country=row["c"], indicator=row["i"], unit=history["u"], frequency=row["f"],
                            observation_date=obs.isoformat(), value=points[start-1][1])
                comparisons.rate_context(data, points[:start], spec, {})
                slim["rate_context"] = data.get("rate_context")
            candidate = scan.rank(slim, series[j - widths[j]:j + 1], metric,
                                  as_of=obs, years=windows[obs][0], stale=False, expires=None)
            if candidate and candidate["signal"]:
                yield obs, candidate

    winners = dict(selected(tape, "print"))
    changes = [(d, v) for d, v, _ in scan.moves(tape, freq)]
    for day, change in selected(changes, "change_3m"):
        if day not in winners or change["score"] > winners[day]["score"]:
            winners[day] = change  # C11 gives the shorter print label the tie
    return [winners[d] for d in sorted(winners)]


def signals(row, history, spec, as_of):
    """Re-create a synthetic slim + snapshot pair from *each prefix only*.

    Call the production percentile/window and attention builders. This keeps
    print versus 3m selection, missing periods, ranks, rate breaks, flags and
    C11 tie order identical. Never reuse today's comparisons for older dates.
    """
    if spec.get("percentile_eligible") == "false":
        return
    rule = clock(row)
    points = [p for p in history["p"] if p[0] <= as_of and available(p[0], rule) <= as_of]
    if (len(points) < 21 or any(not comparisons.valid(v) for d, v in points)
            or any(a[0] >= b[0] for a, b in zip(points, points[1:]))):
        return
    # Each edition can display only its latest reading. In a weekly,
    # monthly or annual batch, earlier rows still inform that day's score.
    visible = set({available(d, rule): d for d, _ in points}.values())
    freq = row["f"].lower().split(";")[0]
    # fetch_all.metrics uses calendar-month anchors even on some daily
    # series whose full frequency specifies a monthly publication.
    if freq.startswith("daily") and not any(k in row["f"].lower() for k in ("month", "quarter")):
        # Ask the tab whether the line is rankable before using its fast
        # daily windows. Excluded calendar/forecast rows have no such field.
        params = dict(spec, country=row["c"], indicator=row["i"], frequency=row["f"])
        if "percentile" not in feeds.metrics(points[:1], params):
            return
        for winner in _daily(row, history, spec, points, visible):
            yield winner, available(winner["obs_date"], rule)
        return
    for j in range(20, len(points)):
        stamp, value = points[j]
        if stamp not in visible:
            continue
        first_close = available(stamp, rule)
        prefix = points[:j + 1]
        source = dict(country=row["c"], indicator=row["i"], unit=history["u"], frequency=row["f"], state="ok")
        source.update(feeds.metrics(prefix, {**spec, **source}))
        if not source.get("percentile"):
            continue
        slim = {k: row[k] for k in ("c", "i", "b", "u", "f")}
        slim.update(d=stamp, v=round(value, 4 if abs(value) < 10 else 2), st="ok",
                    pcts=source.get("percentile", {}))
        if row["c"] != "India":
            comparisons.rate_context(source, prefix, spec, {})
            slim["rate_context"] = source.get("rate_context")
        doc = dict(as_of=stamp, fetch_utc=stamp + "T12:00:00+00:00")
        choices = scan.candidates(slim, source, dict(history, p=prefix), doc)
        best = min((x for x in choices if x["signal"]),
                   key=lambda x: (-x["score"], x["label"], x["signal"]), default=None)
        if best:
            yield best, first_close


# Dashboard market histories published only as snapshots can sometimes be
# verified independently from allowlisted public publishers. Request only the
# static source-map URL, never a URL or module supplied by a branch snapshot.
PUBLISHERS = {"data-api.ecb.europa.eu", "sdmx.oecd.org", "stats.bis.org", "www.rba.gov.au",
              "fred.stlouisfed.org"}
PARSERS = {"markets", "market_more", "rootseries", "us_peers"}
OECD_IRLT = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/"
             "AUS+KOR+MEX+ZAF.M.IRLT.PA.....?startPeriod=2004&format=csvfile")
OECD_MARKETS = {"Australia": "AUS", "South Korea": "KOR", "Mexico": "MEX", "South Africa": "ZAF"}
GASOLINE = "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMR_PTE_NUS_DPGw.xls"


def _receipt(ctx, url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in PUBLISHERS | {"home.treasury.gov", "www.eia.gov"}:
        raise ValueError("Unexpected Countries publisher")
    path = ctx.cache / "countries" / ctx.as_of / sha256(url.encode()).hexdigest()
    path.parent.mkdir(exist_ok=True, parents=True)
    error = path.with_suffix(".failed")
    if not path.exists() and not error.exists():
        host = parsed.hostname
        if any(f"Countries {host} (HTTP {code})" in ctx.missing for code in (401, 403, 429, 451, 503)):
            return b""
        feeds._space(host)
        try:
            response = requests.get(url, timeout=(8, 60), allow_redirects=False)
            if response.status_code == 200:
                path.write_bytes(response.content)
            else:
                error.write_text(f"HTTP {response.status_code}")
        except requests.RequestException:
            error.write_text("connection")
    if path.exists():
        return path.read_bytes()
    ctx.missing.add(f"Countries {parsed.hostname} ({error.read_text()})")
    return b""


def _gasoline(body):
    """Weekly regular gasoline, all formulations. Refuse other EIA series."""
    import xlrd
    if not body.startswith(b"\xd0\xcf\x11\xe0"):
        return []
    with xlrd.open_workbook(file_contents=body, logfile=StringIO()) as book:
        if "Data 1" not in book.sheet_names():
            return []
        sheet = book.sheet_by_name("Data 1")
        if (sheet.nrows < 4 or sheet.ncols != 2
                or sheet.row_values(1) != ["Sourcekey", "EMM_EPMR_PTE_NUS_DPG"]):
            return []
        return [(xlrd.xldate_as_datetime(sheet.cell_value(i, 0), book.datemode).date().isoformat(),
                 float(sheet.cell_value(i, 1))) for i in range(3, sheet.nrows)
                if sheet.cell_type(i, 0) == xlrd.XL_CELL_DATE and sheet.cell_type(i, 1) == xlrd.XL_CELL_NUMBER]


def _official(ctx, wanted, specs):
    """Other public dashboard tapes, with no market-history account or tokens."""
    from .technical_prices import _official as technical_yield

    nominal = {}
    for tenor in (2, 5, 10, 30):
        key = ("United States", f"yield_{tenor}y")
        if key not in wanted or wanted[key]["frequency"] != "daily":
            continue
        symbol = f"US{tenor}Y"
        try:
            close = ctx.prices.get("tech:" + symbol)
            if close is None:
                frame, _ = technical_yield(ctx, symbol)
                close = frame.close
        except (ValueError, KeyError, RuntimeError, OSError):
            ctx.missing.add("Countries US Treasury curve")
            break
        # Source units are whole bp, the page uses percent. Require the
        # observation, 3m anchor, changes, ranks and depths to match exactly.
        series = [(d.date().isoformat(), round(v / 100, 2)) for d, v in close.items()
                  if d.date().isoformat() <= wanted[key]["observation_date"]]
        if matches(series, wanted[key]):
            yield key, series
            if tenor == 10:
                nominal = dict(series)

    # The History accuracy check independently sources both legs of the
    # Treasury 10y breakeven from the issuer's dated curve archives.
    real = ("United States", "real_yield_10y")
    breakeven = ("United States", "breakeven_10y")
    if real in wanted:
        from history.accuracy_sample import _treasury, _windows
        rates = {}
        for url in _windows("DFII10", None, ["2003-01-02", ctx.as_of]):
            body = _receipt(ctx, url)
            if not body:
                break
            try:
                rates.update(_treasury(body, "10 yr", 1))
            except (KeyError, ValueError):
                ctx.missing.add("Countries US Treasury real curve")
                break
        else:
            series = sorted((d, v) for d, v in rates.items() if d <= wanted[real]["observation_date"])
            if matches(series, wanted[real]):
                yield real, series
                spreads = [(d, round(nominal[d] - v, 2)) for d, v in series if d in nominal]
                if breakeven in wanted and matches(spreads, wanted[breakeven]):
                    yield breakeven, spreads

    # These four page indicators are OECD monthly averages. The original
    # publisher provides the same series in the tab's standard SDMX format.
    for country, area in OECD_MARKETS.items():
        key = (country, "yield_10y")
        spec = specs.get(key, {})
        if (key not in wanted or wanted[key]["frequency"] != "monthly"
                or not spec.get("agency", "").startswith("OECD") or spec["unit"] != wanted[key]["unit"]):
            continue
        body = _receipt(ctx, OECD_IRLT)
        if not body:
            break
        args = dict(spec, params=dict(kind="sdmx", period_end=True, filter={"REF_AREA": area}))
        series = sorted((d, v) for d, v in import_module("market_more").parse(body, args)
                        if d <= wanted[key]["observation_date"] and comparisons.valid(v))
        if matches(series, wanted[key]):
            yield key, series

    key = ("United States", "retail_fuel_price")
    spec = specs.get(key, {})
    if (key in wanted and spec.get("params", {}).get("id") == "GASREGW"
            and wanted[key]["frequency"] == spec["frequency"] == "weekly"):
        raw = _gasoline(_receipt(ctx, GASOLINE))
        points = [(d, v) for d, v in raw if d <= wanted[key]["observation_date"]]
        series, unit = feeds.derive.apply(points, spec)
        if unit == wanted[key]["unit"] and matches(series, wanted[key]):
            yield key, series

    # This is the dashboard's own finite RBI archive. No later December
    # observations or web requests are needed to replay its actual dates.
    for name in ("overnight_fix", "overnight_treps"):
        key = ("India", name)
        spec = specs.get(key, {})
        params = spec.get("params", {})
        if (key in wanted and spec.get("module") == "rbi_live" and params.get("kind") == "mmo"
                and spec["unit"] == wanted[key]["unit"] and spec["frequency"] == wanted[key]["frequency"]):
            col = params["col"]
            archive = json.loads((feeds.ROOT / "mod/rbi_mmo_history.json").read_bytes())
            yield key, sorted((d, data[col]) for d, data in archive.items()
                              if d <= wanted[key]["observation_date"] and comparisons.valid(data.get(col)))


def _supplement(ctx, wanted, specs, public):
    """Require C11's exact evidence hash, transform and comparison checks."""
    inputs = dict(_official(ctx, wanted, specs))
    for key, source in wanted.items():
        spec = specs.get(key)
        if not spec or key in inputs:
            continue
        url = urlsplit(spec["url"])
        if (url.scheme != "https" or url.netloc not in PUBLISHERS or spec["method"] != "GET"
                or spec["discover"] or spec["discover_second"] or spec.get("splice_into")
                or source.get("source_url") != spec["url"] or source.get("publisher", {}).get("used")
                or spec["module"] not in PARSERS or spec["module"] != source.get("module")
                or spec["frequency"] != source["frequency"] or source["state"] != "ok"):
            continue
        body = _receipt(ctx, spec["url"])
        payload = vintage(body, source.get("evidence_sha256"), source["observation_date"])
        if not payload:
            if body:
                ctx.missing.add(f"Countries {url.hostname} (unmatched vintage)")
            continue
        params = {**spec, "indicator": spec.get("parser_indicator") or key[1]}
        if key[1] == "interbank_3m" and url.hostname == "sdmx.oecd.org":
            params["_oecd"] = spec["_oecd"] = {}
        points = {}
        for day, value in import_module(spec["module"]).parse(payload, params):
            if day <= source["observation_date"] and comparisons.valid(value):
                if day in points and points[day] != value:
                    raise ValueError("Conflicting country history")
                points[day] = value
        series, unit = feeds.derive.apply(sorted(points.items()), spec)
        if unit == source["unit"] and matches(series, source):
            inputs[key] = series

    # C11's spread, slope and policy calculations require both verified legs.
    for key, hist in public.items():
        if key[1] == "policy_rate":
            inputs[key] = hist["p"]
    derived = feeds.derive.derive(inputs, sorted({c for c, _ in inputs}), {}, money_rows=specs)
    for key, series in derived.items():
        archived = key == ("India", "overnight_less_policy") and ("India", "overnight_fix") in inputs
        if key in wanted and (archived or matches(series, wanted[key])):
            inputs[key] = series
    for key, series in inputs.items():
        if key in public or key[1] in scan.HIDDEN:
            continue
        source = wanted[key]
        start = feeds.shift_months(date.fromisoformat(source["observation_date"]), -240).isoformat()
        public[key] = dict(f=source["frequency"], u=source["unit"],
                           p=[[d, v] for d, v in series if d > start])


def _edition(ctx):
    root = ctx.inputs / "countries-data"
    audit(root)  # Reject non-public market histories and nested series before replay.
    doc = json.loads((root / "countries.json").read_bytes())
    snap = json.loads((root / "snapshot.json").read_bytes())
    if (doc["as_of"], doc["fetch_utc"]) != (snap["as_of"], snap["fetch_utc"]):
        raise ValueError("Countries edition mismatch")
    specs = {(r["country"], r["indicator"]): r for r in feeds.read_map()}
    files = {path.stem: data for path, data in histories(root)}
    wanted, rows, public = {}, {}, {}
    for row in doc["rows"]:
        c, i = key = row["c"], row["i"]
        source = snap["series"].get(f"{c}/{i}")
        if (i in scan.HIDDEN or not source or row["st"] not in ("ok", "retained")
                or not comparisons.valid(row.get("v")) or not comparisons.valid(source.get("value"))
                or round(source["value"], 4 if abs(source["value"]) < 10 else 2) != row["v"]
                or (source["country"], source["indicator"]) != key or source["state"] != row["st"]
                or row["f"] != source["frequency"] or row["d"] != source["observation_date"]
                or row["d"] > doc["as_of"]):
            continue
        history = files.get(slug(c), {}).get(i)
        if not row["pcts"] and not history:
            continue
        # Annual windows max out at ten points, below C11's minimum of 21.
        if not any(k in row["f"].lower() for k in ("daily", "week", "month", "quarter")):
            continue
        rows[key] = row
        if history:
            if (history["u"] == source["unit"] and history["f"] == row["f"]
                    and history["p"] and history["p"][-1] == [row["d"], source["value"]]):
                public[key] = history
        else:
            wanted[key] = source
    # The RBA matched-date slope is a hidden input to the displayed curve.
    # Its 10y leg is distinct from the separately displayed OECD monthly 10y.
    slope = snap["series"].get("Australia/slope_2s10s")
    if (slope and ("Australia", "curve_2s10s") in wanted
            and slope.get("country") == "Australia" and slope.get("indicator") == "slope_2s10s"):
        wanted["Australia", "slope_2s10s"] = slope
    _supplement(ctx, wanted, specs, public)
    return rows, public, specs, snap["series"]


def _duplicate(key, public, snapshot):
    c, i = key
    if i == "fx_usd" and public.get((c, "fx_fix")) == public[key]:
        a, b = (snapshot[f"{c}/{k}"] for k in ("fx_usd", "fx_fix"))
        digest = a.get("evidence_sha256")
        return bool(a.get("source_url") and a["source_url"] == b.get("source_url")
                    and isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest)
                    and digest == b.get("evidence_sha256"))
    return False


def replay(ctx):
    from .prices import yahoo
    rows, public, specs, snapshot = _edition(ctx)
    for asset, ticker in SUPPLEMENT.items():
        if asset not in ctx.prices:
            frame = yahoo(ctx, ticker)
            if not frame.empty:
                ctx.add_price(asset, frame.close, "%", "Yahoo " + ticker)
    global_seen = set()
    for key, row in rows.items():
        if row["c"] not in MARKETS:
            ctx.missing.add("Countries unmapped economy")
            continue
        c, i = key
        instrument = scan.identity(row)[1]
        mapping = dict(tab="countries", id=f"{c}|{i}", x=dict(instrument=instrument))
        period, days = clock(row)
        timing = "next ECB session" if period == "XECB" else f"{period} end + {days}d (assumed)"
        if key in public and public[key]["p"] and c == "India" and i.startswith("overnight_"):
            timing += ", RBI public archive through " + public[key]["p"][-1][0]
        if key not in public:
            timing += ", no verified public history"
            if row["pcts"]:
                source = urlsplit(specs.get(key, {}).get("url", "")).hostname
                ctx.missing.add("Countries " + (source or "derived inputs") + " (missing history)")
        outcomes = [(role, symbol, f"{label}, {timing}") for role, symbol, label in targets(row)]
        for role, symbol, note in outcomes:
            ctx.map(mapping, symbol, role=role, note=note)
        if key not in public or _duplicate(key, public, snapshot):
            continue
        if instrument == "FAO_FOOD":
            if instrument in global_seen:
                continue
            global_seen.add(instrument)
        for event, first_close in signals(row, public[key], specs.get(key, {}), ctx.as_of):
            for role, symbol, note in outcomes:
                ctx.emit(event, symbol, available=first_close, note=note, role=role)
