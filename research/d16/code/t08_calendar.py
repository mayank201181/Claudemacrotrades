"""Freeze all 105 funding turns before measuring the outcomes.

Source calendars are compared on dates only. Good Fridays with Treasury trading
but no SOFR reference rate are explicit. No running test for episode selection.
"""
from hashlib import sha256
import json
import pandas as pd
import pandas_market_calendars as mcal
from t08_inputs import DIR,O
from common import END

START=pd.Timestamp('2018-04-02')
LAST=pd.Timestamp('2026-12-28')
OPEN_GF=pd.to_datetime(['2021-04-02','2023-04-07','2026-04-03'])
BOND=mcal.get_calendar('SIFMA_US').valid_days('2017-01-01','2027-03-31').tz_localize(None)
GRID=BOND[(BOND>=START)&~BOND.isin(OPEN_GF)]
FULL=GRID[GRID<=END]
HISTORY=GRID[GRID<=LAST]


def roster():
    obs=pd.DataFrame(json.loads((DIR/'NY.json').read_text())['refRates'])
    ix=pd.DatetimeIndex(obs[obs.type=='SOFR'].effectiveDate).sort_values()
    fred=pd.read_csv(DIR/'viso.csv',parse_dates=[0],index_col=0).SOFR
    add=fred[fred.index>ix[-1]]
    assert set(add[add.isna()].index)==set(pd.to_datetime(['2026-11-11','2026-11-26']))
    assert not add[add.isna()].index.isin(BOND).any()
    dates=ix.append(add[add.index.isin(BOND)].index)
    stress=json.loads((DIR/'stress.json').read_text())['series']
    latest=pd.DatetimeIndex([a[0] for a in stress['sofr']])
    dates=dates.append(latest[(latest>dates[-1])&(latest<=LAST)])
    assert dates.equals(HISTORY) and dates.is_unique
    assert all(x not in dates for x in OPEN_GF)
    auction=pd.DatetimeIndex([])
    for p in sorted(DIR.glob('bill-rates-*.csv')):
        tmp=pd.read_csv(p,usecols=[0])
        auction=auction.append(pd.DatetimeIndex(pd.to_datetime(tmp.iloc[:,0],format='%m/%d/%Y')))
    auction=pd.DatetimeIndex(auction).sort_values()
    assert auction[(auction>=START)&(auction<=END)].equals(BOND[(BOND>=START)&(BOND<=END)])
    months=pd.period_range('2018-04','2026-12',freq='M')
    rows=[]
    for month in months:
        seq=GRID[GRID.to_period('M')==month]
        day=seq[-1]
        k=GRID.get_loc(day)
        cat='year' if month.month==12 else 'quarter' if month.month%3==0 else 'month'
        cal7=day-pd.Timedelta(days=7)
        j=GRID.searchsorted(cal7,side='right')-1
        rows.append(dict(period=str(month),group=cat,scheduled=len(seq),observed=(seq<=LAST).sum(),
                         day=day,pre=GRID[k-1],last_known_at_pre=GRID[k-2],start=GRID[k-10],
                         calendar_week=cal7,effective_week=GRID[j],known_week=GRID[j-1],
                         minus5=GRID[k-5],known_minus5=GRID[k-6],publication=GRID[k+1],
                         next1=GRID[k+1],next2=GRID[k+2],limit=day+pd.DateOffset(months=1),
                         complete=day<=LAST))
    result=pd.DataFrame(rows)
    assert len(result)==105 and result.complete.sum()==104 and result.day.is_unique
    return result


def frozen():
    out=roster()
    assert (O/'t08_calendar.csv').read_bytes()==out.to_csv(index=False).encode()
    return out


if __name__=='__main__':
    frame=roster()
    frame.to_csv(O/'t08_calendar.csv',index=False)
    print(frame.groupby('group').complete.agg(['sum','size']))
    print(frame.tail(1).to_string(index=False))
    print(sha256((O/'t08_calendar.csv').read_bytes()).hexdigest())
