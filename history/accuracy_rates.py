"""Check 6. Rates and curve identities on observed dates only.

All calculations use bp. A stored arithmetic identity may differ by 0.01 bp
for rounding. Allow 15 bp between a benchmark issue and an official tenor
for fixing time, liquidity and remaining maturity. Fitted zero yields are
not par bonds. For the shape test a 50 bp excursion beyond *both* neighbours
screens for an isolated bad tenor without rejecting a steep or inverted curve.
"""
from collections import defaultdict, deque
from math import isfinite
from statistics import median
import re

IDENTITY_BP = 0.01
BENCHMARK_BP = 15
KINK_BP = 50
# Match site/history-curves.js. The 5Y trade series predate the CRV identifiers.
COUNTRY = dict(USD="US", GBP="UK", EUR="EU", JPY="JP", CAD="CA", AUD="AU",
               MXN="MX", COP="CO", CLP="CL", PLN="PL", HUF="HU", KRW="KR",
               TWD="TW", THB="TH", SGD="SG", INR="IN", MYR="MY")
ZERO = {"DE", "CH", "UK", "EU"}
# history.sources._slope uses Treasury par, ECB AAA spot and JGB constant
# maturity. Never substitute a live cash benchmark for these same-date legs.
SPREADS = {
    "US2Y10Y": ("US10Y", "US2Y"), "US5Y30Y": ("US30Y", "US5Y"),
    "US2Y30Y": ("US30Y", "US2Y"), "DIFF_EUR": ("US2Y", "EU2Y"),
    "DIFF_JPY": ("US2Y", "JP2Y"),
}
WEIGHTS = {"2S10S": {2: -1, 10: 1}, "5S30S": {5: -1, 30: 1},
           "2S5S10S": {2: -1, 5: 2, 10: -1}}
REASONS = {"rate_identity": "leg_mismatch", "benchmark_curve": "benchmark_basis",
           "swap_spread": "swap_outlier", "curve_kink": "isolated_tenor"}


def _node(key, row):
    """Identify only priced annual tenors, keeping bond and swap families separate."""
    match = re.fullmatch(r"CRV_([A-Z]{2})_(GOV|REAL|BE|SWAP|SWAP6M|OIS|IRS)_(\d+)Y", key)
    if match:
        return match[1], match[2], int(match[3])
    match = re.fullmatch(r"([A-Z]{2})(\d+)Y", key)
    if match and row.get("sub_class") == "Government":
        return match[1], "BENCH", int(match[2])
    match = re.fullmatch(r"([A-Z]{3})(\d+)Y[A-Z0-9]+", key)
    if match and row.get("sub_class") == "Swap" and match[1] in COUNTRY:
        family = {"HUF5YIRS": "IRS", "EUR5YEURIBOR6M": "SWAP6M"}.get(key, "SWAP")
        return COUNTRY[match[1]], family, int(match[2])


def _test(book, key, code, day, error, limit):
    book.record(key, code, day, error if abs(error) > limit + 1e-9 else None, "bp", REASONS[code])


def _bp(book, key, unit):
    """Keep malformed prints out of all legs. Integrity reports them separately."""
    scale = 100 if unit == "%" else 1
    return {d: v * scale for d, v in book.col(key).items()
            if type(v) in (int, float) and isfinite(v * scale)}


def _identity(book, key, legs, bp, code="rate_identity", limit=IDENTITY_BP, *, inputs=False):
    """Check only exact date intersections. A missing leg cannot imply zero."""
    if not legs or any(not bp.get(leg) for leg, _ in legs):
        if inputs:
            book.skip(key, "rate_inputs", "missing_leg")
        book.skip(key, code, "missing_leg")
        return
    first = max(next(iter(bp[leg])) for leg, _ in legs)
    last = min(next(reversed(bp[leg])) for leg, _ in legs)
    covered = observed = False
    for day in book.dates(key):
        if day not in bp[key] or not first <= day <= last:
            continue
        covered = True
        aligned = all(day in bp[leg] for leg, _ in legs)
        if inputs:
            book.record(key, "rate_inputs", day, None if aligned else 1, "count", "missing_leg")
        if aligned:
            observed = True
            expected = sum(weight * bp[leg][day] for leg, weight in legs)
            _test(book, key, code, day, bp[key][day] - expected, limit)
    if inputs and not covered:
        book.skip(key, "rate_inputs", "outside_coverage")
    if not observed:
        book.skip(key, code, "no_overlap")


def _benchmark(book, key, pair, market, meta, bp):
    if not pair:
        book.skip(key, "benchmark_curve", "missing_curve")
        return
    # EU2Y etc are themselves ECB AAA zero rates. The Swedish legacy
    # identifiers also duplicate the precise upstream SWEA series.
    same = (market == "EU" and meta[key].get("source") == "ECB AAA spot curve" or
            market == "SE" and meta[key].get("symbol") and
            meta[key]["symbol"] == meta[pair].get("symbol"))
    if market in ZERO and not same:
        book.skip(key, "benchmark_curve", "fitted_zero_vs_bond")
        return
    _identity(book, key, [(pair, 1)], bp, "benchmark_curve", IDENTITY_BP if same else BENCHMARK_BP)


def _swap(book, key, pair, bp):
    """Estimate a band for each swap family, country and tenor independently.

    Use at most the last 252 corresponding observations, requiring 60 before
    a test. A 6 robust-sigma band resists bad prints. A 30 bp minimum avoids
    flagging small timing gaps in very quiet markets. Exclude the day tested.
    """
    if not pair or not bp.get(pair):
        book.skip(key, "swap_spread", "missing_government")
        return
    history = deque(maxlen=252)
    score = set(book.dates(key))
    observed = False
    for day, swap in bp[key].items():
        if day not in bp[pair]:
            continue
        spread = swap - bp[pair][day]
        if day in score and len(history) >= 60:
            center = median(history)
            mad = median(abs(x - center) for x in history)
            _test(book, key, "swap_spread", day, spread - center, max(30, 6 * 1.4826 * mad))
            observed = True
        history.append(spread)
    if not observed:
        book.skip(key, "swap_spread", "insufficient_history" if history else "no_overlap")


def _shape(book, nodes, bp, meta):
    """Find single and adjacent holes inside a dated, populated tenor range.

    A missing center has no observation date of its own. Use the union of
    scored dates across the curve, bounded below by each tenor's inception.
    Kinks require three consecutive quoted tenors, never interpolation.
    """
    keys = [k for _, k in sorted(nodes.items()) if bp[k]]
    if len(keys) < 3:
        return
    dates = sorted({d for k in keys for d in book.dates(k)})
    first = {k: max(next(iter(bp[k])), next(iter(book.dates(k)), "~")) for k in keys}
    last = {k: meta[k].get("discontinued") for k in keys}
    checked = set()
    for day in dates:
        quotes = [bp[k].get(day) for k in keys]
        have = [i for i, v in enumerate(quotes) if v is not None]
        if len(have) < 2:
            continue
        for i in range(have[0]+1, have[-1]):
            key = keys[i]
            if day < first[key] or last[key] and day > last[key]:
                continue
            left, value, right = quotes[i-1:i+2]
            book.record(key, "curve_gap", day, 1 if value is None else None, "count", "missing_tenor")
            checked.add((key, "curve_gap"))
            if left is None or right is None or value is None:
                continue
            # Signed distance outside the interval. A monotone curve is fine.
            low, high = sorted((left, right))
            excursion = value - high if value > high else min(0, value - low)
            _test(book, key, "curve_kink", day, excursion, KINK_BP)
            checked.add((key, "curve_kink"))
    for key in keys[1:-1]:
        for code in ("curve_gap", "curve_kink"):
            if (key, code) not in checked:
                book.skip(key, code, "no_overlap")


def run(book):
    """Inspect matching legs in the private registry, without any external reads."""
    meta = {k: {**book.specs.get(k, {}), **m} for k, m in book.meta.items()
            if m.get("asset_class", book.specs.get(k, {}).get("asset_class")) == "Rates"}
    bp, groups, nodes = {}, defaultdict(dict), {}
    for key, row in meta.items():
        if row.get("unit") not in ("bp", "%"):
            continue  # e.g. Treasury futures and duration ETFs are prices
        bp[key] = _bp(book, key, row["unit"])
        node = _node(key, row)
        if node:
            market, family, tenor = nodes[key] = node
            group = groups[market, family]
            # HUF5YIRS and CRV_HU_IRS_5Y denote one BIRS node, not neighbours.
            if tenor not in group or (bp[key] and (not bp[group[tenor]] or key.startswith("CRV_"))):
                group[tenor] = key

    for key in bp:
        if key in SPREADS:
            a, b = SPREADS[key]
            legs = [(f"CRV_{leg[:2]}_GOV_{leg[2:]}", w) for leg, w in ((a, 1), (b, -1))]
            _identity(book, key, legs, bp, inputs=True)
        elif key == "USD5YSPREAD":
            _identity(book, key, [("USD5YSOFR", 1), ("CRV_US_GOV_5Y", -1)], bp, inputs=True)
        elif key == "T10YIE":
            nominal = "CRV_US_GOV_10Y"
            if (all(meta.get(k, {}).get("source") == "FRED" and meta[k].get("symbol") == k
                    for k in ("DFII10", "T10YIE")) and
                    meta.get(nominal, {}).get("source") in {"US Treasury", "Fed H.15 via FRED"}):
                _identity(book, key, [(nominal, 1), ("DFII10", -1)], bp)
            else:
                book.skip(key, "rate_identity", "unmatched_definition")
        elif key.startswith("DRV_"):
            # The current UI builds these on demand. Only check an actual
            # stored target, never score a synthetic structure against itself.
            match = re.fullmatch(r"DRV_([A-Z]{2})_(\w+)_([0-9S]+)", key)
            if match and match[3] in WEIGHTS:
                members = groups[match[1], match[2]]
                legs = [(members.get(t), w) for t, w in WEIGHTS[match[3]].items()]
                _identity(book, key, legs, bp, inputs=True)
            else:
                book.skip(key, "rate_identity", "unknown_structure")
        elif key in nodes:
            market, family, tenor = nodes[key]
            government = groups[market, "GOV"].get(tenor)
            if family == "BENCH":
                _benchmark(book, key, government, market, meta, bp)
            elif family == "BE":
                real = groups[market, "REAL"].get(tenor)
                _identity(book, key, [(government, 1), (real, -1)], bp, inputs=True)
            elif family in {"SWAP", "SWAP6M", "OIS", "IRS"}:
                # UK OIS and nominal spot curves share the BoE convention.
                # A par swap requires a cash benchmark or a par curve.
                if not government or market in ZERO and family != "OIS":
                    government = groups[market, "BENCH"].get(tenor) if market != "EU" else None
                _swap(book, key, government, bp)
    for nodes_by_tenor in groups.values():
        _shape(book, nodes_by_tenor, bp, meta)
