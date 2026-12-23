"""DTCC CFTC Part 43 term points, using the same contracts and lifecycle rules as A54."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from multiprocessing import get_context
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import requests
from technicals import sdr_calendars as calendars, sdr_coverage, sdr_feed, sdr_prints as prints
from .feed_tapes import NoPrints

YEARS = (1, 2, 3, 5, 7, 10, 20, 30, 40)
DAY = timedelta(days=1)
PUBLIC_URL = "https://pddata.dtcc.com/ppd/cftcdashboard"


def _key(benchmark, days, row):
    """Keep A54's 5Y band. Other maturities allow settlement slippage,
    including 13 x 28-day MXN years, without admitting a 9M print into 1Y.
    """
    if any(not "1901" <= row[field][:4] <= "2199" for field in ("Execution Timestamp", "Effective Date")):
        return None  # Outside QuantLib's supported dates.
    year = round(days / 365.25)
    if year not in YEARS:
        return None
    tolerance = 0.25 * 365.25 if year == 5 else 10 + 2 * year
    if abs(days - year * 365.25) > tolerance:
        return None
    venue = row.get("Platform identifier", "").strip().upper()
    return f"{benchmark}:{year}:{venue}"


def _groups(key):
    """Partition observed trades by platform code after lifecycle resolution.

    BILT denotes bilateral reporting. It is retained in the disjoint group,
    not classified as a named venue. This is an internal consistency check.
    """
    code, venue = key.rsplit(":", 1)
    yield code
    if venue in {"TWSF", "TREU", "TWEM", "TWSG", "TWHK", "TWJP", "TWUK"}:
        yield code + ":reference"
    elif venue not in {"", "XXXX", "XOFF", "NONE"} and not venue.startswith("TW"):
        yield code + ":holdout"


def _gbp(ctx):
    """Annual par-equivalent check only, from BoE continuously compounded OIS zeros."""
    from math import exp
    from .curves import boe
    rates = boe(ctx)
    panel = {}
    for years in YEARS:
        maturities = range(1, years + 1)
        common = set.intersection(*(set(rates.get(t, {})) for t in maturities))
        ref = {}
        for d in common:
            discounts = [exp(-t * rates[t][d] / 100) for t in maturities]
            ref[d] = 10000 * (1 - discounts[-1]) / sum(discounts)
        panel[years] = ref
    return panel


def _compare(rows, reference, start, end):
    """Differences on every common day with three trades, in bp.

    A54 drew ten of these days by rank. One odd block among them then decided
    whether a tenor was published that day.
    """
    gaps = sorted(abs(bar["close"] - reference[day]) for day, bar in rows.items()
                  if start <= day <= end and day in reference and bar["print_count"] >= 3 and bar["close"] is not None)
    return dict(n=len(gaps), median=median(gaps) if gaps else None, largest=gaps[-1] if gaps else None,
                agree=len(gaps) >= 5 and median(gaps) <= 3, far=sum(gap > 10 for gap in gaps))


def _checks(daily, first, last, gbp):
    nodes = {f"{key}:{n}": market for key, market in prints.SERIES.items() for n in YEARS}
    admission = sdr_coverage.measure(nodes, daily, first, last)
    for row in admission:
        key = row["series"]
        benchmark, tenor = key.split(":")
        use_boe = benchmark == "GBPSONIA"
        ref = (gbp.get(int(tenor), {}) if use_boe else
               {d: r["close"] for d, r in daily.get(key + ":reference", {}).items() if r["close"] is not None})
        primary = daily.get(key, {})
        holdout = primary if use_boe else daily.get(key + ":holdout", {})
        window = row["window_start"], row["window_end"]
        test = _compare(holdout, ref, *window)
        full = _compare(primary, ref, *window)
        row.update(reference="BoE annual par equivalent" if use_boe else "DTCC disjoint platform codes (incl. BILT)",
                   n=test["n"], median_error_bp=test["median"], maximum_error_bp=test["largest"],
                   full_median_error_bp=full["median"], full_maximum_error_bp=full["largest"])
        if benchmark in sdr_feed.ASSETS.values() and tenor == "5":
            reason = "Existing A54 5Y instrument"
        elif benchmark == "JPYTONA" and tenor == "5":
            reason = "Desk exclusion. Two reference dates differed by over 50 bp vs JSCC in A54."
        elif benchmark == "CNYFR007":
            reason = "A54 onshore reference failed. Requires independent onshore revalidation."
        elif row["depth_pass"] != "yes":
            reason = "Under 80% of prior-year sessions had three eligible trades"
        elif not (test["agree"] and full["agree"]):
            reason = "Fewer than five common days or median difference above 3 bp"
        elif any(part["far"] > part["n"] / 5 for part in (test, full)):
            reason = "More than one common day in five differs by over 10 bp"
        else:
            reason = ""
        row.update(reason=reason, admitted=not reason)
        yield row, ref


# Reviewed on 731 continuous UTC reports, 2024-12-11 to 2026-12-11.
# Existing A54 five-year identifiers remain canonical. New tenors must also
# pass the rolling depth and reference checks at publication time.
ADMITTED = {
    "AUDBBSW6M": ("AU", (10,)), "CLPICP": ("CL", (2, 3, 10)),
    "COPIBR": ("CO", (2, 10)), "EURESTR": ("EU", (2,)),
    "EUREURIBOR6M": ("EU", (10, 20, 30)), "INRMIBOR": ("IN", (2,)),
    "JPYTONA": ("JP", (1, 2, 3, 7, 10, 20, 30)), "KRWCD91D": ("KR", (1, 2, 10)),
    "MXNFTIIE": ("MX", (1, 2, 3, 10)), "PLNWIBOR6M": ("PL", (2,)),
    "USDSOFR": ("US", (1, 2, 3, 7, 10, 20)),
}


def universe():
    from .catalog import item, region
    result = []
    for benchmark, (country, terms) in ADMITTED.items():
        contract = prints.SERIES[benchmark]
        ccy = contract.currency
        group = "SWAP6M" if benchmark == "EUREURIBOR6M" else "SWAP"
        for years in terms:
            code = f"CRV_{country}_{group}_{years}Y"
            label = f"{ccy} {contract.name} {years}Y"
            convention = (f"Median of the trades from 15:00 to 17:00 {calendars.ZONES[ccy]}, or of the last three "
                          "before 17:00. Bilateral trades count only near the venues' rates. Tradeweb subset "
                          "overlaps the full tape. Admission tests disjoint platform codes, including bilateral BILT.")
            row = item(code, label + " · DTCC print median", "Rates", "Swap curve", region(ccy),
                       "swap_curve", f"{benchmark}:{years}", bar="close", unit="%", cal=ccy,
                       aliases=f"{label} {contract.family} swap {country} {years}Y", tenor=str(years),
                       source="DTCC public CFTC Part 43", second="DTCC Tradeweb subset", conv=convention)
            note = f"Cumulative Reports → Rates. Filter spot-start {contract.family} / {label}."
            row.update(source_url=PUBLIC_URL, source_note=note, second_source_url=PUBLIC_URL,
                       second_source_note=note + " Platform codes TWSF, TREU, TWEM, TWSG, TWHK, TWJP, TWUK on the same tape.",
                       prefix_url="", prefix_note="", licence="Public regulatory prints. Review DTCC terms before sharing.")
            result.append(row)
    return result


def _read_day(day):
    try:
        raw = sdr_feed._download(day)
    except requests.HTTPError as error:
        if error.response.status_code == 404:
            return None
        raise
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / f"{day}.zip"
        path.write_bytes(raw)
        doc = prints.parse_archive(path, curve_key=_key)
    if doc["date"] != day.isoformat():
        raise ValueError("Wrong CFTC report date")
    return doc


def _continuous(reports, dates):
    """Only tolerate an expired prefix and a publication lag of up to two UTC reports."""
    previous = None
    for day, doc in zip(dates, reports, strict=True):
        if doc is None:
            continue
        if previous is not None and day != previous + DAY:
            raise ValueError("Missing interior DTCC cumulative rates report")
        previous = day
        yield doc
    if previous is None or previous < dates[-1] - 2 * DAY:
        raise ValueError("Missing current DTCC reports")


def _panel(ctx):
    # Rebuild from daily cumulative reports. A54's private 5Y cache has
    # already discarded the other maturities. Never reuse it for them.
    end = ctx.now.date() - DAY
    start = max(sdr_feed.FIRST_REPORT, end - (730 if ctx.full else 385) * DAY)
    days = sdr_feed._days(start, end)
    observed = []

    def documents(pool):
        # Bound the pending queue even on Python 3.12 so a stalled network
        # request does not queue a full archive in RAM.
        def reports():
            for offset in range(0, len(days), 18):
                yield from pool.map(_read_day, days[offset:offset+18])
        for doc in _continuous(reports(), days):
            observed.append(date.fromisoformat(doc["date"]))
            yield doc

    with ProcessPoolExecutor(3, mp_context=get_context("spawn")) as pool:
        daily = prints.aggregate_archives(documents(pool), groups_for=_groups)
    first, last = observed[0], observed[-1]
    # No GBP tenor passed the original independent check. Avoid loading
    # unrelated BoE history during ordinary publication.
    gbp = _gbp(ctx) if "GBPSONIA" in ADMITTED else {}
    return daily, {r["series"]: (dict(r, report_end=str(last)), ref)
                   for r, ref in _checks(daily, first, last, gbp)}


def fetch(ctx, spec, start, end):
    daily, checks = ctx.once(("dtcc-swap-panel",), lambda: _panel(ctx))
    key = spec["symbol"]
    result, ref = checks[key]
    if result.get("report_end", end) < start:
        raise ValueError("Swap window not yet reported")
    if not result["admitted"]:
        if result.get("depth_pass") == "no":
            raise NoPrints("below_depth" if result["first_three_print_day"] else "no_eligible_prints")
        raise ValueError("Depth or reference test failed for swap curve")
    lo = max(start, result["history_coverage_from"])
    hi = min(end, result["window_end"])
    rows = [[d, None, None, None, bar["close"] / 100] for d, bar in sorted(daily[key].items())
            if lo <= d <= hi and bar["print_count"] >= 3 and bar["close"] is not None
            and calendars.is_business_day(result["currency"], date.fromisoformat(d))]
    if not rows:
        raise NoPrints()
    secondary = [[d, None, None, None, rate / 100] for d, rate in sorted(ref.items()) if lo <= d <= hi]
    # Only interior sessions on the admitted, continuous release tape
    # with trades that make no rate can explain a missing tenor.
    dated = {row[0] for row in rows}
    thin = [d for d in daily[key] if rows[0][0] < d < rows[-1][0] and d not in dated
            and calendars.is_business_day(result["currency"], date.fromisoformat(d))]
    return dict(primary=rows, secondary=secondary, prefix=[], rolls=[], thin_sessions=thin,
                warnings=["same_public_tape_venue_check"])
