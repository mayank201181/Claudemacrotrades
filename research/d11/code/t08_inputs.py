"""Public USDJPY intraday inputs. Shared sources supply the daily controls and MoF."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import csv
import json
import re
import time
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from sources import CACHE, CODE, END, NY, WORK

ROOT = WORK / 't08'
ROOT.mkdir(exist_ok=True)
VENDOR = 'https://raw.githubusercontent.com/bunqii/OANDA_USDJPY_USDJPY/4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5/1/'
RECEIPTS = {}


def get(name, url):
    """Re-use downloaded public files and verify the original content hash."""
    assert Path(name).name == name
    assert url.startswith('https://') and urlsplit(url).hostname in {
        'raw.githubusercontent.com', 'www.bis.org', 'www.rba.gov.au', 'www.mof.go.jp'}
    path = ROOT / name
    meta = path.with_suffix(path.suffix+'.meta')
    if not path.exists():
        for delay in (0, 2, 5):
            if delay:
                time.sleep(delay)
            r = requests.get(url, allow_redirects=False, timeout=75,
                             headers={'User-Agent': 'D11-public-research/1.0'})
            if r.status_code != 503 or r.headers.get('Retry-After') not in ('0', None):
                break
        if r.status_code != 200:
            raise ValueError((name, r.status_code))
        path.write_bytes(r.content)
        meta.write_text(json.dumps(dict(file=name,url=url,sha256=sha256(r.content).hexdigest(),
                        fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
    receipt = json.loads(meta.read_text())
    assert receipt['url'] == url and receipt['sha256'] == sha256(path.read_bytes()).hexdigest()
    RECEIPTS[name] = receipt
    return path


def minute_month(m):
    end = m + pd.offsets.MonthEnd()
    key = f'OANDA_USDJPY_USDJPY_1_{m:%Y-%m-%d}_to_{end:%Y-%m-%d}.parquet'
    return get(f'{m:%Y-%m}.parquet', VENDOR+key)


def acquire():
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(minute_month,pd.date_range('2005-01-01','2026-12-01',freq='MS')))


# D10b early.py and C12 early_fx.py. The thin early archive holds isolated
# daily OHLC at the dated Sunday–Thursday open. It cannot identify an hour.
def qhs():
    import struct
    import zstandard as zstd
    from io import BytesIO
    from sources import read_git, PINS
    pins = pd.read_csv(BytesIO(read_git(PINS['d10b'],'research/d10b/code/sources.csv'))).set_index('file')

    def read(name):
        row = pins.loc[name]
        if (CACHE/name).exists():
            blob = (CACHE/name).read_bytes()
            RECEIPTS[name] = json.loads((CACHE/(name+'.meta')).read_text())
        else:
            blob = get(name,row.url).read_bytes()
        assert sha256(blob).hexdigest() == row.sha256
        return blob

    data = read('qhs_USDJPY.qhs4')
    header = read('qhs_xquotes_dictionary_candles.hpp').decode()
    dictionary = bytes(int(c, 16) for c in re.findall(r'0x([0-9A-Fa-f]{2})',header))
    assert len(dictionary)==102400
    reader = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    offset, = struct.unpack_from('<I', data)
    n, = struct.unpack_from('<I', data, offset)
    assert offset+8+n*10 == len(data)
    rows=[]
    for day,size,start in struct.iter_unpack('<HII', data[offset+4:-4]):
        d = pd.Timestamp(day+1, unit='D')
        if not 1993 <= d.year <= 1998:
            continue
        assert start >= 4 and start+size<=offset
        raw = np.frombuffer(reader.decompress(data[start:start+size]), dtype='<u4').reshape(1440,4)
        slots = np.flatnonzero(raw[:,3] > 0)
        if len(slots)==1 and slots[0] in (1320,1380):
            rows.append((d,*raw[slots[0],1:4]))
    out=pd.DataFrame(rows,columns=['date','high','low','close']).set_index('date') / 100000
    assert out.index.is_unique
    return out.assign(feed='QHS daily')


def group_quotes(bars, stamp):
    """17 NY end. Use timestamp of the first print of each extreme. No future bars."""
    f = bars[['high','low','close']].copy()
    f.index = pd.DatetimeIndex(stamp)
    assert f.index.is_monotonic_increasing and f.index.is_unique
    f['at'] = f.index
    session = (f.index+pd.Timedelta(hours=7)).normalize()
    g = f.groupby(session)
    out = g.agg(high=('high','max'),low=('low','min'),close=('close','last'),
                last=('at','max'), ticks=('at','size'),ht=('high','idxmax'),lt=('low','idxmin'))
    # The open and opposite extreme in the extreme bar have ambiguous order.
    # Use the close of that bar and the ranges of strictly later bars.
    low_time = out['lt'].reindex(session).to_numpy()
    high_time = out['ht'].reindex(session).to_numpy()
    post_low = f.high.where(f.index > low_time, f.close.where(f.index == low_time))
    post_high = f.low.where(f.index > high_time, f.close.where(f.index == high_time))
    out['post_low_high'] = post_low.groupby(session).max()
    out['post_high_low'] = post_high.groupby(session).min()
    assert out.post_low_high.ge(out.close).all() and out.post_high_low.le(out.close).all()
    return out.loc[out.index.weekday<5]


def intraday():
    """D10b MT5 1999–2004, then OANDA, then current Yahoo hourly indications."""
    parts = []
    for year in range(1999,2005):
        b = pd.read_csv(CACHE/f'USDJPY_PS_M1_{year}.csv.gz',usecols=['ts','high','low','close','tick_volume'])
        assert b.tick_volume.gt(0).all()
        t = pd.to_datetime(b.ts,unit='s')-pd.Timedelta(hours=7)
        parts.append(group_quotes(b,t))
    mt = pd.concat(parts).assign(feed='MT5 minute')
    assert mt.index.is_unique

    # Monthly downloads are UTC partitions. Aggregate overlapping NY dates only after
    # assembling their pieces, including the late December open for a January session.
    items = acquire()
    batches=[]
    for i in range(0,len(items),12):
        files=items[max(0,i-1):i+13]
        b=pd.concat([pd.read_parquet(path,columns=['time','high','low','close']) for path in files],
                    ignore_index=True)
        t=pd.to_datetime(b.time,unit='s',utc=True).dt.tz_convert(NY).dt.tz_localize(None)
        panel=group_quotes(b,t)
        batches.append(panel.loc[panel.index.year==int(items[i].stem[:4])])
    oa=pd.concat(batches).assign(feed='OANDA minute')
    assert oa.index.is_unique
    from markets import ohlc
    daily=ohlc('USDJPY').loc['2005':'2026-11']
    ck=(daily[['high','low','close']]-oa[['high','low','close']]).abs()
    # Last November minute file ends at 02:50 NY. Use the independent daily
    # aggregation for this date. Reconcile all other sessions before use.
    assert (ck.loc[:'2026-11-27'].max()<1e-9).all()
    assert daily.loc['2026-11-30','high']>oa.loc['2026-11-30','high']
    cols=['high','low','close']
    oa.loc['2026-11-30',cols]=daily.loc['2026-11-30',cols]
    oa.loc['2026-11-30',['last','ticks','ht','lt','feed']]=[pd.NaT,np.nan,pd.NaT,pd.NaT,'OANDA daily']
    assert pd.Timestamp('2019-01-03') in oa.index
    assert oa.loc['2019-01-03','lt']==pd.Timestamp('2019-01-02 17:36')

    y=json.loads((CACHE/'USDJPY.json').read_bytes())['chart']['result'][0]
    assert y['meta']['symbol']=='JPY=X' and y['meta']['dataGranularity']=='1h'
    t=pd.to_datetime(y['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    q=pd.DataFrame(y['indicators']['quote'][0],index=t)
    q=q[(q.index>=pd.Timestamp('2026-11-30 17:00')) & (q.index<END+pd.Timedelta(hours=17))]
    q=q[(q.index+pd.Timedelta(hours=7)).weekday<5]
    assert not q[['high','low','close']].isna().any().any()
    latest=group_quotes(q,q.index).assign(feed='Yahoo hour')
    assert latest.index.equals(pd.bdate_range('2026-12-01',END))
    assert latest.loc['2026-12-22':].ticks.eq(24).all()
    assert latest['last'].dt.hour.eq(16).all()
    assert ((latest.close/oa.close-1).abs().dropna()<.001).all()
    # 7, 14 and 21 Dec have only 22 hourly bars. The close is available.
    # Substitute a complete minute session on the 7th where one exists.
    assert latest.index[latest.ticks.lt(24)].day.tolist()==[7,14,21]
    latest.loc['2026-12-07']=oa.loc['2026-12-07']
    return pd.concat([mt,oa.loc[:'2026-11'],latest])


def calendar():
    dates=pd.bdate_range('1993-01-01',END)
    dates=dates[~dates.strftime('%m-%d').isin(['12-25','01-01'])]
    # D10b broker closures, checked against the OANDA daily file.
    return dates.difference(pd.to_datetime(['2016-12-26','2017-01-02','2022-12-26']))


def panel():
    q=qhs()
    early = pd.read_csv(CACHE/'jpy_old.csv',parse_dates=['Date'],index_col='Date')
    early=early.rename(columns=str.lower)[['high','low','close']].round(3)
    from markets import h10
    noon=h10('JA')
    # Same-label winter archive. Verify against a dated, independent intraday mark.
    valid=early.high.gt(early.low)&early.close.between(early.low,early.high)
    winter=early[valid & early.index.month.isin([11,12,1,2,3])]
    sample=winter.loc[:'1998']
    inside=[noon.reindex(sample.index).between(sample.low.shift(k),sample.high.shift(k)).sum()
            for k in (-1,0,1)]
    assert inside[1]>max(inside[0],inside[2])
    # The four truncated summer MT5 sessions fall in Sunday–Thursday Yahoo runs.
    # Move their labels forward a calendar day and check H.10 on the resulting date.
    wall=pd.to_datetime(['1999-05-28','1999-09-03','1999-10-01','2004-08-25'])
    summer=early.reindex(wall-pd.Timedelta(days=1)).set_axis(wall)
    assert noon.reindex(wall).between(summer.low,summer.high).all()
    proxy=pd.concat([winter,summer]).assign(feed='Yahoo daily proxy')
    aug=intraday()
    result=pd.concat([q,aug]).reindex(calendar())
    result.index.name='date'
    valid=result.high.gt(result.low)&result.close.between(result.low,result.high)
    # OANDA holiday hours can end at 13–14 NY. Their bars reconcile to the
    # complete OANDA daily file. Treat truncated MT5 prints differently.
    bad=~valid | (result.feed.eq('MT5 minute')&result['last'].dt.hour.lt(16))
    fill=proxy.index.intersection(result.index[bad])
    result.loc[bad,['high','low','close','ht','lt','feed','post_low_high','post_high_low']]=np.nan
    result.loc[fill,['high','low','close','feed']]=proxy.loc[fill].values
    result.loc[fill,['last','ticks']]=[pd.NaT,np.nan]
    short=result.feed.eq('Yahoo hour') & result.ticks.ne(24)
    result.loc[short,['high','low','ht','lt']]=[np.nan,np.nan,pd.NaT,pd.NaT]
    result.loc[short,['post_low_high','post_high_low']] = np.nan
    # Fill the remaining December gaps in QHS, before Yahoo begins. Verify the
    # Investing.com daily date convention independently against H.10.
    old=pd.read_csv(CACHE/'jpy_investing.csv',parse_dates=['Date'],index_col='Date',
                    date_format='%m/%d/%Y').sort_index()
    old=old.rename(columns={'High':'high','Low':'low','Price':'close'})
    old=old.reindex(result.loc[:'1995'].index)[['high','low','close']]
    assert old.high.gt(old.low).all() and old.close.between(old.low,old.high).all()
    hits=[noon.reindex(old.index).between(old.low.shift(k),old.high.shift(k)).sum()
          for k in (-1,0,1)]
    assert hits[1]>max(hits[0],hits[2])
    missing=result.close.isna()
    assert result.index[missing].max()<=pd.Timestamp('1995-12-29')
    result.loc[missing,old.columns]=old.reindex(result.index[missing]).values
    result.loc[missing,'feed']='Investing daily proxy'
    assert result.close.notna().all()
    assert result.loc[:'2026-12-11',['low','high']].notna().all().all()
    assert result.loc['2026-12-22':,['high','low','close']].notna().all().all()
    return result


RBA = 'https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html'
MOF = 'https://www.mof.go.jp/public_relations/conference/'
OLD = 'https://raw.githubusercontent.com/mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/'
FJ = ('https://raw.githubusercontent.com/bruce851117/mh-archive-pipeline/'
      '9909c15743d1e07cebefbc0e17a92a0c844bd118/data/archive/2026/12/2026-12-24.json')


def official():
    """Calendar dates from the MoF. Amounts in JPY 100m. No headline inference."""
    with open(CACHE/'mof_intervention.csv',encoding='cp932') as f:
        data=list(csv.reader(f))
    assert any(r[3]=='July - September 2026' for r in data)
    rows=[]
    for r in data[14:]:
        if r[3].isdigit():
            year=int(r[3])
        if r[4]:
            month=datetime.strptime(r[4][:3],'%b').month
        if r[5].isdigit():
            day=pd.Timestamp(year,month,int(r[5]))
            if day>=pd.Timestamp('1995-12-24') and (day.strftime('%m%d')>='1224' or day.strftime('%m%d')<='0105'):
                assert 'Japanese yen' in r[8]
                side='buy' if 'Japanese yen (bought)' in r[8] else 'sell'
                rows.append([day.strftime('%Y-%m-%d'),side,int(r[6].replace(',',''))])
    assert len(rows)==8 and all(t[1]=='sell' for t in rows)
    return rows


def warnings():
    """Hand-coded official remarks. Inspect protocol-0 strings only, never unpickle."""
    import pickletools
    from news import headlines
    events=[]
    assert 'market liquidity was seasonably low' in get('rba_flash.html',RBA).read_text()
    early=[
        ('20081228','T27817920081229','Nakagawa flagged alarm over FX moves.'),
        ('20101224','TKF10714120101224','Noda signalled decisive FX action if needed.'),
        ('20101227','TOE6BR01T20101228','Noda flagged one-way FX moves and readiness to act.'),
        ('20111227','T9E7N701Y20111228','Government official signalled continued FX action as appropriate.'),
        ('20120105','T9E7NF04H20120105','Government official flagged close monitoring.'),
        ('20121225','T9N09M01120121225','Abe called for a correction in yen strength.'),
        ('20121228','T9E8LU04B20121228','Aso flagged the risk of renewed yen gains.'),
    ]
    for stamp,ref,description in early:
        name=stamp+'.pkl'
        blob=get(name,OLD+name).read_bytes()
        fields=[str(v) for op,v,_ in pickletools.genops(blob) if op.name=='STRING']
        idx=next(i for i,x in enumerate(fields) if x.endswith('idUS'+ref))
        assert stamp in fields[idx+1] and 'Japan' in fields[idx+2]
        events.append((str(pd.Timestamp(ref[-8:]).date()),description,'Reuters '+ref))

    # Wire metadata dates are publication days. Titles alone do not identify
    # a publication hour or an exact event-to-market lag.
    wires=headlines(r'(?i)Japan.*(yen|currency|forex|intervention|FX)',start='2016-01-01')
    for ref,description in [
        ('20191f6a8c84','Government spokesman called for a firm response to excessive FX moves.'),
        ('1f87f55ed1f5','Top currency official signalled readiness to act against volatility.'),
        ('9090a581925c','Top FX official cautioned against excessive yen swings.'),
        ('7033594fbe3d','Government warned of intervention and a disconnect from fundamentals.')]:
        f=wires[wires.article_id.str.startswith(ref)]
        assert len(f)==1 and f.provider.iloc[0]=='reuters'
        events.append((str(f.publication_day.iloc[0]),description,'Reuters '+ref))
    for day in ('20241224','20241227'):
        url=MOF+'my'+day+'.html'
        doc=get('mofmy'+day+'.html',url).read_text()
        assert '加藤財務大臣' in doc and '行き過ぎた動きに対しては適切な対応' in doc
        events.append((str(pd.Timestamp(day).date()),'Kato flagged one-way moves and a response to excesses.',
                       f'[MoF transcript]({url})'))
    current=json.loads(get('fj24.json',FJ).read_bytes())
    assert any('weak yen' in r['headline'] and 'Ueda' in r['headline'] for r in current)
    assert all(d[5:]>='12-24' or d[5:]<='01-05' for d,_,_ in events)
    return sorted(events)


def receipts():
    """The shared ledger covers MoF, news, Investing, Yahoo, MT5 and OANDA daily."""
    path=CODE/'t08_sources.csv'
    pins=pd.DataFrame(RECEIPTS.values()).sort_values('file').reset_index(drop=True)
    if not path.exists():
        pins.to_csv(path,index=False)
    else:
        columns=['file','url','sha256']
        assert pd.read_csv(path)[columns].equals(pins[columns]),'A topic 8 source changed'
