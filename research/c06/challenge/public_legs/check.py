"""Independent second pass over the unresolved desk calculations in the G4 ledger.
No private market histories. Run after g4/publishers.py. Only the extra agency
queries need --fetch. All published receipts exclude observations and levels.
"""
import csv
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
import math
from pathlib import Path
import random
import sys

from dateutil.relativedelta import relativedelta
from lxml import etree
import requests

HERE = Path(__file__).resolve().parent
G4 = HERE.parents[1] / 'g4'
sys.path.insert(0, str(G4))
from check_feeds import (CEILING, get, independent, monthly, no_network, period,
                         read_mapped, rows, series, text_rows, trace)
import publishers as pub

SEED = 20261216
NAMES = dict(AUS='Australia', BRA='Brazil', CAN='Canada', CHN='China', DEU='Germany', FRA='France',
             GBR='United Kingdom', IDN='Indonesia', IND='India', ITA='Italy', JPN='Japan', KOR='South Korea',
             MEX='Mexico', NZL='New Zealand', ZAF='South Africa', CHE='Switzerland', ESP='Spain', USA='United States')
OECD = ('https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_NATIO_CURR,1.1/'
        'Q..AUS+BRA+CAN+CHN+EA20+EA21+DEU+FRA+GBR+IDN+IND+ITA+JPN+KOR+MEX+NZL+ZAF+CHE+ESP+USA...B1GQ.......'
        f'?startPeriod={int(CEILING[:4])-8}-Q1&format=csvfile')
MNA = ('https://data-api.ecb.europa.eu/service/data/MNA/Q.Y..W2.S1.S1.B.B1GQ._Z._Z._Z.EUR.V.N'
       f'?startPeriod={int(CEILING[:4])-4}-Q1&format=csvdata')
AREA = 'https://data-api.ecb.europa.eu/service/codelist/ECB/CL_AREA_EE/latest'
CBTA = ('https://stats.bis.org/api/v1/data/WS_CBTA/M.CH+CN+ZA+MY....?detail=full&format=csv'
        f'&startPeriod={int(CEILING[:4])-8}-01')
RATIOS = {'broad_money': 'broad_money_gdp', 'monetary_base': 'monetary_base_gdp',
          'private_credit': 'private_credit_stock_gdp', 'cb_assets': 'cb_assets_gdp'}
GROWTH = {'broad_money': 'broad_money_headline_yoy', 'monetary_base': 'monetary_base_yoy',
          'private_credit': 'private_credit_yoy_monthly', 'cb_assets': 'cb_balance_sheet_yoy',
          **{k: k+'_yoy' for k in ('credit_nfc', 'credit_households', 'm1', 'm2', 'm3')}}
receipts = []
quarter = defaultdict(dict)
bis = defaultdict(dict)


def output(name, records):
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, list(records[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(records)


def source(name, url):
    body, meta = pub.fetch(('GET', url, '{}', 'null'))
    if meta.get('http') != 200:
        raise RuntimeError((name, meta.get('http')))
    receipts.append(dict(agency=name, utc=meta['fetch_utc'], sha256=meta['sha256'], url=url))
    return body


def economies():
    requests.sessions.Session.send = pub.restricted_send
    for item in text_rows(source('OECD QNA', OECD)):
        if item['PRICE_BASE'] != 'V' or not item['OBS_VALUE']:
            continue
        c = NAMES[item['REF_AREA']]
        conf = rows[c+'/a46_input_nominal_gdp']['params']['a46']
        if item['ADJUSTMENT'] != ('Y' if conf['sa'] else 'N'):
            continue
        assert item['UNIT_MEASURE'] == 'XDC' and item['CURRENCY'] == conf['currency']
        assert item['TRANSACTION'] == 'B1GQ' and item['TRANSFORMATION'] == 'N' and item['SECTOR'] == 'S1'
        d = period(item['TIME_PERIOD'])
        assert d not in quarter[c] and item['FREQ'] == 'Q'
        quarter[c][d] = float(item['OBS_VALUE'])*10**int(item['UNIT_MULT'])
    root = etree.fromstring(source('ECB composition', AREA))
    code, = [f.get('id') for f in root.findall('.//{*}Code')
             if f.findtext('{*}Name', '').startswith('Euro area 21 (fixed composition) as of ')]
    assert 'geo=EA21' in rows['Euro area/a46_input_nominal_gdp']['url']
    for item in text_rows(source('ECB MNA', MNA)):
        if item['REF_AREA'] != code or not item['OBS_VALUE']:
            continue
        assert item['UNIT_MEASURE'] == 'EUR' and item['PRICES'] == 'V' and item['ADJUSTMENT'] == 'Y'
        assert item['STO'] == 'B1GQ' and item['FREQ'] == 'Q' and item['TRANSFORMATION'] == 'N'
        d = period(item['TIME_PERIOD'])
        assert d not in quarter['Euro area']
        quarter['Euro area'][d] = float(item['OBS_VALUE'])*10**int(item['UNIT_MULT'])
    for item in text_rows(source('BIS CBTA', CBTA)):
        if item['UNIT_MEASURE'] != 'XDC' or item['TRANSFORMATION'] != 'N' or not item['OBS_VALUE']:
            continue
        c = dict(CH='Switzerland', CN='China', MY='Malaysia', ZA='South Africa')[item['REF_AREA']]
        assert item['CURRENCY'] == rows[c+'/a46_input_cb_assets']['params']['a46']['currency']
        d = monthly(item['TIME_PERIOD'])
        assert d not in bis[c] and item['COMP_METHOD']=='B' and item['COLLECTION']=='E'
        bis[c][d] = float(item['OBS_VALUE'])*10**int(item['UNIT_MULT'])
    requests.sessions.Session.send = no_network
    output('sources.csv', receipts)


@lru_cache(maxsize=None)
def history(c, i):
    chart = get('countries','hist/'+c.lower().replace(' ','_')+'.json')
    return {d[:7]:(d,v) for d,v in sorted(chart.get(i,{}).get('p',[])) if d <= CEILING}


def shift(d, n):
    return (date.fromisoformat(d[:7]+'-01')+relativedelta(months=-n, day=31)).isoformat()


def trailing(c, d):
    # Calendar-quarter flows in local currency. Only use a one-quarter carry.
    end = date.fromisoformat(d)
    most = 3*((end.month+2)//3)
    quarter_end = (end.replace(month=most,day=1)+relativedelta(day=31)).isoformat()
    if quarter_end > d:
        quarter_end = shift(quarter_end,3)
    if quarter_end not in quarter[c]:
        quarter_end = shift(quarter_end,3)
    amounts = [quarter[c][shift(quarter_end,j)] for j in (0,3,6,9)]
    assert all(a>0 for a in amounts)
    return sum(amounts),quarter_end


@lru_cache(maxsize=None)
def mapped(key):
    conf = rows[key]
    if key not in trace:
        raise KeyError('missing public history')
    b, meta = read_mapped(conf)
    if meta.get('http') != 200:
        raise KeyError('mapped source unavailable')
    observations = independent(b,conf,conf['params'])
    if not observations:
        raise KeyError('no independent parser')
    return {d:v for d,v in observations.items() if d<=CEILING}


def stock(c, k, d):
    key = c+'/a46_input_'+k
    config = rows[key]['params']['a46']
    assert config['verified'] and config['price_basis']=='nominal'
    assert config['currency'] == rows[c+'/a46_input_nominal_gdp']['params']['a46']['currency']
    values = mapped(key)
    day = max(x for x in values if x[:7]==d[:7])
    return day, values[day]*config['scale']


def one_sided(levels, d):
    # Rebuild the one-sided seasonal factor from 64 consecutive monthly inputs.
    delta = [math.log(levels[shift(d,i)[:7]]/levels[shift(d,i+1)[:7]]) for i in range(63)]
    return 100*math.expm1(4*sum(delta[j]-sum(delta[j+12:j+61:12])/5+sum(delta[j+1:j+61])/60 for j in range(3)))


def eliminate(year, d):
    # log m/m minus the mean of the prior five same-month changes, in annual-growth space.
    def y(n):
        return math.log1p(year[shift(d,n)[:7]]/100)
    s = sum((5-i)*(y(j+12*i)-y(j+12*i+1))/5+y(j+12*i+1)/60 for i in range(5) for j in range(3))
    return 100*math.expm1(4*s)


def synthetic():
    rng = random.Random(SEED)
    for i in range(200):
        levels = {shift(CEILING,j)[:7]:math.exp(rng.gauss(0,.02)) for j in range(64)}
        years = {shift(CEILING,j)[:7]:100*(levels[shift(CEILING,j)[:7]]/
                  levels[shift(CEILING,j+12)[:7]]-1) for j in range(52)}
        ref = one_sided(levels, CEILING)
        assert abs(eliminate(years, CEILING)-ref) < 1e-10
        years[CEILING[:7]] += 1
        assert abs(eliminate(years, CEILING)-ref) > 1e-5


def recover(c, kind, d, k):
    when, ratio = history(c, RATIOS[kind])[shift(d,k)[:7]]
    denominator, _ = trailing(c,when)
    if not k:
        assert when == d
    return denominator*ratio/100


def mom_target(config, d, months):
    return not any(shift(d,months)[:7] < t <= d[:7] for t in config.get('breaks',[]))


def examine(row, perturb=False):
    c, i, d = row['country'], row['indicator'], row['observation']
    key = c+'/'+i
    r = series[key]
    assert d==r['observation_date']
    target = r['value'] + (1 if perturb else 0)
    out = dict(key=key, day=d, original=row['formula'], status='unresolved', method='', benchmark_date='',
               inputs='', panel_size='', controls='')
    def check(method, value, basis, inputs, end='', count='', tolerance=0.00005001):
        if math.isclose(value,target,abs_tol=tolerance,rel_tol=0):
            out.update(status=basis,method=method,inputs=inputs,benchmark_date=end,panel_size=count)
            return True
        return False
    def control(tag):
        out['controls'] = '|'.join(filter(None,[out['controls'], tag]))
    qsrc = 'ECB MNA EA21' if c=='Euro area' else 'OECD QNA'
    if i=='y2_less_policy':
        owner = 'Euro area' if c=='Germany' else c
        policy = mapped(owner+'/policy_rate')
        assert policy[d] == dict(
            get('countries','hist/'+owner.lower().replace(' ','_')+'.json')['policy_rate']['p'])[d]
        try:
            y = mapped(c+'/yield_2y')
            if not check('historical_yield_minus_policy',round(100*(y[d]-policy[d]),2),
                         'external_inputs', 'mapped two-year + BIS daily', d, 2):
                control('different_dated_spread')
        except KeyError:
            control('two_year_source_blocked')
        return out
    if i=='spread_10y_bund':
        # Harmonised OECD yields are a distinct series from the national daily issue.
        b, _ = read_mapped(rows[c+'/yield_10y'])
        values = {x['REF_AREA']:float(x['OBS_VALUE']) for x in text_rows(b) if x['TIME_PERIOD']==d[:7] and
                  x['MEASURE']=='IRLT' and x['UNIT_MEASURE']=='PA' and x['OBS_VALUE']}
        val = values[{'France':'FRA','Italy':'ITA','Spain':'ESP'}[c]]
        assert math.isclose(val,series[c+'/yield_10y']['value'],abs_tol=1e-8)
        if round((val-values['DEU'])*100,2)!=target:
            control('nonidentical_OECD_benchmark')
        control('daily_Bund_source_blocked')
        return out
    if i=='excess_money_growth':
        try:
            # The headline may be weekly or quarterly. Preserve the last observation
            # of the quarter-end calendar month, never a later print.
            when,val=history(c,'broad_money_headline_yoy')[d[:7]]
            assert when<=d
            q=quarter[c]
            candidate=val-100*(q[d]/q[shift(d,12)]-1)
            if not check('headline_less_quarterly_nominal_growth',candidate,'public_plus_feed',
                         'headline + '+qsrc,d,3):
                control('quarterly_comparator_differs')
        except KeyError:
            control('missing_nominal_GDP')
        return out
    if i in RATIOS.values():
        family = next(k for k,v in RATIOS.items() if v==i)
        try:
            total,end=trailing(c,d)
        except KeyError:
            control('missing_nominal_GDP')
            return out
        try:
            when,amount=stock(c,family,d)
            if when==d:
                if check('stock_over_four_quarters',100*amount/total,'external_inputs',
                         'mapped stock + '+qsrc,end,5):
                    return out
                control('vintage_or_scale_difference')
            else:
                control('stock_date_differs')
        except KeyError:
            control('stock_source_blocked')
        if family=='cb_assets' and c in bis:
            if d not in bis[c]:
                control('BIS_does_not_cover_date')
            elif not check('central_bank_stock_over_four_quarters',100*bis[c][d]/total,
                           'external_inputs','BIS CBTA + '+qsrc,end,5):
                control('BIS_comparator_differs')
            else:
                return out
        # An internal consistency identity can still be tested when the national
        # stock is unreachable. Match adjustment, frequency and price basis.
        src=c+'/a46_input_'+family
        opts=rows[src]['params']['a46']
        growth=GROWTH[family]
        pubkey=c+'/'+growth
        if opts.get('sa') and c+'/'+family+'_3m_ann' in series:
            mom=series[c+'/'+family+'_3m_ann']
            if (mom.get('meta',{}).get('notes','').split('.')[0]=='a46_input_'+family and
                    mom.get('observation_date')==d):
                try:
                    old=recover(c,family,d,3)
                    value=old*(1+mom['value']/100)**.25
                    if check('seasonally_adjusted_stock_bridge',100*value/total,'identity_only',
                             'prior-quarter ratio + published SA growth + '+qsrc,end,2):
                        return out
                except KeyError:
                    pass
        if pubkey not in rows:
            control('no_matching_growth')
            return out
        meta=rows[pubkey]
        config=meta['params']['a46']
        if meta['module']=='a46_bcb_vintage':
            control('release_rate_vs_revised_stock')
            return out
        if (config.get('price_basis')!='nominal' or opts['sa']!=meta['adjustment'].startswith('SA')
                or meta['frequency'].lower()!='monthly' or not mom_target(opts,d,12)):
            control('growth_basis_or_frequency')
            return out
        try:
            day,growthrate=history(c,growth)[d[:7]]
            if day!=d:
                control('growth_day_differs')
            else:
                prior=recover(c,family,d,12)
                if not check('annual_stock_bridge',prior*(100+growthrate)/total,'identity_only',
                             'last-year ratio + annual growth + '+qsrc,end,2):
                    control('growth_precision_or_vintage')
        except KeyError:
            control('prior_ratio_or_growth_missing')
        return out
    if i=='credit_impulse':
        flows='Publisher net transactions' in r['meta']['notes']
        try:
            total,end=trailing(c,d)
            if flows:
                values=[stock(c,'private_credit_flow',shift(d,j))[1] for j in range(24)]
                change = sum(values[:12])-sum(values[12:])
            else:
                values=[stock(c,'private_credit',shift(d,j))[1] for j in (0,12,24)]
                change = values[0]-2*values[1]+values[2]
            assert stock(c,'private_credit_flow' if flows else 'private_credit',d)[0]==d
            if check('change_in_annual_transactions' if flows else 'second_stock_difference',
                     100*change/total,'external_inputs','mapped credit + '+qsrc,end,len(values)+4):
                return out
            control('independent_flow_differs')
        except KeyError:
            control('mapped_flow_or_GDP_unavailable')
        if flows:
            return out
        try:
            x, y, z = (recover(c,'private_credit',d,j) for j in (0,12,24))
            if check('stock_ratio_second_difference',100*(x-2*y+z)/total,'identity_only',
                     'three stock ratios + '+qsrc,end,3):
                return out
            control('ratio_vintage_difference')
        except KeyError:
            pass
        try:
            a=history(c,'private_credit_yoy_monthly')
            ratio=history(c,'private_credit_stock_gdp')[d[:7]][1]
            config=rows[c+'/private_credit_yoy_monthly']['params']['a46']
            if config['price_basis']=='nominal':
                g,h=(1+a[shift(d,j)[:7]][1]/100 for j in (0,12))
                if not check('credit_growth_chain',ratio*(1-2/g+1/(g*h)),'identity_only',
                             'stock ratio + two annual growth rates','',3,1e-5):
                    control('annual_rate_precision_or_basis')
        except KeyError:
            control('annual_rates_unavailable')
        return out
    assert i.endswith('_3m_ann'),key
    k=i.removesuffix('_3m_ann')
    src=r['meta']['notes'].split('.')[0]
    assert src.startswith('a46_input_'),src
    opts=rows[c+'/'+src]['params']['a46']
    sa=opts['sa']
    months=3 if sa else 63
    if not mom_target(opts,d,months):
        control('window_includes_series_break')
        return out
    if k=='cb_assets' and c in bis and d in bis[c] and not sa:
        try:
            candidate=one_sided({day[:7]:val for day,val in bis[c].items()},d)
            if check('central_bank_seasonal_momentum',candidate,'external_inputs',
                     'BIS CBTA monthly inputs',d,64):
                return out
        except KeyError:
            control('incomplete_BIS_panel')
    if k in RATIOS and src=='a46_input_'+k and quarter[c]:
        try:
            levels={shift(d,j)[:7]:recover(c,k,d,j) for j in range(months+1)}
            candidate=100*((levels[d[:7]]/levels[shift(d,3)[:7]])**4-1) if sa else one_sided(levels,d)
            if check('recovered_stock_momentum',candidate,'identity_only',
                     RATIOS[k]+' + '+qsrc,trailing(c,d)[1],len(levels)):
                return out
            control('stock_history_basis_or_precision')
        except KeyError:
            control('incomplete_ratio_panel')
    yoy=GROWTH[k]
    ycfg=rows[c+'/'+yoy]
    if sa != ycfg['adjustment'].startswith('SA') or src!='a46_input_'+k:
        control('different_adjustment_or_stock')
        return out
    if ycfg['module']=='a46_bcb_vintage':
        control('release_rate_vs_revised_stock')
        return out
    obs=history(c,yoy)
    if d[:7] not in obs or obs[d[:7]][0]!=d or ycfg['frequency'].lower()!='monthly':
        control('annual_frequency_or_day')
        return out
    if ycfg['params']['a46'].get('price_basis')!=opts.get('price_basis'):
        control('different_annual_price_basis')
        return out
    try:
        ys={t:v for t,(_,v) in obs.items()}
        if sa:
            old=history(c,i)[shift(d,12)[:7]][1]
            factor=(100+ys[d[:7]])/(100+ys[shift(d,3)[:7]])
            candidate=(100+old)*factor**4-100
        else:
            if not all(shift(d,j)[:7] in ys for j in range(52)):
                raise KeyError('unavailable panel')
            candidate=eliminate(ys,d)
        if not check('annual_chain_SA' if sa else 'annual_chain_NSA',candidate,'identity_only',
                     yoy+(' + prior annualized growth' if sa else ''),'',3 if sa else 52,1e-5):
            control('annual_rate_precision_or_basis')
    except KeyError:
        control('incomplete_annual_panel')
    return out


if __name__=='__main__':
    synthetic()
    economies()
    with (G4/'ledger.csv').open() as f:
        pending = [r for r in csv.DictReader(f) if r['formula'] in (
            'internal_inputs','missing_leg','monthly_private_benchmark')]
    assert len(pending)==len({(r['country'],r['indicator']) for r in pending})
    results=[examine(r) for r in pending]
    for row, result in zip(pending,results,strict=True):
        if result['status']!='unresolved':
            assert examine(row,perturb=True)['status']=='unresolved',result['key']
    output('results.csv',results)
    print('Methods',Counter(r['method'] for r in results))
    print('Status',Counter(r['status'] for r in results))
