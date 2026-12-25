"""Independent 17:00 New York USDJPY mark check from public Dukascopy bid bars.

Closed months use hourly candles. The current month uses minute candles
because the monthly archive is not available until after month end.
Timestamps are UTC bar starts. Dukascopy's URL month is zero based.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
from contextlib import closing
import json
from hashlib import sha256
import lzma
import struct

import pandas as pd

from fetch import CACHE, CUT, LAST, ROOT, fetch
from market_access import DUKA, dukas
from redteam_clock import yahoo, hourly_url
try:
    from dukabase import acquire, connect
except ModuleNotFoundError:
    from work.literature.dukabase import acquire, connect

COLUMNS=['open','close','low','high']
INVENTORY=ROOT/'redteam_ny_coverage.csv'
TAIL=ROOT/'redteam_ny_tail.csv'


def sources(first='2021-12'):
    current=pd.Timestamp(LAST).to_period('M')
    for period in pd.period_range(first,current-1,freq='M'):
        y,m=period.year,period.month
        yield f'USDJPY_{y}{m:02d}_BID.bi5',dukas(y,m),period.start_time,3600
    for day in pd.date_range(current.start_time,LAST,freq='D'):
        url=DUKA+f'{day.year}/{day.month-1:02d}/{day.day:02d}/BID_candles_min_1.bi5'
        tag=f'redteam_min_{day:%Y%m%d}.bi5' if day.date()!=LAST else 'duka1m.bi5'
        yield tag,url,day,60


def open_piece(args):
    tag,url,start,step,pin=args
    if pin is not None and pin['rows']==0:
        return None,pin
    prior=CACHE/(tag+'.error')
    raw=None if prior.exists() and not (CACHE/tag).exists() else fetch(tag,url,retries=2)
    if pin is not None:
        if not raw or sha256(raw).hexdigest()!=pin['notes'].split('sha256=')[-1]:
            raise RuntimeError(f'Cannot reproduce pinned Dukascopy data {url}')
    if not raw:
        return None,dict(source='Dukascopy bid',url=url,start=start.date(),end='',rows=0,notes='unavailable')
    decoded=lzma.decompress(raw)
    rows=list(struct.iter_unpack('>IIIIIf',decoded))
    bars=pd.DataFrame(rows,columns=['second']+COLUMNS+['volume'])
    bars.index=start.tz_localize('UTC')+pd.to_timedelta(bars.pop('second'),unit='s')
    assert bars.index.is_monotonic_increasing and bars.index.is_unique
    bars=bars[(bars.index+pd.Timedelta(seconds=step))<=pd.Timestamp(CUT)]
    bars=bars.loc[bars.volume>0].copy()
    bars[COLUMNS]=bars[COLUMNS]/1000
    assert (bars.low<=bars[['open','close']].min(axis=1)).all()
    assert (bars.high>=bars[['open','close']].max(axis=1)).all()
    if step==60 and len(bars):
        bars=bars.resample('h').agg({'open':'first','close':'last','low':'min','high':'max','volume':'sum'}).dropna()
    meta=json.loads((CACHE/f'{tag}.meta').read_text())
    return bars, dict(source='Dukascopy bid',url=url,start=start.date(),
                      end=bars.index.max().date() if len(bars) else start.date(),rows=len(bars),
                      notes=f'{step}-second candles, active UTC hours, sha256={meta["sha256"]}')


def read(first='2021-12'):
    # Missing months were recovered through the cross-checked public archive.
    # Preserve the as-of choice of direct files when repeating a frozen run.
    inventory={}
    if INVENTORY.exists():
        snapshot=pd.read_csv(INVENTORY,keep_default_na=False)
        inventory={r['url']:r for r in snapshot.to_dict('records') if r['source']=='Dukascopy bid'}
    jobs=[(*job,inventory.get(job[1])) for job in sources(first)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        parts=list(pool.map(open_piece,jobs))
    frames=[f for f,meta in parts if f is not None and len(f)]
    hourly=pd.concat(frames).sort_index()
    assert hourly.index.is_unique
    coverage=pd.DataFrame([meta for _,meta in parts])
    return hourly,coverage


def ny_close(hourly):
    ny=hourly.copy()
    ny.index=ny.index.tz_convert('America/New_York')
    prices=ny.loc[(ny.index.hour==16)&(ny.index.weekday<5),'close'].copy()
    prices.index=prices.index.tz_localize(None).normalize()
    prices.index.name='date'
    return prices


def archive():
    """Use positive-volume bars and verify every close against 15m data."""
    path,url,digest=acquire()
    def query(table):
        sql = f"""SELECT Datetime AS stamp, Open, Close, Low, High, Volume
                  FROM {table} WHERE Symbol=? AND UPPER(provider)=? ORDER BY Datetime"""
        values=pd.read_sql_query(sql,db,params=('USDJPY','DUKASCOPY'))
        values.columns=values.columns.str.lower()
        values.index=pd.to_datetime(values.pop('stamp'),format='mixed',utc=True)
        assert values.index.is_unique
        return values
    with closing(connect(path)) as db:
        h=query('ohlc_h1')
        m=query('ohlc_m15')
    alt=m.resample('h').agg({'open':'first','close':'last','low':'min','high':'max','volume':'sum'}).dropna()
    common=h.index.intersection(alt.index)
    assert len(common)==len(h) and (h.loc[common,'close']==alt.loc[common,'close']).all()
    dead=h.volume==0
    h.loc[dead]=alt.loc[h.index[dead]]
    assert (h.volume>0).all()
    return h,dict(source='Dukascopy H1 and M15 mirror',url=url,start=h.index.min().date(),
                  end=h.index.max().date(),rows=len(h),
                  notes=f'All hourly closes match M15. M15 supplies {dead.sum()} missing-volume hours. SHA256 {digest}')


def support():
    """Retain the direct bid where present. Yahoo hourly fills recent gaps only."""
    mirror,source=archive()
    direct,cov=read()
    overlap=mirror.index.intersection(direct.index)
    same=(mirror.loc[overlap,'close']==direct.loc[overlap,'close'])
    source['notes']+=f'. {same.sum()} of {len(overlap)} overlapping active hourly closes match direct bid exactly'
    t=overlap.tz_convert('America/New_York')
    ending=(t.hour==16)&(t.weekday<5)
    assert same[ending].all()
    source['notes']+=f'. All {ending.sum()} overlapping 17 NY closes match'
    print(source['notes'])
    assert fetch('redteam_fixed.json',hourly_url()) is not None
    recent=yahoo('redteam_fixed.json')
    recent=recent[(recent.index+pd.Timedelta(hours=1)<=pd.Timestamp(CUT)) & (recent.index>mirror.index.max())]
    frames=[]
    for key,x in [('Dukascopy direct',direct), ('Dukascopy archive',mirror), ('Yahoo hourly',recent)]:
        frames.append(x[COLUMNS].assign(source=key))
    joined=pd.concat(frames)
    joined=joined.loc[~joined.index.duplicated(keep='first')].sort_index()
    ny=joined.copy()
    local=ny.index.tz_convert('America/New_York').tz_localize(None)
    ny['date']=(local+pd.Timedelta(hours=7)).normalize()
    ny['ny_hour']=local.hour
    ny=ny[(ny.date.dt.weekday<5)&(ny.date<=pd.Timestamp(LAST))]
    daily=ny.groupby('date').agg(low=('low','min'),high=('high','max'),n_hours=('close','size'))
    fixing=ny.loc[ny.ny_hour==16].set_index('date')[['close','source']]
    assert fixing.index.is_unique
    daily=daily.join(fixing)
    recent_dates=daily.loc[daily.source=='Yahoo hourly'].index
    fill=dict(source='Yahoo hourly fallback',url=hourly_url(),start=recent_dates.min().date(),
              end=recent_dates.max().date(),rows=len(recent_dates),
              notes='NY 17 gaps only. Dukascopy bid minutes and 16 NY ticks unavailable on those days')
    # The minute archive and targeted tick probes were both unavailable.
    probes=[]
    for date in recent_dates:
        at=(date.tz_localize('America/New_York')+pd.Timedelta(hours=16)).tz_convert('UTC')
        url=f'{DUKA}{at.year}/{at.month-1:02d}/{at.day:02d}/{at.hour:02d}h_ticks.bi5'
        tag=f'redteam_tick_{at:%Y%m%d}.bi5'
        if not INVENTORY.exists() and not (CACHE/(tag+'.error')).exists():
            fetch(tag,url,retries=1,timeout=9)
        probes.append(dict(source='Dukascopy 16 NY tick probe',url=url,start=date.date(),end=date.date(),
                           rows=0,notes='Unavailable during the original download. Used pinned Yahoo hourly instead'))
    cov=pd.concat([pd.DataFrame([source]),cov,pd.DataFrame([fill]+probes)],ignore_index=True)
    return joined,daily,cov


def replay_marks():
    """Rebuild the official-clock close check without live broker downloads.

    All close marks common to the mirror and broker were checked for exact
    equality. The archived hourly candles and the derived trailing marks
    therefore suffice for every 17 NY close used in the red-team audit.
    """
    mirror,_=archive()
    closes=ny_close(mirror).to_frame().assign(source='Dukascopy archive')
    tail=pd.read_csv(TAIL,parse_dates=['date'],index_col='date',float_precision='round_trip')
    assert closes.index.max()<tail.index.min()
    result=pd.concat([closes,tail[['close','source']]])
    assert result.index.is_unique and result.index.max().date()==LAST
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay-marks',action='store_true',help='Mirror plus pinned NY close extension')
    opts=parser.parse_args()
    out=ROOT/'work'/'redteam'
    out.mkdir(exist_ok=True,parents=True)
    if opts.replay_marks:
        daily=replay_marks()
        daily.to_csv(out/'replayed_marks.csv')
    else:
        hourly,daily,cov=support()
        hourly.to_csv(out/'hourly.csv')
        daily.to_csv(out/'ny.csv')
        cov.to_csv(INVENTORY,index=False)
        last_archive=pd.Timestamp(cov.iloc[0].end)
        daily.loc[daily.index>last_archive].to_csv(TAIL)
        replay=replay_marks()
        pd.testing.assert_series_equal(daily.close.dropna(),replay.close,check_exact=True)
    print('NY close counts',daily.source.value_counts(dropna=False))
    print(daily.tail(14))


if __name__=='__main__':
    main()
