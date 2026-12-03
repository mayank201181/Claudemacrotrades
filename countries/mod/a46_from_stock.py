"""Use a national reader's published stock only when the publisher offers no 12-month growth series.

The verified public row declares params.a46.native_module, native_indicator and breaks.
Monthly comparisons use exact reference months. Weekly comparisons use the comparable week.
"""
from datetime import date, timedelta
from importlib import import_module
from math import isfinite
from a46_money_calc import breaks, crosses, monthly, options, period

def native(row):
    args=options(row)
    module=args['native_module']
    if not module.isidentifier() or module==__name__:
        raise ValueError('Invalid national parser module')
    copy={**row,'indicator':args.get('native_indicator') or row['indicator']}
    return import_module(module),copy

def discover(body,row):
    module,source=native(row)
    return module.discover(body,source)

def discover_second(body,row):
    module,source=native(row)
    return module.discover_second(body,source)

def parse(body,row):
    module,source=native(row)
    args=options(row)
    if args.get('growth_basis')!='no_publisher_yoy':
        raise ValueError('Stock growth requires evidence that no national 12-month rate is published')
    points=module.parse(body,source)
    cut=breaks(args)
    if 'week' in row['frequency'].lower():
        by_date={date.fromisoformat(str(d)):float(v) for d,v in points if isinstance(v,(float,int)) and isfinite(v) and v>0}
        result=[]
        for d,v in sorted(by_date.items()):
            old=d-timedelta(weeks=52)
            if old in by_date and not crosses(cut,period(old),period(d)):
                result.append((d.isoformat(),100*(v/by_date[old]-1)))
        return result
    prices=monthly(points)
    return [(d,100*(v/prices[m-12][1]-1)) for m,(d,v) in sorted(prices.items())
            if m-12 in prices and min(v,prices[m-12][1])>0 and not crosses(cut,m-12,m)]
