"""CFTC Part 43 public reports -> private 5Y executed-rate distributions.

Local execution dates, one disclosed notional per trade (capped amounts use the
published lower bound). P10/P90 are unweighted linear percentiles. The opening
coupon and the close can lie outside the percentile interval.

The close is the rate late in the local day, from trades on trading venues (see
close()). Until December 2026 it was the notional-weighted median of the whole
day. A few large bilateral trades at rates agreed earlier carry that median 30
to 250 bp away from the market. Against the official curves of the US, UK,
Japan, euro area and Canada (25 maturities, the year to 21 December 2026) its
daily change was off by 6.8 bp (standard deviation), the close built here by 1.8.
"""
from __future__ import annotations

from array import array
from bisect import bisect_left, bisect_right
from collections import defaultdict
import csv
from dataclasses import dataclass, replace
from datetime import date, datetime, time
from functools import lru_cache
from io import TextIOWrapper
from math import floor, isfinite
from pathlib import Path
import re
from statistics import median
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from . import sdr_calendars as calendars

VERSION = 5
LATE, CUT = time(15), time(17)          # local. The close comes from the trades between them
VOTES, ENOUGH = 2, 3
BILATERAL = {"", "BILT", "XOFF", "XXXX", "NONE"}        # platform codes that name no trading venue
NEAR, FAR = 5, 10                       # bp


@dataclass(frozen=True)
class Series:
    currency: str
    name: str
    settlement: str
    family: str
    aliases: tuple[str, ...]
    resets: tuple[tuple[str, int], ...] = ()


def _spec(currency, label, family, aliases, months=0):
    resets = (("MNTH", months),) if months else ()
    return Series(currency, label, "native / USD / undeclared", family, tuple(aliases.split("|")), resets)


# Explicit index aliases and term resets distinguish different local curves.
# OIS reset fields can describe the payment interval; the OIS product and exact
# overnight index determine identity, rather than an assumed reset multiplier.
SERIES = {
    "USDSOFR": _spec("USD", "SOFR", "OIS", "USD-SOFR|USD-SOFR-COMPOUND|USD-SOFR-OIS-COMPOUND"),
    "EURESTR": _spec("EUR", "€STR", "OIS", "EUR-EUROSTR|EUR-EUROSTR-COMPOUND|EUR-EUROSTR-OIS-COMPOUND"),
    "EUREURIBOR6M": _spec("EUR", "6M EURIBOR", "IRS", "EUR-EURIBOR|EUR-EURIBOR-REUTERS", 6),
    "GBPSONIA": _spec("GBP", "SONIA", "OIS", "GBP-SONIA|GBP-WMBA-SONIA-COMPOUND|GBP-SONIA-COMPOUND|GBP-SONIA-OIS-COMPOUND"),
    "JPYTONA": _spec("JPY", "TONA", "OIS", "JPY-TONA|JPY-TONA-COMPOUNDED-INDEX|JPY-TONA-OIS-COMPOUND"),
    "AUDBBSW6M": _spec("AUD", "6M BBSW", "IRS", "AUD-BBSW|AUD-BBR-BBSW", 6),
    "AUDBBSW3M": _spec("AUD", "3M BBSW", "IRS", "AUD-BBSW|AUD-BBR-BBSW", 3),
    "AUDAONIA": _spec("AUD", "AONIA", "OIS", "AUD-AONIA|AUD-AONIA-OIS-COMPOUND"),
    "CADCORRA": _spec("CAD", "CORRA", "OIS", "CAD-CORRA|CAD-CORRA-OIS-COMPOUND"),
    "CHFSARON": _spec("CHF", "SARON", "OIS", "CHF-SARON|CHF-SARON-OIS-COMPOUND"),
    "SGDSORA": _spec("SGD", "SORA", "OIS", "SGD-SORA|SGD-SORA-COMPOUND|SGD-SORA-OIS-COMPOUND"),
    "KRWCD91D": _spec("KRW", "91D CD", "IRS", "KRW-CD-91D|KRW-CD-KSDA-BLOOMBERG|KRW-CD-3220"),
    "TWDTAIBOR3M": _spec("TWD", "3M TAIBOR", "IRS", "TWD-TAIBOR|TWD-TAIBOR-REUTERS", 3),
    "CNYFR007": _spec("CNY", "7D repo", "IRS", "CNY-CNREPOFIX=CFXS-REUTERS|CNY-FIXING-REPO-RATE"),
    "THBTHOR": _spec("THB", "THOR", "OIS", "THB-THOR|THB-THOR-COMPOUND|THB-THOR-OIS-COMPOUND"),
    "MYRKLIBOR3M": _spec("MYR", "3M KLIBOR", "IRS", "MYR-KLIBOR|MYR-KLIBOR-BNM|MYR-KLIBOR-REFERENCE-BANKS", 3),
    "INRMIBOR": _spec("INR", "MIBOR", "OIS", "INR-MIBOR|INR-MIBOR-OIS-COMPOUND|INR-FBIL-MIBOR-OIS-COMPOUND"),
    "HKDHIBOR3M": _spec("HKD", "3M HIBOR", "IRS", "HKD-HIBOR|HKD-HIBOR-HKAB|HKD-HIBOR-HKAB-BLOOMBERG", 3),
    "CNHHIBOR3M": _spec("CNH", "3M CNH HIBOR", "IRS", "CNH-HIBOR|CNH-HIBOR-TMA|CNY-CNH-HIBOR|CNY-CNH-HIBOR-TMA", 3),
    "NZDBKBM3M": _spec("NZD", "3M BKBM", "IRS", "NZD-BBR-FRA|NZD-BKBM-FRA", 3),
    "NOKNIBOR6M": _spec("NOK", "6M NIBOR", "IRS", "NOK-NIBOR|NOK-NIBOR-NIBR|NOK-NIBOR-OIBOR", 6),
    "SEKSTIBOR3M": _spec("SEK", "3M STIBOR", "IRS", "SEK-STIBOR|SEK-STIBOR-SIDE", 3),
    "HUFBUBOR6M": _spec("HUF", "6M BUBOR", "IRS", "HUF-BUBOR|HUF-BUBOR-REUTERS", 6),
    "IDRINDONIA": _spec("IDR", "IndONIA", "OIS", "IDR-INDONIA|IDR-INDONIA-OIS-COMPOUND"),
    "PHPORR": _spec("PHP", "ORR", "OIS", "PHP-ORR|PHP-ORR-OIS-COMPOUND"),
    "BRLCDI": _spec("BRL", "DI (CDI)", "OIS", "BRL-CDI|BRL-CDI-COMPOUND"),
    "MXNFTIIE": _spec("MXN", "Fondeo TIIE", "OIS", "MXN-TIIE-ON|MXN-TIIE-ON-OIS-COMPOUND"),
    "ZARJIBAR3M": _spec("ZAR", "3M JIBAR", "IRS", "ZAR-JIBAR|ZAR-JIBAR-SAFEX", 3),
    "ZARZARONIA": _spec("ZAR", "ZARONIA", "OIS", "ZAR-ZARONIA|ZAR-ZARONIA-OIS-COMPOUND"),
    "PLNWIBOR6M": _spec("PLN", "6M WIBOR", "IRS", "PLN-WIBOR|PLN-WIBOR-WIBO|PLN-WIBOR-REFERENCE-BANKS", 6),
    "CZKPRIBOR6M": _spec("CZK", "6M PRIBOR", "IRS", "CZK-PRIBOR|CZK-PRIBOR-PRBO|CZK-PRIBOR-REFERENCE-BANKS", 6),
    "DKKCIBOR6M": _spec("DKK", "6M CIBOR", "IRS", "DKK-CIBOR|DKK-CIBOR2|DKK-CIBOR2-DKNA13|DKK-CIBOR-DKNA13", 6),
    "ILSSHIR": _spec("ILS", "SHIR", "OIS", "ILS-SHIR|ILS-SHIR-OIS-COMPOUND"),
    "ILSTELBOR3M": _spec("ILS", "3M TELBOR", "IRS", "ILS-TELBOR|ILS-TELBOR01-REUTERS|ILS-TELBOR-REUTERS", 3),
    # CFTC rule 1344 and CME cleared-IRS product scope identify CLP-TNA as ICP.
    "CLPICP": _spec("CLP", "ICP", "OIS", "CLP-ICP|CL-CLICP-BLOOMBERG|CLP-TNA"),
    "COPIBR": _spec("COP", "IBR", "OIS", "COP-IBR|COP-IBR-OIS-COMPOUND"),
    "TRYTLREF": _spec("TRY", "TLREF", "OIS", "TRY-TLREF|TRY-TLREF-OIS-COMPOUND"),
}
SERIES["CNYFR007"] = replace(SERIES["CNYFR007"], resets=(("WEEK", 1), ("DAIL", 7)))
SERIES["KRWCD91D"] = replace(SERIES["KRWCD91D"], resets=(("MNTH", 3), ("DAIL", 91), ("WEEK", 13)))
_ALIASES = defaultdict(list)
for _key, _market in SERIES.items():
    for _alias in _market.aliases:
        _ALIASES[_alias].append(_key)

_STEMS = ("Dissemination Identifier", "Original Dissemination Identifier", "Action type", "Event type",
          "Execution Timestamp", "Effective Date", "Expiration Date", "UPI FISN", "UPI Underlier Name",
          "Unique Product Identifier", "Package indicator", "Non-standardized term indicator",
          "Embedded Option type", "Other payment amount", "Other payment type", "Package transaction price",
          "Package transaction spread", "Call amount", "Put amount", "Option Type", "Option Premium Amount",
          "First exercise date", "Strike Price", "Amendment indicator", "Post-priced swap indicator",
          "Prime brokerage transaction indicator", "Custom basket indicator", "Exchange rate", "Exchange rate basis")
_LEGS = ("Notional amount-Leg", "Notional currency-Leg", "Settlement currency-Leg", "Fixed rate-Leg",
         "Spread-Leg", "Floating rate reset frequency period-leg", "Floating rate reset frequency period multiplier-leg",
         "Fixed rate payment frequency period-Leg", "Floating rate payment frequency period-Leg",
         "Notional amount in effect on associated effective date-Leg")
_REQUIRED = set(_STEMS) | {f"{k} {n}" for k in _LEGS for n in (1, 2)} | {"Platform identifier"}
_ZEROABLE = ("Other payment amount", "Option Premium Amount", "Strike Price", "Call amount", "Put amount", "Spread-Leg 1", "Spread-Leg 2")
_EMPTY = ("Embedded Option type", "Option Type", "First exercise date", "Package transaction price", "Package transaction spread")
_FALSE = ("Non-standardized term indicator", "Amendment indicator", "Prime brokerage transaction indicator",
          "Post-priced swap indicator", "Custom basket indicator")
_BULLET_PAY = {"DAIL", "WEEK", "MNTH", "YEAR"}
_ZONES = {}
_NAME = re.compile(r"CFTC_CUMULATIVE_RATES_(\d{4})_(\d{2})_(\d{2})\.csv\Z", re.I)


@lru_cache(maxsize=65536)
def _spot(currency, trading_day, effective):
    return (trading_day <= effective and calendars.is_business_day(currency, trading_day)
            and effective <= calendars.add_business_days(currency, trading_day, 3)
            and calendars.is_business_day(currency, effective))


def _amount(value):
    # Trailing '+' is CFTC cap notation. Retain its disclosed floor, never invent the hidden size.
    number = float(value.removesuffix("+").replace(",", ""))
    if not isfinite(number) or number <= 0:
        raise ValueError("nonpositive or non-finite notional")
    return number


def _trade(r, keys, settlement, *, curve_key=None):
    f1, f2 = r["Fixed rate-Leg 1"], r["Fixed rate-Leg 2"]
    if bool(f1) == bool(f2):
        return None
    fixed, floating = (1, 2) if f1 else (2, 1)
    if r["Package indicator"].upper() != "FALSE" or any(r[k].upper() not in ("", "NONE") for k in _EMPTY):
        return None
    if any(r[k].upper() not in ("", "FALSE") for k in _FALSE) or any(float(r[k]) != 0 for k in _ZEROABLE if r[k]):
        return None
    if r["Exchange rate"] or r["Exchange rate basis"]:
        return None
    if r["Other payment type"] and not r["Other payment amount"]:
        return None
    start, end = date.fromisoformat(r["Effective Date"]), date.fromisoformat(r["Expiration Date"])
    if curve_key is None and not 4.75 * 365.25 <= (end-start).days <= 5.25 * 365.25:
        return None
    execution = datetime.fromisoformat(r["Execution Timestamp"])
    if execution.tzinfo is None:
        return None
    bp = float(f1 or f2) * 10000
    if not isfinite(bp):
        return None
    amounts = [r[f"Notional amount-Leg {n}"] for n in (1, 2)]
    if not all(amounts) or _amount(amounts[0]) != _amount(amounts[1]):
        return None
    weight = _amount(amounts[0])
    for n in (1, 2):
        schedule = r[f"Notional amount in effect on associated effective date-Leg {n}"]
        if schedule and any(_amount(a) != weight for a in schedule.split(";")):
            return None
    for key in keys:
        group = key if curve_key is None else curve_key(key, (end - start).days, r)
        if group is None:
            continue
        market = SERIES[key]
        c = market.currency
        if r["Notional currency-Leg 1"] not in ({c, "CNY"} if c == "CNH" else {c}):
            continue
        if r["Notional currency-Leg 2"] != r["Notional currency-Leg 1"]:
            continue
        fisn_currency = r["Notional currency-Leg 1"]
        # A plain overnight index with an explicit compounded alias also appears in
        # the fixed/float template. A bare overnight name is ambiguous in that template.
        allowed = {f"NA/Swap Fxd Flt {fisn_currency}"}
        if market.family == "OIS":
            allowed.add(f"NA/Swap OIS {fisn_currency}")
            if r["UPI FISN"].startswith("NA/Swap Fxd Flt") and "COMPOUND" not in r["UPI Underlier Name"].upper() and key not in {"BRLCDI", "CLPICP"}:
                continue
        if key == "BRLCDI":
            # The standard DI fixed-versus-compounded floating contract pays once at maturity.
            allowed.add("NA/Swap Zero Cpn BRL")
        if r["UPI FISN"] not in allowed:
            continue
        if market.resets:
            reset = (r[f"Floating rate reset frequency period-leg {floating}"],
                     int(r[f"Floating rate reset frequency period multiplier-leg {floating}"] or 0))
            if reset not in market.resets:
                continue
        pay = [r[f"Fixed rate payment frequency period-Leg {fixed}"], r[f"Floating rate payment frequency period-Leg {floating}"]]
        allowed_pay = _BULLET_PAY | ({"EXPI"} if key == "BRLCDI" else set())
        if r["UPI FISN"] == "NA/Swap Zero Cpn BRL" and pay != ["EXPI", "EXPI"]:
            continue
        if any(p not in allowed_pay for p in pay):
            continue
        zone = _ZONES.get(c)
        if zone is None:
            zone = _ZONES[c] = ZoneInfo(calendars.ZONES[c])
        local = execution.astimezone(zone).date()
        if not _spot(c, local, start):
            continue
        if settlement == c or c == "CNH" and settlement == "CNY":
            payout = "native"
        elif settlement == "USD":
            payout = "usd"
        elif not settlement:
            payout = "undeclared"
        else:
            continue
        return [group, local.isoformat(), execution.timestamp(), bp, weight, payout,
                r["Platform identifier"].strip().upper()]
    return None


def parse_archive(path, *, curve_key=None):
    """Read one native CSV ZIP. By default only the established A54 5Y contracts qualify.

    A private curve consumer may supply its own maturity filter and grouping
    key. Use a separate cache for this output. All other filters are shared.
    """
    with ZipFile(Path(path)) as z:
        files = z.namelist()
        match = _NAME.fullmatch(files[0]) if len(files) == 1 else None
        if not match:
            raise ValueError("Expected a single native CFTC cumulative RATES report")
        stamp = date.fromisoformat("-".join(match.groups())).isoformat()
        roots, trades, updates = [], [], []
        with z.open(files[0]) as source:
            records = csv.reader(TextIOWrapper(source, encoding="utf-8-sig", newline=""))
            header = next(records)
            if len(set(header)) != len(header) or not _REQUIRED.issubset(header):
                raise ValueError("Unexpected CFTC rates report schema")
            idx = {k: header.index(k) for k in _REQUIRED}
            for fields in records:
                if len(fields) != len(header):
                    if not fields:
                        continue
                    raise ValueError("Incomplete CFTC rates report row")
                action = fields[idx["Action type"]]
                parent = fields[idx["Original Dissemination Identifier"]]
                ordinary = action == "NEWT" and fields[idx["Event type"]] == "TRAD" and not parent
                update = action in {"CORR", "EROR", "CANC", "REVI"} and bool(parent)
                if not ordinary and not update:
                    continue
                ident = int(fields[idx["Dissemination Identifier"]])
                if ordinary:
                    roots.append(ident)
                item = None
                alias = fields[idx["UPI Underlier Name"]].upper().replace(" ", "-")
                keys = _ALIASES.get(alias)
                if keys and action not in ("EROR", "CANC"):
                    a, b = (fields[idx[f"Settlement currency-Leg {n}"]] for n in (1, 2))
                    settlement = a or b
                    if not (a and b and a != b):
                        try:
                            item = _trade(dict(zip(header, fields)), keys, settlement, curve_key=curve_key)
                        except (ValueError, OverflowError):
                            pass  # Malformed individual economic terms are ineligible.
                if update:
                    updates.append([ident, int(parent), action, item])
                elif item is not None:
                    trades.append([ident, *item])
    return {"version": VERSION, "date": stamp, "roots": sorted(set(roots)), "trades": trades,
            "updates": updates}


def _percentile(values, percentile):
    at = (len(values) - 1) * percentile
    left = floor(at)
    return values[left] + (values[min(left+1, len(values)-1)] - values[left]) * (at-left)


def _middle(prints):
    """The first ordered coupon whose cumulative notional reaches half the total."""
    ordered = sorted((p[2], p[3]) for p in prints)
    half = sum(weight for _, weight in ordered) / 2
    cumulative = 0
    for rate, weight in ordered:
        cumulative += weight
        if cumulative >= half:
            return rate


def _bar(prints):
    coupons = sorted(p[2] for p in prints)
    return dict(open=min(prints)[2], high=_percentile(coupons, .9), low=_percentile(coupons, .1),
                close=_middle(prints), print_count=len(prints),
                settlement_native=sum(p[4] == "native" for p in prints),
                settlement_usd=sum(p[4] == "usd" for p in prints),
                settlement_undeclared=sum(p[4] == "undeclared" for p in prints))


def close(trades, last=None):
    """The day's rate from (local time, bp, venue) votes, or None without two that agree.

    1. Votes from a trading venue, and bilateral ones within 5 bp of their median. On a
       day without a venue trade, bilateral ones within 10 bp of the last close.
    2. A vote more than 10 bp from the median of the five nearest in time is left out.
    3. The median of the votes from 15:00 to 17:00, or of the last three before 17:00
       when there are fewer.
    """
    traded = any(venue not in BILATERAL for _, _, venue in trades)
    for until in (CUT, time.max):       # a thin market may trade only after its own afternoon
        votes = sorted(t for t in trades if t[0] < until)
        venues = [rate for _, rate, venue in votes if venue not in BILATERAL]
        if venues:
            middle, near = median(venues), NEAR
        elif traded or last is None:
            continue
        else:
            middle, near = last, FAR
        votes = [t for t in votes if t[2] not in BILATERAL or abs(t[1] - middle) <= near]
        starts = [min(max(0, i - 2), max(0, len(votes) - 5)) for i in range(len(votes))]
        votes = [t for t, i in zip(votes, starts) if abs(t[1] - median(x[1] for x in votes[i:i + 5])) <= FAR]
        if len(votes) >= VOTES:
            late = [t for t in votes if t[0] >= LATE]
            return median(t[1] for t in (late if len(late) >= ENOUGH else votes[-ENOUGH:]))
    return None


def _close(prints, zone, last):
    """One vote per venue and second: a block given to several funds, or a list of old swaps, is reported many times."""
    blocks = defaultdict(list)
    for p in prints:
        blocks[p[0], p[5]].append(p)
    return close([(datetime.fromtimestamp(stamp, zone).time(), _middle(block), venue)
                  for (stamp, venue), block in blocks.items()], last)


def aggregate_archives(archives, *, include_undeclared=True, groups_for=None):
    """Resolve revisions once per original execution, then form unfilled, unthresholded daily bars.

    Currency is determined by both notionals, the UPI product and the floating
    benchmark. Explicit local, explicit USD and undeclared payout are pooled,
    retaining their separate counts. A USD payment for a non-USD index does
    not turn it into a USD rate. A blank settlement is counted as undeclared.
    include_undeclared=False computes a sensitivity on disclosed payouts only.
    groups_for optionally separates venues after all corrections have resolved.
    """
    days, root_arrays, active, updates = set(), [], {}, {}
    for doc in archives:
        if doc["version"] != VERSION or doc["date"] in days:
            raise ValueError("Duplicate or incompatible CFTC report")
        days.add(doc["date"])
        ids = array("Q", doc["roots"])
        if ids:
            root_arrays.append((ids[0], ids[-1], ids))
        for ident, *trade in doc["trades"]:
            if ident in active and active[ident] != trade:
                raise ValueError("Conflicting duplicate execution")
            active[ident] = trade
        for ident, parent, action, trade in doc["updates"]:
            entry = (parent, action, trade)
            previous = updates.get(ident)
            if previous and entry != previous[:3]:
                raise ValueError("Conflicting duplicate lifecycle report")
            day = min(previous[3], doc["date"]) if previous else doc["date"]
            updates[ident] = (*entry, day)

    # Link reports even when a correction changes the original's benchmark,
    # currency, maturity, or eligibility. A termination of a real swap does not
    # erase the original execution. A correction of a later amendment is not a print.
    roots_by_start = sorted(root_arrays, key=lambda x:x[0])
    first_ids = [x[0] for x in roots_by_start]
    prefix_max = []
    for _, end, _ in roots_by_start:
        prefix_max.append(max(end, prefix_max[-1] if prefix_max else 0))

    def was_trade(ident):
        i = bisect_right(first_ids, ident) - 1
        while i >= 0 and prefix_max[i] >= ident:
            first, last, ids = roots_by_start[i]
            if first <= ident <= last:
                j = bisect_left(ids, ident)
                if j < len(ids) and ids[j] == ident:
                    return True
            i -= 1
        return False

    lineage, removed = {}, set()
    # Use report chronology for siblings. Dissemination numbers sometimes run
    # backwards: a child must follow its parent even if its ID sorts first.
    for first in sorted(updates, key=lambda ident: (updates[ident][3], ident)):
        chain = []
        ident = first
        while ident in updates:
            parent, action, trade, _ = updates.pop(ident)
            chain.append((ident, parent, action, trade))
            ident = parent
        if chain and ident != chain[-1][0] and any(ident == link[0] for link in chain):
            # A closed cycle with no identifiable original is not an execution.
            continue
        for ident, parent, action, trade in reversed(chain):
            root = lineage.get(parent, parent)
            if root not in active and not was_trade(root):
                continue
            lineage[ident] = root
            if action in ("EROR", "CANC"):
                removed.add(root)
            elif action == "REVI":
                removed.discard(root)
                if trade is not None:
                    active[root] = trade
            else:
                # A correction can make a formerly eligible execution ineligible.
                active[root] = trade

    groups = defaultdict(list)
    for ident, trade in active.items():
        if trade is None or ident in removed:
            continue
        key, day, stamp, rate, weight, payout, venue = trade
        if payout == "undeclared" and not include_undeclared:
            continue
        for group in groups_for(key) if groups_for else (key,):
            groups[group, day].append((stamp, ident, rate, weight, payout, venue))
    result = {} if groups_for else {key: {} for key in SERIES}
    last = {}
    for (key, day), prints in sorted(groups.items()):
        zone = ZoneInfo(calendars.ZONES[SERIES[key.split(":")[0]].currency])
        rate = _close(prints, zone, last.get(key))
        if rate is not None:
            last[key] = rate
        result.setdefault(key, {})[day] = dict(_bar(prints), close=rate)
    return result
