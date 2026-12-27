"""Swap rates for Attention > Moves (seasonality/moves.py), read from the trades DTCC publishes.

The rate of a day, which contracts count and how corrections are applied are History's own code: technicals/sdr_prints.py
and history/swap_curves.py. Two things are different here. More maturities are read than History keeps, and the day that
is ending is in: DTCC posts the full report of a UTC day just after that day has ended, and the morning edition is built
before midnight UTC. That day is therefore read from the small files DTCC posts through the day, with the market pack's
reader. For 21 December 2026 they hold all 1,059 usable trades of the full report.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

REPORTS = 300           # calendar days for 166 sessions, holidays and less frequent prints
REQUIRED = 140          # an outage in the extra history must not lose the existing report window
RECENT = timedelta(days=3)              # a report missing from these days is read from the small files instead
CLOSE = time(17)        # local. A session counts as over from here
TAPE = dict(US="USDSOFR", EU="EURESTR", UK="GBPSONIA", JP="JPYTONA", KR="KRWCD91D", IN="INRMIBOR", AU="AUDBBSW6M",
            NZ="NZDBKBM3M", MX="MXNFTIIE", PL="PLNWIBOR6M", CZ="CZKPRIBOR6M", HU="HUFBUBOR6M", ZA="ZARZARONIA",
            CL="CLPICP", CO="COPIBR")


def contract(sid):
    """(DTCC benchmark, years) of a History swap id; None for anything else."""
    from technicals import sdr_feed
    if sid in sdr_feed.ASSETS:
        return sdr_feed.ASSETS[sid], 5
    curve = re.fullmatch(r"CRV_([A-Z]{2})_(SWAP|SWAP6M)_(\d+)Y", sid)
    return curve and ("EUREURIBOR6M" if curve[2] == "SWAP6M" else TAPE[curve[1]], int(curve[3]))


# ---- reports -----------------------------------------------------------------------------------------------------
def group(benchmark, days, row):
    """benchmark:years for a trade that History's curves accept."""
    from history import swap_curves
    key = swap_curves._key(benchmark, days, row)
    return key and key.rsplit(":", 1)[0]


def parse(day, write):
    from technicals import sdr_prints
    with TemporaryDirectory() as folder:
        path = Path(folder) / "report.zip"
        write(path)
        doc = sdr_prints.parse_archive(path, curve_key=group)
    if doc["date"] != day.isoformat():
        raise ValueError("Wrong CFTC report date")
    return doc


def full_day(day):
    """The full report of a UTC day, None while DTCC has not posted it."""
    import requests
    from technicals import sdr_feed
    try:
        raw = sdr_feed._download(day)
    except requests.HTTPError as exc:
        if exc.response.status_code == 404:
            return None
        raise
    return parse(day, lambda path: path.write_bytes(raw))


def _earlier(day):
    try:
        return full_day(day)
    except Exception:  # noqa: BLE001 - an older missing report consumes its session, never invent a print
        return None


def full_days(days):
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
        recent = list(pool.map(full_day, days[-REQUIRED:]))
        return [*pool.map(_earlier, days[:-REQUIRED]), *recent]


def part_day(day):
    """What DTCC has posted so far of a UTC day, put through the same parser as a full report. None on a weekend without files."""
    from scripts.marketpack import marketpack
    try:
        rows = list(marketpack.dtcc_slices(day, "RATES", "CFTC_IR")[0])
    except ValueError as exc:
        if day.weekday() < 5 or "no intraday files" not in str(exc):
            raise
        return None
    text = io.StringIO(newline="")
    out = csv.DictWriter(text, list(rows[0]))
    out.writeheader()
    out.writerows(rows)

    def write(path):
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"CFTC_CUMULATIVE_RATES_{day:%Y_%m_%d}.csv", text.getvalue())

    return parse(day, write)


# ---- one rate a day ----------------------------------------------------------------------------------------------
def rates(ids, now=None, full=full_days, part=part_day):
    """{History id: (currency, {day: rate in bp})} for the sessions that are over and that the reports cover whole."""
    from technicals import sdr_calendars as calendars, sdr_prints
    now = now or datetime.now(timezone.utc)
    days = [now.date() - timedelta(days=n) for n in range(REPORTS, -1, -1)]
    reports = []
    for day, doc in zip(days, [*full(days[:-1]), None]):
        if not doc and day >= days[-1] - RECENT:
            doc = part(day)
        if doc:                         # an old report that DTCC no longer has costs that day only
            reports.append(doc)
    daily = sdr_prints.aggregate_archives(reports)
    out = {}
    for sid in ids:
        if not (key := contract(sid)):
            continue
        currency = sdr_prints.SERIES[key[0]].currency
        here = now.astimezone(ZoneInfo(calendars.ZONES[currency]))
        first = calendars.full_local_dates(currency, days[0], days[-1])[0]
        last = here.date() if here.time() >= CLOSE else here.date() - timedelta(days=1)
        out[sid] = currency, {
            day: bar["close"] for day, bar in sorted(daily.get(f"{key[0]}:{key[1]}", {}).items())
            if bar["close"] is not None and first <= date.fromisoformat(day) <= last
            and calendars.is_business_day(currency, date.fromisoformat(day))}
    return out


def replace(history, ids, read=rates):
    """Put these rates in place of History's swap medians, with the spread over Treasuries that follows from them."""
    def rate(sid, calendar, closes, **more):
        history[sid] = (dict(dict(asset_class="Rates", calendar=calendar, cadence="print"), **more, id=sid, unit="bp",
                             struck="late trades"), list(closes), list(closes.values()))

    for sid, (currency, closes) in read(ids).items():
        rate(sid, currency, closes)
    if {"USD5YSPREAD", "USD5YSOFR", "CRV_US_GOV_5Y"} <= history.keys():
        meta, days, closes = history["CRV_US_GOV_5Y"]
        par = {str(d): c * (1 if meta.get("unit") == "bp" else 100) for d, c in zip(days, closes)}
        swap = dict(zip(*history["USD5YSOFR"][1:]))
        # A gap where the par yield was withheld must also block the spread's base.
        rate("USD5YSPREAD", meta.get("calendar", ""), {d: swap[d] - par[d] for d in swap if d in par},
             accuracy=meta.get("accuracy"), quarantine=meta.get("quarantine"))
