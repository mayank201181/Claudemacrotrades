"""Optional public-source availability checks. Never linked into scored panels."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlencode
import argparse
import pandas as pd
from research.c01 import yields_probe as c01
from hybrid import market_sources as ms


def candidates(cut):
    sources = {k: v for k, v in c01.SOURCES.items()
               if k.startswith(('stooq_', 'ecb_de_', 'boe_de_', 'rba_intl'))}
    for name in ('2ydey.b', '5ydey.b'):
        sources['stooq_' + name.split('.')[0]] = c01.stooq(name)
    for symbol in ('^UST2Y', '^TNX', '^FVX', '^UST5Y', '^DE10Y'):
        sources['yahoo_' + symbol[1:]] = (
            ms.YAHOO + quote(symbol, safe='') + '?' + urlencode(
                dict(interval='1d', period1=int(pd.Timestamp('1950-01-01', tz='UTC').timestamp()),
                     period2=int((cut + pd.Timedelta(days=1)).normalize().timestamp()))
            ))
    for code in ('DGS2', 'DGS5', 'DGS10'):
        sources[code] = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + code
    for key in ('mof_historical','mof_current','rba_historical','rba_current','boe_workbook',
                'cboe_US10Y','tnx_clock','treasury_1990-2023'):
        sources[key] = c01.SOURCES[key]
    sources['boe_uk_full'] = c01.SOURCES['boe_uk'].replace('2000','1950')
    sources['treasury_current'] = ms.TREASURY + f'par-yield-curve-rates-{cut.year}.csv'
    sources['h15'] = ('https://www.federalreserve.gov/datadownload/Output.aspx?' +
                      'filetype=csv&label=include&lastObs=&layout=seriescolumn&rel=H15' +
                      '&series=bf17364827e38702b42a58cf8eaa3f78&type=package')
    sources['h15_choose'] = 'https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H15'
    sources['h15_zip'] = 'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip'
    for y in range(1950, cut.year+1, 15):
        a = pd.Timestamp(y,1,1)
        b = min(cut.tz_localize(None), pd.Timestamp(y+14,12,31))
        sources[f'boe_{y}'] = ('https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?' +
                                  urlencode({'csv.x': 'yes', 'Datefrom': a.strftime('%d/%b/%Y'),
                                             'Dateto': b.strftime('%d/%b/%Y'), 'SeriesCodes':'IUDMNPY',
                                             'CSVF':'TN','UsingCodes':'Y'}))
    sources['jp_launch'] = 'https://www.mof.go.jp/jgbs/reference/interest_rate/pressrelease.htm'
    sources['jp_qa'] = 'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm'
    sources['uk_qa'] = 'https://www.bankofengland.co.uk/statistics/yield-curves'
    sources['au_schedule'] = 'https://www.rba.gov.au/statistics/tables/frequency-statistical-releases.html'
    sources['us_schedule'] = 'https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology'
    sources['au_changes'] = 'https://www.rba.gov.au/statistics/tables/changes-to-tables.html'
    for k in ('p220226', 'p220623', 'p230729'):
        sources[k] = f'https://www.mof.go.jp/jgbs/reference/interest_rate/{k}.htm'
    for freq in ('B','D'):
        for family, key in [('FM','.....'),('IRS','.......'),('YC','.....')]:
            name = f'{family}_{freq}'
            sources[name] = f'https://data-api.ecb.europa.eu/service/data/{family}/{freq}.DE{key}?format=csvdata&lastNObservations=1'
    sources['fm_all'] = 'https://data-api.ecb.europa.eu/service/data/FM/?format=csvdata&lastNObservations=1'
    sources['ecb_flows'] = 'https://data-api.ecb.europa.eu/service/dataflow'
    sources['uk_methods'] = 'https://www.bankofengland.co.uk/statistics/details/further-details-about-yields-data'
    sources['fed_qa'] = 'https://www.federalreserve.gov/releases/h15/faq.htm'
    sources['ust_faq'] = 'https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/interest-rates-frequently-asked-questions'
    sources['fm_keys'] = 'https://data-api.ecb.europa.eu/service/data/FM/......?format=csvdata&lastNObservations=1'
    sources['fm_daily'] = 'https://data-api.ecb.europa.eu/service/data/FM/D......?format=csvdata&lastNObservations=1'
    sources['fm_business'] = 'https://data-api.ecb.europa.eu/service/data/FM/B......?format=csvdata&lastNObservations=1'
    return sources


def main(root, cutoff, keys):
    queries = candidates(pd.Timestamp(cutoff))
    if keys:
        queries = {k: queries[k] for k in keys}
    def group(host):
        import time
        for k, url in queries.items():
            if host == 'stooq.com' and not (root / 'probe' / k).exists():
                # Initial probes received an HTML challenge. No retries.
                continue
            if url.split('/')[2] == host:
                print(*c01.check(root, k, url), flush=True)
                if host.endswith('.finance.yahoo.com'):
                    time.sleep(3)
    with ThreadPoolExecutor(5) as exe:
        list(exe.map(group, sorted({u.split('/')[2] for u in queries.values()})))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('cutoff')
    p.add_argument('keys', nargs='*')
    main(**vars(p.parse_args()))
