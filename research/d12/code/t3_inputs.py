"""Thailand customs calendars and market clocks. Shared markets come from common.py."""
from calendar import month_abbr
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
from hashlib import sha256
from io import TextIOWrapper
import json
import re
import time
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, CODE, END, NY, TABLES, WORK, fetch
from common import CHECK, hourly, us

MIN = pd.Timedelta(minutes=1)
HOUR = pd.Timedelta(hours=1)
PINS = pd.read_csv(CODE/'t3_sources.csv').set_index('file',verify_integrity=True)
NEWS = 't3_public_news.json'


def source(name):
    pin = PINS.loc[name]
    # Reuse the coordinator's copy of the same public release archive where present.
    if name == NEWS:
        p = WORK/'t1/q4'
        if p.is_file() and sha256(p.read_bytes()).hexdigest() == pin.sha256:
            return p
    for attempt in range(5):
        try:
            return fetch(name, pin.url, pin.sha256)
        except ValueError as exc:
            if 'HTTP 503' not in str(exc) or attempt == 4:
                raise
            time.sleep(2+attempt)


def save(df, label):
    df.to_csv(TABLES/f't3_{label}.csv', index=False, float_format='%.9g')


def calendar():
    """Use the C03 Investing UTC+8 clock and explicit release-date observations."""
    rows = []
    for year in range(2007,2027):
        name = f't3_xau{year}.csv'
        q = pd.read_csv(source(name),low_memory=False)
        q = q[q['Cur.'].eq('THB') & q.Event.str.contains('Custom-Based Trade Data',na=False)]
        for _,r in q.iterrows():
            if pd.isna(r.Actual) or pd.isna(r.Forecast):
                continue
            stamp = pd.Timestamp(r.Date+' '+r.Time,tz='Asia/Singapore').tz_convert('UTC')
            assert stamp.day != 1 or stamp.hour != 9  # 17:00 first-of-month backfills
            period = pd.Timestamp(r.Date).to_period('M')-1
            m = re.search(r'\(([A-Z][a-z]{2})\)$',r.Event)
            if m and m[1]!=month_abbr[period.month]:
                assert r.Date in ('2022-03-01','2023-03-02')
                period -= 1
            assert (m and m[1]==month_abbr[period.month]) or r.Date=='2020-03-23'
            assert r.Actual.endswith('B') and r.Forecast.endswith('B')
            rows.append((str(period),stamp,float(r.Actual[:-1]),float(r.Forecast[:-1]),name,r.Date))
    assert len(rows) == 126
    before, after = [json.loads(source(name).read_text()) for name in ('tv.json','tv_current.json')]
    t = [pd.Timestamp(x['fetched'], unit='s',tz='UTC') for x in (before, after)]
    flags = {e['id']:e for e in before['events']}
    for e in after['events']:
        if not (e['country']=='TH' and e['title']=='Balance of Trade'
                and e['actual'] is not None and e['forecast'] is not None):
            continue
        assert e['source']=='MOC' and e['indicator']=='Customs-Based Trade Data*'
        assert (e['scale'],e['unit']) == ('B','$')
        when = pd.Timestamp(e['date'])
        if when == rows[-1][1]:  # 25 Jun overlap, retain Investing for the calendar run
            assert e['actual']==rows[-1][2] and e['forecast']==-6.12 and rows[-1][3]==-6.60
            continue
        previous = flags[e['id']]
        assert e['date']==previous['date'] and e['forecast']==previous['forecast']
        if when.date()==END.date():
            assert t[0]<when<t[1] and previous['actual'] is None
        period = e['referenceDate'][:7]
        rows.append((period,when,e['actual'],e['forecast'],'tv_current.json',e['id']))
    panel = pd.DataFrame(rows,columns=['month','release_utc','actual_bn','consensus_bn','file','locator'])
    assert len(panel)==132 and panel.release_utc.is_monotonic_increasing
    assert panel.month.is_unique and panel.release_utc.is_unique
    assert panel.release_utc.dt.weekday.lt(5).all()
    panel['day'] = panel.release_utc.dt.tz_localize(None).dt.normalize()
    panel['error_bn'] = (panel.actual_bn-panel.consensus_bn).round(6)
    panel['prior_n'] = np.arange(len(panel))
    panel['prior_sd_bn'] = panel.error_bn.shift().expanding(min_periods=2).std()
    z = panel['z'] = panel.error_bn / panel.prior_sd_bn.replace(0,np.nan)
    deficit = panel.actual_bn.lt(0)
    panel['group'] = np.select([z.isna(),z.abs()<1,deficit & (z<=-1),deficit & (z>=1),z<=-1],
        ['Warm-up','Ordinary','Larger deficit','Smaller deficit','Non-deficit miss'],
        default='Non-deficit beat')
    return panel


def trade_history(panel):
    """Record lows from the total, world-partner series. Revisions do not change release surprises."""
    latest = json.loads(source('t3_release.json').read_text())
    assert latest['label']=='2026-10' and latest['backfill_complete']
    raw = json.loads(gzip.open(source('t3_store.json.gz')).read())
    for name,key in [('sum','value_usd_import'),('imp:2709','value_usd'),('imp:2710','value_usd')]:
        partial = raw[name+':2026-11']
        assert len(partial)>0 and all(float(r[key])==0 for r in partial)
    del raw
    m = pd.read_csv(source('t3_trade_th.csv'),parse_dates=['date'])
    m = m[(m.partner=='WLD') & (m['product']=='TOTAL') & (m.economy=='TH')]
    assert m.unit.eq('USD million').all()
    totals = m.pivot(index='date',columns='flow',values='usd_mn')/1000
    assert totals.index.equals(pd.date_range('1991-01','2026-10',freq='MS'))
    assert totals.notna().all().all()
    balance = totals.exports-totals.imports
    balance.at[pd.Timestamp('2026-11-01')] = panel.actual_bn.iloc[-1]
    assert balance.iloc[-2].round(2)==panel.actual_bn.iloc[-2]
    low = balance.cummin().shift()
    new = (balance<low) & (balance<0)
    out = pd.DataFrame({'month':balance.index.strftime('%Y-%m'),'balance_bn':balance,
                        'previous_record_bn':low,'new_record':new.astype('boolean'),'next_month_bn':balance.shift(-1)})
    out['narrowed'] = (out.next_month_bn>balance).astype(int).where(out.next_month_bn.notna())
    out['vintage'] = 'MOC WLD TOTAL, 23 Dec extract'
    out.loc[out.index[-1],'vintage']='MOC headline, 25 Dec'
    out.loc[out.index[0],'new_record']=pd.NA
    out=out[balance<0].copy()
    recent=out[out.new_record.eq(True)].tail(10)
    assert len(recent)==10 and recent.narrowed.count()==9
    save(recent,'records')
    save(out,'deficits')
    print('narrowing',recent.narrowed.sum(),recent.narrowed.count(),out.narrowed.sum(),out.narrowed.count())
    reports = {r['id']:r for r in json.loads(source(NEWS).read_text())}
    for key in ('9dcbc063111fd8592f85','b1997b7243ca25d3db85'):
        report=reports[key]
        assert report['time'].startswith('2026-12-25') and '泰国' in report['content']
        assert all(x in report['content'] for x in ['104%','68.1%','93%','65.5%'])
    assert '99.9亿美元' in reports['9dcbc063111fd8592f85']['content']
    assert '111.0亿美元' in reports['b44fa5149788ee6847f9']['content'].replace(' ','')
    news=reports['aac75f5499cc8ce23560']
    assert all(x in news['content'] for x in ['505亿美元','357亿美元','68.1%'])
    imp = next(e for e in json.loads(source('tv_current.json').read_text())['events']
               if e['id']=='1001701393202')
    assert imp['actual']==68.1 and imp['referenceDate'].startswith('2026-11')
    print('Approximate import increase USD bn',50.5-50.5/(1+imp['actual']/100))


def minute_data():
    """OANDA candles, UTC start, to November. Yahoo 5m opens in December."""
    prices=[]
    for name in PINS.index[PINS.index.str.startswith('t3_OANDA_')]:
        data=pd.read_parquet(source(name),columns=['time','close'])
        data.index=pd.to_datetime(data.time,unit='s',utc=True)+MIN
        prices.append(data.close)
    old=pd.concat(prices).sort_index()
    assert old.index.is_unique and old.notna().all()
    recent=hourly('THB=X',interval='5m',start='2026-10-29').close.round(5).tz_convert('UTC').copy()
    recent.index+=5*MIN
    last=recent.tz_convert(NY).loc['2026-12-25 05:10':'2026-12-25 17:00']
    assert last.index.equals(pd.date_range('2026-12-25 05:10','2026-12-25 17:00',freq='5min',tz=NY))
    assert last.eq(34.02).all() and recent.loc['2026-12-25 10:05']!=34.02
    px=pd.concat([old,recent.loc['2026-12-01':'2026-12-25 22:00']])
    return px


def dollar_data():
    from common import dxy_hourly
    x=dxy_hourly().tz_convert('UTC').round(3).copy()
    x=x[(x.index.minute==0)]
    x.index+=HOUR
    clips=[]
    for name in PINS.index[PINS.index.str.startswith('K_dxy_15m')]:
        data=pd.read_csv(source(name),index_col=0,parse_dates=[0]).tz_convert('UTC')
        data.index+=15*MIN
        clips.append(data.Close.round(3).iloc[:-1])  # drop possible unfinished final candle
    y=hourly('DX-Y.NYB',interval='5m',start='2026-10-29').close.tz_convert('UTC').round(3).copy()
    y.index+=5*MIN
    clips.append(y)
    # Join by bar end, never substitute a later mark for a missing pre-release quote.
    data=pd.concat(clips).sort_index()
    grouped=data.groupby(level=0)
    assert (grouped.max()-grouped.min()).max()<.002
    return data[~data.index.duplicated()].combine_first(x).sort_index()


def tail_checks(thb,dxy):
    # DXY holidays are not replaced. The CFTC TFF archives have no baht contract.
    q=pd.DataFrame({'USDTHB_17NY':thb,'DXY_daily':dxy,'US2Y_pct':us()['2y']}).reindex(CHECK)
    assert q.USDTHB_17NY.notna().all() and q.iloc[:3].notna().all().all()
    assert q.iloc[3,1:].isna().all()
    q['note']=['observed','observed','DXY early close','USDTHB flat from 05:10 NY. US holiday']
    save(q.round(5).rename_axis('date').reset_index(),'tail')
    for year in range(2014,2027):
        with ZipFile(CACHE/f'tff{year}.zip') as z:
            with TextIOWrapper(z.open(z.namelist()[0]),encoding='latin-1') as f:
                assert not any(re.search('THAI|BAHT|THB',r['Market_and_Exchange_Names'],re.I)
                               for r in csv.DictReader(f))


def acquire():
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(source,PINS.index))
