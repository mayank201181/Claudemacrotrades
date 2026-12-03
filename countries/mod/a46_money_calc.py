"""National money and credit comparisons. Hidden map rows never leave the fetcher as public levels."""
from calendar import monthrange
from datetime import date
from math import expm1, isfinite, log
from statistics import mean

PREFIX = 'a46_input_'
GROWTH = {
    'broad_money': 'broad_money_headline_yoy', 'monetary_base': 'monetary_base_yoy',
    'private_credit': 'private_credit_yoy_monthly', 'cb_assets': 'cb_balance_sheet_yoy',
    'm1': 'm1_yoy', 'm2': 'm2_yoy', 'm3': 'm3_yoy',
    'credit_households': 'credit_households_yoy', 'credit_nfc': 'credit_nfc_yoy',
}
RATIOS = {
    'monetary_base': ('monetary_base_gdp', 'monetary_base_gdp_chg12m'),
    'broad_money': ('broad_money_gdp', 'broad_money_gdp_chg12m'),
    'private_credit': ('private_credit_stock_gdp', 'private_credit_gdp_chg12m'),
    'cb_assets': ('cb_assets_gdp', None),
}
SPREADS = {
    'real_broad_money_yoy': ('broad_money_headline_yoy', 'cpi_yoy'),
    'real_m1_yoy': ('m1_yoy', 'cpi_yoy'),
    'narrow_less_broad': ('m1_yoy', 'broad_money_headline_yoy'),
    'base_less_broad': ('monetary_base_yoy', 'broad_money_headline_yoy'),
}
def definition(name, frequency, unit, note):
    return (name, 'money_banking', frequency, unit, note)

DEFINITIONS = [definition(name, 'monthly', 'pp', f'{left} minus {right}, same reference month.')
               for name, (left, right) in SPREADS.items()]
DEFINITIONS += [definition('excess_money_growth', 'quarterly', 'pp, broad money less nominal GDP growth',
                           'Quarter-end broad-money y/y less same-quarter nominal GDP y/y. Both must cover that quarter.'),
                definition('credit_impulse', 'monthly', '% of trailing four-quarter nominal GDP',
                           'Change from a year ago in the 12-month net flow of credit divided by trailing nominal GDP.')]
for stock, (ratio, change) in RATIOS.items():
    DEFINITIONS.append(definition(ratio, 'monthly', '% of trailing four-quarter nominal GDP',
                                  f'{stock} in national currency divided by four consecutive quarters of nominal GDP.'))
    if change:
        DEFINITIONS.append(definition(change, 'monthly', 'pp, change over 12 months',
                                      f'{ratio} minus its value for the same month one year ago.'))
for name in GROWTH:
    DEFINITIONS.append(definition(name + '_3m_ann', 'monthly', '% 3m annualised', 
                                  f'Annualised growth in {name} across three calendar months.'))

DERIVED_NAMES = {x[0] for x in DEFINITIONS}
RATIO_PAIRS = {ratio: change for ratio, change in RATIOS.values() if change}
def options(row):
    params = (row or {}).get('params') or {}
    return params.get('a46', {}) if isinstance(params, dict) else {}

def verified(row):
    return bool(row and row.get('status') == 'PASS' and
                str(row.get('row_origin', '')).upper().split()[:1] == ['A46'] and
                options(row).get('verified') is True)

def compatible_growth(first, second):
    # An index of notional stocks expresses break-adjusted nominal growth, never a currency level.
    basis = {'nominal': 'nominal', 'notional_index': 'nominal', 'real': 'real'}
    a, b = (basis.get(opt.get('price_basis')) for opt in (first, second))
    if a is None or a != b:
        return False
    return a == 'nominal' or bool(first.get('deflator') and first['deflator'] == second.get('deflator'))

def spread_eligible(indicator, a, b):
    if indicator in ('real_broad_money_yoy', 'real_m1_yoy'):
        # A publisher's already-real headline is visible in its own right.
        return a.get('price_basis') == 'nominal'
    return compatible_growth(a, b)


def month_id(when):
    return when.year * 12 + when.month - 1

def period(ym):
    return month_id(date.fromisoformat(str(ym)[:7]+'-01'))

def month_close(m):
    y, zero_month = divmod(m, 12)
    return date(y, zero_month + 1, monthrange(y, zero_month + 1)[1]).isoformat()

def monthly(points):
    """Last dated observation in each actual month. Never fill an absent stock or survey month."""
    out = {}
    for s, v in sorted(points):
        if isinstance(v, (int, float)) and isfinite(v):
            out[period(s)] = (s, v)
    return out

def breaks(options):
    return tuple(sorted(period(s) for s in options.get('breaks', [])))

def crosses(breaks, lo, hi):
    return any(lo < b <= hi for b in breaks)

def same_currency(stock, gdp):
    c = stock.get('currency')
    return bool(stock.get('price_basis') == gdp.get('price_basis') == 'nominal' and
                c and len(c) == 3 and c == gdp.get('currency') and
                all(isinstance(x, (float, int)) and isfinite(x) and x > 0
                    for x in (stock.get('scale'), gdp.get('scale'))))

def quarterly_gdp(points, opt):
    """Current-vintage national currency GDP; GDP dates can label either end of the quarter."""
    divisor = {'quarterly_flow': 1, 'saar': 4}.get(opt.get('basis'))
    scale = opt.get('scale')
    if opt.get('price_basis') != 'nominal' or not divisor or not isinstance(scale, (float,int)) or not isfinite(scale) or scale <= 0:
        return {}
    q = {}
    for d, value in points:
        if not isinstance(value, (float, int)) or not isfinite(value) or value <= 0:
            continue
        end = 3 * (period(d) // 3) + 2
        if end in q and q[end] != value * scale / divisor:
            raise ValueError('inconsistent national GDP observations within a quarter')
        q[end] = value * scale / divisor
    return q

def trailing_gdp(quarters, boundaries):
    return {end: sum(quarters[end - j] for j in (0, 3, 6, 9)) for end in quarters
            if all(end - j in quarters for j in (3, 6, 9)) and not crosses(boundaries, end - 9, end)}

def denominator(ttm, m, observation):
    # For the latest stock, GDP can still be one release behind. Do not carry an old GDP
    # denominator across two missing quarters. No later-quarter GDP is ever assigned.
    q = m - (m + 1) % 3
    if q == m and observation < month_close(q):
        q -= 3
    return ttm.get(q) or ttm.get(q - 3)

def current_pairs(stock, metadata, ttm, gdpopts, change):
    if not same_currency(metadata, gdpopts):
        return {}, {}
    ratios = {m: (d, 100 * value * metadata['scale'] / denom) for m, (d, value) in stock.items()
              if value > 0 and (denom := denominator(ttm, m, d))}
    if not change:
        return ratios, {}
    limits = breaks(metadata)
    gdpbreaks = breaks(gdpopts)
    changes = {m: (d, val - ratios[m - 12][1]) for m, (d, val) in ratios.items()
               if m - 12 in ratios and not crosses(limits, m - 12, m) and not crosses(gdpbreaks, m - 12, m)}
    # Every ratio displayed in a chart, including its last point, has the companion change.
    return {m: ratios[m] for m in changes}, changes

def momentum(levels, metadata):
    """One-sided log seasonal factors use only earlier years and comparable month-to-month observations."""
    sa = metadata.get('sa')
    if not isinstance(sa, bool) or (not sa and metadata.get('publisher_sa_available') is True):
        # The author has identified native SA data. An unverified native input cannot
        # silently trigger a second seasonal-adjustment methodology on its NSA counterpart.
        return {}
    cut = breaks(metadata)
    log_change = {m: log(v / levels[m-1][1]) for m, (_, v) in levels.items()
                  if m-1 in levels and min(v, levels[m-1][1]) > 0 and not crosses(cut, m-1, m)}
    if not sa:
        adjusted = {}
        for m, delta in log_change.items():
            prior = [v for k, v in log_change.items() if m - 60 <= k < m and not crosses(cut, k-1, m)]
            same = [log_change[k] for k in range(m-60,m,12) if k in log_change and not crosses(cut,k-1,m)]
            if len(prior) >= 48 and len(same) >= 4:
                adjusted[m] = delta - (mean(same) - mean(prior))
        log_change = adjusted
    return {m: (levels[m][0], 100 * expm1(4 * sum(log_change[m-i] for i in (0,1,2))))
            for m in log_change if m-1 in log_change and m-2 in log_change}

def official_momentum(monthly_rates, metadata):
    """Compound three official SA, break-adjusted monthly transaction growth rates."""
    cuts=breaks(metadata)
    if metadata.get('sa') is not True:
        return {}
    out={}
    for m,(d,_) in monthly_rates.items():
        months=(m-2,m-1,m)
        if not all(k in monthly_rates and monthly_rates[k][1]>-100 for k in months) or crosses(cuts,m-3,m):
            continue
        g=1.
        for k in months:g *= 1+monthly_rates[k][1]/100.
        out[m]=d,100*(g**4-1)
    return out

def net_credit_flow(stock, stockopt, flow, flowopt, gdpopts):
    if flow and same_currency(flowopt, gdpopts):
        br = breaks(flowopt)
        annual = {m: sum(flow[m-j][1] * flowopt['scale'] for j in range(12))
                  for m in flow if all(m-j in flow for j in range(12)) and not crosses(br,m-11,m)}
        return flow, annual, br, 'Publisher net transactions summed over 12 months.'
    if not same_currency(stockopt, gdpopts):
        return {}, {}, (), ''
    br = breaks(stockopt)
    annual = {m: (v-stock[m-12][1])*stockopt['scale'] for m, (_,v) in stock.items()
              if m-12 in stock and not crosses(br, m-12, m)}
    return stock, annual, br, 'Net flow proxied by the 12-month change in credit stock. Valuation and unreported reclassifications may affect it.'

def calculate(points, countries, metadata):
    """Receives only successful current-run histories. Return points, country-specific units and explanatory notes."""
    out, units, notes = {}, {}, {}
    for country in countries:
        def observed(ind):
            k = (country, ind)
            if ind != 'cpi_yoy' and not verified(metadata.get(k)):
                return []
            return points.get(k, [])
        def get(ind):
            return monthly(observed(ind))
        def opt(ind):
            return options(metadata.get((country,ind)))
        def put(ind, values, note=None, unit=None, required_month=None):
            if values:
                points_out=[(m,d,round(v,6)) for m,(d,v) in sorted(values.items()) if isfinite(v)]
                if not points_out:
                    return
                end=points_out[-1][0]
                if required_month is not None and end != required_month:
                    return
                step=3 if ind=='excess_money_growth' else 1
                ten_years=points_out[0][0] <= end-120+step
                if not ten_years:
                    return
                out[country,ind] = [(d,v) for _,d,v in points_out]
                if note: notes[country,ind] = note
                if unit: units[country,ind] = unit
        for ind, (first, second) in SPREADS.items():
            if not spread_eligible(ind, opt(first), opt(second)):
                continue
            a, b = get(first), get(second)
            put(ind, {m: (max(d,b[m][0]), v - b[m][1]) for m,(d,v) in a.items() if m in b},
                required_month=min(max(a,default=-1),max(b,default=-1)))
        gdpi = PREFIX+'nominal_gdp'
        gopt = opt(gdpi)
        q = quarterly_gdp(observed(gdpi), gopt)
        gb = breaks(gopt)
        ttm = trailing_gdp(q, gb)
        broad = get('broad_money_headline_yoy') if opt('broad_money_headline_yoy').get('price_basis') == 'nominal' else {}
        end_broad=max(broad,default=-1)
        end_quarter=end_broad-(end_broad+1)%3
        put('excess_money_growth', {m:(max(d, month_close(m)), v-100*(q[m]/q[m-12]-1)) for m,(d,v) in broad.items()
                                    if m in q and m-12 in q and not crosses(gb,m-12,m)},
            required_month=min(end_quarter,max(q,default=-1)))
        for family, (ratio, change) in RATIOS.items():
            key = PREFIX+family
            stock = get(key)
            r, c = current_pairs(stock, opt(key), ttm, gopt, change)
            put(ratio, r, required_month=max(stock, default=-1))
            if change: put(change, c, required_month=max(stock, default=-1))
        k, f = PREFIX+'private_credit', PREFIX+'private_credit_flow'
        sample, flow, cb, note = net_credit_flow(get(k),opt(k),get(f),opt(f),gopt)
        impulse = {m:(sample[m][0],100*(v-flow[m-12])/g) for m,v in flow.items()
                   if m-12 in flow and not crosses(cb,m-12,m) and not crosses(gb,m-12,m) and (g:=denominator(ttm,m,sample[m][0]))}
        put('credit_impulse',impulse,required_month=max(sample, default=-1),note=note+' Change between consecutive 12-month flows, divided by current trailing four-quarter nominal GDP.')
        for family, growth in GROWTH.items():
            if not observed(growth):
                continue
            official = PREFIX+family+'_mom_sa'
            if observed(official) and compatible_growth(opt(growth), opt(official)):
                rates = get(official)
                put(family+'_3m_ann',official_momentum(rates,opt(official)),required_month=max(rates,default=-1),
                    note=official+'. The publisher’s three consecutive seasonally adjusted m/m rates, compounded and annualised.')
                continue
            key = PREFIX+family+'_sa' 
            if not observed(key) or not compatible_growth(opt(growth), opt(key)):
                key = PREFIX+family
            spec = opt(key)
            if not compatible_growth(opt(growth), spec):
                continue
            series = get(key)
            method = 'Publisher seasonally adjusted data.' if spec.get('sa') else 'One-sided adjustment of log monthly changes: remove month-specific excess over the previous five years (minimum 48 months and four same-month observations).'
            put(family+'_3m_ann', momentum(series,spec), required_month=max(series,default=-1), note=key+'. '+method+' Last available dated stock in each reference month; three consecutive monthly changes, compounded and annualised.')
    return out, units, notes

def configured(country, indicator, metadata, held):
    """A genuine transient outage may retain a certified derived line. Deleting or withholding an input must remove it."""
    def active(ind):
        k = country, ind
        return k not in held and (k in metadata if ind == 'cpi_yoy' else verified(metadata.get(k)))
    def opt(ind):
        return options(metadata.get((country, ind)))
    gdpi = PREFIX + 'nominal_gdp'
    def usable_stock(ind):
        return active(gdpi) and active(ind) and same_currency(opt(ind), opt(gdpi))
    if indicator in SPREADS:
        first, second = SPREADS[indicator]
        return active(first) and active(second) and spread_eligible(indicator, opt(first), opt(second))
    if indicator == 'excess_money_growth':
        return (active('broad_money_headline_yoy') and active(gdpi) and
                opt('broad_money_headline_yoy').get('price_basis') == opt(gdpi).get('price_basis') == 'nominal')
    if indicator == 'credit_impulse':
        return any(usable_stock(PREFIX + k) for k in ('private_credit_flow', 'private_credit'))
    for stock, pair in RATIOS.items():
        if indicator in pair:
            return usable_stock(PREFIX + stock)
    for stock, yoy in GROWTH.items():
        if indicator == stock + '_3m_ann':
            if not active(yoy):
                return False
            for suffix in ('_mom_sa', '_sa', ''):
                source = PREFIX + stock + suffix
                spec = opt(source)
                if active(source) and compatible_growth(opt(yoy), spec) and (
                        spec.get('sa') is True or (spec.get('sa') is False and not spec.get('publisher_sa_available'))):
                    return True
            return False
    return False
