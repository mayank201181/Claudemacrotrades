"""Turn raw levels into comparisons and compute desk lines from lines already fetched.

Owner's rule (29 Nov 2026): no raw level without a comparison. A trending level (employment in persons, an
index, USD exports) has a meaningless percentile, so it is shown as % y/y (or % over 3 months for reserves).
Derived lines (29 Nov 2026 indicator review): real policy rate, 2y less policy, 2s10s, 10y spread to UST,
core CPI 3-month annualised. Standard library only.
"""
from datetime import date, timedelta

# Indicator -> transform, applied only when the row's own unit is a level (no %, percent, y/y in it).
LEVEL_TRANSFORMS = {
    'employment': 'yoy', 'industrial_production': 'yoy', 'retail_sales': 'yoy', 'exports': 'yoy',
    'ppi': 'yoy', 'wages': 'yoy', 'cb_balance_sheet': 'yoy', 'fast_tracker': 'yoy', 'fx_reserves': 'pct3m',
}
UNIT_TEXT = {'yoy': '% y/y', 'pct3m': '% change over 3 months'}


def is_level(unit):
    u = (unit or '').lower()
    return not any(t in u for t in ('%', 'percent', 'y/y', 'yoy', 'pp ', 'diffusion', 'balance'))


def planned(row):
    """The transform this row will get, or None."""
    t = LEVEL_TRANSFORMS.get(row['indicator'])
    return t if t and is_level(row['unit']) else None


def _d(s):
    return date.fromisoformat(s)


def _near(points_by_date, target, tol):
    """Value at the date closest to target within tol days, else None."""
    best = None
    for k in range(tol + 1):
        for d in (target - timedelta(k), target + timedelta(k)):
            if d in points_by_date:
                return points_by_date[d]
    return best


def yoy(points, frequency):
    """% change on the same period a year earlier. Monthly/quarterly/annual match on calendar month;
    weekly matches 52 weeks back (±3 days); daily is smoothed to a 7-observation mean first."""
    f = frequency.lower()
    pts = [(_d(d), float(v)) for d, v in points if isinstance(v, (int, float))]
    if not pts:
        return []
    out = []
    if any(t in f for t in ('daily', 'business day', 'trading day')) and 'week' not in f.split(';')[0]:
        sm = []
        for i in range(6, len(pts)):
            sm.append((pts[i][0], sum(v for _, v in pts[i - 6:i + 1]) / 7))
        by = dict(sm)
        for d, v in sm:
            b = _near(by, d - timedelta(364), 3)
            if b:
                out.append((d.isoformat(), round(100 * (v / b - 1), 4)))
        return out
    if 'week' in f:
        by = dict(pts)
        for d, v in pts:
            b = _near(by, d - timedelta(364), 3)
            if b:
                out.append((d.isoformat(), round(100 * (v / b - 1), 4)))
        return out
    by = {(d.year, d.month): v for d, v in pts}
    for d, v in pts:
        b = by.get((d.year - 1, d.month))
        if b:
            out.append((d.isoformat(), round(100 * (v / b - 1), 4)))
    return out


def pct3m(points, frequency):
    pts = [(_d(d), float(v)) for d, v in points if isinstance(v, (int, float))]
    by = {(d.year, d.month): v for d, v in pts}
    out = []
    for d, v in pts:
        y, m = divmod(d.year * 12 + d.month - 1 - 3, 12)
        b = by.get((y, m + 1))
        if b:
            out.append((d.isoformat(), round(100 * (v / b - 1), 4)))
    return out


def apply(points, row):
    """(points, unit) after the row's transform; the raw series and unit when the transform has no base."""
    t = planned(row)
    if not t:
        return points, row['unit']
    new = (yoy if t == 'yoy' else pct3m)(points, row['frequency'])
    if not new:
        return points, row['unit']
    return new, f"{UNIT_TEXT[t]} (from {row['unit']})"


# ---------- derived lines ----------
def _asof(series, d, max_gap):
    """Last value at or before d, no older than max_gap days."""
    lo, hi, best = 0, len(series) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        if series[mid][0] <= d:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None or (d - series[best][0]).days > max_gap:
        return None
    return series[best][1]


def _ser(points):
    return [(_d(d), float(v)) for d, v in points if isinstance(v, (int, float))]


def _sa_mom(points):
    """Crude seasonal adjustment of an NSA m/m series: remove each calendar month's mean excess over the
    prior five years. Used only for the 3-month annualised core line where no SA series is published."""
    s = _ser(points)
    out = []
    for i, (d, v) in enumerate(s):
        prior = [(dd, vv) for dd, vv in s[:i] if dd.year >= d.year - 5]
        if len(prior) < 48:
            continue
        overall = sum(vv for _, vv in prior) / len(prior)
        same = [vv for dd, vv in prior if dd.month == d.month]
        if len(same) < 4:
            continue
        out.append((d, v - (sum(same) / len(same) - overall)))
    return out


DERIVED = [
    # indicator, block, frequency, unit, note
    ('real_policy_rate', 'policy', 'monthly', 'pp, policy rate less core CPI y/y',
     'Policy rate on the CPI date less core CPI y/y (headline where no core is fetched). Positive = restrictive in real terms. Computed by the desk from the two lines on this page.'),
    ('y2_less_policy', 'markets', 'daily', 'bp, 2y yield less policy rate',
     'What the 2y prices beyond today\'s policy rate: negative = cuts priced, positive = hikes or term premium. Computed by the desk.'),
    ('curve_2s10s', 'markets', 'daily', 'bp, 10y less 2y',
     'Government curve slope. Computed by the desk from the 2y and 10y lines on this page (same date, or the 2y up to 7 days earlier).'),
    ('spread_10y_ust', 'markets', 'daily', 'bp, 10y less US 10y',
     '10y government yield less the US 10y on the same date (US value up to 7 days earlier). Computed by the desk.'),
    ('core_cpi_3m_ann', 'inflation', 'monthly', '% 3m annualised, core CPI',
     'Last three core CPI m/m prints compounded and annualised. Where the official m/m is not seasonally adjusted, the desk removes each month\'s average seasonal excess over the prior five years first.'),
]


def derive(pts, countries, adjustments):
    """pts: {(country, indicator): [(iso_date, value)]} after transforms. Returns {(country, indicator): points}."""
    out = {}
    us10 = _ser(pts.get(('United States', 'yield_10y'), []))
    for c in countries:
        pol = _ser(pts.get((c, 'policy_rate'), []))
        core = _ser(pts.get((c, 'core_cpi_yoy'), [])) or _ser(pts.get((c, 'cpi_yoy'), []))
        y2 = _ser(pts.get((c, 'yield_2y'), []))
        y10 = _ser(pts.get((c, 'yield_10y'), []))
        if pol and core:
            r = [(d.isoformat(), round(p - v, 4)) for d, v in core if (p := _asof(pol, d, 4000)) is not None]
            if r:
                out[(c, 'real_policy_rate')] = r
        if pol and y2:
            r = [(d.isoformat(), round(100 * (v - p), 2)) for d, v in y2 if (p := _asof(pol, d, 4000)) is not None]
            if r:
                out[(c, 'y2_less_policy')] = r
        if y2 and y10:
            r = [(d.isoformat(), round(100 * (v - b), 2)) for d, v in y10 if (b := _asof(y2, d, 7)) is not None]
            if r:
                out[(c, 'curve_2s10s')] = r
        if c != 'United States' and us10 and y10:
            r = [(d.isoformat(), round(100 * (v - b), 2)) for d, v in y10 if (b := _asof(us10, d, 7)) is not None]
            if r:
                out[(c, 'spread_10y_ust')] = r
        mom = pts.get((c, 'core_cpi_mom'), [])
        if mom:
            adj = (adjustments.get((c, 'core_cpi_mom')) or '').upper()
            s = _ser(mom) if adj.startswith('SA') or adj.startswith('SCA') else _sa_mom(mom)
            r = []
            for i in range(2, len(s)):
                (d0, _), (d2, _) = s[i - 2], s[i]
                if (d2 - d0).days > 75:
                    continue
                g = 1.0
                for _, v in s[i - 2:i + 1]:
                    g *= 1 + v / 100
                r.append((d2.isoformat(), round(100 * (g ** 4 - 1), 4)))
            if r:
                out[(c, 'core_cpi_3m_ann')] = r
    return out
