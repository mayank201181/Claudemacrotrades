"""Turn raw levels into comparisons and compute desk lines from lines already fetched.

Owner's rule (29 Nov 2026): no raw level without a comparison. A trending level (employment in persons, an
index, USD exports) has a meaningless percentile, so it is shown as % y/y (or % over 3 months for reserves).
Derived lines (29 Nov 2026 indicator review): real policy rate, 2y less policy, 2s10s, 10y spread to UST,
core CPI 3-month annualised. Standard library only.
"""
from datetime import date, timedelta
from mod import a46_money_calc as money

# SingStat M130501 is receipts only. Preserve monthly_fiscal in SGD millions
# and publish growth under a separate key with its own history.
SG_REVENUE_YOY = 'government_operating_revenue_yoy'

# Indicator -> transform, applied only when the row's own unit is a level (no %, percent, y/y in it).
LEVEL_TRANSFORMS = {
    SG_REVENUE_YOY: 'yoy',
    'employment': 'yoy', 'industrial_production': 'yoy', 'retail_sales': 'yoy', 'exports': 'yoy',
    'ppi': 'yoy', 'wages': 'yoy', 'cb_balance_sheet': 'yoy', 'fast_tracker': 'yoy', 'fx_reserves': 'pct3m',
}
# A30 lines (29 Nov 2026): every trending level becomes % y/y. Signed flows (current account, trade balance, portfolio
# and TIC flows, fiscal balance), rates, survey balances and real exchange rates stay as they are and are read
# against their own 10-year history; a percentile of REER/NEER is the valuation read itself.
for _i in ('air_passengers capital_goods_output car_sales construction_output container_throughput electricity_demand '
           'electricity_generation electricity_supply factory_orders household_electricity_demand inventories '
           'machinery_investment machinery_orders motor_trade_turnover motor_vehicle_registrations port_cargo '
           'private_construction_investment private_investment_index rail_freight services_output '
           'card_spending consumer_credit debit_card_spending household_consumption nominal_retail_sales '
           'private_consumption_index real_retail_sales electricity_consumption energy_commodities_electricity_generation '
           'fao_food_price_index gas_storage oil_stocks retail_diesel_price retail_electricity_tariff retail_fuel_price '
           'retail_gas_tariff retail_petrol_price retail_power_price retail_subsidised_petrol_price '
           'domestic_electricity_tariff_monthly gross_external_debt_usd short_term_external_debt_usd terms_of_trade '
           'travel_receipts_bop_usd building_permits house_prices_monthly house_prices_quarterly house_sales '
           'housing_starts mortgage_approvals mortgage_credit_stock compensation_per_employee hourly_earnings '
           'hourly_earnings_all median_monthly_wages monthly_earnings unit_labour_costs vacancies equity_index '
           'gdp_usd gdp_per_capita_usd population dram_exports_monthly exports_to_asean_monthly exports_to_china_monthly '
           'exports_to_eu_monthly exports_to_us_monthly imports_from_asean_monthly imports_from_eu_monthly '
           'imports_from_us_monthly semiconductor_exports semiconductor_exports_monthly capital_goods_output').split():
    LEVEL_TRANSFORMS.setdefault(_i, 'yoy')
# Daily vessel estimates are too noisy on a 7-day mean (see port_cargo_yoy): 28-observation mean vs a year earlier.
LEVEL_TRANSFORMS.update(port_throughput='yoy28', seaborne_freight_estimate='yoy28')
# Korea's 10- and 20-day cumulative exports: same cut-off date a year earlier (two prints a month).
LEVEL_TRANSFORMS.update(early_exports_10d='yoyd', early_exports_20d='yoyd')
# Audit 30 Nov 2026: investment in currency units and total hours worked are trending levels too.
LEVEL_TRANSFORMS.update(capex='yoy', hours_worked='yoy')
UNIT_TEXT = {'yoy': '% y/y', 'yoy28': '% y/y, 28-day mean', 'yoyd': '% y/y, same cut-off date', 'pct3m': '% change over 3 months'}


def is_level(unit):
    u = (unit or '').lower()
    return not any(t in u for t in ('%', 'percent', 'y/y', 'yoy', 'pp ', 'diffusion', 'balance'))


def planned(row):
    """The transform this row will get, or None."""
    t = LEVEL_TRANSFORMS.get(row['indicator'])
    if row['indicator'] == 'hours_worked' and 'weekly' in (row['unit'] or '').lower():
        return None  # mean weekly hours per person is a rate, not a trending total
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


def _positive(pts):
    """A % change only means something on a series that is always above zero. A flow that changes sign (change in
    inventories, net employment change) gave -13,380% y/y on the page (audit, 30 Nov 2026): such a series gets no
    transform, and slim.py then leaves the raw level out."""
    return all(v > 0 for _, v in pts)


def yoy(points, frequency, window=7, by_date=False):
    """% change on the same period a year earlier. Monthly/quarterly/annual match on calendar month;
    weekly matches 52 weeks back (±3 days); daily is smoothed to a 7-observation mean first."""
    f = frequency.lower()
    pts = [(_d(d), float(v)) for d, v in points if isinstance(v, (int, float))]
    if not pts or not _positive(pts):
        return []
    out = []
    if by_date:
        by = dict(pts)
        for d, v in pts:
            b = _near(by, d - timedelta(365), 5)
            if b:
                out.append((d.isoformat(), round(100 * (v / b - 1), 4)))
        return out
    if any(t in f for t in ('daily', 'business day', 'trading day')) and 'week' not in f.split(';')[0]:
        sm = []
        for i in range(window - 1, len(pts)):
            sm.append((pts[i][0], sum(v for _, v in pts[i - window + 1:i + 1]) / window))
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
    if not _positive(pts):
        return []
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
    if t == 'pct3m':
        new = pct3m(points, row['frequency'])
    else:
        new = yoy(points, row['frequency'], window=28 if t == 'yoy28' else 7, by_date=t == 'yoyd')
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


def _monthly(series):
    """True when a series prints about once a month (an OECD/Eurostat monthly average, not a daily close)."""
    if len(series) < 3:
        return False
    span = (series[-1][0] - series[0][0]).days
    return span / (len(series) - 1) > 20


def _mmean(series):
    acc = {}
    for d, v in series:
        acc.setdefault((d.year, d.month), []).append(v)
    return {k: sum(x) / len(x) for k, x in acc.items()}


def _spread(y, base, details=None, monthly=None):
    """y less base in bp: a daily line on the same date (base up to 7 days earlier); a monthly-average line against
    the base's mean over the same calendar month, so an average is never set against a single day."""
    if monthly is None:
        monthly = _monthly(y) and not _monthly(base)
    if monthly:
        if details is not None:
            details['frequency'] = 'monthly'
        mm = _mmean(base)
        return [(d.isoformat(), round(100 * (v - mm[(d.year, d.month)]), 2)) for d, v in y if (d.year, d.month) in mm]
    result = [(d.isoformat(), round(100 * (v - b), 2)) for d, v in y if (b := _asof(base, d, 7)) is not None]
    # Keep the established local observation date. A carried leg can be older
    # and must age independently on the page and in the publication receipt.
    if details is not None and result:
        last = _d(result[-1][0])
        benchmark = next(day for day, _ in reversed(base) if day <= last)
        if benchmark < last:
            details['benchmark_date'] = benchmark.isoformat()
    return result


def _ser(points):
    return [(_d(d), float(v)) for d, v in points if isinstance(v, (int, float))]


def _spacing(series):
    """Median days between the last 13 observations (about 1 daily, 30 monthly)."""
    t = [d for d, _ in series[-13:]]
    gaps = sorted((b - a).days for a, b in zip(t, t[1:]))
    return gaps[len(gaps) // 2] if gaps else 0


def _sa_mom(points):
    """Crude seasonal adjustment of an NSA m/m series: remove each calendar month's mean excess over the
    prior five years. Used only for the 3-month annualised core line where no SA series is published."""
    s = _ser(points)
    out = []
    for i, (d, v) in enumerate(s):
        # Use calendar months, so a missing release never extends the window
        # and month-end conventions (including leap February) don't shift it.
        prior = [(dd, vv) for dd, vv in s[:i] if 1 <= (d.year - dd.year) * 12 + d.month - dd.month <= 60]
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
    (SG_REVENUE_YOY, 'fiscal', 'monthly', '% y/y',
     'SingStat M130501, Total Government Operating Revenue. Monthly receipts compared with the same month one year earlier.'),
    ('real_policy_rate', 'policy', 'monthly', 'pp, policy rate less core CPI y/y',
     'Policy rate on the CPI date less core CPI y/y (headline where no core is fetched). Positive = restrictive in real terms. Computed by the desk from the two lines on this page.'),
    ('y2_less_policy', 'markets', 'daily', 'bp, 2y yield less policy rate',
     'The 2y yield less the policy rate on the observation date. Both signs can reflect term, credit and liquidity premia as well as rate expectations.'),
    ('overnight_less_policy', 'rates_curve', 'daily', 'bp, overnight rate less policy rate',
     'Overnight market rate on this page less the policy rate in force that day: above zero = liquidity tight or a hike '
     'being traded, below = surplus liquidity. Computed by the desk (16 Dec 2026).'),
    ('curve_2s10s', 'markets', 'daily', 'bp, 10y less 2y',
     'Government curve slope: the publisher\'s own matched-date 10y less 2y where it prints one; else computed by the desk from the 2y and 10y lines on this page (same date, or the 2y up to 7 days earlier; a monthly-average 10y against the same month\'s mean 2y, monthly).'),
    ('spread_10y_ust', 'markets', 'daily', 'bp, 10y less US 10y',
     '10y government yield less the US 10y on the same date (US value up to 7 days earlier); where this country\'s 10y is a monthly average, against the US monthly average. Computed by the desk.'),
    ('spread_10y_bund', 'markets', 'daily', 'bp, 10y less German 10y',
     '10y government yield less the German 10y; a monthly-average 10y is set against the German monthly average. Computed by the desk.'),
    ('core_cpi_3m_ann', 'inflation', 'monthly', '% 3m annualised, core CPI',
     'Last three core CPI m/m prints compounded and annualised. Where the official m/m is not seasonally adjusted, the desk removes each month\'s average seasonal excess over the prior five years first.'),
]


EURO = {'Germany', 'France', 'Italy', 'Spain'}
# Unit text for a derived line that differs from the DERIVED default, filled by derive() (e.g. headline CPI used).
UNITS = {}
NOTES = {}
DERIVED.extend(money.DEFINITIONS)


def derive(pts, countries, adjustments, money_pts=None, money_rows=None, spread_info=None):
    """pts: {(country, indicator): [(iso_date, value)]} after transforms. Returns {(country, indicator): points}."""
    out = {}
    if spread_info is None:
        spread_info = {}
    us10 = _ser(pts.get(('United States', 'yield_10y'), []))
    de10 = _ser(pts.get(('Germany', 'yield_10y'), []))
    for c in countries:
        if c == 'Singapore' and (receipts := pts.get((c, 'monthly_fiscal'))):
            source = (money_rows or {}).get((c, 'monthly_fiscal'), {})
            level = dict(indicator=SG_REVENUE_YOY, frequency='monthly', unit=source.get('unit', 'SGD millions'))
            growth, unit = apply(receipts, level)
            # apply() falls back to the raw series if no base exists. A gap in
            # the latest base must not make an older rate look freshly updated.
            if unit != level['unit'] and growth[-1][0] == receipts[-1][0]:
                out[(c, SG_REVENUE_YOY)] = growth
        # Euro members run on the ECB rate.
        pol = _ser(pts.get((c, 'policy_rate'), [])) or (_ser(pts.get(('Euro area', 'policy_rate'), [])) if c in EURO else [])
        core = _ser(pts.get((c, 'core_cpi_yoy'), []))
        if not core:
            core = _ser(pts.get((c, 'cpi_yoy'), []))
            UNITS[(c, 'real_policy_rate')] = 'pp, policy rate less headline CPI y/y (no core series)'
        else:
            UNITS.pop((c, 'real_policy_rate'), None)
        y2 = _ser(pts.get((c, 'yield_2y'), []))
        y10 = _ser(pts.get((c, 'yield_10y'), []))
        if pol and core:
            r = [(d.isoformat(), round(p - v, 4)) for d, v in core if (p := _asof(pol, d, 4000)) is not None]
            if r:
                out[(c, 'real_policy_rate')] = r
        if pol and y2:
            # A daily observation published weekly is verified only through its
            # observation date. A change-only rate remains in force between decisions.
            owner = c if pts.get((c, 'policy_rate')) else 'Euro area'
            frequency = (money_rows or {}).get((owner, 'policy_rate'), {}).get('frequency', '').lower()
            gap = 4000 if frequency in ('on change', 'on mpc decision') else 0
            r = [(d.isoformat(), round(100 * (v - p), 2)) for d, v in y2 if (p := _asof(pol, d, gap)) is not None]
            if r:
                out[(c, 'y2_less_policy')] = r
        on = _ser(pts.get((c, 'overnight_fix'), []))
        if pol and on:
            owner = c if pts.get((c, 'policy_rate')) else 'Euro area'
            frequency = (money_rows or {}).get((owner, 'policy_rate'), {}).get('frequency', '').lower()
            # A policy rate stays in force between decisions; 45 days covers a BIS publication lag (India, Dec 2026).
            gap = 4000 if frequency in ('on change', 'on mpc decision') else 45
            r = [(d.isoformat(), round(100 * (v - p), 2)) for d, v in on if (p := _asof(pol, d, gap)) is not None]
            if r:
                out[(c, 'overnight_less_policy')] = r
        # A57-018: a publisher's matched-date 2s10s (slope_2s10s, bp) wins; else a monthly 10y (AU: OECD average) is
        # set against the same month's mean 2y and keeps its monthly cadence; else matched dates within 7 days.
        slope = _ser(pts.get((c, 'slope_2s10s'), []))
        if slope:
            out[(c, 'curve_2s10s')] = [(d.isoformat(), round(v, 2)) for d, v in slope]
            agency = (money_rows or {}).get((c, 'slope_2s10s'), {}).get('agency')
            if agency == 'Reserve Bank of Australia':
                spread_info[(c, 'curve_2s10s')] = {'curve_basis': 'RBA daily interpolated bond yields'}
            if agency == 'Asian Development Bank / AsianBondsOnline' and c == 'South Korea':
                spread_info[(c, 'curve_2s10s')] = {'curve_basis': 'ADB daily close'}
        elif y2 and y10:
            r = _spread(y10, y2, spread_info.setdefault((c, 'curve_2s10s'), {}),
                        monthly=_spacing(y10) > 20 and _spacing(y2) < 10)
            if r:
                out[(c, 'curve_2s10s')] = r
        if c != 'United States' and us10 and y10:
            r = _spread(y10, us10, spread_info.setdefault((c, 'spread_10y_ust'), {}))
            if r:
                out[(c, 'spread_10y_ust')] = r
        if c in EURO and c != 'Germany' and de10 and y10:
            r = _spread(y10, de10, spread_info.setdefault((c, 'spread_10y_bund'), {}))
            if r:
                out[(c, 'spread_10y_bund')] = r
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
    # Money calculations can use internal stock series. Only the fetcher's successful,
    # unwithheld national histories enter here; retained snapshots supply no denominator.
    if money_rows:
        calculated, units, notes = money.calculate(money_pts or {}, countries, money_rows)
        out.update(calculated)
        UNITS.update(units)
        NOTES.clear()
        NOTES.update(notes)
    return out
