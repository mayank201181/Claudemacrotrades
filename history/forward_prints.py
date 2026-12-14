"""Traded FX outright prints, expressed as points against a prior hourly spot.

The public CFTC FOREX tape has an exchange rate for an NDF or deliverable
forward. It does not publish a simultaneous spot. Reported FX swaps have no
unambiguous pair of near and far outright rates. Never interpret a package
spread, an option strike or an indicative parity curve as a trade.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from hybrid import dtcc_tape as tape
from hybrid.dtcc_weekly import spot_lookup
from scripts.freshness import is_session
from technicals import sdr_coverage, sdr_prints as a54
from vol import dtcc
from . import catalog
from .feed_tapes import NoPrints, missing_spots

NY = ZoneInfo("America/New_York")
DAY = timedelta(days=1)
URL = "https://pddata.dtcc.com/ppd/cftcdashboard"
# A45 days to expiry. No pooling across sessions and no 2M in this screen.
TENORS = {n: catalog.TENORS[str(n)] for n in dtcc.BUCKETS if n != 42}
CANDIDATES = {
    "EURBRL": "1M",
    "EURKRW": "1M",
    "EURUSD": "1W",
    "USDBRL": "1W 2W 1M 3M 6M 1Y",
    "USDCLP": "1W 2W 1M 3M",
    "USDCOP": "1W 2W 1M 3M",
    "USDIDR": "1W 2W 1M 3M",
    "USDINR": "1W 2W 1M 3M 6M 1Y",
    "USDKRW": "1W 2W 1M 3M 6M 1Y",
    "USDMYR": "1W 1M",
    "USDPEN": "1W 2W 1M 3M",
    "USDPHP": "1W 2W 1M 3M",
    "USDTWD": "1W 2W 1M 3M 6M",
}
NDF = set("BRL CLP COP IDR INR KRW MYR PEN PHP TWD".split())


def universe():
    fx = {s["id"]: s for s in catalog.universe() if s["asset_class"] == "FX"}
    yahoo = {s["id"]: s["source_url"] if s["feed"] == "nyhour" else s["second_source_url"]
             for s in fx.values() if "nyhour" in (s["feed"], s["second_feed"])}
    rows = []
    for pair, tenors in CANDIDATES.items():
        base = fx[pair]
        fixing = "NDF" if {pair[:3], pair[3:]} & NDF else "deliverable forward"
        spot_note = (f"{pair} hourly reference, last completed hour before each trade."
                     if "USD" in (pair[:3], pair[3:]) else
                     f"Synchronous {pair[:3]}/USD and USD/{pair[3:]} hourly reference legs.")
        locator = pair if "USD" in (pair[:3], pair[3:]) else "USD" + pair[3:]
        for tenor in tenors.split():
            lo, hi = dtcc.BUCKETS[next(k for k, v in TENORS.items() if v == tenor)]
            spec = catalog.item(f"FWD_{pair}_{tenor}_T", f"{base['name']} {tenor} forward points",
                                "FX", "TRADED", base["region"], "forward_prints", pair,
                                aliases=base["aliases"] + f" {fixing} traded forward DTCC points",
                                cal=base["calendar"], unit="pips", bar="close", tenor=tenor,
                                source="DTCC CFTC FX forward prints",
                                conv=f"Traded outright minus prior Yahoo hourly spot · {lo}–{hi} days to expiry")
            spec.update(source_url=URL, licence=catalog.PRIVATE, source_note=(
                "Cumulative Reports → Forex. NY 17:00 session. Notional-weighted median of points from "
                "outrights less the last completed Yahoo hourly spot in that session (≤2h old). "
                f"Use {pair} {fixing} prints. The reference can differ from execution-time spot. "
                "At least three prints. Annualisation uses the nominal tenor."),
                second="Input · Yahoo hourly spot", second_source_url=yahoo[locator],
                second_source_note=spot_note, prefix_url="", prefix_note="")
            rows.append(spec)
    return rows


def _session(stamp):
    local = stamp.astimezone(NY)
    return local.date() + (DAY if local.hour >= 17 else timedelta())


class _Points(float):
    """Preserve the matched spot on the exact trade selected by A54."""
    def __new__(cls, points, spot, fix, expiry):
        obj = super().__new__(cls, points)
        obj.spot = spot
        obj.fix, obj.expiry = fix, expiry
        return obj


def _trade(r, pairs, lookup):
    if (r["Package indicator"].upper() != "FALSE" or
            any(r[k].upper() not in ("", "NONE") for k in a54._EMPTY) or
            any(r[k].upper() not in ("", "FALSE") for k in a54._FALSE) or
            any(float(r[k]) != 0 for k in a54._ZEROABLE if r[k]) or
            tape._family(r["Product name"], r["UPI FISN"]) != "Forward"):
        return None
    rate = r["Exchange rate"]
    if rate.replace(",", "") in tape.UNAVAILABLE_EXCHANGE_RATES:
        return None
    def currency(s):
        return s.replace("CNY", "CNH") if r["Settlement location"] == "HK" else s
    a, b = [currency(r[f"Notional currency-Leg {i}"]) for i in (1, 2)]
    pair = a + b if a + b in pairs else b + a
    if pair not in pairs or len(a) != 3 or len(b) != 3:
        return None
    # Keep local-fixing NDFs separate from deliverables. An onshore yuan
    # reference cannot establish the basis of an offshore or NDF print.
    if {a, b} & {"CNY", "CNH"} or (bool({a, b} & NDF) != ("NDF" in r["UPI FISN"].split())):
        return None
    for name in ("Exchange rate basis", "UPI Underlier Name"):
        if set(tape._two_ccys(currency(r[name]))) != {a, b}:
            return None
    timestamp = datetime.fromisoformat(r["Execution Timestamp"])
    if timestamp.tzinfo is None:
        return None
    session = _session(timestamp)
    days = (date.fromisoformat(r["Expiration Date"]) - session).days
    tenor = TENORS.get(dtcc.BY_DTE.get(days))
    if not tenor or tenor not in pairs[pair]:
        return None
    match = lookup(pair, timestamp)
    if not match:
        return None
    spot, close = match
    if (not math.isfinite(spot) or spot <= 0 or not 0 <= (timestamp-close).total_seconds() <= 7200
            or _session(close - timedelta(microseconds=1)) != session):
        return None
    n1, n2 = r["Notional amount-Leg 1"], r["Notional amount-Leg 2"]
    weight = a54._amount(n1 if a == pair[:3] else n2)
    legs = dict(ccy1=a, ccy2=b, n1=n1, n2=n2, call_currency="", call_amount="", put_currency="", put_amount="")
    fwd = tape._oriented(legs, rate, currency(r["Exchange rate basis"]), pair, spot, True, None)
    # Reject unit errors before the robust median. Do not rescale a print to fit parity.
    if abs(math.log(fwd / spot)) > .03 + .35 * days / 365:
        return None
    points = _Points((fwd - spot) * (100 if pair.endswith("JPY") else 10000), spot,
                     close.timestamp(), days)
    return (pair, tenor), session.isoformat(), timestamp.timestamp(), points, weight, "native"


_REQUIRED = set(a54._STEMS) | set(a54._ZEROABLE) | {
    "Settlement location", "Product name", "Notional currency-Leg 1", "Notional currency-Leg 2",
    "Notional amount-Leg 1", "Notional amount-Leg 2"}


def _report(raw, day, pairs, lookup):
    roots, trades, updates = [], [], []
    name = dtcc.raw_name(day).replace(".zip", ".csv")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.namelist() != [name] or z.getinfo(name).file_size > 250_000_000:
            raise ValueError("Unexpected DTCC FOREX archive")
        with z.open(name) as stream:
            rows = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
            header = next(rows, [])
            if len(set(header)) != len(header) or not _REQUIRED <= set(header):
                raise ValueError("Unexpected FOREX schema")
            indices = {k: header.index(k) for k in _REQUIRED}
            for fields in rows:
                if not fields:
                    continue
                if len(fields) != len(header):
                    raise ValueError("Incomplete FOREX record")
                action = fields[indices["Action type"]]
                parent = fields[indices["Original Dissemination Identifier"]]
                ordinary = not parent and action == "NEWT" and fields[indices["Event type"]] == "TRAD"
                update = parent and action in {"CORR", "CANC", "EROR", "REVI"}
                if not ordinary and not update:
                    continue
                ident = int(fields[indices["Dissemination Identifier"]])
                item = None
                if action not in {"CANC", "EROR"}:
                    try:
                        item = _trade({k: fields[i] for k, i in indices.items()}, pairs, lookup)
                    except (ValueError, OverflowError, tape.Rejected):
                        pass
                if update:
                    updates.append([ident, int(parent), action, item])
                else:
                    roots.append(ident)
                    if item is not None:
                        trades.append([ident, *item])
    return dict(date=day, version=a54.VERSION, roots=sorted(set(roots)), trades=trades, updates=updates)


def _spots(pairs, end):
    """Read the runner's A45 bars. Fetch the same provider for missing legs."""
    root = os.environ.get("A64_VOL_ROOT")
    bars = dtcc.load_bars(Path(root) / "vol/dtcc/bars") if root else {}
    required = {p for p in pairs if "USD" in (p[:3], p[3:])}
    symbols = dtcc.configure()
    for pair in pairs:
        for ccy in (pair[:3], pair[3:]):
            if ccy != "USD":
                required.add(ccy + "USD" if ccy + "USD" in symbols else "USD" + ccy)
    for pair in sorted(required):
        if bars.get(pair) and date.fromtimestamp(max(bars[pair])) >= end - 4 * DAY:
            continue
        ticker = symbols.get(pair, pair[3:] + "=X")
        for code in dict.fromkeys([ticker, pair + "=X"]):
            try:
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}?interval=60m&range=730d"
                frame = json.loads(dtcc.get_bytes(url, timeout=20))["chart"]["result"][0]
                if frame["meta"]["symbol"] != code or frame["meta"]["dataGranularity"] not in {"60m", "1h"}:
                    continue
                values = {int(t) + 3600: v for t, v in zip(frame["timestamp"],
                          frame["indicators"]["quote"][0]["close"], strict=True)
                          if v and v > 0 and math.isfinite(v)}
                if values:
                    bars[pair] = values
                    break
            except (ValueError, OSError, KeyError, TypeError, IndexError, RuntimeError):
                continue
    missing = missing_spots(pairs, bars, end)
    if len(missing) == len(pairs):
        raise ValueError("Missing hourly spot inputs")
    return spot_lookup(bars), missing


def _bar(prints):
    """Screen unweighted dispersion before an unusually large trade can dominate."""
    if len(prints) < 3:
        return None
    centre = median(p[2] for p in prints)
    mad = median(abs(p[2] - centre) for p in prints)
    # Four robust standard deviations, with a two-pip tick/rounding floor.
    limit = max(2, 4 * 1.4826 * mad)
    keep = [p for p in prints if abs(p[2] - centre) <= limit]
    if len(keep) < 3:
        return None
    # Keep only for the current block's diagnostic. Never publish the trades.
    return dict(a54._bar(keep), prints=keep)


def _aggregate(documents):
    """Resolve A54 correction chains before calculating this instrument's MAD.

    The rates aggregator binds keys to its own contract list, so keep the
    execution ledger here and reuse its notional-weighted estimator directly.
    """
    active, changes = {}, {}
    for doc in documents:
        for ident in doc["roots"]:
            active.setdefault(ident, None)
        for ident, *trade in doc["trades"]:
            if active[ident] is not None and active[ident] != trade:
                raise ValueError("Conflicting execution")
            active[ident] = trade
        for ident, parent, action, item in doc["updates"]:
            if ident in changes and changes[ident][:3] != (parent, action, item):
                raise ValueError("Conflicting correction")
            changes[ident] = parent, action, item, doc["date"]
    lineage, removed = {}, set()
    for ident in sorted(changes, key=lambda i: (changes[i][3], i)):
        chain = []
        while ident in changes:
            parent, action, item, _ = changes.pop(ident)
            chain.append((ident, action, item))
            ident = parent
        root = lineage.get(ident, ident)
        if root not in active:
            continue
        for child, action, item in reversed(chain):
            lineage[child] = root
            if action in {"EROR", "CANC"}:
                removed.add(root)
            elif action == "REVI":
                removed.discard(root)
                if item is not None:
                    active[root] = item
            else:
                active[root] = item
    groups = defaultdict(list)
    for ident, trade in active.items():
        if trade and ident not in removed:
            key, day, stamp, rate, weight, payout = trade
            groups[key, day].append((stamp, ident, rate, weight, payout))
    result = defaultdict(dict)
    for (key, day), prints in groups.items():
        bar = _bar(prints)
        if bar:
            result[key][day] = bar
    return result


class _Daily(defaultdict):
    def __init__(self):
        super().__init__(dict)
        self.evidence = defaultdict(dict)


def _daily(pairs, lookup, start, end, acquire):
    """Bound peak memory while including all revisions to the append window.

    Read complete UTC reports newest first. Each block also needs the previous
    UTC evening. Carry lifecycle messages through the following 35 days, not
    the millions of uncorrected executions. A54 resolves the lineage and picks
    the notional-weighted median. Keep its actual spot and discard thin days.
    """
    from .forward_review import compare
    result = _Daily()
    updates, overlap = [], None
    saw_activity = False
    last = end
    while last >= start:
        first = max(start, last - 13 * DAY)
        reports = [last - i * DAY for i in range(int(overlap is not None), (last-first).days + 2)]
        def documents():
            nonlocal overlap, saw_activity
            yield from updates
            if overlap:
                yield overlap
                if overlap["updates"]:
                    updates.append(dict(overlap, trades=[], roots=[]))
            for day, raw in zip(reports, downloads, strict=True):
                overlap = _report(raw, day.isoformat(), pairs, lookup)
                if overlap["roots"] or overlap["updates"]:
                    saw_activity = True
                if day > first - DAY and overlap["updates"]:
                    updates.append(dict(overlap, trades=[], roots=[]))
                yield overlap
        with ThreadPoolExecutor(2) as pool:
            downloads = pool.map(acquire, reports)
            bars = _aggregate(documents())
        for key, observations in bars.items():
            for stamp, row in observations.items():
                when = date.fromisoformat(stamp)
                if first <= when <= last and row["print_count"] >= 3:
                    median = row["close"]
                    result[key][stamp] = (float(median), median.spot, row["print_count"])
                    for short in pairs[key[0]]:
                        peer = bars.get((key[0], short), {}).get(stamp)
                        if not peer or peer is row:
                            continue
                        try:
                            proof = compare(row, peer)
                        except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
                            continue  # Missing diagnostic keeps the original inversion unresolved.
                        if proof:
                            result.evidence[key].setdefault(stamp, {})[short] = proof
        last = first - DAY
        updates = [doc for doc in updates if doc["date"] <= str(last + 35 * DAY)]
    if not saw_activity:
        raise ValueError("Empty DTCC FOREX archive")
    return result


def _depth(values, calendar, end):
    """A54 admission: three or more prints on 80% of trailing-year sessions."""
    first = sdr_coverage.prior_year(end) + DAY
    sessions = [first + i * DAY for i in range((end - first).days + 1)
                if is_session(calendar, first + i * DAY)]
    return bool(sessions) and sum(str(d) in values for d in sessions) * 5 >= len(sessions) * 4


def _load(ctx, full):
    # UTC reports can only be complete the following day. Never relabel them
    # as a live NY close or fill a session with a previous print.
    end = min(date.fromisoformat(ctx.end), ctx.now.date() - DAY)
    start = end - 728 * DAY if full else date.fromisoformat(ctx.start)
    pairs = {p: set(t.split()) for p, t in CANDIDATES.items()}
    lookup, missing = _spots(pairs, end)
    def acquire(day):
        return dtcc.get_bytes(dtcc.BASE + dtcc.raw_name(str(day)), timeout=30)
    daily = _daily(pairs, lookup, start, end, acquire)
    for pair in missing:
        for tenor in pairs[pair]:
            daily[pair, tenor] = None
    return daily, end


def fetch(ctx, spec, start, end):
    full = ctx.full or start < ctx.start
    daily, last = ctx.once(("forward_prints", full), lambda: _load(ctx, full))
    if str(last) < start:
        raise ValueError("Forward window not yet reported")
    values = daily.get((spec["symbol"], spec["tenor"]), {})
    if values is None:
        raise ValueError("Missing hourly spot inputs for forward")
    if not values:
        raise NoPrints()
    if full and not _depth(values, spec["calendar"], last):
        raise NoPrints("below_depth")
    rows = [[d, None, None, None, values[d][0]] for d in sorted(values)
            if start <= d <= end and is_session(spec["calendar"], date.fromisoformat(d))]
    if not rows:
        raise NoPrints()
    evidence = getattr(daily, "evidence", {}).get((spec["symbol"], spec["tenor"]), {})
    return dict(primary=rows, secondary=[], prefix=[], rolls=[], warnings=[],
                forward_evidence={r[0]: evidence[r[0]] for r in rows if r[0] in evidence},
                spot={r[0]: values[r[0]][1] for r in rows})
