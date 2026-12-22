"""The swap sessions History does not have yet, for Attention > Moves (seasonality/moves.py).

DTCC posts the full report of a UTC day just after that day has ended, and the morning edition is built before midnight
UTC. History's swaps therefore stand a session behind every morning, and those of the Americas two: a New York day runs
five hours into the next report. DTCC also posts the same trades through the day, a few rows a file. For 21 December 2026
those files hold all 1,059 usable trades of the full report and give the same 132 medians, and a New York day read at
18:26 was within 0.03bp of its final median for the US 2, 5 and 10 year swaps.

The trades are filtered and turned into medians by History's own code (history/swap_curves.py). Only the UTC day that
has no full report yet is read from the small files, with the market pack's reader.
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

REPORTS = 4             # full reports read before the day that is ending: enough for a long weekend
CLOSE = time(17)        # local time from which a session counts as over
DEPTH = 3               # trades, History's own minimum


def full_day(day):
    """The full report of a UTC day, None while DTCC has not posted it."""
    from history import swap_curves
    return swap_curves._read_day(day)


def part_day(day):
    """What DTCC has posted so far of a UTC day, put through the same parser as a full report."""
    from history import swap_curves
    from scripts.marketpack import marketpack
    from technicals import sdr_prints
    rows = list(marketpack.dtcc_slices(day, "RATES", "CFTC_IR")[0])
    name, text = f"CFTC_CUMULATIVE_RATES_{day:%Y_%m_%d}", io.StringIO(newline="")
    out = csv.DictWriter(text, list(rows[0]))
    out.writeheader()
    out.writerows(rows)
    with TemporaryDirectory() as folder:
        path = Path(folder) / f"{name}.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"{name}.csv", text.getvalue())
        return sdr_prints.parse_archive(path, curve_key=swap_curves._key)


def latest(now=None, full=full_day, part=part_day):
    """{History id: {day: median rate in bp}} for the sessions that are over and that the reports cover from midnight."""
    from history import swap_curves
    from technicals import sdr_calendars as calendars, sdr_feed, sdr_prints
    now = now or datetime.now(timezone.utc)
    days = [now.date() - timedelta(days=n) for n in range(REPORTS, -1, -1)]
    bars = sdr_prints.aggregate_archives([(full(d) if d < days[-1] else None) or part(d) for d in days],
                                         groups_for=swap_curves._groups)
    markets = {sid: f"{benchmark}:5" for sid, benchmark in sdr_feed.ASSETS.items()}
    markets |= {x["id"]: x["symbol"] for x in swap_curves.universe()}
    out = {}
    for sid, key in markets.items():
        currency = sdr_prints.SERIES[key.split(":")[0]].currency
        here = now.astimezone(ZoneInfo(calendars.ZONES[currency]))
        first = calendars.full_local_dates(currency, days[0], days[-1])[0]
        last = here.date() if here.time() >= CLOSE else here.date() - timedelta(days=1)
        out[sid] = {day: bar["close"] for day, bar in bars.get(key, {}).items()
                    if bar["print_count"] >= DEPTH and first <= date.fromisoformat(day) <= last
                    and calendars.is_business_day(currency, date.fromisoformat(day))}
    return out


def extend(history, read=latest):
    """History's closes with those sessions added, for the swaps it already carries. The spread over Treasuries follows
    wherever the day's par yield is in as well."""
    def bp(meta):
        return 1.0 if meta.get("unit") == "bp" else 100.0       # History keeps rates in percent or in bp

    def add(sid, new):
        meta, days, closes = history[sid]
        more = sorted(d for d in new if d > str(days[-1]))
        history[sid] = meta, [*days, *more], [*closes, *(new[d] / bp(meta) for d in more)]

    for sid, new in read().items():
        if sid in history:
            add(sid, new)
    if {"USD5YSPREAD", "USD5YSOFR", "CRV_US_GOV_5Y"} <= history.keys():
        swap, par = ({str(d): c * bp(m) for d, c in zip(days, closes)}
                     for m, days, closes in (history["USD5YSOFR"], history["CRV_US_GOV_5Y"]))
        add("USD5YSPREAD", {d: swap[d] - par[d] for d in swap.keys() & par})
