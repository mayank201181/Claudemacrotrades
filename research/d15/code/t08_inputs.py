"""Public ChinaBond, CFETS, cross-market and PBoC data underlying T08."""
import json
from hashlib import sha256

import exchange_calendars as xc
import numpy as np
import pandas as pd

from common import AUDIT, END
from t08_fetch import W,D,RAW,fetch,save
from market import tape, broker, hours, CACHE

PIN='be6a7e95fedcaf689ed0ed7b524603af4d589a59263c9059056fe4f0b39c4a8c'
def events():
    assert sha256((D/'t08_events.csv').read_bytes()).hexdigest()==PIN
    return pd.read_csv(D/'t08_events.csv',parse_dates=['date','asia_day'])

BONDS=RAW+'jy-zhang-sig/bond-yield-curve/837fa72891d8600dbdff0157b8b546a37a589792/'
URLS=dict(gov=BONDS+'data_gov_ytm.json',aaa=BONDS+'data_corp_aaa_ytm.json',
          repo=RAW+'LY069/China-Mowntary-and-liquidity-conditions/6aa1987814d485fd252a6201f9950e1fed201a8e/data/seed/series.json',
          cash=RAW+'ivan-shork/MacroFactors/f831a3ce32e4ea47f111d2a5785d508728047758/data-staging/v3-candidates/dr007_r007_sample.csv',
          policy=RAW+'qweeqw231/macro-news/b8051801c34ff9da58276605f7d0c2497bbde9bc/data/pboc/events.json',
          dr=RAW+'ericxuzhesheng/Bond-Futures-Data-Monitor/a6d161920f00e2370a09920357167f69b5021268/reports_output/daily_features.csv')


def frame(k):
    q=json.loads(fetch(k,URLS[k]).read_bytes())
    assert q['meta']['rateType']=='ytm'
    return pd.DataFrame(q['rows'],columns=q['terms'],index=pd.to_datetime(q['dates'])).loc[:END]


def seed(k):
    q=json.loads(fetch('repo',URLS['repo']).read_bytes())['series']
    d=pd.Series({date:v for date,v in q[k]['observations'] if len(date)==10})
    d.index=pd.to_datetime(d.index)
    assert d.index.is_monotonic_increasing
    return d


URLS['aa']=BONDS+'data_corp_aa_ytm.json'
LOCAL={'CGB10','CGB30','AAA1','AA1','AAA spread','AA spread','FR007','HSCEI'}
PCT={'USDCNH','Copper','HSCEI'}


def assemble():
    events()
    for k,url in URLS.items():
        fetch(k,url)
    gov=frame('gov')
    ten=seed('cgb_10y')
    check=(ten-gov['10Y']).abs().dropna()
    assert len(check)==2601 and check.le(.001).sum()==2600
    ten=gov['10Y'].combine_first(ten)
    fr=seed('r007')
    cash=pd.read_csv(W/'cash',index_col='date',parse_dates=True).fr007
    overlap=(cash-fr).dropna()
    assert len(overlap)==682 and overlap.eq(0).all()
    fr=cash.combine_first(fr)
    def grid(code):
        return xc.get_calendar(code,start='2010-01-01',end='2026-12-28').sessions
    # Include observed weekend workdays and retain empty expected dates across all onshore panels.
    bank=ten.index.union(gov.index).union(fr.index).union(grid('XSHG').intersection(
        pd.date_range(ten.index.min(),END))).sort_values()
    aaa=frame('aaa')['1Y']
    aa=frame('aa')['1Y']
    bank=bank.union(aa.index).union(aaa.index)
    hk=tape('^HSCE').reindex(grid('XHKG'))
    hourly=tape('^HSCE','1h').tz_convert('Asia/Hong_Kong')
    after=hourly.loc[hourly.index.hour>=15].dropna()
    final=after.groupby(after.index.tz_localize(None).normalize()).last()
    rec={r['id']:r for r in json.loads((W/'current').read_bytes())}
    assert '7609.85' in rec['e9e87f54b917d96d6eb8']['content']
    assert round(final.loc[END],2)==7609.85
    hk=hk.combine_first(final.reindex(hk.index))
    base=broker('CNH')
    q=hours('CNH')
    tail=q.mark.where(q.age_h.eq(0))
    overlap=(tail/base-1).dropna().abs()
    assert len(overlap)>300 and overlap.quantile(.95)<.004
    spot=base.combine_first(tail)
    weekdays=pd.bdate_range(spot.index.min(),END)
    spot=spot.reindex(weekdays[~weekdays.strftime('%m%d').isin(['0101','1225'])])
    copper=tape('HG=F').reindex(grid('CMES'))
    x={'CGB10':ten,'CGB30':gov['30Y'],'AAA1':aaa,'AA1':aa,'AAA spread':aaa-gov['1Y'],
       'AA spread':aa-gov['1Y'],'FR007':fr}
    x={k:y.reindex(bank) for k,y in x.items()}
    x.update(HSCEI=hk,USDCNH=spot,Copper=copper)
    dates=[]
    for k,y in x.items():
        assert y.index.is_monotonic_increasing and y.index.is_unique
        use=y.loc[max(pd.Timestamp('2015-01-01'),y.first_valid_index()):]
        entry=dict(asset=k,first=y.first_valid_index(),last=y.last_valid_index(),
                   missing=int(use.isna().sum()),expected=len(use))
        for day in AUDIT:
            entry[str(day.date())]='closed' if day not in y.index else ('unknown' if pd.isna(y.at[day])
                                                                      else round(y.at[day],6))
        dates.append(entry)
    save(pd.DataFrame(dates),'availability')
    z=pd.read_csv(W/'dr',index_col='date',parse_dates=True).dr007_change
    save(z.loc[AUDIT.min():END].mul(100).rename('DR007_bp_change').reset_index(),'dr007')
    p=json.loads((W/'policy').read_bytes())['events']
    cuts=pd.DataFrame([r for r in p if r['type']=='rrr' and r['direction']=='cut'])
    save(cuts.loc[cuts.announceDate.ge('2015-01-01'),['announceDate','effectiveDate','scope','delta','unit','sourceUrl']],'reserve_cuts')
    meta=[json.loads((W/(k+'.receipt')).read_bytes()) for k in URLS]
    for f in sorted(CACHE.glob('*.meta')):
        if any(f.name.startswith(s) for s in ('^HSCE_','HG=F_','OANDA_USDCNH_','CNH=X_1h_')):
            info=json.loads(f.read_bytes())
            info['item']=info.pop('name')
            meta.append(info)
    save(pd.DataFrame(meta),'market_sources')
    return x


if __name__=='__main__':
    assemble()
