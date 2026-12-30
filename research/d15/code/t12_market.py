"""Daily exchange closes. Validate trading dates and supplemental observations before use."""
from functools import lru_cache
from hashlib import sha256
import json

import exchange_calendars as xc
import holidays
import numpy as np
import pandas as pd

from common import D, END, AUDIT
from t12_get import TMP, chart, receipts, SYMBOLS, BENCH, DOMESTIC

PIN = '0aa13d1f1f540d5633145f03a839e96e9e125baab5df0aff57cbe79ff5158b21'
EXCHANGE = {'KS':'XKRX','KQ':'XKRX','HK':'XHKG','TW':'XTAI','SS':'XSHG','SZ':'XSHG','T':'XTKS'}
COUNTRY = {'XSHG':'CN','XHKG':'HK','XTAI':'TW','XKRX':'KR','XTKS':'JP','XNYS':'US'}


def ledger():
    file=D/'t12_ledger.csv'
    assert sha256(file.read_bytes()).hexdigest()==PIN
    return pd.read_csv(file,keep_default_na=False)


def market(sym):
    if sym=='^HSI':
        return 'XHKG'
    return 'XKRX' if sym=='^KS11' else EXCHANGE.get(sym.split('.')[-1],'XNYS')


@lru_cache(None)
def calendar(code):
    return xc.get_calendar(code,start='2019-01-01',end='2026-12-31')


@lru_cache(None)
def raw(sym,period='1d'):
    p=chart(sym,period)
    if p is None:
        return None,{}
    q,=json.loads(p.read_bytes())['chart']['result']
    meta=q['meta']
    local=pd.to_datetime(q['timestamp'],unit='s',utc=True).tz_convert(meta['exchangeTimezoneName'])
    t=local.tz_localize(None)
    if period=='1d':
        t=t.normalize()
    # Some feeds append a live quote outside the requested period. It cannot enter this scan.
    data=pd.DataFrame(q['indicators']['quote'][0],index=t)
    data=data.loc[data.index.normalize()<=END].sort_index()
    assert data.index.is_unique and data.index.is_monotonic_increasing
    return data,meta


@lru_cache(None)
def verified_closures(code):
    # Calendar corrections require a statutory holiday and absence across the full venue.
    if code not in ('XTAI','XKRX'):
        return []
    names=[s for s in SYMBOLS if market(s)==code and s!='3454.TW']
    statutory=holidays.country_holidays(COUNTRY[code],years=range(2019,2027))
    cal=calendar(code)
    q=pd.concat({s:raw(s)[0].close for s in names},axis=1).reindex(cal.sessions[cal.sessions<=END])
    return [t for t in q.index[q.isna().all(axis=1)] if t in statutory]


def hstech():
    w=json.loads((TMP/'hstech_wind.json').read_bytes())['series']['hstech']
    a=pd.Series({pd.Timestamp(k):float(v) for k,v in w['data']}).loc[w['launch_date']:]
    t=json.loads((TMP/'hstech_raw.json').read_bytes())['data']['hkHSTECH']['day']
    b=pd.Series({pd.Timestamp(row[0]):float(row[2]) for row in t})
    diff=(a-b).abs().dropna()
    assert len(diff)>1150 and diff.le(.011).mean()>.97
    print('HSTECH daily overlap, same cent, worst deviation',len(diff),diff.le(.011).sum(),diff.max())
    hours,_=raw('HSTECH.HK','1h')
    minute=hours.index.hour*60+hours.index.minute
    local=hours.index.normalize()
    half=local.isin(calendar('XHKG').early_closes)
    end=hours.close[((minute>=15*60+30)&(minute<=16*60+15)) |
                    (half & (minute>=11*60+30) & (minute<=12*60+15))]
    last=end.groupby(end.index.normalize()).last().dropna()
    s=a.combine_first(b).combine_first(last)
    label=pd.Series('Yahoo H1 close',index=s.index)
    label.loc[b.index]='archived Tencent'
    label.loc[a.index]='archived Eastmoney'
    # Verify the last two fixes against an archived dated cash close and its reported move.
    quote=next(r for r in json.loads((TMP/'news.json').read_bytes()) if r['id']=='e9e87f54b917d96d6eb8')
    assert '3495.72' in quote['content'] and '126.06' in quote['content']
    assert round(s.loc[END],2)==3495.72 and round(s.loc['2026-12-24'],2)==3621.78
    return s.round(2),label


@lru_cache(None)
def quotes(sym):
    code=market(sym)
    cal=calendar(code)
    days=cal.sessions[cal.sessions<=END]
    days=days.difference(verified_closures(code))
    data,meta=raw(sym)
    notes=pd.Series('no source',index=days)
    name=meta.get('longName',meta.get('shortName',sym))
    if data is None:
        return pd.Series(np.nan,index=days), notes, name
    if sym=='HSTECH.HK':
        prices,labels=hstech()
        days=days[days>=prices.index.min()]
        return prices.reindex(days),labels.reindex(days).fillna('unknown'),name
    days=days[days>=data.index.min()]
    d=data.reindex(days)
    s=d.close.copy()
    # Zero volume plus a flat quote is not evidence of a traded close.
    if sym not in BENCH and sym not in DOMESTIC.values():
        s=s.mask((d.volume.fillna(0)<=0) & d.high.eq(d.low))
    label=pd.Series('Yahoo daily',index=days)
    if code=='XHKG':
        h,_=raw(sym,'1h')
        mask=h.index.normalize().isin(cal.early_closes) & (h.index.hour>=11)
        u=h.loc[mask & h.volume.gt(0),'close']
        end=u.groupby(u.index.normalize()).last()
        for date in days.intersection(end.index):
            if d.volume.loc[date]==0 or pd.isna(s.loc[date]):
                s.loc[date]=end.loc[date]
                label.loc[date]='Yahoo H1 short day'
    if sym in ('AZTA','ILMN','^KS11','000001.SS','399001.SZ','^HSI'):
        if sym=='^KS11':
            # Distinct earlier dated Yahoo receipt used in §3, independently hashed there.
            p=D/'.cache/t03/KOSPI'
            if p.exists():
                digest=sha256(p.read_bytes()).hexdigest()
                if digest=='d9a4d0857a06bceddc3ac0fbb4f84f699a9b0231436e53ce9952531470b85f9d':
                    meta=json.loads(p.read_bytes())['chart']['result'][0]['meta']
        ts=pd.to_datetime(meta['regularMarketTime'],unit='s',utc=True)
        if ts.tz_convert(cal.tz).date()==END.date() and ts>=cal.session_close(END):
            s.loc[END]=meta['regularMarketPrice']
            label.loc[END]='T03 timestamped Yahoo' if sym=='^KS11' else 'Yahoo closing metadata'
        elif sym=='^KS11':
            # Frozen earlier metadata value. Market metadata can turn over intraday on reruns.
            s.loc[END]=5139.09
            label.loc[END]='T03 archived 28 Dec 11:05:40 UTC'
    if sym in ('2408.TW','2344.TW','4195.TW'):
        # Daily zero-volume placeholders on 23 Oct have no traded intraday counterpart.
        clock=raw(sym,'1h')[0]
        assert clock.loc['2026-10-23':'2026-10-23','close'].count()==0
    if sym=='^KS11':
        assert abs(s.loc['2026-06-29']-8394.65)<.01  # Independent KRX date in market_sources.csv.
    if sym=='LKCOF':
        # Historical LKCO line, currently stale with no traded mark in the final audit.
        s=s.mask(d.volume.fillna(0).le(0))
    label.loc[s.isna()]='unknown'
    assert s.dropna().gt(0).all()
    return s,label,name


def run():
    ledger()
    stock=[]
    audit=[]
    for sym in SYMBOLS:
        s,label,name=quotes(sym)
        code=market(sym)
        valid=s.dropna()
        stock.append(dict(symbol=sym,security=name,country=COUNTRY[code],calendar=code,
                          first=s.first_valid_index(),last=s.last_valid_index(),
                          sessions=len(s),usable=len(valid),blanks=int(s.isna().sum())))
        for date in AUDIT:
            audit.append(dict(symbol=sym,date=date,session=calendar(code).is_session(date),
                              value=s.get(date),source=label.get(date,'exchange closed')))
    closed=[]
    for code in ('XTAI','XKRX'):
        h=holidays.country_holidays(COUNTRY[code],years=range(2019,2027))
        closed.extend(dict(venue=code,date=d,holiday=h.get(d)) for d in verified_closures(code))
    pd.DataFrame(closed).to_csv(D/'t12_closures.csv',index=False)
    pd.DataFrame(stock).to_csv(D/'t12_securities.csv',index=False)
    q=pd.DataFrame(audit)
    q.to_csv(D/'t12_marks.csv',index=False,float_format='%.6f')
    print('Unknown 22–28 Dec',q[q.session & q.value.isna()].groupby('symbol').size().to_dict())
    receipts()


if __name__=='__main__':
    run()
