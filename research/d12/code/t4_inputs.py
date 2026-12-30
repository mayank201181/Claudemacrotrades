"""Hong Kong cash sessions and cross-market marks available before the reopening."""
from concurrent.futures import ThreadPoolExecutor
import json
from zipfile import ZipFile
from csv import DictReader
from io import TextIOWrapper
import re

import exchange_calendars as xc
import holidays
import pandas as pd
import numpy as np

from common import csi, hourly, us, yahoo, END, US_END, CHECK
from sources import CACHE, TABLES, fetch, yf_file

HK = 'Asia/Hong_Kong'
START = pd.Timestamp('2005-01-01')
HA = 'https://raw.githubusercontent.com/lcgr-jg/strategy_library/99c949faa6234d25ffc204fefed100c96b439bf2/cache/HSCEI_Index__PX_LAST.parquet'
OH = ('https://raw.githubusercontent.com/bunqii/OANDA_USDCNH_USDCNH/'
      '28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae/1/OANDA_USDCNH_USDCNH_1_')
AMERICAN = {'FXI':'FXI','KWEB':'KWEB','SOX':'^SOX'}
NAMES = ['FXI','KWEB','CSI300','SOX','USDCNH']


def grid(k):
    return xc.get_calendar(k, start='2003-01-01',end='2026-12-31')


def nonempty(series):
    return series.index[series.notna()]


def hk_cash(cal):
    """The calendar, not a quote sequence with holes removed, determines the sessions."""
    raw = yahoo('^HSCE').loc['2003':, ['open','close']].round(2)
    sessions = cal.sessions_in_range(cal.first_session, END)
    gap = pd.Timestamp('2012-03-19')
    assert sessions.difference(nonempty(raw.close)).tolist() == [gap]
    assert nonempty(raw.close).difference(sessions).empty
    prices = raw.reindex(sessions)
    repair = fetch('t4_hscei.parquet', HA,
                   '8244897b50ba4a1c3457a222a5a8e66478a418cdd7c82a1cc1ee396e9496895f')
    second = pd.read_parquet(repair).set_index('date').value
    delta = (second - prices.close).abs().dropna()
    assert len(delta) == 5376 and delta[delta>.005].index.tolist() == [pd.Timestamp('2016-08-25')]
    assert second.at[gap] == 11036.10 and pd.isna(prices.at[gap,'open'])
    prices.at[gap,'close'] = second.at[gap]
    assert prices.close.notna().all() and prices.open.isna().sum()==1
    assert prices.index[-1]==US_END
    return prices


def fx_month(month):
    day0,day1 = month.start_time.date(),month.end_time.date()
    f = fetch(f't4_{month}.parquet', f'{OH}{day0}_to_{day1}.parquet')
    bars = pd.read_parquet(f, columns=['time','close'])
    bars.index = pd.to_datetime(bars.time, unit='s',utc=True) + pd.Timedelta(minutes=1)
    return bars.close


def cn_quotes():
    """Only clock endpoints enter the calculation. Do not treat missing endpoints as zero."""
    months = pd.period_range('2011-02','2026-12',freq='M')
    with ThreadPoolExecutor(3) as pool:
        x = pd.concat(pool.map(fx_month, months))
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.notna().all()
    x.index = x.index.tz_convert(HK)
    # Dated 5m closes in HK time for the final month. Reconcile both current endpoints
    # to the one-minute archive before using the Christmas afternoon mark.
    def quotes(interval,start):
        b = hourly('USDCNH=X',interval=interval,start=start).close.copy()
        b.index = b.index.tz_convert(HK) + pd.Timedelta(minutes=int(interval[:-1]))
        return b.round(5)
    y = quotes('5m','2026-12-01')
    t = quotes('1m','2026-12-21')
    for stamp in ('2026-12-24 12:10','2026-12-25 16:00'):
        assert pd.notna(y.at[stamp]) and y.at[stamp]==t.at[stamp]
    both = x.index.intersection(y.index)
    assert len(both)>1000 and ((x.loc[both]-y.loc[both]).abs()<.02).sum()>1000
    # No cross-vendor returns in the ordinary-date controls.
    cross = pd.Timestamp('2026-12-01',tz=HK)
    return pd.concat([x[x.index<cross], y[y.index>=cross]]),cross


def inputs():
    hk, ny, sh = map(grid, ('XHKG','XNYS','XSHG'))
    prices = hk_cash(hk)
    assert len(hk.sessions_in_range('2026-12-25','2026-12-27'))==0
    assert hk.is_session('2026-12-28')
    holiday = holidays.HongKong(years=2026, language='en_US')
    assert '2026-12-25' in holiday and '2026-12-28' not in holiday
    calendar = pd.DataFrame(index=pd.date_range('2026-12-22','2026-12-30'))
    for cal, zone in [(hk,HK),(ny,'America/New_York'),(sh,'Asia/Shanghai')]:
        for field in ('open','close'):
            calendar[f'{cal.name}_{field}_local'] = (
                cal.schedule[field].reindex(calendar.index).dt.tz_convert(zone).dt.strftime('%H:%M'))
    calendar=calendar.fillna('closed')
    calendar['HK_public_holiday']=[holiday.get(d,'') for d in calendar.index]
    calendar.rename_axis('date').to_csv(TABLES/'t4_calendar.csv')
    curves = us()['2y']
    panel = {}
    for name,symbol in AMERICAN.items():
        q = yahoo(symbol).loc['2003':].copy()
        sessions = ny.sessions_in_range(max(q.index[0],ny.first_session), US_END)
        assert nonempty(q.close).equals(sessions) and nonempty(q.open).equals(sessions)
        q['factor'] = 1.
        if name in ('FXI','KWEB'):
            data = json.loads(yf_file(symbol).read_text())['chart']['result'][0]
            q['factor'] = np.array(data['indicators']['adjclose'][0]['adjclose']) / q.close
        q = q.reindex(sessions)
        assert q[['open','close','factor']].gt(0).all().all()
        # Preserve fractional-cent ETF marks, including old split-adjusted FXI prices.
        q[['open','close']] = q[['open','close']].round(2 if name=='SOX' else 5)
        panel[name] = q
    cn = csi()
    assert nonempty(cn).equals(sh.sessions_in_range(cn.index.min(),END))
    fx,cross = cn_quotes()
    marks = {'HSCEI close':prices.close, 'HSCEI open':prices.open, 'CSI300':cn,
             'US 2y (%)':curves, **{a:v.close for a,v in panel.items()}}
    assert all(v.reindex(CHECK[:3]).notna().all() for v in marks.values())
    assert all((END in v.index)==(a=='CSI300') for a,v in marks.items())
    check = pd.DataFrame({k:v.reindex(CHECK) for k,v in marks.items()})
    check['USDCNH 16 HKT'] = fx.reindex(CHECK.tz_localize(HK)+pd.Timedelta(hours=16)).values
    assert check['USDCNH 16 HKT'].notna().all()
    check.fillna('closed').rename_axis('date').to_csv(TABLES/'t4_tail.csv')

    # No directly corresponding HSCEI leveraged funds contract in the CFTC futures-only files.
    for p in [CACHE/'back.zip', *sorted(CACHE.glob('tff20*.zip'))]:
        with ZipFile(p) as z, TextIOWrapper(z.open(z.namelist()[0]),encoding='latin1') as f:
            assert not any(re.search('HANG SENG|HSCE|H[- ]SHARE|HONG ?KONG',r['Market_and_Exchange_Names'],re.I)
                           for r in DictReader(f))
    assert len(list(CACHE.glob('tff20*.zip')))==17
    receipts = [*sorted(CACHE.glob('t4_*.meta')),
                *(CACHE/(yf_file(s).name+'.meta') for s in ['^HSCE','000300.SS',*AMERICAN.values()]),
                CACHE/(yf_file('USDCNH=X','5m','2026-12-01').name+'.meta'),
                CACHE/(yf_file('USDCNH=X','1m','2026-12-21').name+'.meta'),
                CACHE/'CSI300.parquet.meta', CACHE/'h15.zip.meta', CACHE/'tsy2026.csv.meta',
                CACHE/'back.zip.meta', *sorted(CACHE.glob('tff20*.zip.meta'))]
    pd.DataFrame(json.loads(p.read_text()) for p in receipts).to_csv(TABLES/'t4_sources.csv',index=False)
    return hk,ny,sh,prices,panel,cn,fx,cross
