"""Independent arithmetic and C45 clock checks, plus short direct intraday tapes."""
from hashlib import sha256
from io import StringIO
import json
from math import comb

import numpy as np
import pandas as pd

from t01_inputs import CACHE, OUT, c45
from t01_marks import ASSETS, FX, HKT, NY, ret


def direct(e, marks):
    check=[]
    for asset in ASSETS:
        p=json.loads((CACHE/(asset+'5m.json')).read_text())['chart']['result'][0]
        idx=pd.to_datetime(p['timestamp'],unit='s',utc=True)+pd.Timedelta(minutes=5)
        x=pd.Series(p['indicators']['quote'][0]['close'],index=idx)
        for r in marks[marks.asset==asset].itertuples():
            t=pd.Timestamp(r.clock_utc)
            if t<x.index.min():
                continue
            pre=x.get(t,np.nan)
            half=x.get(t+pd.Timedelta(minutes=30),np.nan)
            hour=x.get(t+pd.Timedelta(minutes=60),np.nan)
            check.append(dict(asset=asset,release=r.release,period=r.period,utc=t,pre=pre,
                              end30=half,end60=hour,m30_bp=ret(pre,half),m60_bp=ret(pre,hour),
                              to_close_bp=ret(pre,r.close),oanda30_bp=r.m30,oanda60_bp=r.m60))
    frame=pd.DataFrame(check)
    frame.to_csv(OUT/'t01_yahoo_check.csv',index=False,float_format='%.7f')
    assert len(frame)==12


def check():
    for row in pd.read_csv(OUT/'t01_sources.csv').itertuples():
        assert sha256((CACHE/row.file).read_bytes()).hexdigest()==row.sha256
    e=pd.read_csv(OUT/'t01_events.csv')
    assert e.period.tolist()==list(pd.period_range('2010-01','2026-11',freq='M').astype(str))
    q=e[e.eligibility.eq('pair')]
    assert (q.lead_min>0).all() and len(q)==136
    p=q.private_surprise
    n=q.official_surprise
    assert (p*n>0).sum()==69 and (p>0).sum()==70
    turns=q[q.private_utc.str[:4]!=q.official_utc.str[:4]]
    assert len(turns)==7 and (turns.private_surprise>0).sum()==(turns.official_surprise>0).sum()==2
    assert (turns.official_surprise*turns.private_surprise>0).sum()==5
    assert sum(comb(2,i)*comb(5,2-i) for i in (1,2))==11 and comb(7,2)==21
    for name in ['private','official']:
        u=e[name+'_surprise']
        assert np.allclose(e[name+'_actual']-e[name+'_forecast'],u,equal_nan=True)
        assert np.allclose(u/e[name+'_past_sd'],e[name+'_sigma'],equal_nan=True)
        assert np.allclose(u.shift().rolling(36,min_periods=12).std()[36:],e[name+'_past_sd'][36:],equal_nan=True)
    m=pd.read_csv(OUT/'t01_marks.csv')
    assert not m.duplicated(['asset','period','release']).any()
    assert (m.prior<m.date).all() and (m.next_session>m.date).all()
    for a,b,h in [('pre_price','price_30','m30'),('pre_price','price_60','m60'),
                  ('pre_price','price_close','intraday_close'),('previous_price','close','d0'),
                  ('close','next_close','d1')]:
        assert np.allclose(1e4*(m[b]/m[a]-1),m[h],atol=.001,equal_nan=True),h
    c=pd.read_csv(OUT/'t01_closes.csv')
    assert len(c)==32 and not c.status.eq('blank').any()
    assert pd.read_csv(OUT/'t01_nearest.csv').groupby(['asset','release']).size().eq(5).all()
    for g in pd.read_csv(OUT/'t01_blanks.csv').itertuples():
        s=m[m.asset==g.asset]
        assert s[s.prior==g.date][['previous_price','d0','reopen','w5','w21','ma50','ma200','rv']].isna().all().all()
    # C45 expresses CNH strength as inverse log return. Every common minute
    # must match within CSV precision after inverting the USD quote.
    old=pd.read_csv(StringIO(c45('tables/market_events.csv')))
    s=m[(m.release=='private')&(m.asset=='USDCNH')].set_index('period')
    for k,h,n in [('30m','m30',145),('60m','m60',143),('close','intraday_close',147)]:
        t=old[(old.release=='cn')&(old.asset=='CNH')&(old.horizon==k)].set_index('period').change
        diff=(t+1e4*np.log1p(s[h]/1e4)).dropna()
        assert len(diff)==n and diff.abs().max()<1e-6
    direct(e,m)
    a=pd.read_csv(OUT/'t01_reactions.csv')
    sp=pd.read_csv(OUT/'t01_splits.csv')
    for (asset,release,window,group,pre),subset in sp.groupby(['asset','release','window','group','pre']):
        assert subset.n.sum()==subset.group_n.iloc[0]
        assert subset.directional_n.sum()==subset.group_directional_n.iloc[0]
    print('T01 roster, prices, 435 C45 clock matches, close grids and split counts verified.')


if __name__=='__main__':
    check()
