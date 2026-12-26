"""Run daily.py --fetch after publishers.py. Independent Treasury/H.15 and policy overlap tests."""
import csv
import io
import math
import requests
import sys
import zipfile
from datetime import datetime
from lxml import etree
from urllib.parse import urlsplit

import publishers as pub
from check_feeds import CEILING, get, series, write
from publishers import OUT

year = int(CEILING[:4])
treasury = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/'
boe = 'https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom='
H15 = 'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip'
URLS = {
    'U.S. Treasury par': treasury + f'par-yield-curve-rates-{year}.csv',
    'U.S. Treasury real': treasury + f'par-real-yield-curve-rates-{year}.csv',
    'Bank of England SONIA': boe + f'01%2FJan%2F{year}&Dateto=now&SeriesCodes=IUDSOIA&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N',
    'Bank of England Bank Rate': boe + f'01/Jan/{year-2}&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y',
    'RBA F1': 'https://www.rba.gov.au/statistics/tables/csv/f1-data.csv',
    'ECB DFR': f'https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?startPeriod={year-2}-01-01&format=csvdata',
}
CODES = {'RIFLGFCY02_N.B': 'yield_2y', 'RIFLGFCY05_N.B': 'yield_5y', 'RIFLGFCY10_N.B': 'yield_10y',
         'RIFLGFCY30_N.B': 'yield_30y', 'RIFLGFCY10_XII_N.B': 'real_yield_10y'}


def capture(url):
    body, meta = pub.fetch(('GET', url, '{}', 'null'))
    if meta.get('http') != 200:
        raise ValueError((urlsplit(url).hostname, meta.get('http')))
    return body, meta


def h15():
    body, meta = capture(H15)
    data = {}
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        with z.open('H15_data.xml') as stream:
            for _, x in etree.iterparse(stream, tag='{*}Series'):
                code = x.get('SERIES_NAME')
                if code in CODES:
                    obs = {}
                    for item in x:
                        if item.get('OBS_STATUS') == 'A' and item.get('TIME_PERIOD') and item.get('TIME_PERIOD') <= CEILING:
                            try:
                                obs[item.get('TIME_PERIOD')] = float(item.get('OBS_VALUE'))
                            except (TypeError, ValueError):
                                continue
                    data[CODES[code]] = obs
                x.clear()
    assert set(data) == set(CODES.values())
    data['slope_2s10s'] = slope(data)
    return data, meta


def slope(data):
    a, b = data['yield_10y'], data['yield_2y']
    return {d: round(100*(a[d]-b[d]), 6) for d in a.keys() & b.keys()}


def direct():
    pub.requests.sessions.Session.send = pub.restricted_send
    output = []

    def verify(key, source, meta, data, ref=None):
        before = series[key]
        d = before['observation_date']
        upto = {day: value for day, value in data.items() if day <= CEILING and math.isfinite(value)}
        same = lambda a, b: math.isclose(a, b, abs_tol=1e-6, rel_tol=0)
        common = sorted(set(upto) & set(ref or {}))
        diff = [day for day in common if not same(upto[day], ref[day])]
        recent = set(sorted(upto)[-90:]) & set(common)
        output.append(dict(key=key, publisher=source, fetched=meta['fetch_utc'], digest=meta['sha256'][:16],
                           published_date=d, published_match=d in upto and same(before['value'], upto[d]),
                           latest=max(upto), newer=max(upto) > d, overlap=len(common), disagreements=len(diff),
                           last_difference=diff[-1] if diff else '', recent_overlap=len(recent),
                           recent_disagreements=len(recent & set(diff))))
    fed, meta = h15()
    for i, points in fed.items():
        verify('United States/' + i, 'Fed H.15', meta, points)
    nom = {}
    for source, url in URLS.items():
        body, meta = capture(url)
        text = io.StringIO(body.decode('utf-8-sig'))
        lines = list(csv.DictReader(text))
        if source.startswith('U.S.'):
            real = source.endswith('real')
            for y in ([10] if real else [2, 5, 10, 30]):
                col = str(y) + (' YR' if real else ' Yr')
                raw = {datetime.strptime(row['Date'], '%m/%d/%Y').date().isoformat(): float(row[col])
                       for row in lines if row[col] not in ('', 'N/A')}
                indicator = ('real_' if real else '') + 'yield_' + str(y) + 'y'
                verify('United States/' + indicator, source, meta, raw, fed[indicator])
                nom[indicator] = raw
            if not real:
                vals = slope(nom)
                for key in ('curve_2s10s', 'slope_2s10s'):
                    verify('United States/' + key, source, meta, vals, fed['slope_2s10s'])
            else:
                a, b = nom['yield_10y'], nom['real_yield_10y']
                vals = {d: round(a[d] - b[d], 6) for d in a.keys() & b.keys()}
                verify('United States/breakeven_10y', source + ' + par', meta, vals)
            continue
        if source.startswith('Bank'):
            code = 'IUDSOIA' if source.endswith('SONIA') else 'IUDBEDR'
            vals = {datetime.strptime(item['DATE'], '%d %b %Y').date().isoformat(): float(item[code])
                    for item in lines if item.get(code)}
            country = 'United Kingdom'
            if code == 'IUDSOIA':
                verify(country + '/overnight_fix', source, meta, vals)
                continue
        if source == 'RBA F1':
            records = csv.reader(io.StringIO(body.decode('utf-8-sig')))
            header = next(row for row in records if row and row[0] == 'Series ID')
            j = header.index('FIRMMCRTD')
            vals = {datetime.strptime(row[0], '%d-%b-%Y').date().isoformat(): float(row[j])
                    for row in records if len(row) > j and row[j]}
            country = 'Australia'
        if source == 'ECB DFR':
            vals = {row['TIME_PERIOD']: float(row['OBS_VALUE']) for row in lines
                    if row.get('OBS_VALUE') and row['KEY'].endswith('.DFR.LEV')}
            country = 'Euro area'
        history = get('countries', 'hist/' + country.lower().replace(' ', '_') + '.json')
        verify(country + '/policy_rate', source, meta, vals, dict(history['policy_rate']['p']))
    return output


if __name__ == '__main__':
    checked = direct()
    write('daily.csv', checked)
    print('checks', len(checked), 'matched as published', sum(r['published_match'] for r in checked),
          'newer', sum(r['newer'] for r in checked))
