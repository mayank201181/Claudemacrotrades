"""Rank the same transformed prints and three-month changes as Countries.

Run after slim, while histories are still together. Use the current vintage of
each page metric (including its y/y or m/m transform). There is no consensus
history to infer a release surprise from. No history, price, source text or
release payload leaves this step. The India publisher is untouched.
"""
import argparse
from bisect import bisect_right
from datetime import UTC, date, datetime, time, timedelta
import json
import math
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from attention.score import report, score, write_report
from .comparisons import valid
from .fetch_all import shift_months
from .market_history import histories, slug

SGT = ZoneInfo("Asia/Singapore")
HIDDEN = {"rates_curve_policy_rate", "rates_curve_yield_2y", "rates_curve_yield_10y", "slope_2s10s"}
MARKETS = {"markets", "rates_curve", "financial_conditions", "fx_detail"}
SHORT = {"United States": "US", "United Kingdom": "UK", "Euro area": "EA"}
ACRONYMS = set("ara cb cpi dram eu fao fdi fx gdp imf m1 m2 m3 neer nfc niip npl oecd pmi ppi reer tic treps us usd ust".split())
TERMS = dict(yoy="y/y", mom="m/m", qoq="q/q", ann="annualised", chg12m="12m change",
             china="China", fed="Fed", wei="WEI", bop="BoP", bund="Bund", y2="2y")
DAY = timedelta(days=1)


def identity(r):
    """Use the on-page key to jump, and an underlying for cross-source matches."""
    c, i = r["c"], r["i"]
    instrument = f"{c}|{i}"
    title = " ".join(w.upper() if w in ACRONYMS else TERMS.get(w, w) for w in i.split("_"))
    if i == "fao_food_price_index":  # the same world index appears under many countries
        return "Global FAO food prices y/y", "FAO_FOOD"
    if i.endswith(("_gdp", "_gdp_chg12m")):
        title = title.replace(" GDP", "/GDP")
    if c == "Singapore" and i == "monthly_fiscal":
        title = "government operating revenue"
    if i == "fx_reserves":
        title = "FX reserves, 3m % change"
    if r["f"].lower().startswith("monthly"):
        if i == "interbank_3m":
            title = "3m interbank rate (monthly avg)"
        elif i.startswith("yield_"):
            title = i.split("_")[1] + " yield (monthly avg)"
    if i == "core_cpi_mom" and r["f"].lower().startswith("quarter"):
        title = "core CPI q/q"
    # "Policy less CPI y/y" is a spread, not y/y growth of the spread.
    unit = "" if i == "real_policy_rate" else r["u"].lower()
    for pattern, suffix in ((r"\byoy\b|y/y", "y/y"), (r"\bmom\b|m/m", "m/m"), (r"\bqoq\b|q/q", "q/q")):
        if re.search(pattern, unit) and suffix not in title:
            title += " " + suffix
            break
    if i in ("fx_fix", "fx_usd") and re.fullmatch("[A-Z]{3} per USD", r["u"]):
        base = r["u"][:3]
        instrument = base + "USD" if base in ("EUR", "GBP", "AUD", "NZD") else "USD" + base
        # The quote direction on the page can differ from the desk pair.
        title = r["u"] + (" fix" if i == "fx_fix" else "")
    if i.startswith("yield_") and r["f"].lower().startswith("daily"):
        prefix = {"United States": "UST", "Japan": "JP", "Euro area": "EU", "Germany": "DE",
                  "United Kingdom": "UK", "Australia": "AU"}.get(c)
        if prefix:
            instrument = prefix + i.split("_")[1].upper()
    return f"{SHORT.get(c, c)} · {title}", instrument


def freshness(r, doc, obs):
    """Mirror the tab's source warnings, including decision and release lags."""
    f = r["f"].lower()
    daily = any(period in f for period in ("daily", "business", "trading"))
    days = (300 if r["b"] == "credit" else 21 if "week" in f else
            7 if daily else 75 if "month" in f else 200 if "quarter" in f else 500)
    expiry = datetime.combine(obs + (days + 1) * DAY, time(), SGT)
    stale = r["st"] != "ok" or any(r.get(k) for k in ("pending", "policy_check", "lag"))
    stale |= (date.fromisoformat(doc["as_of"]) - obs).days > days
    if r.get("session"):
        dates = doc.get("sessions", {}).get(r["session"], [])
        through = min(r["d"], r.get("benchmark_date") or r["d"])
        next_day = next((d for d in dates if d > through), None)
        if r.get("session_status") != "fresh" or r.get("lag_sessions") != 0 or not next_day:
            stale = True
        else:
            expiry = min(expiry, datetime.combine(date.fromisoformat(next_day) + DAY, time(), SGT))
    elif daily and r["b"] in MARKETS:
        stale = True  # calendar check unavailable
    survey = r.get("survey") or {}
    if survey.get("due"):
        after_due = date.fromisoformat(survey["due"]) + DAY
        expiry = min(expiry, datetime.combine(after_due, time(), ZoneInfo("Europe/London")))
    stale = stale or bool(survey.get("concept_warning")) or datetime.fromisoformat(doc["fetch_utc"]) >= expiry
    return stale, expiry.astimezone(UTC).isoformat()


def month(d):
    return d.year * 12 + d.month - 1


def slots(points, freq):
    """Preserve missing releases, e.g. September to November is not one month."""
    end = points[-1][0]
    if freq in ("monthly", "semimonthly"):
        per_month = 1 if freq == "monthly" else 2
        periods = {month(d) * per_month + (per_month == 2 and d.day > 15): (d, v) for d, v in points}
        if len(periods) == len(points):
            grid = []
            for index in range(min(periods), max(periods) + 1):
                m, half = divmod(index, per_month)
                grid.append(periods.get(index, (date(m // 12, m % 12 + 1, 1 + 15 * half), None)))
            return grid, (None, per_month)
    if freq == "weekly":
        weeks = {((end - d).days + 3) // 7: (d, v) for d, v in points}
        if len(weeks) == len(points):
            return [weeks.get(w, (end - 7 * w * DAY, None))
                    for w in range(max(weeks), -1, -1)], (1, 4)
    if freq.startswith("daily"):
        # A calendar-daily policy series has weekends. A trading series doesn't.
        week, mo = (7, 30) if len(points) > .9 * (end - points[0][0]).days else (5, 21)
        def lag(n, lo, hi):
            if len(points) > n and lo <= (end - points[-n-1][0]).days <= hi:
                return n
        return points, (lag(week, 5, 10), lag(mo, 24, 38))
    return points, (None, None)  # no fabricated weekly or monthly move on a quarterly line


def moves(points, freq):
    """Reconstruct fetch_all.metrics' three-month comparison for each endpoint."""
    values = dict(points)
    dates = list(values)
    monthly = freq in ("monthly", "quarterly")
    by_month = {month(d): d for d in dates}
    for end, value in points:
        target = shift_months(end, -3)
        if monthly:
            start = by_month.get(month(target))
        else:
            n = bisect_right(dates, target)
            start = dates[n-1] if n and (target - dates[n-1]).days <= 7 else None
        if start:
            yield end, value - values[start], start


def rank(r, series, metric, *, as_of, years, stale, expires):
    """Rank a verified print or change window, also used by the historical replay."""
    label, instrument = identity(r)
    extra = dict(country=r["c"], indicator=r["i"], block=r["b"], years=years,
                 instrument=instrument, stale_after=expires, metric=metric)
    freq = r["f"].lower().split(";")[0]
    grid, lags = slots(series, freq)
    # Respect the tab's check for a comparable prior, including breaks in
    # OECD monthly rates. An unavailable comparison is never a zero move.
    context = r.get("rate_context")
    if context is not None and (not valid(context.get("bp")) or not context.get("date")):
        lags = (None, None) if freq == "monthly" else (None, lags[1])
    return score(series[-1][1], grid[:-1], lags=lags, obs_date=series[-1][0], as_of=as_of,
                 tab="countries", item_id=f"{r['c']}|{r['i']}", label=label,
                 stale=stale, x=extra, lookback=f"prior {years}y")


def candidates(r, source, hist, doc):
    """Only exact snapshot/history pairs qualify. Keep the stronger comparison."""
    if (r["i"] in HIDDEN or r["st"] not in ("ok", "retained") or not valid(r["v"]) or
            not hist or not hist.get("p") or not source or not valid(source.get("value")) or
            source["country"] != r["c"] or source["indicator"] != r["i"] or
            source["observation_date"] != r["d"] or source["state"] != r["st"] or
            hist["u"] != source["unit"] or hist["f"] != r["f"] or source["frequency"] != r["f"] or
            hist["p"][-1] != [r["d"], source["value"]]):
        return
    v = source["value"]
    if round(v, 4 if abs(v) < 10 else 2) != r["v"] or r["d"] > doc["as_of"]:
        return
    # Use the default window where available. Never shop for the more extreme one.
    years = next((y for y in (10, 5, 2, 1) if valid(r["pcts"].get(str(y)))), None)
    if not years:
        return
    obs = date.fromisoformat(r["d"])
    start = shift_months(obs, -12 * years)
    # Earlier anchors for changes whose endpoint is in the chosen window.
    lower = (shift_months(start, -3) - 7 * DAY).isoformat()
    tape = [(date.fromisoformat(d), x) for d, x in hist["p"] if lower <= d]
    points = [(d, x) for d, x in tape if d > start]
    if (len(points) < 21 or any(not valid(x) for _, x in tape)
            or any(a[0] >= b[0] for a, b in zip(tape, tape[1:]))):
        return
    freq = r["f"].lower().split(";")[0]
    stale, expires = freshness(r, doc, obs)
    context = dict(as_of=doc["as_of"], years=years, stale=stale, expires=expires)
    row = rank(r, points, "print", **context)
    if not row:
        return
    # The table counts today's observation as a half-tie. Reconcile its rank
    # to rounding, but exclude today in the shared scanner's reference sample.
    n = row["x"]["n"]
    if abs((row["pctl"] * n + 50) / (n + 1) - r["pcts"][str(years)]) > .011:
        return
    yield row
    # Preserve the scanner's print-only rule for semimonthly series.
    # Older snapshots can carry a cross-half three-month comparison.
    if freq == "semimonthly" or not valid(source.get("three_month_change")):
        return
    deltas = [triple for triple in moves(tape, freq) if triple[0] > start]
    if (not deltas or deltas[-1][0] != obs or deltas[-1][2].isoformat() != source.get("comparison_date")
            or not math.isclose(deltas[-1][1], source["three_month_change"], abs_tol=1e-10)):
        return
    change = rank(r, [(end, delta) for end, delta, _ in deltas], "change_3m", **context)
    if change:
        change["x"]["comparison_date"] = source["comparison_date"]
        change["label"] += " · 3m change"
        change["reason"] = f"Move since {source['comparison_date']} at " + change["reason"]
        yield change


def build(root):
    """Read one edition on disk. Missing histories are unavailable, never filled."""
    doc = json.loads((root / "countries.json").read_bytes())
    snap = json.loads((root / "snapshot.json").read_bytes())
    if (doc["as_of"], doc["fetch_utc"]) != (snap["as_of"], snap["fetch_utc"]):
        raise ValueError("Countries edition mismatch")
    by_country = {}
    for r in doc["rows"]:
        by_country.setdefault(slug(r["c"]), []).append(r)
    found, aliases = [], {}
    for path, data in histories(root):
        for r in by_country.get(path.stem, ()):
            source = snap["series"].get(f"{r['c']}/{r['i']}")
            found.extend(candidates(r, source, data.get(r["i"]), doc))
            # Markets and FX detail can repeat one fixing. Distinct fixes,
            # differently transformed histories and unverified copies stay separate.
            if r["i"] == "fx_usd" and source and data.get("fx_usd") == data.get("fx_fix"):
                fix = snap["series"].get(f"{r['c']}/fx_fix", {})
                digest = source.get("evidence_sha256")
                if (isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest)
                        and digest == fix.get("evidence_sha256") and source.get("source_url")
                        and source["source_url"] == fix.get("source_url")):
                    aliases[f"{r['c']}|fx_usd"] = f"{r['c']}|fx_fix"
    # Preserve the current row's native jump. The global FAO line also repeats.
    ranked = report(found, doc["as_of"], limit=len(found))
    unique = {}
    for row in ranked["rows"]:
        key = "FAO_FOOD" if row["x"]["instrument"] == "FAO_FOOD" else aliases.get(row["id"], row["id"])
        unique.setdefault(key, row)
    return report(unique.values(), doc["as_of"], built_at=doc["fetch_utc"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    write_report(args.out or args.root / "attention.json", build(args.root))
