"""In-memory History checks 1, 2 and 10. Diagnostics contain gaps, never quotes.

fx_triangle_close / fx_triangle_open: g10_spread, other_spread and ndf_spread
identify the allowance for bid/ask, local-market liquidity and rounding.
fx_inputs: missing_leg means the two primary NY legs cannot support a stored cross.
fx_computed: leg_mismatch suggests a stale, misoriented or misaligned dollar leg.
fx_inverse / duplicate: inverse_rounding and duplicate_rounding indicate excess
rounding error, a unit conversion problem or mismatched quote direction.
iv_band: iv_range suggests a scale or premium inversion error.
iv_triangle: iv_inconsistent means same-date estimates imply impossible
correlation. Sparse ATM prints may have different execution times or pool spans.
"""
from collections import defaultdict
from itertools import combinations
import math
import re

from technicals.feeds import G10
from .fx_review import Review


ONSHORE = frozenset("BRL CLP CNY COP IDR INR KRW MYR PEN PHP THB TWD".split())
COMPUTED_EPS_BP = 1e-8
RATE_ROUNDING_BP = 0.01
IV_MIN, IV_MAX = 0.01, 150.0  # annualised vol points, inclusive

# Verified common publisher series and fixing. Search aliases also include
# related instruments (cash versus futures, spot versus IV, par versus zero).
RATE_ALIASES = {
    **{f"EU{n}Y": f"CRV_EU_GOV_{n}Y" for n in (2, 5, 10, 30)},  # ECB AAA
    **{f"SE{n}Y": f"CRV_SE_GOV_{n}Y" for n in (2, 5, 10)},      # SWEA
    "ID2Y": "CRV_ID_GOV_2Y",   # ADB
    "MY2Y": "CRV_MY_GOV_2Y",   # BNM indicative, not traded MGS
    "HUF5YIRS": "CRV_HU_IRS_5Y",  # MNB BIRS
}


def _first(book, key):
    """First native close. The first *candle* may be substantially later."""
    meta = book.meta.get(key, {})
    if meta.get("primary_first") or meta.get("prefix_last"):
        # ISO keys sort before their own extension. Both bounds are authoritative.
        return max(meta.get("primary_first") or "", (meta.get("prefix_last") or "") + " ")
    if meta.get("prefix"):
        return meta.get("splice") or "~"  # unknown fixing boundary
    return ""


def _dollars(keys, pair, suffix=""):
    # Same priority as sources._ny_cross. Neither leg may be a proxy currency.
    return tuple(next((leg for leg in (ccy + "USD" + suffix, "USD" + ccy + suffix)
                       if leg in keys), None) for ccy in (pair[:3], pair[3:]))


def _allowance(key):
    currencies = {key[:3], key[3:]}
    if currencies <= G10:
        return 5, "g10_spread"
    if currencies & ONSHORE:
        return 30, "ndf_spread"
    return 12, "other_spread"


def _rounding_bp(key, value):
    # Half one conventional pip as a fraction of each contributing quote.
    return (50 if key.endswith("JPY") else 0.5) / value


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _positive(value):
    return _number(value) and value > 0


def _diagnose(book, day, quotes, limit, fallback):
    """Name a possible outlier only with three opposite-venue NY closes.

    Require the independent triangle to close, two quotes to agree within
    10 bp and just one to disagree outside the triangle's own allowance.
    No alternative observation enters an instrument's stored history.
    """
    reference, gaps = [], []
    for key, value in quotes:
        spec = book.specs[key]
        if {spec.get("feed"), spec.get("second_feed")} != {"duka", "nyhour"}:
            return fallback
        other = book.secondary.get(key, {}).get(day)
        if spec.get("second_feed") == "nyhour":
            other = book.fx_cuts.get(key, {}).get("c", {}).get(day, other)
        if not _positive(other):
            return fallback
        reference.append(other)
        gaps.append(abs(10000 * (value / other - 1)))
    direct, first, second = reference
    if quotes[1][0].startswith("USD"):
        first = 1 / first
    if quotes[2][0].startswith("USD"):
        second = 1 / second
    if abs(10000 * (direct * second / first - 1)) > limit:
        return fallback
    if sorted(gaps)[1] <= 10 and max(gaps) > max(10, limit):
        return ("direct_gap", "base_leg_gap", "quote_leg_gap")[gaps.index(max(gaps))]
    return fallback


def _triangle(book, key, legs, first, computed):
    left, right = legs
    allowance, reason = _allowance(key)
    days = book.dates(key)
    review = None if computed else Review(book, key, legs, allowance, reason)
    fields = (("c", "fx_computed"),) if computed else (
        ("c", "fx_triangle_close"), ("o", "fx_triangle_open"))
    for field, code in fields:
        own = book.col(key, field)
        a = book.col(left, field) if left else {}
        b = book.col(right, field) if right else {}
        cutoff = max(first.get(left, "~"), first.get(right, "~"))
        scored = inputs = False
        if review:
            review.begin(field)
        # Inspect earlier observations only to warm each direct quote's
        # directional reference band. Never score those rows on an append.
        active = set(days)
        sequence = sorted(own) if review and review.eligible and active else days
        for day in sequence:
            if day < first[key] or day not in own:
                continue
            value, x, y = own[day], a.get(day), b.get(day)
            aligned = day >= cutoff and _positive(x) and _positive(y)
            if computed:
                inputs = True
                book.record(key, "fx_inputs", day, None if aligned else 1, unit="count", reason="missing_leg")
            if not aligned or not _positive(value):
                continue
            # Independent calculation in quote currency per base unit. Reciprocal
            # legs flip the sign of their log returns, not the observation day.
            base_usd = 1 / x if left.startswith("USD") else x
            quote_usd = 1 / y if right.startswith("USD") else y
            implied = base_usd / quote_usd
            if not _positive(implied):
                continue
            gap = 10000 * (value / implied - 1)
            if not math.isfinite(gap):
                continue
            if computed:
                limit, why = COMPUTED_EPS_BP, "leg_mismatch"
            else:
                limit = (allowance + _rounding_bp(key, value)
                         + _rounding_bp(left, x) + _rounding_bp(right, y))
                if review.carried(day):
                    continue
                why = reason
                if day in active and field == "c" and abs(gap) > limit:
                    why = _diagnose(book, day, [(key, value), (left, x), (right, y)],
                                    limit, "scale_or_symbol" if abs(gap) > 1000 else reason)
                limit = review.observe(day, gap, limit, (value, x, y), why, scored=day in active)
                if day not in active:
                    continue
                if field == "c":
                    book.triangle(key, day, gap, why)
            book.record(key, code, day, gap if abs(gap) > limit else None, unit="bp", reason=why)
            scored = True
        if computed and not inputs:
            book.skip(key, "fx_inputs")
        if not scored:
            book.skip(key, code)
        if review:
            review.finish()
    if review and all(legs):
        book.fx_review.append(review.output)


def _inverse(book, key, spots, first):
    other = key[3:] + key[:3]
    if other not in spots:
        book.skip(key, "fx_inverse", "no_inverse")
        return
    own, opposite = book.col(key), book.col(other)
    cutoff = max(first[key], first[other])
    scored = False
    for day in book.dates(key):
        a, b = own.get(day), opposite.get(day)
        if day < cutoff or not _positive(a) or not _positive(b):
            continue
        gap = 10000 * (a * b - 1)
        if not math.isfinite(gap):
            continue
        limit = _rounding_bp(key, a) + _rounding_bp(other, b)
        book.record(key, "fx_inverse", day, gap if abs(gap) > limit else None,
                    unit="bp", reason="inverse_rounding")
        scored = True
    if not scored:
        book.skip(key, "fx_inverse")


def _duplicates(book):
    """Only explicit aliases or identical provider series, cut, tenor and units."""
    groups = defaultdict(list)
    for key, spec in book.specs.items():
        if spec.get("source") and spec.get("symbol") and spec.get("source_url"):
            identity = tuple(spec.get(k, "") for k in (
                "asset_class", "source", "symbol", "source_url", "tenor", "calendar", "unit"))
            groups[identity].append(key)
    pairs = {tuple(sorted(pair)) for members in groups.values() for pair in combinations(members, 2)}
    for a, b in RATE_ALIASES.items():
        if a in book.specs and b in book.specs:
            pairs.add(tuple(sorted((a, b))))
    for a, b in sorted(pairs):
        left, right = book.specs[a], book.specs[b]
        if left.get("asset_class") != right.get("asset_class") or not left.get("unit") or not right.get("unit"):
            continue
        rates = left.get("asset_class") == "Rates" and {left["unit"], right["unit"]} <= {"bp", "%"}
        if (left.get("calendar") != right.get("calendar") or
                (not rates and left["unit"] != right["unit"])):
            continue
        for key, other in ((a, b), (b, a)):
            x, y = book.col(key), book.col(other)
            cutoff = max(_first(book, key), _first(book, other))
            scored = False
            for day in book.dates(key):
                if day < cutoff or not _number(x.get(day)) or not _number(y.get(day)):
                    continue
                if rates:
                    gap = (x[day] * (100 if book.specs[key]["unit"] == "%" else 1)
                           - y[day] * (100 if book.specs[other]["unit"] == "%" else 1))
                else:
                    scale = max(abs(x[day]), abs(y[day]))
                    gap = 10000 * (x[day] / scale - y[day] / scale) if scale else 0
                if not math.isfinite(gap):
                    continue
                limit = RATE_ROUNDING_BP + 1e-9 if rates else COMPUTED_EPS_BP
                book.record(key, "duplicate", day, gap if abs(gap) > limit else None,
                            unit="bp", reason="duplicate_rounding")
                scored = True
            if not scored:
                book.skip(key, "duplicate")


def _vol(book, key, vols):
    pair, suffix = key[:6], key[6:]
    own = book.col(key)
    days = book.dates(key)
    valid = False
    for day in days:
        if not _number(own.get(day)):
            continue
        value = own[day]
        overrun = value - IV_MIN if value < IV_MIN else value - IV_MAX if value > IV_MAX else None
        book.record(key, "iv_band", day, overrun, unit="vol_pt", reason="iv_range")
        valid = True
    if not valid:
        book.skip(key, "iv_band")
    if "USD" in pair:
        return
    left, right = _dollars(vols, pair, suffix)
    a = book.col(left) if left else {}
    b = book.col(right) if right else {}
    scored = False
    for day in days:
        value, x, y = own.get(day), a.get(day), b.get(day)
        if not (_positive(value) and _positive(x) and _positive(y)):
            continue
        # Orient the two legs as USD per unit of each currency, then restore
        # their quoted directions when reporting the signed correlation excess.
        scale = max(x, y, value)
        x, y, value = x / scale, y / scale, value / scale
        if x * y == 0:
            continue  # Numerical underflow. The corresponding IV band is already flagged.
        rho = (x*x + y*y - value*value) / (2*x*y)
        if not math.isfinite(rho):
            continue
        if left.startswith("USD") != right.startswith("USD"):
            rho = -rho
        excess = rho - min(1, max(-1, rho))
        book.record(key, "iv_triangle", day, excess if abs(excess) > 1e-12 else None,
                    unit="rho", reason="iv_inconsistent")
        scored = True
    if not scored:
        book.skip(key, "iv_triangle")


def run(book):
    spots = {key for key, spec in book.specs.items() if spec.get("asset_class") == "FX"
             and spec.get("feed") in {"nyhour", "duka", "cross"} and re.fullmatch("[A-Z]{6}", key)}
    first = {key: _first(book, key) for key in spots}
    direct = {key for key in spots if book.specs[key]["feed"] != "cross"}
    for key in sorted(spots):
        if "USD" in key:
            _inverse(book, key, spots, first)
        else:
            _triangle(book, key, _dollars(direct, key), first, key not in direct)
    _duplicates(book)
    vols = {key for key, spec in book.specs.items() if spec.get("asset_class") == "Vol"
            and spec.get("unit") == "%" and re.fullmatch(r"[A-Z]{6}_IV_\d+[WMY]", key)}
    for key in sorted(vols):
        _vol(book, key, vols)
