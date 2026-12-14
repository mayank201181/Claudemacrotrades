"""Private cross-instrument diagnostics (7–9). No synthetic observations.

Use only simultaneous *dates*. Intraday fixing times, delivery, collateral
and funding conventions can differ. Estimate normal basis separately for
each quoted instrument from prior common observations, excluding today's.
"""
from collections import defaultdict, deque
from datetime import date
from math import exp, isfinite
import re
from statistics import StatisticsError, correlation, median

from scripts.freshness import lag
from .forwards import DAYS, scale


LOOKBACK, WARMUP = 252, 60
CARRY_BP, CIP_FLOOR_BP, FUTURES_FLOOR_BP = 50, 10, 100
TRACK_DAYS, MIN_CORR, TRACK_BP = 60, 0.90, 50
SPOTS = {"WTI": "WTI_SPOT", "BRENT": "BRENT_SPOT", "NATGAS": "NATGAS_SPOT",
         "GOLD_FUT": "XAUUSD", "SILVER_FUT": "XAGUSD"}
INDICES = {"SPY": "SPX", "QQQ": "NDX", "CSI300_ETF": "CSI300",
           "EEM": "MXEF", "EFA": "MXEA"}

# Only single-payment spot-start OIS or OIS zero rates. No overnight,
# government or interpolated substitutes. Use the desk's nominal tenor
# days because the fixing shards do not store individual settlement dates.
RATES = {
    ("USD", "1Y"): ("CRV_US_SWAP_1Y", 360),
    ("JPY", "1Y"): ("CRV_JP_SWAP_1Y", 365),
    ("GBP", "1Y"): ("CRV_UK_OIS_1Y", "continuous"),
}


def _band(history, value, floor):
    center = median(history)
    width = max(floor, 6 * 1.4826 * median(abs(x - center) for x in history))
    error = value - center
    return error if abs(error) > width + 1e-9 else None


def _growth(book, currency, tenor):
    if (currency, tenor) not in RATES:
        return {}
    key, basis = RATES[currency, tenor]
    spec = book.specs.get(key, {})
    divisor = {"%": 100, "bp": 10_000}.get(spec.get("unit"))
    if not divisor or spec.get("tenor", tenor) not in (tenor, tenor[:-1]):
        return {}
    result = {}
    for day, rate in book.col(key).items():
        rate /= divisor
        if not isfinite(rate) or abs(rate) >= 1:
            continue
        growth = exp(rate * DAYS[tenor] / 365) if basis == "continuous" else 1 + rate * DAYS[tenor] / basis
        if growth > 0:
            result[day] = growth
    return result


def _carry(points, spot, pair, tenor):
    if spot and spot > 0 and isfinite(spot) and isfinite(points):
        return points / scale(pair) / spot * 10_000 * 365 / DAYS[tenor]


def _parity(book, key, pair, tenor, source):
    # DTCC print buckets lack exact maturities. A same-label rate would
    # falsely attribute differences in remaining life to basis.
    base, quote = _growth(book, pair[:3], tenor), _growth(book, pair[3:], tenor)
    if source == "T" or not base or not quote:
        reason = "bucketed_maturity" if source == "T" else "missing_tenor_rate"
        for code in ("fwd_cip", "fwd_sign"):
            book.skip(key, code, reason)
        return
    spots, score = book.col(key, "spot"), set(book.dates(key))
    history = deque(maxlen=LOOKBACK)
    reason = "no_overlap"
    for day, points in book.col(key).items():
        if day not in base or day not in quote:
            continue
        observed = _carry(points, spots.get(day), pair, tenor)
        if observed is None:
            continue
        # Ratio in quote units per base, compared only in annualised bp.
        # Never materialise an implied forward series or store its levels.
        differential = (quote[day] / base[day] - 1) * 10_000 * 365 / DAYS[tenor]
        basis = observed - differential
        if day in score:
            reason = "insufficient_history"
            if len(history) >= WARMUP:
                error = _band(history, basis, CIP_FLOOR_BP)
                book.record(key, "fwd_cip", day, error, "bp", "unusual_basis")
                reason = "low_carry"
                if abs(differential) >= CARRY_BP:
                    # A structural basis can ordinarily reverse the sign.
                    opposite = observed * differential <= 0
                    book.record(key, "fwd_sign", day, error if opposite else None,
                                "bp", "unexplained_sign")
        history.append(basis)
    book.skip(key, "fwd_cip", reason)
    book.skip(key, "fwd_sign", reason)


def _ladder(book, pair, nodes):
    """Compare successively longer available tenors at one provider only."""
    ordered = sorted(nodes, key=DAYS.get)
    for i, tenor in enumerate(ordered):
        key = nodes[tenor]
        reason = "no_shorter_tenor" if not i else "no_overlap"
        for day in book.dates(key):
            points = book.col(key).get(day)
            if points is None:
                continue
            carry = _carry(points, book.col(key, "spot").get(day), pair, tenor)
            if carry is None:
                continue
            for short in reversed(ordered[:i]):
                other = nodes[short]
                prev = book.col(other).get(day)
                if prev is None:
                    continue
                earlier = _carry(prev, book.col(other, "spot").get(day), pair, short)
                if earlier is None:
                    continue
                reason = "low_carry"
                if max(abs(carry), abs(earlier)) >= CARRY_BP:
                    gap = abs(points) - abs(prev)
                    book.record(key, "fwd_term", day, gap if gap <= 0 else None,
                                "pips", "tenor_inversion")
                    if gap <= 0:
                        book.forward_peers[key, day] = other
                break
        book.skip(key, "fwd_term", reason)


def _future(book, key):
    spot = book.col(SPOTS[key]) if key in SPOTS else {}
    if not spot:
        reason = "unverified_grade" if key == "COPPER" else "no_matching_spot"
        book.skip(key, "futures_basis", reason)
        return
    score = set(book.dates(key))
    rolls = set(book.data.get(key, {}).get("rolls", []))
    history = deque(maxlen=LOOKBACK)
    reason = "no_overlap"
    for day, value in book.col(key).items():
        cash = spot.get(day)
        if day in rolls:
            if day in score:
                reason = "roll"
            continue
        if not cash or not isfinite(cash) or not isfinite(value):
            continue
        # USD per bbl, MMBtu or troy ounce on both legs. Preserve the
        # direction of the difference even if a physical price is negative.
        basis = (value - cash) / abs(cash) * 10_000
        if day in score:
            reason = "insufficient_history"
            if len(history) >= WARMUP:
                book.record(key, "futures_basis", day, _band(history, basis, FUTURES_FLOOR_BP),
                            "bp", "unusual_basis")
        history.append(basis)
    book.skip(key, "futures_basis", reason)


def _returns(column):
    previous, close = None, None
    for day, value in column.items():
        if close and close > 0 and value > 0 and isfinite(value) and isfinite(close):
            yield day, (previous, value / close - 1, close)
        previous, close = day, value


def _etf(book, key):
    index = book.col(INDICES[key]) if key in INDICES else {}
    if not index:
        for code in ("etf_gap", "etf_corr"):
            book.skip(key, code, "no_matching_index")
        return
    reference = dict(_returns(index))
    dividends = book.dividends.get(key, {})
    calendar = book.specs[key].get("calendar")
    score = set(book.dates(key))
    fund, benchmark = deque(maxlen=TRACK_DAYS), deque(maxlen=TRACK_DAYS)
    reason = "no_overlap"
    for day, (previous, change, price) in _returns(book.col(key)):
        # Intersect *returns*, not levels. A missing local session must
        # never turn two different horizons into an apparent tracking gap.
        if day not in reference or reference[day][0] != previous:
            continue
        if calendar:
            # A joint hole in both tapes is still a multi-session return.
            try:
                if lag(calendar, date.fromisoformat(previous), date.fromisoformat(day)) != 1:
                    continue
            except ValueError:
                continue  # invalid dates are reported by the integrity check
        target = reference[day][1]
        cash = dividends.get(day)
        if cash and cash > 0 and isfinite(cash):
            adjusted = change + cash / price
            if abs(adjusted - target) < abs(change - target):
                change = adjusted
        fund.append(change)
        benchmark.append(target)
        if day not in score:
            continue
        gap = (change - target) * 10_000
        book.record(key, "etf_gap", day, gap if abs(gap) > TRACK_BP + 1e-9 else None,
                    "bp", "tracking_gap")
        reason = "insufficient_history"
        if len(fund) == TRACK_DAYS:
            try:
                rho = correlation(fund, benchmark)
            except StatisticsError:
                reason = "zero_variance"
                continue
            book.record(key, "etf_corr", day, rho - MIN_CORR if rho < MIN_CORR else None,
                        "r", "weak_correlation")
    book.skip(key, "etf_gap")
    book.skip(key, "etf_corr", reason)


def run(book):
    ladders = defaultdict(dict)
    book.forward_peers = {}
    for key, spec in book.specs.items():
        match = re.fullmatch(r"FWD_([A-Z]{6})_(\d+[WMY])_([BOT])", key)
        if match and match[2] in DAYS:
            pair, tenor, source = match.groups()
            _parity(book, key, pair, tenor, source)
            ladders[pair, source][tenor] = key
        elif key in SPOTS or (spec.get("asset_class") == "Commodities" and spec.get("sub_class") == "Future"):
            _future(book, key)
        elif key in INDICES or spec.get("sub_class") == "ETF":
            _etf(book, key)
    for (pair, _), nodes in ladders.items():
        _ladder(book, pair, nodes)
