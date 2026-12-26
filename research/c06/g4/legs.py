"""Extra public input checks for desk spreads and locally adjusted money growth.
This independently compounds dated stocks. Some stock inputs require a production
file reader, explicitly marked in the calculation log.
"""
from datetime import date
import math
from statistics import mean

from dateutil.relativedelta import relativedelta
import requests

from check_feeds import (CEILING, get, independent, mod_parse, no_network, read_mapped,
                        rows as source_map, series, trace, write)
from daily import h15


def stock(code):
    src = source_map[code]
    body, meta = read_mapped(src)
    if meta.get('http') != 200:
        raise LookupError('source blocked')
    values = independent(body, src, src['params'])
    reader = 'independent'
    if values is None:
        values = dict(mod_parse(body,src))
        reader = 'reader_replay'
    out = {d[:7]:v for d,v in sorted(values.items()) if d <= CEILING}
    return out, src['params']['a46'], reader


def momentum(code, day):
    data, options, reader = stock(code)
    def period(n):
        return (date.fromisoformat(day)-relativedelta(months=n)).isoformat()[:7]
    latest_break = max((d for d in options.get('breaks',[]) if d<=period(0)), default='')
    def monthly(n):
        if period(n) <= latest_break:
            raise LookupError('break')
        return data[period(n)]/data[period(n+1)]
    if code.endswith('_mom_sa'):
        assert options['sa'] and period(3)>=latest_break
        gross = math.prod(1+data[period(i)]/100 for i in range(3))
    elif options['sa']:
        gross = math.prod(monthly(i) for i in range(3))
    else:
        gross = 1
        for i in range(3):
            past = {}
            for k in range(i+1,i+61):
                try:
                    past[k] = math.log(monthly(k))
                except LookupError:
                    pass
            same = [v for k,v in past.items() if (k-i)%12 == 0]
            if len(past)<48 or len(same)<4:
                raise LookupError('limited seasonal sample')
            gross *= monthly(i)*math.exp(mean(past.values())-mean(same))
    return 100*(gross**4-1), reader


def build():
    doc = get('countries','countries.json')
    issued = {r['c']+'/'+r['i']:r for r in doc['rows']}
    requests.sessions.Session.send = no_network
    fed,_ = h15()
    out = []
    for code,r in sorted(issued.items()):
        if r['ag']!='Desk calculation' or not r['d']:
            continue
        day,cl,reader = r['d'],series[code],'independent'
        c,i = code.split('/')
        if i.endswith('_3m_ann') and (r['note'] or '').startswith('a46_input_'):
            src = c+'/'+r['note'].split('.')[0]
            if src not in trace:
                continue
            val,reader = momentum(src,day)
            how = 'seasonal_3m_annualized'
        elif i=='spread_10y_ust':
            local = series[c+'/yield_10y']
            if local['observation_date'] != day:
                continue
            if local['frequency'].lower().startswith('monthly'):
                values = [v for d,v in fed['yield_10y'].items() if d[:7]==day[:7]]
                assert len(values)>=15
                base = mean(values)
                how = 'monthly_mean'
            elif day in fed['yield_10y']:
                base = fed['yield_10y'][day]
                how = 'same_day'
            else:
                continue
            val = round((local['value']-base)*100,2)
            src = 'Fed H.15'
        elif i=='y2_less_policy' and c=='United States' and day in fed['yield_2y']:
            points = get('countries','hist/united_states.json')['policy_rate']['p']
            assert points[-1][0] == day
            val = round((fed['yield_2y'][day]-points[-1][1])*100,2)
            src = 'Fed H.15'
            how = 'same_day'
        else:
            continue
        match = math.isclose(cl['value'],val,rel_tol=0,abs_tol=.000051)
        out.append(dict(key=code, observation=day, source=src, method=reader, calculation=how,
                        result='derived_match' if match else 'derived_difference'))
    return out


if __name__ == '__main__':
    records = build()
    print('extra derived calculations',len(records))
    print([r for r in records if r['result']!='derived_match'])
    write('legs.csv',records)
