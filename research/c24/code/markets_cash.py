"""Daily cash indices and government yields. No synthetic OHLC bounds."""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import json
from urllib.parse import urlencode

import exchange_calendars as xc
import numpy as np
import pandas as pd

from markets_io import (BERLIN, END, NY, PRICES, START, check, daily_yahoo, fetch,
                        finish, github, session_frame, stamp)
from analogs import markets as analogs, rates

# Source ticker, issuer, IANA clock, venue calendar, ordinary local cash
# close, end-of-auction / publication buffer in minutes. Actual scheduled
# half days and historical bell changes override ordinary hours.
INDICES = {
    'SPX': ('^GSPC', 'US', NY, 'XNYS', '16:00', 0),
    'NDX': ('^NDX', 'US', NY, 'XNYS', '16:00', 0),
    'RUT': ('^RUT', 'US', NY, 'XNYS', '16:00', 0),
    'SX5E': ('^STOXX50E', 'EU', BERLIN, 'XPAR', '17:30', 0),
    'DAX': ('^GDAXI', 'DE', BERLIN, 'XETR', '17:30', 5),
    'FTSE': ('^FTSE', 'GB', 'Europe/London', 'XLON', '16:30', 5),
    'N225': ('^N225', 'JP', 'Asia/Tokyo', 'XTKS', '15:30', 0),
    'TOPIX': (None, 'JP', 'Asia/Tokyo', 'XTKS', '15:30', 0),
    'KOSPI': ('^KS11', 'KR', 'Asia/Seoul', 'XKRX', '15:30', 0),
    'TAIEX': ('^TWII', 'TW', 'Asia/Taipei', 'XTAI', '13:30', 0),
    'HSI': ('^HSI', 'HK', 'Asia/Hong_Kong', 'XHKG', '16:00', 10),
    'HSCEI': ('^HSCE', 'HK', 'Asia/Hong_Kong', 'XHKG', '16:00', 10),
    'CSI300': (None, 'CN', 'Asia/Shanghai', 'XSHG', '15:00', 0),
    'NIFTY': ('^NSEI', 'IN', 'Asia/Kolkata', 'XBOM', '15:30', 0),
    'STI': ('^STI', 'SG', 'Asia/Singapore', 'XSES', '17:00', 10),
    'ASX200': ('^AXJO', 'AU', 'Australia/Sydney', 'XASX', '16:00', 12),
    'JCI': ('^JKSE', 'ID', 'Asia/Jakarta', 'XIDX', '15:50', 15),
    'IBOV': ('^BVSP', 'BR', 'America/Sao_Paulo', 'BVMF', '17:00', 0),
    'VIX': ('^VIX', 'US', NY, 'XNYS', '16:00', 15),
    'SOX': ('^SOX', 'US', NY, 'XNYS', '16:00', 0),
}
RAW = 'https://raw.githubusercontent.com/'
TOPIX = (RAW + 'keroppa88/jpx_data/dbb605a351d2f0c5965d4e650b761ad4e0c00716/data/TOPIX (東証株価指数).csv',
         RAW + 'yingjieli176-art/macro_dashboard/55bccc668614a150880c019b309ba40ad0f1cb6f/data_snapshots/topix_daily.json')
CSI = RAW + 'wj624/earl-etf-dashboard/204bf6f40797b0310d340ebc2e7d14d9e9695bd1/cache/'
CSI_FULL = RAW + ('Ymy1ovo/ashare-fund-agent-new/86fbb9053dcb88310a940670a5a80c6f0c9af9cd/'
                  'reports/evidence/phase3B6_2_3_1_0/hist_000300_20040101_20261127.json')
CSI_NEW = RAW + 'C00l70/etf-Hamburger/5f1a2fbdabc30430702019ddde829ea4a79ca9ab/hs300_index_120d.csv'
NIFTY = RAW + ('PriyamSrivastava1507/Nifty50-Trend-Predictor/f892070c5b5b614f4184557e6b243508216ae022/'
               'Nifty-50-Trend-Predictor/content/nifty.csv')
ARCHIVE = RAW + 'TerryJDeveau/ratesplot/d4c4c7ef9e37a47d0aaf4eeed2cdfefbcffae3ab/ratesplot/data/'
BUND = RAW + 'NicoWob/bund-curve/d504eb754b7e397a979a3757a0dcca940a11c5a4/data/bundesbank_curve/'
BBSSY = RAW + 'poctave/gas-bund-curve/51f2fe11001e19edb531f1ccfdde3f0b813bc9d6/data/raw/'


@lru_cache
def venue_clock(venue, zone, extra):
    calendar = xc.get_calendar(venue, start='2000-01-01', end='2026-12-31')
    times = calendar.schedule['close'].dt.tz_convert(zone) + pd.Timedelta(minutes=extra)
    return times.dt.strftime('%H:%M')


def bell(venue, dates, zone, standard, extra=0):
    backup = (pd.Timestamp('2000-01-01 ' + standard) + pd.Timedelta(minutes=extra)).strftime('%H:%M')
    return venue_clock(venue, zone, extra).reindex(dates).fillna(backup)


def topix():
    archive = pd.read_csv(BytesIO(github(TOPIX[0])), index_col='Date', parse_dates=True)
    archive.columns = archive.columns.str.lower()
    archive = session_frame(archive[PRICES])
    sn = json.loads(github(TOPIX[1]))
    if sn['symbol'] != '998405.T':
        raise ValueError('Wrong TOPIX symbol')
    current = pd.DataFrame(sn['records']).set_index('observation_date')
    current.index = pd.to_datetime(current.index)
    current = session_frame(current)
    check('TOPIX', 'JPX archive', 'Yahoo Japan snapshot', archive.close, current.close, min_n=800, limit=.01)
    return pd.concat([archive, current.loc[current.index > archive.index.max()]])


def csi():
    """CSI launch onward, no pre-launch backcast and no ETF substitution."""
    def history(path):
        frame = pd.read_csv(BytesIO(github(CSI + path)), dtype={'date': str})
        frame.index = pd.to_datetime(frame.pop('date'), format='%Y%m%d')
        return frame.close.sort_index().loc['2005-04-08':END]
    closing = history('csi000300.csv')
    mirror = history('txsh000300.csv')
    check('CSI300', 'CSI 000300 archive', 'Tencent SH000300 archive', closing, mirror, min_n=1000, limit=.1)
    doc = json.loads(github(CSI_FULL))
    hist = pd.DataFrame(doc['data'])
    if not doc['success'] or set(hist.indexCode) != {'000300'} or set(hist.indexNameEn) != {'CSI 300'}:
        raise ValueError('CSI archive identity')
    hist.index = pd.to_datetime(hist.tradeDate, format='%Y%m%d')
    old = session_frame(hist[PRICES].loc['2005-04-08':])
    new = pd.read_csv(BytesIO(github(CSI_NEW)), dtype={'指数代码': str}, index_col='日期', parse_dates=True)
    if set(new['指数代码']) != {'000300'} or set(new['指数名称']) != {'沪深300'}:
        raise ValueError('CSI300 identity')
    new = new.rename(columns={'收盘': 'close', '开盘': 'open', '最高': 'high', '最低': 'low'})
    new = session_frame(new[PRICES])
    check('CSI300', 'CSI publisher', 'Current daily candles', old.close, new.close, min_n=80, limit=.1)
    if len(old.loc[new.index.min():].index.difference(new.index)):
        raise ValueError('Missing CSI sessions')
    bars = pd.concat([old.loc[old.index < new.index.min()], new])
    check('CSI300', 'CSI publisher and current', 'Tencent SH000300', bars.close, mirror, min_n=1800, limit=.1)
    return bars


def nifty(data):
    earlier = pd.read_csv(BytesIO(github(NIFTY)), index_col='Date', na_values='-')
    if set(earlier['Index Name']) != {'NIFTY 50'}:
        raise ValueError('Nifty 50 identity')
    earlier.index = pd.to_datetime(earlier.index, format='%d %b %Y')
    earlier.columns = earlier.columns.str.lower()
    earlier = session_frame(earlier)
    check('NIFTY', 'NIFTY50 archive', 'Yahoo ^NSEI', earlier.close, data.close, min_n=2000, limit=.1)
    return pd.concat([earlier.loc[earlier.index < data.index.min()], data])


def indices():
    for name, (ticker, cc, zone, venue, regular, extra) in INDICES.items():
        if name == 'TOPIX':
            data = topix()
            basis = 'TOPIX OHLC archive and Yahoo Japan 998405.T close'
        elif name == 'CSI300':
            data = csi()
            basis = 'CSI 000300 with matched index OHLC where available'
        else:
            data = daily_yahoo(ticker)
            basis = 'Yahoo ' + ticker
            if name == 'NIFTY':
                data = nifty(data)
                basis = 'Nifty50 archive and ' + basis
            if name == 'ASX200':
                data = data.loc[analogs._FLOORS[name]:]
        times = bell(venue, data.index, zone, regular, extra)
        # The 2026 SGX half-day has a noon close, not a normal 17:00 finish.
        if name == 'STI':
            times.loc[times.index == END] = '12:10'
        data = stamp(data, basis, zone, times)
        if name == 'TOPIX':
            data.loc[data.index > '2026-09-15', 'source'] = 'Yahoo Japan 998405.T close'
            data.loc[data.index <= '2026-09-15', 'source'] = 'TOPIX OHLC archive'
        elif name == 'CSI300':
            data.loc[data.index < '2026-07-03', 'source'] = 'CSI 000300 historical archive'
            data.loc[data.index >= '2026-07-03', 'source'] = 'HS300 000300 current archive'
        elif name == 'NIFTY':
            data.loc[data.index < '2007-09-17', 'source'] = 'Nifty50 archive'
            data.loc[data.index >= '2007-09-17', 'source'] = 'Yahoo ^NSEI'
        finish(name, 'vol' if name == 'VIX' else 'equity', cc, data, basis)


def german(n):
    benchmark = {2: 'A610.000000WT0202', 10: 'A630.000000WT1010'}[n]
    curve_url = BUND + f'zero_{n:02d}y.csv'
    issue_url = BBSSY + f'bbk_bund_{n}y_BBSSY.D.REN.EUR.{benchmark}.A.csv'
    def decode(url, tag, delimiter, decimal):
        raw = github(url)
        if tag not in raw.splitlines()[0].decode() or b'prozent' not in raw[:1700].lower():
            raise ValueError('Bund series key or scale')
        data = pd.read_csv(BytesIO(raw), skiprows=9, header=None, usecols=[0, 1], index_col=0,
                           parse_dates=True, sep=delimiter, decimal=decimal, na_values='.')
        return (data[1].dropna().astype(float)*100).round(7)
    zero = decode(curve_url, f'BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{n:02d}XX.', ';', ',')
    issue = decode(issue_url, 'BBSSY.D.REN.EUR.' + benchmark, ',', '.')
    key = f'BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{n:02d}XX.R.A.A._Z._Z.A'
    current = rates_archive('bbk/'+key+'.csv', ('Deutsche Bundesbank', 'in percent',
                            key.removeprefix('BBSIS.'), f'{n}.0 years'))
    check(f'DE{n}Y', 'BBSIS zero', 'Earlier BBSIS mirror', current, zero, bp=True, min_n=6000, limit=0)
    if not current.reindex(zero.index).eq(zero).all():
        raise ValueError('Bundesbank snapshots differ')
    check(f'DE{n}Y', 'BBSIS zero', 'BBSSY current issue', current, issue, bp=True, min_n=2000, limit=30)
    return current


def rates_archive(path, tags):
    raw = github(ARCHIVE + path)
    header = raw[:800].decode()
    if not all(tag in header for tag in tags):
        raise ValueError('Mismatched archived series ' + path)
    x = pd.read_csv(BytesIO(raw), index_col='date', parse_dates=True, comment='#')
    return (x.value*100).round(7).sort_index().loc[:END]


def published_gilt(calculated):
    """IADB series IUDMNPY is the BoE 10-year nominal par yield. Compare
    with both an independent download of the same key and the curve fit.
    """
    url = 'https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?' + urlencode({
        'csv.x': 'yes', 'Datefrom': '01/Jan/2000', 'Dateto': '24/Dec/2026',
        'SeriesCodes': 'IUDMNPY', 'CSVF': 'TN', 'UsingCodes': 'Y'})
    raw = pd.read_csv(BytesIO(fetch.get(url, timeout=120)), index_col='DATE', na_values='..')
    raw.index = pd.to_datetime(raw.index, format='%d %b %Y')
    direct = (raw.IUDMNPY.dropna()*100).round(7).sort_index().loc[START:END]
    backup = rates_archive('boe/IUDMNPY.csv', ('Bank of England', 'IUDMNPY', 'nominal par yield, 10 years'))
    check('GB10Y', 'BoE IUDMNPY', 'IADB mirror', direct, backup, bp=True, min_n=6500, limit=0)
    if not backup.reindex(direct.index).eq(direct).all():
        raise ValueError('BoE snapshots differ')
    check('GB10Y', 'BoE IUDMNPY', 'Reconstructed semiannual par', direct, calculated,
          bp=True, min_n=6500, limit=5)
    return direct


def publication_lag(dates, cc):
    """Known publisher calendar, no substitution of the next observed price."""
    days = dates.to_numpy(dtype='datetime64[D]')
    holidays = {d for year in range(1999, 2028) for d in rates._closed(cc, year)}
    cal = np.busdaycalendar(holidays=np.array(sorted(holidays), dtype='datetime64[D]'))
    if cc == 'AU':
        # Weekly RBA F2 with a two-business-day data lag. Allow a later
        # release on a public holiday rather than bring it forward.
        earliest = np.busday_offset(days, 2, roll='forward', busdaycal=cal)
        friday = np.busday_offset(earliest, 0, roll='forward', weekmask='0000100')
        pub = np.busday_offset(friday, 0, roll='forward', busdaycal=cal)
    else:
        # The BoE database par series has stated observation dates. It
        # appeared later than the curve workbooks in December snapshots.
        pub = np.busday_offset(days, 2 if cc == 'UK' else 1, roll='forward', busdaycal=cal)
    return (pub-days).astype(int)


def yields():
    get = lambda url: BytesIO(fetch.get(url, timeout=120))
    treasury = rates._us(get, END.date())
    for n, ticker in ((2, None), (5, '^FVX'), (10, '^TNX'), (30, '^TYX')):
        name = f'US{n}Y'
        official = (treasury[n]*100).round(7)
        if n == 2:
            basis = 'US Treasury par, H.15 cross-check'
            data = session_frame(official.to_frame('close'))
            early = bell('XNYS', data.index, NY, '16:00').eq('13:00')
            data = stamp(data, basis, NY, np.where(early, '14:00', '15:30'), 0, '18:00')
        else:
            basis = 'Cboe yield index via Yahoo ' + ticker
            data = daily_yahoo(ticker, negative_ok=True)
            if n == 30:
                # The index remains quoted while 30-year Treasury par
                # issuance is suspended, with a shortening underlying.
                data = data.loc[~data.index.to_series().between('2002-02-19', '2006-02-08')]
            data[PRICES] = (data[PRICES]*100).round(7)
            check(name, ticker, 'Treasury par', data.close, official, bp=True, min_n=5000, limit=2)
            early = bell('XNYS', data.index, NY, '16:00').eq('13:00')
            data = stamp(data, basis, NY, np.where(early, '15:00', '16:00'))
        finish(name, 'rates', 'US', data, basis)
    for n in (2, 10):
        x = session_frame(german(n).to_frame('close'))
        basis = 'Bundesbank BBSIS fitted Federal zero'
        finish(f'DE{n}Y', 'rates', 'DE', stamp(x, basis, BERLIN, '12:00',
                                              publication_lag(x.index, 'DE'), '17:00'), basis)
    for cc, reader, tenor, basis, publish in (
        ('UK', rates._uk, 'par', 'BoE IUDMNPY nominal par', '18:00'),
        ('JP', rates._jp, 10, 'Japan MoF JGB constant maturity', '10:00'),
        ('AU', rates._au, 10, 'RBA F2 weekly FCMYGBAG10D', '15:00'),
    ):
        country = 'GB' if cc == 'UK' else cc
        series = (reader(get, END.date())[tenor]*100).round(7)
        if cc == 'UK':
            series = published_gilt(series)
        x = session_frame(series.to_frame('close'))
        zone, minutes = rates.CLOSE[cc]
        clock = f'{minutes // 60:02d}:{minutes % 60:02d}'
        finish(country+'10Y', 'rates', country,
               stamp(x, basis, zone, clock, publication_lag(x.index, cc), publish), basis)
