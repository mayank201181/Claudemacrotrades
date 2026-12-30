"""Cumulative local closes. Customs of dates and proxy choices in t10_notes.md."""
from zipfile import ZipFile
import json
import exchange_calendars as xc
import pandas as pd
import numpy as np

from t01_marks import daily
from common import END, AUDIT, NY
from t10_inputs import C, OUT, NEWS

CN='Asia/Shanghai'
START=pd.Timestamp('2013-01-01')
BOUND=pd.Timestamp('2015-01-01')


def clocks(asset,dates):
    if asset=='USDCNH':
        t=(dates+pd.Timedelta(hours=17)).tz_localize(NY).tz_convert(CN).tz_localize(None)
    elif asset=='HSCEI':
        cal=xc.get_calendar('XHKG',start='2009-01-01',end=END)
        t=pd.DatetimeIndex(cal.closes.reindex(dates)).tz_convert(CN).tz_localize(None)
        if t.hasnans:
            t=t.where(t.notna(),dates+pd.Timedelta(hours=16))
    else:
        t=dates+pd.Timedelta(hours=17 if asset=='CGB10' else 15)
    assert not t.hasnans and t.is_monotonic_increasing and t.is_unique
    return t


def prices():
    m={}; checks=[]; audit=[]; facts=[]
    cn=xc.get_calendar('XSHG',start=START,end=END).sessions
    with ZipFile(C/'news.zip') as z:
        for sym in ['sse50','csi300','csi1000']:
            q=json.loads(z.read('macro-news-'+NEWS+'/data/kline/'+sym+'_full.json'))
            rows=q['bars']
            s=pd.Series([r[2] for r in rows],index=pd.to_datetime([r[0] for r in rows])).sort_index()
            s=s.loc[START:END]
            assert s.index.is_unique
            m[sym.upper()]=s.reindex(cn)
    other={}
    for num,sym in [('000016','SSE50'),('000852','CSI1000')]:
        other[sym]=pd.read_csv(C/(num+'mp.csv'),index_col=0,parse_dates=True)['收盘价']
    r=pd.DataFrame(json.loads((C/'old.json').read_text())['data'])
    old=pd.Series(r.close.values,index=pd.to_datetime(r.tradeDate,format='%Y%m%d'))
    new=pd.read_csv(C/'new.csv',index_col='日期',parse_dates=True)['收盘']
    other['CSI300']=new.combine_first(old)
    pair=pd.DataFrame({'CSI300':m['CSI300'],'second':other['CSI300']}).reindex(cn).tail(252)
    assert pair.notna().all().all() and pair.CSI300.idxmax()==pair.second.idxmax()
    pair.loc[[pair.index[0],pair.CSI300.idxmax(),pair.index[-1]]].to_csv(OUT/'t10_peak.csv')
    q=json.loads((C/'cgb.json').read_text())
    other['CGB10']=pd.DataFrame(q['rows'],columns=q['terms'],index=pd.to_datetime(q['dates']))['10Y']
    s=pd.read_csv(C/'mo.csv',index_col=0,parse_dates=True,comment='#').value.loc[START:END]
    m['CGB10']=s.reindex(s.index.union(cn).union(other['CGB10'].index.intersection(pd.date_range(START,END))))
    for sym,b in other.items():
        s=m[sym]
        diff=(100*(s-b) if sym=='CGB10' else 1e4*(s/b-1)).abs().dropna()
        fills=s.isna()&b.reindex(s.index).notna()
        checks.append(dict(asset=sym,n=len(diff),from_date=diff.index.min(),to_date=diff.index.max(),
                           max_abs_bp=diff.max(),p95_abs_bp=diff.quantile(.95),
                           fills=' '.join(s.index[fills].strftime('%Y-%m-%d'))))
        m[sym]=s.fillna(b)
    for sym in ['USDCNH','HSCEI']:
        m[sym]=daily(sym)[0].loc[START:END]
    for sym,id in [('SOE100','510270'),('Central50','510060')]:
        q=json.loads((C/f'{id}.SS.json').read_text())['chart']['result'][0]
        quote=q['indicators']['quote'][0]
        idx=pd.to_datetime(q['timestamp'],unit='s',utc=True).tz_convert(CN).tz_localize(None).normalize()
        x=pd.Series(quote['close'],index=idx).where(np.array(quote['volume'],dtype=float)>0)
        # Zero volume on Dec 18. Source positive final-session bar instead.
        tick=json.loads((C/f'{id}.SS1h.json').read_text())['chart']['result'][0]
        local=pd.to_datetime(tick['timestamp'],unit='s',utc=True).tz_convert(CN).tz_localize(None)
        quotes=tick['indicators']['quote'][0]
        s=pd.Series(quotes['close'],index=local)
        s=s[(s.index.hour==14)&(s.index.minute==30)&(np.array(quotes['volume'],dtype=float)>0)]
        s.index=s.index.normalize()
        delta=((s/x-1)*1e4).abs().dropna()
        assert len(delta)>=6 and delta.median()<1
        missing=s.index.intersection(x.index[x.isna()])
        x.loc[missing]=s.loc[missing]
        checks.append(dict(asset=sym,n=len(delta),from_date=delta.index.min(),to_date=delta.index.max(),
                           max_abs_bp=delta.max(),p95_abs_bp=delta.quantile(.95),
                           fills=' '.join(missing.strftime('%Y-%m-%d'))))
        m[sym]=x.reindex(cn[cn>=x.index.min()])
    for sym in ['SOE100','Central50','SSE50']:
        m[sym+'/CSI1000']=m[sym]/m['CSI1000'].reindex(m[sym].index)
    for key,s in m.items():
        assert s.index.is_unique and s.index.is_monotonic_increasing
        facts.append(dict(asset=key,first=s.first_valid_index(),last=s.last_valid_index(),
                          gaps_since_2015=s.loc[BOUND:].isna().sum(),
                          gaps=' '.join(s.loc[BOUND:].index[s.loc[BOUND:].isna()].strftime('%Y-%m-%d'))))
        for dt in AUDIT:
            audit.append(dict(asset=key,date=dt,value=s.get(dt),status='closed' if dt not in s.index
                              else 'blank' if pd.isna(s.loc[dt]) else 'observed'))
    for name,data in [('verification',checks),('audit',audit),('histories',facts)]:
        pd.DataFrame(data).to_csv(OUT/f't10_{name}.csv',index=False,float_format='%.8f')
    return m


if __name__=='__main__':
    m=prices()
    print(pd.read_csv(OUT/'t10_histories.csv').iloc[:,:4])
    print(pd.read_csv(OUT/'t10_verification.csv').iloc[:,:6])
    print(m['CSI300'].tail(),m['CSI300'].tail(252).max())
