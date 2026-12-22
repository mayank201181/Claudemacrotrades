"""Swap rates for Attention > Moves (seasonality/moves.py), read from the trades DTCC publishes.

History's swap close is the notional-weighted median of everything reported in the day. A table of moves needs better:
a few large bilateral trades at old prices carry that median (US 2Y on 21 October 2026: 80bp under the market), and it
is a rate of the whole day, not of its end. Against the official curves of the US, UK, Japan, euro area and Canada, 25
maturities over the year to 21 December 2026, its daily change was off by 6.8bp (standard deviation, average of the 25),
the rate built here by 1.8bp: about 1bp in dollars and euros, 2 to 4bp where few trades print. For one local day:

    1. trades on a trading venue, and bilateral trades within 5bp of the median of those
    2. one vote per venue and second: a block given to several funds, or a list of old swaps, is reported many times
    3. a vote more than 10bp from the median of the five nearest in time is left out
    4. the median of the votes from 15:00 to 17:00 where the swap trades, or of the last three before 17:00 when there
       are fewer; two votes at least

Which contracts count and how corrections are applied is History's own code (history/swap_curves.py).

DTCC posts the full report of a UTC day just after that day has ended, and the morning edition is built before midnight
UTC. The day that is ending is therefore read from the small files DTCC posts through the day, with the market pack's
reader. For 21 December 2026 they hold all 1,059 usable trades of the full report.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from multiprocessing import get_context
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

REPORTS = 140           # full reports: the 84 sessions of the 20-day move and its usual day, with room for holidays
RECENT = timedelta(days=3)              # a report missing from these days is read from the small files instead
LATE, CLOSE = time(15), time(17)        # local. A session counts as over from CLOSE
VOTES, ENOUGH = 2, 3
BILATERAL = {"", "BILT", "XOFF", "XXXX", "NONE"}
NEAR, FAR = 5, 10       # bp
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
    """History's benchmark:years:venue for a trade it accepts, and the second of the trade."""
    from history import swap_curves
    key = swap_curves._key(benchmark, days, row)
    return key and f"{key}:{row['Execution Timestamp']}"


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


def full_days(days):
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
        return list(pool.map(full_day, days))


def part_day(day):
    """What DTCC has posted so far of a UTC day, put through the same parser as a full report."""
    from scripts.marketpack import marketpack
    rows = list(marketpack.dtcc_slices(day, "RATES", "CFTC_IR")[0])
    text = io.StringIO(newline="")
    out = csv.DictWriter(text, list(rows[0]))
    out.writeheader()
    out.writerows(rows)

    def write(path):
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"CFTC_CUMULATIVE_RATES_{day:%Y_%m_%d}.csv", text.getvalue())

    return parse(day, write)


# ---- one rate a day ----------------------------------------------------------------------------------------------
def close(trades):
    """The day's rate from (local time, rate in bp, venue) votes, None without two that agree."""
    for until in (CLOSE, time.max):         # a thin market may trade only after its own afternoon
        votes = sorted(t for t in trades if t[0] < until)
        venues = [rate for _, rate, venue in votes if venue not in BILATERAL]
        if not venues:
            continue
        middle = median(venues)
        votes = [t for t in votes if t[2] not in BILATERAL or abs(t[1] - middle) <= NEAR]
        starts = [min(max(0, i - 2), max(0, len(votes) - 5)) for i in range(len(votes))]
        votes = [t for t, i in zip(votes, starts) if abs(t[1] - median(x[1] for x in votes[i:i + 5])) <= FAR]
        if len(votes) >= VOTES:
            late = [t for t in votes if t[0] >= LATE]
            return median(t[1] for t in (late if len(late) >= ENOUGH else votes[-ENOUGH:]))
    return None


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
    trades = defaultdict(lambda: defaultdict(list))
    for key, bars in sdr_prints.aggregate_archives(reports).items():
        if bars:
            benchmark, years, venue, second = key.split(":", 3)
            zone = ZoneInfo(calendars.ZONES[sdr_prints.SERIES[benchmark].currency])
            for day, bar in bars.items():
                at = datetime.fromisoformat(second).astimezone(zone).time()
                trades[benchmark, int(years)][day].append((at, bar["close"], venue))
    out = {}
    for sid in ids:
        if not (key := contract(sid)):
            continue
        currency = sdr_prints.SERIES[key[0]].currency
        here = now.astimezone(ZoneInfo(calendars.ZONES[currency]))
        first = calendars.full_local_dates(currency, days[0], days[-1])[0]
        last = here.date() if here.time() >= CLOSE else here.date() - timedelta(days=1)
        found = {day: close(votes) for day, votes in sorted(trades[key].items())
                 if first <= date.fromisoformat(day) <= last and calendars.is_business_day(currency, date.fromisoformat(day))}
        out[sid] = currency, {day: rate for day, rate in found.items() if rate is not None}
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
        # The par yield's own disputed days travel with the spread.
        rate("USD5YSPREAD", meta.get("calendar", ""), {d: swap[d] - par[d] for d in swap if d in par},
             accuracy=meta.get("accuracy"))
