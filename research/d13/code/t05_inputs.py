"""D13 · 5. Public source clocks, checksums and non-trading days.

The public market feeds are observations. Only explicit closures are removed.
Any unresolved null stays in the array, including in rolling state windows.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys
import urllib.request

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from common import CUT, DATES, ROOT, CACHE, yahoo
from t04_sources import fed, treasury

SCRATCH = ROOT / '.cache' / 't05'
SCRATCH.mkdir(exist_ok=True, parents=True)
DATA = ROOT / 'data'
DETAIL = ROOT / 'detail'
EARLY = '1993-01-01'
EXR = ('https://data-api.ecb.europa.eu/service/data/EXR/'
       'D.USD+GBP+JPY+AUD+NZD+NOK+SEK+CHF+CAD+CNY+INR+IDR+SGD+KRW+MYR+PHP+THB+HKD.'
       'EUR.SP00.A?format=csvdata&detail=dataonly&endPeriod=2026-12-25')
GH = 'https://raw.githubusercontent.com/'
CURVES = GH + 'TerryJDeveau/ratesplot/e718f8a8837fcf388e493ce9636a02c5c37b7fbd/ratesplot/data/'
FUT = GH + 'robcarver17/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/'
DROP = GH + 'lakshmiDRIP/DROP/b3bfcac6af671fafeed6aae28bfd81a332f22ed9/Daemons/Feeds/TreasuryYieldMarks/'
MOF = 'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/'
TWSE_MONTHS = ['199901', '201201', '202610', '202612']
URL = {
    **{f'twse_{m}.json': f'https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={m}01&response=json'
       for m in TWSE_MONTHS},
    'nifty_full.csv': (GH + 'nishanthreddyr24-netizen/nifty50-volatility-var/'
                       '8153d4ad65878f669891597afb76aedcd596b7d0/data/processed/nifty50_nse_1990_2026.csv'),
    'tax2.txt': 'https://www.nber.org/papers/w6616',
    'fx.csv': EXR,
    'JGB.csv': MOF + 'jgbcme.csv',
    'JGBhist.csv': MOF + 'historical/jgbcme_all.csv',
    'RBA.xls': 'https://www.rba.gov.au/statistics/tables/xls-hist/f02dhist.xls',
    'RBA.csv': 'https://www.rba.gov.au/statistics/tables/csv/f2-data.csv',
    'GILT.csv': ('https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?'
                 'csv.x=yes&Datefrom=01%2FJan%2F1993&Dateto=25%2FDec%2F2026&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y'),
    'DE_full.csv': GH + 'datasets/germany-government-bond-yields/aa5d06728097b9677c6e0dc576ce622430401705/data/daily.csv',
    'rate_BD.CDN.10YR.DQ.YLD.csv': CURVES + 'boc/BD.CDN.10YR.DQ.YLD.csv',
    'rate_SEGVB10YC.csv': CURVES + 'riksbank/SEGVB10YC.csv',
    'CN.csv': CURVES + 'mofcn/YIELD.10Y.csv',
    'CAN.csv': DROP + 'CANBenchmarks.csv',
}
# Each pair is (Yahoo symbol, exchange calendar). Calendar used to validate
# a holiday only, never to discard a valid historical close, e.g. a special session.
EQUITIES = {
    'S&P 500': ('^GSPC', 'XNYS'), 'Nasdaq Comp': ('^IXIC', 'XNYS'), 'Dow': ('^DJI', 'XNYS'),
    'Russell 2000': ('^RUT', 'XNYS'), 'TSX': ('^GSPTSE', 'XTSE'), 'Bovespa': ('^BVSP', 'BVMF'),
    'FTSE 100': ('^FTSE', 'XLON'), 'DAX': ('^GDAXI', 'XETR'), 'CAC 40': ('^FCHI', 'XPAR'),
    'Euro Stoxx 50': ('^STOXX50E', 'XPAR'), 'SMI': ('^SSMI', 'XSWX'),
    'Nikkei 225': ('^N225', 'XTKS'), 'Hang Seng': ('^HSI', 'XHKG'),
    'Shanghai': ('000001.SS', 'XSHG'), 'KOSPI': ('^KS11', 'XKRX'), 'TAIEX': ('^TWII', 'XTAI'),
    'Nifty': ('^NSEI', 'XBOM'), 'ASX 200': ('^AXJO', 'XASX'), 'Straits Times': ('^STI', 'XSES'),
    'Jakarta': ('^JKSE', 'XIDX'),
}
# The archived contract series is used for entire early formation+reaction
# windows only, so there is no return across the source switch.
COMMODITIES = {
    'WTI': ('CL=F', 'CRUDE_W'), 'Brent': ('BZ=F', 'BRENT_W'),
    'Natural gas': ('NG=F', 'GAS_US'), 'Heating oil': ('HO=F', 'HEATOIL'),
    'Gold': ('GC=F', 'GOLD'), 'Silver': ('SI=F', 'SILVER'), 'Copper': ('HG=F', 'COPPER'),
    'Platinum': ('PL=F', 'PLAT'), 'Corn': ('ZC=F', 'CORN'), 'Soybeans': ('ZS=F', 'SOYBEAN'),
    'Wheat': ('ZW=F', 'WHEAT'), 'Coffee': ('KC=F', None),
}
for _, old in COMMODITIES.values():
    if old:
        URL['hist_' + old + '.csv'] = FUT + old + '.csv'
G10 = 'EUR JPY GBP CHF CAD AUD NZD SEK NOK'.split()
ASIA = 'CNY HKD INR IDR KRW MYR PHP SGD THB TWD'.split()
FED10 = dict(AUD='AL', NZD='NZ', GBP='UK', JPY='JA', CHF='SZ', CAD='CA', SEK='SD',
             NOK='NO', KRW='KO', INR='IN', MYR='MA', SGD='SI', HKD='HK', THB='TH', CNY='CH')
TFF = {
    'EUR': '099741', 'GBP': '096742', 'JPY': '097741', 'AUD': '232741', 'NZD': '112741',
    'CAD': '090741', 'CHF': '092741', 'S&P 500': '13874+', 'Dow': '12460+',
    'Russell 2000': '239742', 'Nikkei 225': '240741', 'US': '043602',
}


def fetch():
    records = []
    for key, url in URL.items():
        path = SCRATCH / key
        if not path.exists():
            req = urllib.request.Request(url, headers={'User-Agent': 'Macro daily scan'})
            with urllib.request.urlopen(req, timeout=100) as response:
                path.write_bytes(response.read())
        records.append(dict(key=key, source=url,
                            fetched_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec='seconds'),
                            sha256=sha256(path.read_bytes()).hexdigest()))
    return records


def non_sessions():
    # The research environment supplies exchange_calendars in a second Python.
    # In a single installation this uses the interpreter running the analysis.
    script = """
import exchange_calendars as xc
import json, pandas as pd, sys
missing = {}
for code in json.loads(sys.argv[1]):
    for start in ('1993-01-01','1997-01-01','2000-01-01','2005-01-01','2010-01-01'):
        try:
            cal = xc.get_calendar(code, start=start, end='2026-12-25')
            days = pd.bdate_range(start, '2026-12-25')
            missing[code] = list(days.difference(cal.sessions).strftime('%Y-%m-%d'))
            break
        except ValueError:
            pass
print(json.dumps(missing))
"""
    path = SCRATCH / 'holidays.json'
    if not path.exists():
        default = '/workspace/.macro-venv/bin/python'
        exe = os.getenv('CALENDAR_PYTHON', default if Path(default).is_file() else sys.executable)
        arg = sorted({e for _, e in EQUITIES.values()})
        path.write_bytes(subprocess.check_output([exe, '-c', script, json.dumps(arg)]))
    return {k: pd.DatetimeIndex(v) for k, v in json.loads(path.read_text()).items()}


def fx():
    """Home currency appreciation is positive. Use only same-fix crosses."""
    ecb = pd.read_csv(SCRATCH / 'fx.csv', parse_dates=['TIME_PERIOD'])
    ecb = ecb.pivot(index='TIME_PERIOD', columns='CURRENCY', values='OBS_VALUE').sort_index()
    # No ECB publication when the whole fixing panel is shut (TARGET holidays).
    ecb = ecb.loc[~ecb.isna().all(axis=1)]
    ecb['EUR'] = 1.
    h10 = fed('H10')
    block = pd.DataFrame({k: v for k, v in h10.items() if k.startswith('RXI')})
    block = block.loc[~block.isna().all(axis=1)]
    # A lone foreign quote (e.g. BRL on 2 Jan 1995) can survive a US closure.
    holidays = USFederalHolidayCalendar().holidays(EARLY, CUT)
    keep = ~block.index.isin(holidays) | block[['RXI_N.B.JA','RXI_N.B.CA','RXI$US_N.B.UK']].notna().any(axis=1)
    block = block.loc[keep]
    for cc in G10 + ASIA:
        if cc == 'TWD':
            tw = block['RXI_N.B.TA']
            end = tw.last_valid_index()
            h = yahoo('TWD=X', '1h').close.tz_convert('America/New_York')
            h = h.loc[(h.index.hour == 11) & (h.index.minute == 0)]
            h.index = h.index.tz_localize(None).normalize()
            h = h.loc[(h.index > end) & (h.index < CUT)]
            assert list(h.index) == list(pd.bdate_range(end + pd.Timedelta(1,'D'), '2026-12-24'))
            yield 'Asia FX', cc, 1. / pd.concat([tw.loc[:end], h]), (
                f'Fed H.10 RXI_N.B.TA NY noon through {end.date()}, then Yahoo TWD=X 11–12 NY hourly close to 24 Dec')
            continue
        x = ecb.USD / ecb[cc]
        x = x.loc[x.first_valid_index():]
        label = 'ECB EXR, USD per home unit, Frankfurt reference date'
        if cc in FED10:
            direct = cc in ('AUD', 'NZD', 'GBP')
            key = ('RXI$US' if direct else 'RXI') + '_N.B.' + FED10[cc]
            old = block.loc[block.index < x.index[0], key]
            old = old.loc[old.first_valid_index():]
            x = pd.concat([old if direct else 1. / old, x])
            label = 'Fed H.10 ' + key + ' NY noon to ' + str(old.index[-1].date()) + ', then ' + label
        yield 'G10 FX' if cc in G10 else 'Asia FX', cc, x, label


def ten_years(ust):
    yield 'US', ust['10y'], 'US Treasury, nominal par curve (t04_sources.treasury)'
    jp = []
    for key in ('JGBhist.csv', 'JGB.csv'):
        a = pd.read_csv(SCRATCH / key, encoding='cp932', encoding_errors='replace', header=1)
        a.index = pd.to_datetime(a.Date, format='%Y/%m/%d', errors='coerce')
        jp.append(pd.to_numeric(a.loc[a.index.notna(), '10Y'], errors='coerce'))
    yield 'JP', pd.concat(jp, verify_integrity=True), 'Japan MOF, 10Y constant maturity'
    uk = pd.read_csv(SCRATCH / 'GILT.csv', index_col=0, parse_dates=[0], date_format='%d %b %Y')
    yield 'UK', pd.to_numeric(uk.IUDMNPY, errors='coerce'), 'Bank of England IUDMNPY par'
    au = pd.read_csv(SCRATCH / 'RBA.csv', skiprows=10, index_col=0, parse_dates=[0], date_format='%d-%b-%Y')
    au0 = pd.read_excel(SCRATCH / 'RBA.xls', sheet_name='Data', header=10, index_col=0)['FCMYGBAG10D']
    au0 = au0.loc[au0.index < au.index[0]]
    yield 'AU', pd.concat([au0, au.FCMYGBAG10D]), 'RBA F2 interpolated FCMYGBAG10D'
    de = pd.read_csv(SCRATCH / 'DE_full.csv', index_col=0, parse_dates=[0])
    yield 'DE', de.yield_10_year, 'Deutsche Bundesbank fitted zero via datasets'
    for code, file, label in [
        ('CA', 'rate_BD.CDN.10YR.DQ.YLD.csv', 'Bank of Canada BD.CDN.10YR.DQ.YLD'),
        ('SE', 'rate_SEGVB10YC.csv', 'Sveriges Riksbank SEGVB10YC'),
        ('CN', 'CN.csv', 'Ministry of Finance of China, 10Y'),
    ]:
        x = pd.read_csv(SCRATCH / file, comment='#', index_col=0, parse_dates=[0]).value
        if code == 'CA':
            archive = pd.read_csv(SCRATCH / 'CAN.csv', index_col=0, parse_dates=[0])['GCAN10YR Index']
            shared = (x - archive).abs().dropna()
            assert len(shared) > 2000 and shared.quantile(.95) < .1
            x = pd.concat([archive.loc[archive.index < x.index[0]], x])
            label = 'DROP GCAN10YR before 2001, then ' + label
        yield code, x, label + ' via ratesplot'


def inputs():
    records = fetch()
    holidays = non_sessions()
    ust = treasury()
    audit = []
    out = []

    def put(group, name, x, where, closures=None, source='main'):
        raw = x.astype(float).sort_index().loc[EARLY:CUT]
        assert raw.index.is_unique, name
        off = raw.isna() & (((raw.index.dayofweek > 4) & (name == 'DXY')) |
                          raw.index.isin([] if closures is None else closures))
        clean = raw.loc[~off]
        audit.append(dict(group=group, asset=name, source=source, provider=where,
                          first=raw.first_valid_index(), last=raw.last_valid_index(),
                          **{str(d.date()): ('blank' if pd.isna(raw.loc[d]) else str(round(raw.loc[d], 8)))
                             if d in raw.index else 'absent' for d in DATES},
                          closure_rows=int(off.sum()), unresolved=int(clean.isna().sum()),
                          tff_code=TFF.get(name, '')))
        out.append((group, name, clean, source))

    def market(group, name, symbol, closed):
        df = yahoo(symbol)
        receipt = json.loads((CACHE / f'y_{symbol}_1d.json').read_text())
        records.append(dict(key=symbol, source=receipt['url'], fetched_utc=receipt['accessed'],
                            sha256=receipt['sha256']))
        price = df.close
        label = f"Yahoo {symbol} / {df.attrs['zone']} daily date"
        if name == 'Nifty':
            nse = pd.read_csv(SCRATCH / 'nifty_full.csv', index_col='Date', parse_dates=['Date']).Close
            assert nse.index.is_unique and nse.index.is_monotonic_increasing and nse.notna().all()
            errors = (price - nse).abs().dropna()
            assert len(errors) >= 4600 and errors.max() < .001
            assert price.loc[:nse.index[-1]].dropna().index.difference(nse.index).empty
            price = pd.concat([nse, price[price.index > nse.index[-1]]])
            label = 'NSE index archive (GitHub) to 2026-10-30, then ' + label
        if name == 'TAIEX':
            for month in TWSE_MONTHS:
                doc = json.loads((SCRATCH / f'twse_{month}.json').read_text())
                assert doc['stat'] == 'OK' and doc['date'] == month + '01'
                assert doc['fields'][4] == 'TAIEX' and len(doc['data']) >= 12
                tape = pd.Series({pd.Timestamp(r[0]):float(r[4].replace(',', '')) for r in doc['data']})
                local = price.loc[price.index.strftime('%Y%m') == month]
                # 25 Jan 1999 differs by 1.06 index points. Use the exchange
                # for that entire month, including two Saturday sessions.
                errors = (local - tape).abs().dropna()
                assert errors[errors > .02].index.difference([pd.Timestamp('1999-01-25')]).empty
                assert len(local.dropna().index.difference(tape.index)) == 0
                price = pd.concat([price.loc[~price.index.isin(local.index)], tape]).sort_index()
            label += ' / TWSE FMTQIK full official sessions ' + ', '.join(TWSE_MONTHS)
        put(group, name, price, label, closed)

    for group, name, x, where in fx():
        put(group, name, x, where)
    item = json.loads((CACHE / 'y_TWD=X_1h.json').read_text())
    records.append(dict(key='TWD=X', source=item['url'], fetched_utc=item['accessed'], sha256=item['sha256']))
    for name, (sym, venue) in EQUITIES.items():
        market('Equities', name, sym, holidays.get(venue))
    for name, (sym, archive) in COMMODITIES.items():
        market('Commodities', name, sym, holidays['XNYS'])
        if archive:
            f = pd.read_csv(SCRATCH / ('hist_' + archive + '.csv'), parse_dates=['DATETIME'], index_col=0)
            old = f.loc[f.index.hour == 23, 'PRICE']
            old.index = old.index.normalize()
            put('Commodities', name, old.loc[:'2011-12-31'], 'pysystemtrade ' + archive + ' PRICE 23:00 label',
                source='archive')
    for name, x, where in ten_years(ust):
        put('10Y yields', name, x, where)
    put('Regime', 'US2Y', ust['2y'], 'US Treasury par curve (t04_sources.treasury)')
    market('Regime', 'DXY', 'DX-Y.NYB', holidays['XNYS'])
    market('Regime', 'VIX', '^VIX', holidays['XNYS'])
    no_tsy = pd.bdate_range(EARLY, CUT).difference(ust.index)
    market('Regime', 'MOVE', '^MOVE', no_tsy)
    pd.DataFrame(records).to_csv(DATA / 't05_sources.csv', index=False)
    pd.DataFrame(audit).to_csv(DATA / 't05_dates.csv', index=False)
    return out


if __name__ == '__main__':
    for cat, key, s, route in inputs():
        print(cat, key, route, s.first_valid_index(), s.last_valid_index(), int(s.isna().sum()))
