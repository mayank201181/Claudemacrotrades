"""D03 §1 • Priced hikes, 2000 through 16 Dec 2026 NY.

Run python t1_hikes.py for a network-free replay of the derived event ledger.
Pass --cache <directory outside research/> to retrieve public data and rebuild
the market fields. The annotated press columns in the ledger are the dated,
manually read inputs to both modes. This script carries them forward by meeting.
Required libraries: pandas, numpy and matplotlib. A fresh extraction
also uses requests, openpyxl, xlrd and pyarrow. Public rolling releases can be
revised. Keep the dated ledger for the exact results used here.

The rate screen requires at least 70% of the realized move in bp discounted.
This ratio differs from probability. For ten decisions with contracts on
a hike or +25bp, the separate screen requires event price at least 0.70.
The 4 Oct 2022 RBA move illustrates the difference. The 25bp hike passed
after a 45bp OIS spread. The screen is ex post. See rates() for baselines.
The numerator uses quotes dated before the announcement, with present-vintage
historical series. No future rate changes enter the basis correction. Press
readings are retrospective, sparse and separate from selection.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LEDGER = HERE / 't1_events.csv'
CHART = HERE.parent / 'charts' / 't1_hikes.png'
END = pd.Timestamp('2026-12-16')
DAY = pd.Timedelta(days=1)
BANK = {'GB':'BoE', 'JP':'BoJ', 'XM':'ECB', 'US':'Fed', 'AU':'RBA', 'CA':'BoC', 'NZ':'RBNZ'}
PAIR = {'BoE':'GBPUSD', 'BoJ':'USDJPY', 'ECB':'EURUSD', 'Fed':'DXY',
        'RBA':'AUDUSD', 'BoC':'USDCAD', 'RBNZ':'NZDUSD'}
NY = 'America/New_York'
OIS = '1m OIS / ZQ'
BOOT = '30d money'
BILL3 = '3m government'
POOL = '1–3m OIS'
BET = 'event price'
WINDOWS = (0, 1, 5)

# Pinned public compilations are inputs in their own right. No live credentials.
RAW = 'https://raw.githubusercontent.com/'
BOE = 'https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/'
RBA = 'https://www.rba.gov.au/statistics/tables/'
ECB = 'https://data-api.ecb.europa.eu/service/data/'
YF = 'https://query1.finance.yahoo.com/v8/finance/chart/'
DAILY = '?period1=946684800&period2=1797465600&interval=1d'
HOURLY = '?period1=1796169600&period2=1797465600&interval=1h'
URL = {
    'bis98.csv': 'https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+JP+XM+GB+AU+NZ+CA/all'
                 '?startPeriod=1998-01-01&endPeriod=2026-12-16&detail=dataonly&format=csv',
    'irdrates.csv': RAW + 'Interest-Rate-Decision/central-bank-interest-rates/'
                    'de549a3c5aaaf9f5611b1cd0d31aa8a09550f68a/data/decisions.csv',
    'ecbdates.csv': RAW + 'enricovalleri-01/ECB-monetary-surprises-extraction-llm-/'
                    '1d3d6f546ee7df49523ed07284efc2ec32688b21/data/surprises_timeseries.csv',
    'polymarkets.json': RAW + 'NelsonRodMar/next-rate-decision/'
                        'f3af6bd3f67588964a3e3bd7f2bec7d1afa87e6f/data/polymarket.json',
    'ZQ.json': YF + 'ZQ=F' + DAILY,
    'fedusd.json': YF + 'DX-Y.NYB' + DAILY,
    'h15.zip':'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip',
    'tsy2026.csv':'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
                  'daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve'
                  '&field_tdr_date_value=2026&page&_format=csv',
    'f1hist.xls': RBA + 'xls-hist/f01dhist.xls',
    'f1.csv': RBA + 'csv/f1-data.csv',
    'f2hist.xls': RBA + 'xls-hist/f02dhist.xls',
    'f2.csv': RBA + 'csv/f2-data.csv',
    'jgb.csv':'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv',
    'ukglc.zip': BOE + 'glcnominalddata.zip',
    'ukois.zip': BOE + 'oisddata.zip',
    'ukliab.zip': BOE + 'blcnomddata.zip',
    'uknew.zip': BOE + 'latest-yield-curve-data.zip',
    'soniahist.csv':'https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?'
                    'csv.x=yes&Datefrom=01%2FJan%2F1998&Dateto=16%2FDec%2F2026'
                    '&SeriesCodes=IUDSOIA&CSVF=TN&UsingCodes=Y',
    'euribor1m.csv': RAW + 'wegar-2/euribor.historical.data/302fb6241dfa876aeb43cce379591683434f8640/'
                      'R/euribor_historical_data.csv',
    'eu2.csv': ECB + 'YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata',
    'ecbemms_FV.csv': ECB + 'EMMS/B.U2._X._Z.S122.S1ZV._Z.O._X.WR._X.FV._Z._Z.EUR._Z._Z.OIS._Z?format=csvdata',
    'estr.csv': ECB + 'EST/B.EU000A2X2A25.WT?format=csvdata',
    'wt3401.csv': RAW + 'dullibri/zeit-2/db1aba4e34a9accd621dd35113cb9f81a85870c5/'
                   'Data/BuBa/Data/BuBa_2015_03/BBK01.WT3401.csv',
    'cad_daily.csv': RAW + 'eyao0906/Probabilistic-Forecasting-of-Canadian-Government-Yields/'
                      'e1f405839d7ff3ffde17c9021388da5447d2ab7f/data/raw/boc_daily_2000_2026.csv',
    'tonacurr.csv': RAW + 'sanderdayan1982/g8-macro-pipeline/'
                     '8e82ad0a0ec070a91b67ed7afffa2fb86c3652ed/data/TONA.csv',
    'corra.csv': RAW + 'ALENZACODES/canadian-open-datasets/3d39f8eadb4d6650a6b6a3d5402ad441ee005303/'
                  'datasets/canada-corra-overnight-rate/data/corra_daily.csv',
    'jp00.txt': RAW + 'gtfintechlab/WorldCentralBanks/70a90d3c004a8fdb6d74df9e88455a42c0654022/'
                 'raw_data/bank_of_japan/2000/bank_of_japan_11-08-2000.txt',
    'fy2.json': RAW + 'danielprudhomme/fx-yields-2y/da1ffacc35100502cb13f4b68dafd279c7e8eaaa/yields2y.json',
    'nzhist.xlsx': RAW + 'felixworth/AUD-NZD-rates-relative-value/e8448606ca230f94a76781aeff19d74b68db4904/'
                   'data/manual/hb2-daily-close-1985-2017.xlsx',
    'nzlatest.xlsx': RAW + 'Seafooddude/nz-vitals/230d4c3e2277896a07c376283176704601773bf6/'
                     'data/raw/hb2-daily-close.xlsx',
    'ypNZDUSD.json': YF + 'NZDUSD=X' + HOURLY,
    'ypUSDCAD.json': YF + 'CAD=X' + HOURLY,
}
for series in ('CAD_CORRA','JPY_TONAR_LCH'):
    URL[f'ois_{series}_1M.parquet'] = (RAW+'yieldcurvemonkey/ARBS/'
        f'945ee2c6a066b3706a1bcc8f5cc397f4781b8d13/_snapshot/DAILY_CLOSE_PAR/RATES.OIS.{series}.PAR.1M.parquet')
H10 = {'BoE':'uk','ECB':'eu','BoC':'ca','RBA':'al'}
for cc in H10.values():
    URL[f'h10_{cc}.htm'] = f'https://www.federalreserve.gov/releases/h10/hist/dat00_{cc}.htm'
for cc in ['JPY', 'NZD', 'CAD']:
    URL[cc.lower()+'1m.csv'] = (RAW + 'skiamu/Thesis/51d772cdd88acb2a51e8c33c4c761384fa1ca749/'
                              f'MatlabCode/DiscreteEvent/LIBOR_csv_2/data/{cc}1MTD156N.csv')

# OANDA-labelled broker bars, public Bunqii archive. Decade files start at NY 17h.
BAR_REFS = {
    'GBPUSD': '8d799c3d364597a6d1c4d706ca4b9953d18ade67',
    'USDJPY': '4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5',
    'AUDUSD': '50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba',
    'EURUSD': '9cf33603df4a6c66573fca4ffbeee03e5557c64c',
    'USDCAD': '5684f716c4bfcdd82b01cdc08105ba4d4a43ba64',
    'NZDUSD': 'd1072bdfb21b5e9109d2a6a8641987891d5b85ae',
}
for symbol, sha in BAR_REFS.items():
    name = f'OANDA_{symbol}_{symbol}'
    for start in (2000, 2010, 2020):
        part = f'{name}_D_{start}-01-01_to_{start+9}-12-31.parquet'
        URL[part] = f'{RAW}bunqii/{name}/{sha}/D/{part}'


def acquire(cache):
    import requests
    cache = cache.resolve()
    if cache.is_relative_to(HERE.parent):
        raise ValueError('Keep public data downloads outside the report.')
    cache.mkdir(exist_ok=True, parents=True)
    for key, url in URL.items():
        dst = cache / key
        if not dst.exists():
            r = requests.get(url, headers={'User-Agent':'D03-public-markets-research/1.0'},
                             timeout=120, allow_redirects=False)
            if r.status_code != 200:
                raise RuntimeError(f'{key} unavailable ({r.status_code})')
            dst.write_bytes(r.content)


def meetings(cache):
    """BIS change dates are implementation dates. Align with local decision dates."""
    src = pd.read_csv(cache/'bis98.csv', parse_dates=['TIME_PERIOD'])
    records = pd.read_csv(cache/'irdrates.csv', parse_dates=['time_utc'])
    records = records[records.change_bp > 0].copy()
    records['day'] = records.time_utc.dt.tz_localize(None).dt.normalize()
    kiwi = records.bank == 'rbnz'
    records.loc[kiwi, 'day'] = (records.loc[kiwi, 'time_utc'].dt.tz_convert('Pacific/Auckland')
                                .dt.tz_localize(None).dt.normalize())
    old_eu = pd.read_csv(cache/'ecbdates.csv', parse_dates=['meeting_date'])
    old_eu = old_eu.loc[old_eu.dfr_actual_bp > 0, 'meeting_date']  # dates only
    target, rows = {}, []
    for area, g in src.groupby('REF_AREA'):
        bank = BANK[area]
        z = g.set_index('TIME_PERIOD').OBS_VALUE.dropna().sort_index()
        if area == 'AU':
            z = z.round(2)  # avoid fraction-of-a-bp fluctuations in the cash series
        target[bank] = z
        for eff in z.index[(z.diff() >= .05) & (z.index.year >= 2000) & (z.index <= END)]:
            d = eff
            delta = round(100 * (z[eff] - z[z.index < eff].iloc[-1]))
            fxday, blackout = None, None
            if eff.year >= 2008:
                ref = records[(records.bank == bank.lower()) & (records.day <= eff)
                              & (records.day > eff - 10*DAY)]
                assert len(ref) == 1, (bank, eff, ref)
                d = ref.day.iloc[0]
                if bank == 'BoJ':
                    delta = int(ref.change_bp.iloc[0])  # upper bound across 2024 regime change
                assert delta == ref.change_bp.iloc[0]
                if bank == 'RBNZ':
                    # A 9am NZ announcement can land exactly at the prior NY 17h roll.
                    when = ref.time_utc.iloc[0].tz_convert(NY).tz_localize(None)
                    roll = when.normalize() + pd.Timedelta(hours=17)
                    fxday = when.normalize() + (DAY if when >= roll else 0*DAY)
                    if when == roll:
                        blackout = when.normalize()
            elif bank == 'ECB':
                d, = old_eu[(old_eu <= eff) & (old_eu > eff - 10*DAY)]
            elif bank == 'RBNZ':
                # Before the timestamped archive begins, assume the 09:00
                # Auckland release time in its 2008 entries. Disclose separately.
                when = (d.tz_localize('Pacific/Auckland') + pd.Timedelta(hours=9))
                when = when.tz_convert(NY).tz_localize(None)
                fxday = when.normalize() + (DAY if when.hour >= 17 else 0*DAY)
                if when.hour == 17:
                    blackout = when.normalize()
            rows.append((bank, d, eff, delta, fxday if fxday is not None else d, blackout))
    # BIS has no numeric JP target over the zero-rate interval. For the term
    # basis only, approximate the stance as 0 from March 1999. The 11 Aug 2000
    # minutes, lines 568 and 661, identify the 0.25 target and the previous
    # zero-rate policy from Feb 1999. Actual overnight fixings were nonzero.
    jp = pd.Timestamp('2000-08-11')
    assert target['BoJ'][jp] == .25 and jp - target['BoJ'].loc[:jp].index[-2] > 365*DAY
    assert 'In February 1999' in (cache/'jp00.txt').read_text()
    zero = pd.Series(0., index=pd.date_range('1999-03-01', jp-DAY))
    target['BoJ'] = pd.concat([target['BoJ'], zero]).sort_index()
    rows.append(('BoJ', jp, jp, 25, jp, None))
    return target, sorted(rows, key=lambda r: (r[1], r[0]))


def treasury_and_ff(cache):
    data = ZipFile(cache/'h15.zip').read('H15_data.xml')
    def series(code):
        text = data.split(f'SERIES_NAME="{code}"'.encode(), 1)[1].split(b'</kf:Series>', 1)[0]
        obs = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', text.decode())
        return pd.Series({pd.Timestamp(d): float(v) for v, d in obs}).sort_index()
    two = series('RIFLGFCY02_N.B')
    tail = pd.read_csv(cache/'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                       date_format='%m/%d/%Y')['2 Yr'].dropna()
    both = two.index.intersection(tail.index)
    assert np.allclose(two.loc[both], tail.loc[both], atol=.01)
    return (tail.combine_first(two).sort_index(), series('RIFSPFF_N.B'),
            series('RIFSPPFAAD30_N.B'))


def uk(cache, kind):
    """BoE spot zeros. 1m nominal bank liabilities/OIS or the 2y nominal gilt."""
    import openpyxl
    vals = {}
    books = {'OIS':['ukois.zip','uknew.zip'], 'BLC':['ukliab.zip'],
             'GLC Nominal':['ukglc.zip','uknew.zip']}[kind]
    gilt = kind == 'GLC Nominal'
    idx = 4 if gilt else 1
    for tag in books:
        with ZipFile(cache/tag) as archive:
            for f in archive.namelist():
                if not f.startswith(kind) or not f.endswith('.xlsx'):
                    continue
                if re.search(r'1979|1985|1990|1995', f) and not (kind == 'BLC' and '1995' in f):
                    continue
                if kind == 'BLC' and '2016' in f:
                    continue
                w = openpyxl.load_workbook(BytesIO(archive.read(f)), read_only=True, data_only=True)
                key = 'spot curve' if gilt else 'spot'
                sh = w[next(s for s in w.sheetnames if key in s.lower())]
                for row in sh.iter_rows(max_col=idx+1, values_only=True):
                    if row[0] == 'years:':
                        assert abs(row[idx] - (2 if gilt else 1/12)) < 1e-6
                    if isinstance(row[0], datetime) and isinstance(row[idx], (float,int)):
                        vals[row[0]] = row[idx]
                w.close()
    return pd.Series(vals).sort_index().loc[:END]


def new_zealand(cache):
    import openpyxl
    tables = []
    for f in ('nzhist.xlsx', 'nzlatest.xlsx'):
        book = openpyxl.load_workbook(cache/f, read_only=True, data_only=True)
        sheet = book['Data']
        sheet.reset_dimensions()
        rows = sheet.iter_rows(values_only=True, max_col=12)
        header = next(r for r in rows if r[0] == 'Series Id')
        panel = pd.DataFrame([r for r in rows if isinstance(r[0], datetime)], columns=header)
        panel = panel.set_index('Series Id')[['INM.DB01.NZZV', 'INM.DG102.NZZCF']]
        tables.append(panel.apply(pd.to_numeric, errors='coerce'))
        book.close()
    return pd.concat(tables).sort_index()


def australia(cache):
    def current(num):
        df = pd.read_csv(cache/f'f{num}.csv', skiprows=10, index_col=0)
        df.index = pd.to_datetime(df.index, format='%d-%b-%Y')
        return df
    recent = current(1)
    past = pd.read_excel(cache/'f1hist.xls', sheet_name='Data', header=10, index_col=0)
    past.index = pd.to_datetime(past.index, errors='coerce')
    money = pd.concat([past[past.index < recent.index.min()], recent]).sort_index()
    bonds = current(2).FCMYGBAG2D.dropna()
    hist = pd.read_excel(cache/'f2hist.xls', sheet_name='Data', header=10, index_col=0)
    hist.index = pd.to_datetime(hist.index, errors='coerce')
    y = pd.concat([hist.loc[hist.index < bonds.index.min(),'FCMYGBAG2D'], bonds]).sort_index()
    return money.apply(pd.to_numeric, errors='coerce'), y.dropna()


def yahoo(cache, name, symbol, hourly=False):
    obj, = json.loads((cache/name).read_text())['chart']['result']
    assert obj['meta']['symbol'] == symbol
    clock = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert(NY)
    x = pd.Series(obj['indicators']['quote'][0]['close'], index=clock).dropna()
    if hourly:
        x = x[x.index.hour == 16]  # 16–17 NY hour, not the start of Yahoo's daily FX bar
    x.index = x.index.tz_localize(None).normalize()
    return x.loc[:END]


def currencies(cache):
    out = {'DXY':yahoo(cache, 'fedusd.json', 'DX-Y.NYB')}
    for sym in BAR_REFS:
        sub = [pd.read_parquet(cache/key, columns=['time','close']) for key in URL
               if key.startswith('OANDA_'+sym+'_')]
        raw = pd.concat(sub).sort_values('time')
        t = pd.to_datetime(raw.time, unit='s', utc=True).dt.tz_convert(NY)
        assert (t.dt.hour == 17).all()
        dates = t.dt.tz_localize(None).dt.normalize() + DAY
        x = pd.Series(raw.close.to_numpy(), index=dates).dropna()
        x = x[x.index.weekday < 5]
        assert x.index.is_unique and (x > 0).all()
        if sym in ('USDCAD','NZDUSD'):
            y = yahoo(cache, f'yp{sym}.json', 'CAD=X' if sym == 'USDCAD' else 'NZDUSD=X', True)
            overlap = x.index.intersection(y.index)
            assert len(overlap) >= 4 and abs(x[overlap]/y[overlap] - 1).max() < .005
            # Replace the full Dec-2026 window so no event return crosses providers.
            x = pd.concat([x[x.index < y.index.min()], y])
        out[sym] = (1/x if sym.startswith('USD') else x).loc[:END]
    return out


def noon_marks(cache):
    """Fed H.10 observations only for missing early NY 17h windows, kept separate."""
    out = {}
    for bank, cc in H10.items():
        doc = (cache/f'h10_{cc}.htm').read_text()
        rows = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)', doc)
        days, marks = zip(*rows)
        s = pd.Series(np.array(marks,float), index=pd.to_datetime(days, format='%d-%b-%y'))
        out[bank] = 1/s if bank == 'BoC' else s
    return out


def ca_zero(cache):
    df = pd.read_csv(cache/'cad_daily.csv', index_col='Date', parse_dates=['Date'],
                     usecols=['Date','ZC025YR','ZC200YR'], skipinitialspace=True, na_values='na')
    return 100 * df


def curves(cache, us2, au2, nz):
    cad = json.loads((cache/'fy2.json').read_text())['CAD']  # actual observations only
    jgb = pd.read_csv(cache/'jgb.csv', skiprows=1, encoding='cp932', na_values='-',
                      index_col='Date', parse_dates=['Date'], date_format='%Y/%m/%d')['2Y']
    ca = pd.Series({pd.Timestamp(d):v for d,v in cad})
    ca = pd.concat([ca_zero(cache).ZC200YR.loc[:'2005'], ca])
    bund = pd.read_csv(cache/'wt3401.csv', skiprows=5, header=None, na_values='.',
                       index_col=0, parse_dates=[0])[1].dropna()
    eu = pd.concat([bund.loc[:'2003'], ecb_data(cache, 'eu2.csv')])
    curves = {'BoC':ca,
              'BoJ':jgb, 'Fed':us2, 'RBA':au2, 'RBNZ':nz['INM.DG102.NZZCF'],
              'ECB':eu, 'BoE':uk(cache, 'GLC Nominal')}
    return {k:s.dropna().sort_index().loc[:END] for k,s in curves.items()}


def ecb_data(cache, key):
    return pd.read_csv(cache/key, index_col='TIME_PERIOD', parse_dates=['TIME_PERIOD']).OBS_VALUE.dropna()


def bill_spreads(bills, policy, tenor=30):
    """Trailing observations whose next tenor days are complete and had no target change."""
    daily = policy.reindex(pd.date_range(policy.index.min(), policy.index.max()), method='ffill', limit=6)
    window = daily.rolling(tenor+1)
    flat = (window.max() == window.min()).shift(-tenor, fill_value=False)
    return (bills - daily[flat]).dropna()


def rates(cache, target, money, nz, ff, cp):
    sonia = pd.read_csv(cache/'soniahist.csv', parse_dates=['DATE'],
                        date_format='%d %b %Y', index_col='DATE').IUDSOIA.dropna().sort_index()
    ois = {'BoE':(uk(cache, 'OIS'), sonia, 'BoE OIS 1m − SONIA'),
           'RBA':(money.FIRMMOIS1D.dropna(), money.FIRMMCRID.dropna(), 'RBA F1 OIS 1m − cash'),
           'ECB':(ecb_data(cache,'ecbemms_FV.csv'), ecb_data(cache,'estr.csv'),
                  'ECB EMMS FV 1–3m OIS − €STR')}
    # Public daily par snapshot. Pre-2020 CORRA and pre-2023 TONA are
    # unusable (many purported par rates above 50%). Rely only on the more
    # recent continuous series, and keep the proxy identifiable in the ledger.
    tona = pd.read_csv(cache/'tonacurr.csv', index_col='DATE', parse_dates=['DATE'],
                       date_format='%Y%m%d').CLOSE.dropna()
    corra = pd.read_csv(cache/'corra.csv', index_col='date', parse_dates=['date']).corra.dropna()
    for bank, code, start, base in [('BoJ','JPY_TONAR_LCH','2024',tona),
                                     ('BoC','CAD_CORRA','2020',corra)]:
        x = pd.read_parquet(cache/f'ois_{code}_1M.parquet').set_index('timestamp').value
        x = x.loc[start:].dropna().sort_index()
        assert x.index.is_unique and x.between(-1,10).all()
        ois[bank] = (x, base.sort_index(), f'ARBS {code} 1m − overnight')
    bills = {'BoE':(uk(cache, 'BLC'), 'BoE liability zero 1m'),
             'RBA':(money.FIRMMBAB30D.dropna(), 'RBA F1 30d bills'),
             'RBNZ':(nz['INM.DB01.NZZV'].dropna(), 'RBNZ B2 30d bills')}
    euro = pd.read_csv(cache/'euribor1m.csv', index_col='quote_date', parse_dates=['quote_date'])
    bills['ECB'] = (euro.euribor_1m.dropna(), 'EURIBOR 1m')
    def libor(code):
        df = pd.read_csv(cache/(code.lower()+'1m.csv'), index_col='DATE', parse_dates=['DATE'])
        return pd.to_numeric(df.VALUE, errors='coerce').dropna()
    bills['Fed'] = (cp, 'H.15 AA financial CP 30d')
    for bank, cc in {'BoJ':'JPY','BoC':'CAD'}.items():
        bills[bank] = (libor(cc), cc+' LIBOR 1m')
    nzlibor = libor('NZD')
    canada = ca_zero(cache).ZC025YR.dropna()
    ca_clean = bill_spreads(canada, target['BoC'], 90)
    clean = {k:bill_spreads(x, target[k]) for k,(x,_) in bills.items()}
    nzclean = bill_spreads(nzlibor, target['RBNZ'])
    zq = 100 - yahoo(cache,'ZQ.json','ZQ=F')
    pol = json.loads((cache/'polymarkets.json').read_text())['banks']
    contracts = {}
    for bank in BANK.values():
        for event in pol.get(bank.lower(), {}).get('meetings', []):
            leaders = event['odds'].get('leaders', [])
            if not leaders:
                continue
            d = pd.Timestamp(event['meeting']['decidedAt'][:10])
            h = leaders[-1]
            stamp = pd.to_datetime(h['t'], unit='s', utc=True)
            if stamp.tz_localize(None).normalize() == d-DAY:
                contracts[(bank,d)] = (stamp, h['label'], h['p'])

    def previous(series, d):
        s = series.loc[d-5*DAY:d-DAY]
        return s.index[-1] if len(s) else None

    def entry(bank, d, move):
        w = previous(zq,d) if bank == 'Fed' else None
        remain = d.days_in_month - d.day
        # On month boundaries or with <4 days left, nearby futures are noisy
        # or a different contract. Look instead for a money market quote.
        if w is not None and w.month == d.month and remain >= 4:
            # Current-month futures settle on average daily EFFR. Use published
            # overnight prints through w−1, then project the old rate to decision
            # day inclusive. For the former point target, assume EFFR reverts to
            # that target. For the corridor use last published EFFR as the base.
            known = ff.loc[:w-DAY]
            base = target[bank].loc[:w].iloc[-1] if d.year < 2008 else known.iloc[-1]
            path = known.reindex(pd.date_range(d.replace(day=1), d), method='ffill')
            path[path.index >= w] = base
            assert path.notna().all() and known.index[-1] >= w-5*DAY
            bp = 100 * ((zq[w] * d.days_in_month - path.sum()) / remain - base)
            return dict(method=OIS, reference='ZQ nearby, H.15 effective funds', price_date=w,
                        quote_pct=zq[w], base_pct=base, priced_bp=bp, priced_pct=100*bp/move)

        if bank in ois:
            # Fixed-rate equivalents minus the last already-observable overnight
            # fixing. This spread is a proxy. No meeting-specific accrual, risk
            # premium or later meeting adjustment. ECB FV is a wider tenor pool.
            quote, overnight, label = ois[bank]
            w = previous(quote,d)
            if bank == 'RBA' and w is not None:
                # Stop at the last published OIS quote. Switch to the bill if
                # the OIS archive ends before the prior Australian session.
                last_bill = previous(bills[bank][0],d)
                if last_bill is not None and last_bill > w:
                    w = None
            if w is not None:
                fixing = previous(overnight,w)
                assert fixing is not None
                bp = 100 * (quote[w] - overnight[fixing])
                return dict(method=POOL if bank == 'ECB' else OIS, reference=label, price_date=w,
                            base_date=fixing, quote_pct=quote[w], base_pct=overnight[fixing],
                            priced_bp=bp, priced_pct=100*bp/move)

        if (bank,d) in contracts:
            stamp, label, p = contracts[(bank,d)]
            # This source reports the leading contract, not a distribution.
            # Do not substitute a different outcome or treat missing as zero.
            if label in ('Hike 25 bps', 'Hike') and move == 25:
                return dict(method=BET, reference=f'Polymarket {label}', price_date=d-DAY,
                            event_quote_utc=stamp.isoformat(), priced_pct=100*p)

        if bank in bills:
            # Estimate bank credit and term basis with only pre-decision history.
            # At w use the median residual in a trailing year of 30- or 90-day windows
            # completed before w, each with a flat policy rate. Require 20 quotes.
            quote, label = bills[bank]
            history, tenor, method = clean[bank], 30, BOOT
            if bank == 'BoC':
                # Last resort for 2017–18 and London holidays when a newer
                # Canadian print exists. The longer zero can span decisions.
                local, london = previous(canada,d), previous(quote,d)
                if local is not None and (london is None or local > london):
                    quote, label, history = canada, 'BoC ZC025YR 3m zero', ca_clean
                    tenor, method = 90, BILL3
            if bank == 'RBNZ' and d < quote.index.min():
                quote, label, history = nzlibor, 'NZD LIBOR 1m', nzclean
            w = previous(quote,d)
            if w is not None:
                basis = history.loc[w-(365+tenor)*DAY:w-(tenor+1)*DAY]
                if len(basis) < 20:
                    return dict(reason='too few historical basis dates',
                                reference=label, price_date=w, basis_n=len(basis))
                base = target[bank].loc[:w].iloc[-1]
                bp = 100 * (quote[w] - base - basis.median())
                return dict(method=method, reference=label, price_date=w, quote_pct=quote[w],
                            base_pct=base, basis_bp=100*basis.median(), basis_n=len(basis),
                            priced_bp=bp, priced_pct=100*bp/move)
        return {'reason':'no usable prior pricing'}

    print('BoE latest single-month OIS and SONIA, percentage points')
    print(ois['BoE'][0].tail(1), ois['BoE'][1].tail(1))
    return entry


def observed(x, d, prefix, blackout=None):
    """Require actual prints. No carrying a price across the event or a series end."""
    assert x.index.is_unique and x.index.is_monotonic_increasing
    prev = x.loc[d-8*DAY:(blackout if blackout is not None else d)-DAY]
    post = x.loc[d:d+13*DAY]
    if prev.empty or post.empty or post.index[0] != d:
        return {}
    pre = prev.iloc[-1]
    result = {f'{prefix}_pre_date':prev.index[-1]}
    for n in WINDOWS:
        if len(post) <= n:
            continue
        t, v = post.index[n], post.iloc[n]
        result[f'{prefix}_{n}_date'] = t
        if prefix == 'fx':
            result[f'fx_{n}_pct'] = 100*(v/pre - 1)
        else:
            result[f'y2_{n}_bp'] = 100*(v-pre)
    return result


def rebuild(cache):
    target, dates = meetings(cache)
    us2, ff, cp = treasury_and_ff(cache)
    au, au2 = australia(cache)
    nz = new_zealand(cache)
    price = rates(cache, target, au, nz, ff, cp)
    noon = noon_marks(cache)
    fx, y = currencies(cache), curves(cache, us2, au2, nz)
    records = []
    for bank, d, eff, move, fxday, blackout in dates:
        rec = dict(bank=bank, decision=d, effective=eff, hike_bp=move)
        if d.year >= 2008:
            rec['decision_ref'] = 'BIS + InterestRateDecision.com'
        elif bank == 'ECB':
            rec['decision_ref'] = 'BIS + ECB meeting archive'
        elif bank == 'BoJ' and d.year == 2000:
            rec['decision_ref'] = 'BIS + BoJ minutes, approx old target zero'
        else:
            rec['decision_ref'] = 'BIS effective date'
        rec.update(price(bank,d,move))
        rec['passes'] = rec.get('priced_pct', -1) >= 70 - 1e-9
        if rec['passes']:
            rec['fx_asset'] = {'BoC':'CADUSD','BoJ':'JPYUSD'}.get(bank,PAIR[bank])
            rec.update(observed(fx[PAIR[bank]], fxday, 'fx', blackout))
            rec.update(observed(y[bank], d, 'y2'))
            if 'y2_0_bp' in rec:
                rec['y2_mark'] = {
                    'BoE':'BoE nominal gilt zero', 'BoJ':'MoF JGB',
                    'ECB':'Bundesbank WT3401' if d.year < 2004 else 'ECB AAA zero',
                    'Fed':'US Treasury / H.15 CMT', 'RBA':'RBA F2 government',
                    'BoC':'BoC ZC200YR' if d.year < 2006 else 'BoC benchmark via FX-yields',
                    'RBNZ':'RBNZ B2 government',
                }[bank]
            if 'fx_1_pct' in rec:
                rec['fx_mark'] = ('Yahoo DXY' if bank == 'Fed' else
                                  'Yahoo hourly to NY 17h' if d >= pd.Timestamp('2026-12-01')
                                  else 'OANDA-labelled NY 17h')
                rec['fx_0_to_1_pct'] = 100*((100+rec['fx_1_pct'])/(100+rec['fx_0_pct'])-1)
                if bank == 'BoE':
                    ix = [rec['fx_pre_date'], rec['fx_1_date']]
                    cross = fx['GBPUSD'].loc[ix] / fx['EURUSD'].loc[ix]
                    rec['gbpeur_1_pct'] = 100*(cross.iloc[1]/cross.iloc[0]-1)
            if 'fx_0_pct' not in rec and bank in noon:
                rec['fx_mark'] = 'No NY close, H.10 noon appendix only'
                bench = observed(noon[bank], fxday, 'fx')
                rec.update({'noon_'+k:v for k,v in bench.items()})
            if bank == 'RBNZ' and d.year < 2008:
                rec['timing_note'] = '09h Auckland assumed'
            if blackout is not None:
                rec['timing_note'] = '09h Auckland coincides with 17h roll, skip simultaneous bar'
                if d.year < 2008:
                    rec['timing_note'] += ' (time assumed)'
        elif 'reason' not in rec:
            rec['reason'] = 'below 70%'
        records.append(rec)
    return pd.DataFrame(records)


# Manual observations in the published ledger are joined by institution and date.
# Date = calendar day after the local decision, in the outlet / archive's time
# zone. Asian coverage of western decisions can overlap day 0 in New York.
# Direction requires an explicit dovish/hawkish read, a softer/stronger path,
# or a stated pause or continuation signal. Mere vote counts do not suffice.
# Mixed, conditional or conflicting reads without a clear lean are kept apart.
# Some archives index only headlines. Every coded reading has a dated citation.
PRESS = ['press_date','press','press_read','press_src','press_src_2']


def annotate(df, ledger):
    notes = pd.read_csv(ledger, parse_dates=['decision','press_date'])
    notes = notes.loc[notes.press_date.notna(), ['bank','decision']+PRESS]
    assert notes.press_src.notna().all() and notes.press_read.notna().all()
    assert notes.press_date.eq(notes.decision+DAY).all()
    out = df.merge(notes, on=['bank','decision'], how='left', validate='one_to_one')
    assert out.press_date.count() == len(notes)
    out['press'] = out.press.fillna('unread')
    first = ['decision','bank','effective','hike_bp','price_date','method','reference','priced_bp',
             'priced_pct','passes','reason','fx_asset']
    first += [f'fx_{n}_pct' for n in WINDOWS] + [f'y2_{n}_bp' for n in WINDOWS]
    first += ['press','press_date','press_read','fx_0_to_1_pct','gbpeur_1_pct']
    first += ['fx_pre_date','fx_0_date','fx_1_date','fx_5_date','y2_pre_date','y2_0_date',
              'y2_1_date','y2_5_date','timing_note','quote_pct','base_pct','base_date',
              'basis_bp','basis_n','event_quote_utc']
    return out[first + sorted(c for c in out if c not in first and c not in PRESS) + PRESS[-2:]]


def verify(df):
    # Does the published ledger reconcile? There is no model fitting step.
    assert not df.duplicated(['decision','bank']).any()
    assert df.decision.min().year == 2000 and df.decision.max() <= END
    assert (df.effective >= df.decision).all() and (df.hike_bp > 0).all()
    priced = df[df.priced_pct.notna()]
    assert (priced.price_date < priced.decision).all()
    assert (priced.decision - priced.price_date).dt.days.between(1,5).all()
    assert df.passes.eq(df.priced_pct >= 70).all()
    x = priced[priced.method != BET]
    assert np.allclose(100*x.priced_bp/x.hike_bp, x.priced_pct, atol=.00001)
    fix = df[df.base_date.notna()]
    assert (fix.base_date < fix.price_date).all()
    reads = df[df.press_date.notna()]
    assert reads.press_src.notna().all() and (reads.press_date == reads.decision+DAY).all()
    for a in ('fx','y2','noon_fx'):
        for n in WINDOWS:
            metric = f"{a}_{n}_{'bp' if a == 'y2' else 'pct'}"
            date = f'{a}_{n}_date'
            assert df[metric].notna().equals(df[date].notna())
            d = df[df[metric].notna()]
            assert d.passes.all() and (d[date] <= END).all()
            prev = {0:'pre',1:0,5:1}[n]
            assert (d[f'{a}_{prev}_date'] < d[date]).all()
            if a == 'y2' and n == 0:
                assert (d.decision == d[date]).all()
    assert not (df.fx_0_pct.notna() & df.noon_fx_0_pct.notna()).any()


def sample(df):
    all_hikes = df[df.passes]
    local = all_hikes[all_hikes.bank != 'Fed']
    fed = all_hikes[all_hikes.bank == 'Fed']
    uk = local[(local.bank == 'BoE') & (local.method == OIS)]
    return local, fed, uk


def report(df):
    local, fed, uk = sample(df)
    print('Coverage | passes, priced, candidates')
    print(df.groupby('bank').agg(passes=('passes','sum'), priced=('priced_pct','count'),
                                 candidates=('bank','size')))
    print(df.groupby('method').passes.agg(['sum','size']))
    print('Prior mark to 0/+1/+5. FX %, yield bp. Each bracket gives leg n.')
    def row(name, x):
        def group(key, unit, width):
            s = x[[f'{key}_{n}_{unit}' for n in WINDOWS]]
            return ' / '.join(f'{v:+.{width}f}' for v in s.median()) + ' [' + '/'.join(
                map(str,s.count())) + ']'
        print(f'| {name} | {len(x)} | {group("fx","pct",2)} | {group("y2","bp",1)} |')
    for k in BANK.values():
        row(k if k != 'Fed' else 'Fed · DXY', df[df.passes & (df.bank == k)])
    row('BoE 1m OIS', uk)
    for name, x in [('Non-US',local),('Fed',fed)]:
        row(name+' 1m OIS/ZQ only', x[x.method == OIS])
        for tag in ('hawkish','dovish','mixed/neutral','unread'):
            row(name+' '+tag, x[x.press == tag])
    jp = local[local.bank == 'BoJ']
    print('BoJ yen lower by day zero', (jp.fx_0_pct<0).sum(), 'of',len(jp))
    print('Day 0 to +1 NY maximum GBP/USD rebound', uk.fx_0_to_1_pct.max())
    print('BoE 1m OIS, weaker and median moves (%)')
    for tag,x in [('all',uk),('70–100',uk[uk.priced_pct<=100]),('>100',uk[uk.priced_pct>100])]:
        print(tag, 'min pricing', x.priced_pct.min())
        for fld in ['fx_1_pct','gbpeur_1_pct','fx_0_to_1_pct']:
            print(fld, f'{(x[fld]<0).sum()}/{len(x)}', x[fld].median())


def draw(df, dest):
    """One row per BoE one-month OIS or BoJ qualifying event, ordered by pricing."""
    local, _, uk = sample(df)
    narrow = uk[uk.priced_pct <= 100].sort_values('priced_pct')
    over = uk[uk.priced_pct > 100].sort_values('priced_pct')
    jp = local[local.bank == 'BoJ'].sort_values('decision')
    groups = [
        (narrow, 'BoE    One-month OIS at 70–100% of the hike',
         f'17 Dec brief ≈74%   ·   lowest case {narrow.priced_pct.min():.1f}%'),
        (over, 'BoE    One-month OIS above 100% of the hike', 'The spread exceeded the delivered move'),
        (jp, 'BoJ    All qualifying hikes', '18 Dec brief fully priced'),
    ]
    ink, muted = '#142F4A', '#476077'
    teal, amber = '#047E7A', '#B7640B'
    fig = plt.figure(figsize=(15,8.9), dpi=108, facecolor='white')
    ytop, ybase = .851, .088
    nrow = sum(len(x) for x,_,_ in groups) + len(groups)*1.45
    line = (ytop-ybase) / nrow
    def text(x, y, label, c=ink, size=10.7, bold=False, align='left'):
        fig.text(x,y,label,ha=align,va='center',fontsize=size,
                 color=c,weight='bold' if bold else 'normal')
    passed = (narrow.fx_1_pct < 0).sum()
    text(.034,.955,f'Sterling fell by day +1 in {passed} of {len(narrow)} BoE hikes priced at 70–100% by OIS',
         size=21, bold=True)
    text(.034,.912,'Last close before the decision to one session after it   ·   FX at 17:00 New York, yields on local dates   ·   2000 to 16 Dec 2026',
         c=muted,size=12)
    text(.047,.875,'Decision',size=11,bold=True)
    text(.175,.875,'Priced',size=11,bold=True,align='right')
    text(.403,.875,'Home currency vs USD (%)',size=11,bold=True,align='center')
    text(.740,.875,'Two-year yield (bp)',size=11,bold=True,align='center')
    text(.928,.875,'Press',size=11,bold=True,align='center')
    ax_fx = fig.add_axes([.196,ybase,.383,ytop-ybase])
    ax_y = fig.add_axes([.602,ybase,.268,ytop-ybase])
    for ax, xlim in [(ax_fx,(-4.45,1.75)),(ax_y,(-42,78))]:
        ax.set(xlim=xlim,ylim=(nrow,0))
        ax.set_axis_off()
        ax.set_facecolor('none')
    cursor = 0
    for data, desc, marker in groups:
        cursor += .12
        top = ytop - cursor*line
        fig.add_artist(plt.Rectangle((.033,top-1.12*line),.933,1.12*line,
                       transform=fig.transFigure,color='#E7F0F5',lw=0))
        text(.047,top-.56*line,desc+f'   ·   n={len(data)}',size=11.2,bold=True)
        text(.952,top-.56*line,marker,c=muted,size=10.5,align='right')
        cursor += 1.33
        for ax in (ax_fx, ax_y):
            ax.plot([0,0],[cursor,cursor+len(data)],lw=1.2,color='#9CADB6',zorder=0)
        for j,r in enumerate(data.itertuples()):
            y = cursor + j + .5
            fy = ytop-y*line
            text(.047,fy,r.decision.strftime('%d %b %Y'),size=10.3)
            mark = {BOOT:'*',BET:'†'}.get(r.method,'')
            text(.175,fy,f'{r.priced_pct:.1f}%'+mark,c=muted,size=10.3,align='right')
            for ax,v,gap,fmt in [(ax_fx,r.fx_1_pct,.06,'.2f'),(ax_y,r.y2_1_bp,1.15,'.1f')]:
                c = teal if v < 0 else amber
                ax.barh(y,v,height=.57,color=c,edgecolor='none')
                label = format(v,'+'+fmt).replace('-','−')
                ax.text(v-gap if v<0 else v+gap,y,label,va='center',
                        ha='right' if v<0 else 'left',fontsize=10.1,color=ink)
            label = {'hawkish':'Hawkish','dovish':'Dovish','mixed/neutral':'Mixed','unread':'—'}[r.press]
            text(.928,fy,label,c=muted,size=10,align='center')
        cursor += len(data)
    text(.034,.053,'Pricing = prior one-month OIS less the overnight fixing, divided by the hike delivered.  * Basis-adjusted yen LIBOR.  † Polymarket quote.',
         c=muted,size=10.3)
    text(.034,.027,'Next-day press readings are retrospective. A dash means unclassified.  Sources include BoE, ARBS, MoF, OANDA-labelled daily bars and the 17 Dec brief.',
         c=muted,size=10.3)
    dest.parent.mkdir(exist_ok=True, parents=True)
    fig.savefig(dest,dpi=108,facecolor='white')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, help='re-extract in a directory outside the report')
    args = parser.parse_args()
    if args.cache is not None:
        acquire(args.cache)
        tab = annotate(rebuild(args.cache), LEDGER)
        verify(tab)
        tab.to_csv(LEDGER, index=False, float_format='%.8f', date_format='%Y-%m-%d')
    df = pd.read_csv(LEDGER)
    for c in df:
        if c.endswith('_date') or c in ('decision','effective'):
            df[c] = pd.to_datetime(df[c])
    verify(df)
    report(df)
    draw(df,CHART)


if __name__ == '__main__':
    main()
