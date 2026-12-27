"""Audit dashboard observation dates against the previous Singapore day's market close.

python -m scripts.freshness --branch technicals --root out --out out/freshness.json
python -m scripts.freshness --all --out /tmp/freshness.json

The local form reads the exact publish directory. --all pins one commit per data
branch, downloads only its required public inputs and reproduces the same audit.
Neither mode copies observations, source values, free text or time series.
"""

import argparse
import json
import os
import re
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from zoneinfo import ZoneInfo

from hybrid.audit_output import FX_CLOSE_SOURCES

BRANCHES = ("technicals", "hybrid", "vol", "drivers", "countries")
PRIMARY = dict(
    technicals="indicators.json",
    hybrid="hybrid.json",
    vol="vol.json",
    drivers="drivers.json",
    countries="countries.json",
)
DAY = timedelta(days=1)
COUNTRY = {
    "Australia": "AUD",
    "Brazil": "BRL",
    "Canada": "CAD",
    "China": "CNY",
    "Euro area": "EUR",
    "France": "FR",
    "Germany": "DE",
    "India": "INR",
    "Indonesia": "IDR",
    "Italy": "IT",
    "Japan": "JPY",
    "Malaysia": "MYR",
    "Mexico": "MXN",
    "New Zealand": "NZD",
    "Philippines": "PHP",
    "Singapore": "SGD",
    "South Africa": "ZAR",
    "South Korea": "KRW",
    "Spain": "ES",
    "Switzerland": "CHF",
    "Taiwan": "TWD",
    "Thailand": "THB",
    "United Kingdom": "GBP",
    "United States": "USD",
}
# Use venue trading days for prices, and currency-specific fixing/settlement
# calendars for rates. A Fed H.10 bridge retains the Federal Reserve calendar.
VENUE = {
    **dict.fromkeys("DJI SPX NDX RTY SOX EWZ CPER USO TLT EEM GLD FXI VIX VXN OVX MOVE".split(), "XNYS"),
    **dict.fromkeys("WTI_FUT BRENT_FUT NATGAS_FUT GOLD GOLD_FUT SILVER_FUT COPPER".split(), "XCME"),
    **dict.fromkeys("BRENT_SPOT WTI_SPOT NATGAS_SPOT".split(), "XFED"),
    "DAX": "XETR",
    "SX5E": "XETR",
    "STI": "XSES",
    "FTXIN9": "XSHG",
    "CSI300": "XSHG",
    "ASX200": "XASX",
    "NKY": "XJPX",
    "N225": "XJPX",
    "KOSPI": "XKRX",
    "TAIEX": "XTAI",
    "NIFTY": "XNSE",
    "BOVESPA": "BVMF",
    "HSCEI": "XHKG",
    "HSTECH": "XHKG",
    "HSI": "XHKG",
    "FTSE": "XLON",
    "SET": "THB",
    "DXY": "FX",
    "XAUUSD": "FX",
    "XAGUSD": "FX",
    "EU2Y": "XECB",
    "EU10Y": "XECB",
    "UK10Y": "GBP",
    "AU10Y": "AUD",
    "JP10Y": "JPY",
    "UST10": "XSIF",
    "DFII10": "XSIF",
    "T10YIE": "XSIF",
    "USD5YSPREAD": "XSIF",
    "DE2Y": "DE",
    "DE10Y": "DE",
    "DIFF_EUR": "XSIF+XECB",
    "DIFF_JPY": "XSIF+JPY",
}
ISO = {
    "USD",
    "EUR",
    "JPY",
    "GBP",
    "CHF",
    "CAD",
    "AUD",
    "NZD",
    "NOK",
    "SEK",
    "DKK",
    "CNH",
    "CNY",
    "INR",
    "KRW",
    "THB",
    "MYR",
    "TWD",
    "SGD",
    "HKD",
    "PHP",
    "IDR",
    "BRL",
    "CLP",
    "COP",
    "MXN",
    "ZAR",
    "TRY",
    "HUF",
    "PLN",
    "CZK",
    "ILS",
}
LOCAL = {"CNY", "INR", "IDR", "KRW", "MYR", "PHP", "TWD", "THB"}
MARKET_BUCKETS = {"markets", "rates_curve", "financial_conditions", "fx_detail"}
COUNTRY_EXTRA = {
    "energy_commodities": {"retail_petrol_price", "retail_diesel_price", "retail_fuel_price"},
    "external": {"foreign_equity_flow", "foreign_bond_flow", "equity_flows", "bond_flows"},
    "inflation": {"inflation_expectations"},
}
CADENCES = {"daily", "weekly", "source_schedule", "trade-driven"}
REASONS = {
    "source_scheduled",
    "last_dtcc_print",
    "not_reported",
    "source_lag",
    "ecb_curve_publication",
    "retained",
    "print_depth_or_disclosure",
    "off_calendar",
    "future_date",
    "cftc_weekly",
    "legacy_energy_spot_publication",
    "previous_close",
    "weekly_close",
    "short_fx_week",
    "bridge",
    "bridge-yahoo",
    "bridge-dukascopy",
    "partial_or_unavailable",
    "published_after_previous_close",
    "missing_noon_observation",
    "no_new_fx_observation",
    "noon_bridge_not_enabled",
    "noon_source_unavailable",
}


def symbol_calendar(symbol, branch, fixing=""):
    if symbol in ("BRENT", "WTI", "NATGAS"):
        if branch in ("vol", "hybrid") and "publisher daily" in fixing.lower():
            return "XFED"
        return "XCME"  # Yahoo BZ=F is the NYMEX Brent Last Day Financial contract.
    if symbol in VENUE:
        return VENUE[symbol]
    if re.fullmatch(r"US\d+Y(?:\d+Y)?", symbol):
        return "XSIF"
    if "5Y" in symbol and symbol[:3] in ISO:
        return symbol[:3]
    if symbol[:3] in ISO and symbol[3:] in ISO:
        c1, c2 = symbol[:3], symbol[3:]
        noon = "12:00 america/new_york" in fixing.lower() or "noon" in fixing.lower()
        ecb = "ecb" in fixing.lower()
        if noon or ecb:
            return "+".join(v for flag, v in ((noon, "XFED"), (ecb, "XECB")) if flag)
        if symbol == "USDCNH":
            return "FX"
        # Nondeliverable/local quotes and NY-roll paths with local quote hours.
        local = sorted({c1, c2} & LOCAL)
        return "+".join(local) if local else "FX"
    raise ValueError(f"Unmapped market calendar for {branch}/{symbol}")


@lru_cache(maxsize=512)
def _sessions(market, year):
    import holidays

    first, last = date(year, 1, 1), date(year, 12, 31)
    days = (first + n * DAY for n in range((last - first).days + 1))
    if market == "FX":
        return frozenset(d for d in days if d.weekday() < 5 and (d.month, d.day) not in ((1, 1), (12, 25)))
    if market in ("FR", "DE", "IT", "ES", "USD"):
        if market in ("FR", "DE", "IT", "ES"):
            closed = holidays.country_holidays(market, years=year)
        else:
            closed = holidays.financial_holidays("XSIF", years=year)
    elif market in ISO or market == "CLP" or market == "COP":
        # This existing settlement calendar includes exceptional BNM holidays
        # and MNB working Saturdays.
        from technicals.sdr_calendars import business_dates

        return frozenset(business_dates(market, first, last))
    else:
        closed = holidays.financial_holidays(market, years=year)
    return frozenset(d for d in days if d.weekday() < 5 and d not in closed)


def is_session(calendar, day):
    return all(day in _sessions(k, day.year) for k in calendar.split("+"))


def last_fx_session(day):
    """The latest 17:00 New York FX close on or before `day` (none on a weekend, 25 December or 1 January)."""
    return prior_close(day + DAY, "FX", "daily")


@lru_cache(maxsize=4096)
def prior_close(sgt_day, calendar, cadence):
    d = sgt_day - DAY
    if cadence == "weekly":
        d -= ((d.weekday() - 4) % 7) * DAY  # indicators use Friday-labelled weeks
    while not is_session(calendar, d):
        d -= DAY
    return d


def technical_fx_week(friday):
    # NY-roll studies require five sessions. Local quiet hours can carry, so
    # only a scheduled global FX closure disqualifies a week here.
    while any(not is_session("FX", friday - i * DAY) for i in range(5)):
        friday -= 7 * DAY
    return friday


def lag(calendar, start, end):
    if start >= end:
        return 0
    return sum(is_session(calendar, start + i * DAY) for i in range(1, (end - start).days + 1))


def iso(value):
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        raise ValueError("Invalid observation date")
    return date.fromisoformat(value)


def row(day, key, last, calendar, *, cadence="daily", reason=None, cutoff=None):
    expected = None if cadence == "trade-driven" else prior_close(cutoff or day, calendar, cadence)
    observed = iso(last)
    behind = None
    if observed is None:
        status, reason = "unavailable", "not_reported"
    elif cadence == "source_schedule":
        status, reason = "source_schedule", reason or "source_scheduled"
    elif observed > day:
        status, reason = "future", "future_date"
    elif cadence == "trade-driven":
        status, reason = "last_print", "last_dtcc_print"
    elif not is_session(calendar, observed):
        status, reason = "off_calendar", "off_calendar"
    else:
        behind = lag(calendar, observed, expected)
        status = "stale" if behind else "fresh"
        if behind:
            reason = reason or "source_lag"
        elif reason not in ("bridge", "bridge-yahoo", "bridge-dukascopy"):
            reason = (
                "published_after_previous_close"
                if observed > expected
                else ("weekly_close" if cadence == "weekly" else "previous_close")
            )
    return dict(
        id=key,
        last=last,
        expected=expected.isoformat() if expected else None,
        calendar=calendar,
        cadence=cadence,
        lag_sessions=behind,
        status=status,
        reason=reason,
    )


def load(root, name):
    with (root / name).open(encoding="utf-8") as f:
        return json.load(f)


def bridge_source(a):
    day = a.get("last_date")
    if a.get("fx_history") == "ny17-v1":
        return a.get("fx_coverage", {}).get("latest_source") if day else None
    if day:
        for source, dates in (a.get("bridge_sources") or {}).items():
            if day in dates:
                return source
        if day in (a.get("bridge_dates") or []):  # Legacy Dukascopy-only metadata.
            return "bridge-dukascopy"
    return None


def spot_row(day, a, branch):
    symbol = a["symbol"]
    cal = symbol_calendar(symbol, branch, "" if a.get("fx_history") == "ny17-v1" else a.get("fixing") or "")
    result = row(day, symbol, a["last_date"], cal, reason=spot_reason(a, symbol))
    # A newer missing quote explains the lag. Keep the actual origin of the
    # last observed date independently, including Yahoo-backed cross legs.
    source = bridge_source(a)
    if source:
        result["source"] = source
    return result


def spot_reason(a, symbol):
    if a.get("fx_history") == "ny17-v1":
        return "no_new_fx_observation"
    bridge_status = a.get("bridge_status")
    if bridge_status:
        return {
            "not_enabled": "noon_bridge_not_enabled",
            "no_quote": "missing_noon_observation",
            "source_error": "noon_source_unavailable",
        }[bridge_status]
    source = bridge_source(a)
    if source:
        return source
    if symbol in ("EU2Y", "EU10Y"):
        return "ecb_curve_publication"
    if symbol.endswith("_SPOT") or (
        "publisher daily" in str(a.get("fixing")).lower() and symbol in ("WTI", "BRENT", "NATGAS")
    ):
        return "legacy_energy_spot_publication"
    if "DTCC 5Y print median" in a.get("name", ""):
        return "print_depth_or_disclosure"
    if a.get("retained"):
        return "retained"
    return None


def technicals(doc, root, day):
    base = {a["id"]: a for a in load(root, "index.json")["assets"]}
    if set(base) != {a["id"] for a in doc["assets"]}:
        raise ValueError("Technicals source and indicator universes differ")
    for a in doc["assets"]:
        key = a["id"]
        cal = symbol_calendar(key, "technicals")
        reason = spot_reason(a, key)
        yield row(day, key, a["daily"], cal, reason=reason)
        cutoff = day
        if key[:3] in ISO and key[3:] in ISO:
            friday = day - DAY
            friday -= ((friday.weekday() - 4) % 7) * DAY
            cutoff -= friday - technical_fx_week(friday)
        weekly = row(day, key + "/weekly", a.get("weeklySession"), cal, cadence="weekly", reason=reason, cutoff=cutoff)
        if day != cutoff and weekly["status"] == "fresh":
            weekly["reason"] = "short_fx_week"
        yield weekly
        if base[key]["daily"] != a["daily"]:  # retained dashboard and native input dates can differ
            yield row(day, key + "/native", base[key]["daily"], cal, reason="partial_or_unavailable")


def hybrid(doc, root, day):
    for a in doc["universe"]:
        yield spot_row(day, a, "hybrid")
    if doc.get("implied", {}).get("coverage"):
        yield row(day, "DTCC/option_marks", doc["implied"]["coverage"]["marks_last"], "FX")


def vol(doc, root, day):
    from vol.dtcc import SOURCE as DTCC_FX_SOURCE

    for a in doc["universe"]:
        symbol = a["symbol"]
        yield spot_row(day, a, "vol")
        if a["range_first"] or a["range_last"] or a["ohlc_rows"]:
            yield row(day, symbol + "/range", a["range_last"], symbol_calendar(symbol, "vol"))
    for a in doc["cboe"]:
        yield row(day, "CBOE/" + a["index"], a["last_date"], "XNYS")
    yield row(day, "DTCC/reports", doc["dtcc"]["last_report"], "XFED")
    # The ranks omit an old or unusable quote. The asset detail identifies the
    # actual latest observed option mark even when it cannot price today's window.
    for a in doc["universe"]:
        symbol = a["symbol"]
        detail = load(root, asset_path(symbol))
        if detail["as_of"] != doc["as_of"] or detail["symbol"] != symbol:
            raise ValueError("Vol asset shard identity or date mismatch")
        for tenor, outcome in detail["tenors"].items():
            info = outcome["iv_info"]
            if info["provider"] == DTCC_FX_SOURCE:
                yield row(day, f"{symbol}/IV/{int(tenor)}", info["history_end"] or info["date"], "FX", cadence="trade-driven")
            elif info["history_start"] or info["date"]:
                last = info["history_end"] or info["date"]
                calendar = "XNYS" if (info["provider"] or "").lower().startswith("cboe") else "FX"
                yield row(day, f"{symbol}/IV/{int(tenor)}", last, calendar)


def drivers(doc, root, day):
    if "input_dates" in doc:
        from drivers_live.build import YAHOO

        for key in (*YAHOO, "US2Y"):
            # Includes unavailable inputs. Dollar differential rows below use
            # the actual leg dates instead of the latest calculation date.
            yield row(day, "inputs/" + key, doc["input_dates"].get(key), symbol_calendar(key, "drivers"))
    for a in doc["targets"]:
        key = a["key"]
        cal = symbol_calendar(key, "drivers")
        yield row(day, key, a["last_date"], cal)
        for r in a["drivers"]:
            common = "+".join(sorted(set((cal + "+" + symbol_calendar(r["key"], "drivers")).split("+"))))
            yield row(day, key + "/with/" + r["key"], r["last_common"], common)
        if a.get("model"):
            calendars = set(cal.split("+"))
            for k in a["model"]["drivers"]:
                calendars.update(symbol_calendar(k, "drivers").split("+"))
            yield row(day, key + "/model", a["model"]["to"], "+".join(sorted(calendars)))
    d = doc["dollar"]
    for r in d["rates"]:
        c = r["ccy"]
        local = "XECB" if c == "EUR" else "JPY"
        yield row(day, "dollar/" + c + "/US2Y", r["us_last"], "XSIF")
        yield row(day, "dollar/" + c + "/local2Y", r["other_last"], local)
        # The chart differential can be forward-filled. Date it by the oldest
        # observed leg rather than its most recent calculation timestamp.
        legs = [r["us_last"], r["other_last"], r["as_of"]]
        yield row(day, "dollar/" + c + "/differential", min(legs) if all(legs) else None, "XSIF+" + local)
    if d.get("risk"):
        yield row(day, "dollar/risk", d["risk"]["to"], "XNYS")
    if d.get("sell_america") is not None:
        yield row(day, "dollar/sell_america", d["sell_america"].get("to"), "XNYS+XSIF")
    for k in ("lev", "am"):
        v = (d.get("cftc") or {}).get(k) or {}
        yield row(day, "dollar/CFTC/" + k, v.get("as_of"), "XFED",
                  cadence="source_schedule", reason="cftc_weekly")


def countries(doc, root, day):
    for a in doc["rows"]:
        b, i = a["b"], a["i"]
        if b not in MARKET_BUCKETS and i not in COUNTRY_EXTRA.get(b, set()):
            continue
        country = a["c"]
        cal = COUNTRY[country]
        if i == "spread_10y_ust" and cal != "USD":
            cal += "+XSIF"
        elif i == "spread_10y_bund" and cal != "DE":
            cal += "+DE"
        if i in ("fx_usd", "fx_fix") and (
            a.get("ag") == "European Central Bank" or "bancaditalia" in a.get("src", "")
        ):
            cal = "XECB"
        freq = (a["f"] or "").lower()
        cadence = "daily" if freq.startswith("daily") else "source_schedule"
        # Some rows carry the release/as-of date even when no observation exists.
        last = a["d"] if a.get("v") is not None else None
        if last and a.get("benchmark_date"):
            last = min(last, a["benchmark_date"])
        yield row(
            day,
            "/".join((country, b, i)),
            last,
            cal,
            cadence=cadence,
            reason="source_scheduled" if "publication" in freq else None,
        )


READERS = dict(technicals=technicals, hybrid=hybrid, vol=vol, drivers=drivers, countries=countries)


def validate_report(report, branch=None):
    if (
        not isinstance(report, dict)
        or set(report) != {"schema", "branch", "as_of", "series"}
        or type(report["schema"]) is not int
        or report["schema"] != 1
        or report["branch"] not in BRANCHES
        or (branch is not None and report["branch"] != branch)
        or not iso(report["as_of"])
    ):
        raise ValueError("Invalid freshness header")
    if not isinstance(report["series"], list) or not report["series"]:
        raise ValueError("Empty freshness universe")
    ids = set()
    fields = {"id", "last", "expected", "calendar", "cadence", "lag_sessions", "status", "reason"}
    markets = set(VENUE.values()) | ISO | {"IFEU", "FR", "DE", "IT", "ES", "XSIF", "XECB", "XFED", "COP", "CLP"}
    for r in report["series"]:
        if (
            not isinstance(r, dict)
            or set(r) - {"source"} != fields
            or ("source" in r and (branch or report["branch"]) not in ("hybrid", "vol"))
            or ("source" in r and (r["source"] not in FX_CLOSE_SOURCES | {"bridge-yahoo", "bridge-dukascopy"} or not r["last"]))
            or not isinstance(r["id"], str)
            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_ /-]{0,134}", r["id"])
            or r["id"] in ids
        ):
            raise ValueError("Duplicate or invalid freshness identity")
        ids.add(r["id"])
        if (
            (iso(r["expected"]) is None) != (r["cadence"] == "trade-driven")
            or r["cadence"] not in CADENCES
            or r["reason"] not in REASONS
            or not set(r["calendar"].split("+")) <= markets
        ):
            raise ValueError("Invalid freshness metadata")
        state = r["status"]
        last = iso(r["last"])
        n = r["lag_sessions"]
        if r["cadence"] == "trade-driven":
            if (report["branch"] != "vol" or not re.fullmatch(r"[A-Z]{6}/IV/(5|10|21|42|63|126|252)", r["id"])
                    or r["calendar"] != "FX" or "source" in r):
                raise ValueError("Invalid trade-driven IV identity")
            if (state, r["reason"]) not in (("last_print", "last_dtcc_print"), ("unavailable", "not_reported"), ("future", "future_date")):
                raise ValueError("Invalid trade-driven IV status")
        elif state == "last_print" or r["reason"] == "last_dtcc_print":
            raise ValueError("Unexpected trade-driven IV status")
        if state not in ("unavailable", "source_schedule", "stale", "fresh", "off_calendar", "future", "last_print") or (
            state == "unavailable"
        ) != (last is None):
            raise ValueError("Invalid freshness status")
        if state in ("stale", "fresh"):
            if type(n) is not int or not 0 <= n <= 100_000 or (state == "fresh") != (n == 0):
                raise ValueError("Invalid freshness age")
        elif n is not None:
            raise ValueError("Unexpected freshness age")
    return report


def build(branch, root, day):
    doc = load(root, PRIMARY[branch])
    series = sorted(READERS[branch](doc, root, day), key=lambda r: r["id"])
    return validate_report(dict(schema=1, branch=branch, as_of=day.isoformat(), series=series), branch)


RAW_FILE = re.compile(r"https://raw\.githubusercontent\.com/([^/]+/[^/]+)/([^/]+)/(.+)")


def download(url):
    """Read a URL. A raw.githubusercontent.com file it cannot get is read once more through the GitHub API.

    26 Dec 2026, 16:17-17:17 UTC: raw downloads failed on the runners for an hour while the API still answered. Every
    tab read as behind, and the watchdog lost its record of first sightings and of the day's re-runs.
    """
    try:
        return _open(url)
    except (OSError, HTTPException):
        raw = RAW_FILE.fullmatch(url)
        if not raw or not (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")):
            raise
        repo, ref, path = raw.groups()
        return _open(f"https://api.github.com/repos/{repo}/contents/{path}?ref={ref}", "application/vnd.github.raw+json")


def _open(url, accept="application/vnd.github+json"):
    headers = {"User-Agent": "MacroDesk-freshness"}
    # Unauthenticated API calls from shared Actions runners hit the 60-an-hour limit (Desk health 403s, 14-15 Dec
    # 2026), so send the job's own token to the GitHub API only; raw downloads stay anonymous.
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=35) as f:
        return f.read()


def asset_path(symbol):
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,31}", symbol):
        raise ValueError("Invalid Vol symbol in source manifest")
    return f"assets/{symbol}.json"


def extra_inputs(branch, primary):
    if branch == "technicals":
        return ["index.json"]
    if branch == "vol":
        return [asset_path(a["symbol"]) for a in primary["universe"]]
    return []


def remote(branch, root, day):
    repo = "mayank201181/Claudemacrotrades"
    ref = json.loads(download(f"https://api.github.com/repos/{repo}/git/ref/heads/{branch}-data"))["object"]["sha"]
    if not re.fullmatch("[0-9a-f]{40}", ref):
        raise ValueError("Invalid branch commit")
    directory = root / branch
    directory.mkdir()

    def fetch(name):
        target = directory / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(download(f"https://raw.githubusercontent.com/{repo}/{ref}/{name}"))

    fetch(PRIMARY[branch])
    extra = extra_inputs(branch, load(directory, PRIMARY[branch]))
    if extra:
        with ThreadPoolExecutor(12) as pool:
            list(pool.map(fetch, extra))
    return build(branch, directory, day)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--branch", choices=BRANCHES)
    group.add_argument("--all", action="store_true")
    cli.add_argument("--root", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--as-of", type=datetime.fromisoformat)
    args = cli.parse_args()
    instant = args.as_of or datetime.now(UTC)
    if instant.tzinfo is None:
        cli.error("--as-of requires a timezone-aware instant")
    day = instant.astimezone(ZoneInfo("Asia/Singapore")).date()
    if args.all:
        with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor(5) as pool:
            data = {
                "schema": 1,
                "as_of": day.isoformat(),
                "branches": list(pool.map(lambda b: remote(b, Path(work), day), BRANCHES)),
            }
    else:
        if args.root is None:
            cli.error("--root is required for a branch export")
        data = build(args.branch, args.root, day)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
