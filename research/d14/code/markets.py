"""D14 shared market panels. Raw dated rows are retained even when null.

Code for UST, TFF and dealer clocks adapted from D13 (7ca615b) and C12 (ba4d863).
"""
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
import io
import json

import numpy as np
import pandas as pd
from common import yahoo, get, audit, CUT
from clocks import nyclose, usd_cross
from references import ecb_cross, noon, home

TREASURY = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/'
ECB_CODES = 'GBP JPY AUD NZD NOK SEK CHF CAD CNY INR IDR SGD KRW MYR PHP THB HKD'.split()


@lru_cache(None)
def treasury():
    records = []
    for y in ['1990-2023', 2024, 2025, 2026]:
        name = f'par-yield-curve-rates-{y}.csv'
        d = pd.read_csv(io.BytesIO(get(TREASURY + name, name)))
        d.columns = d.columns.str.lower()
        d.index = pd.to_datetime(d['date'], format='%m/%d/%Y')
        records.append(d[[f'{n} yr' for n in [2,3,5,7,10]]].rename(columns=lambda s:s.replace(' yr','y')))
    data = pd.concat(records, verify_integrity=True).sort_index().loc[:CUT].astype(float)
    for k in data:
        audit('US '+k,data[k],TREASURY,'Treasury par yield • date of observation','par_'+k,'percent')
    return data


@lru_cache(None)
def twd():
    """Check lead against NY hourlies, then date daily quotes one weekday earlier."""
    label = yahoo('TWD=X').close
    h = yahoo('TWD=X','1h').tz_convert('America/New_York')
    s = h.loc[(h.index.hour==16)&(h.index.minute==0)&(h.index.weekday<5),'close']
    s.index = s.index.tz_localize(None).normalize()
    s = s.loc['2025-01-02':'2026-12-24']
    delta = label.diff()
    test = pd.concat([delta,s.shift(1).diff()],axis=1).dropna()
    lag = test.iloc[:,0].corr(test.iloc[:,1])
    same = delta.corr(s.diff())
    assert lag > .75 and lag > same
    x = label.copy()
    x.index = x.index - pd.offsets.BDay(1)
    x = x.loc[x.index < s.index.min()]
    assert x.index.is_unique
    out = pd.concat([x,s],verify_integrity=True)
    audit('USDTWD',out,'Yahoo TWD=X 1d then 1h','previous weekday then 17:00 NY from 2 Jan 2025',
          'TWD_checked',f'price-change corr vs prior weekday {lag:.4f}, n={len(test)}, same label {same:.4f}. Historical alignment approximate.')
    return out


SMH_URL = ('https://query1.finance.yahoo.com/v8/finance/chart/SMH?period1=946684800'
           '&period2=1798243200&interval=1d&events=div%2Csplits%2CcapitalGains')


@lru_cache(None)
def smh():
    """Distribution-adjusted SMH closes matched one to one to venue daily prices."""
    raw = json.loads(get(SMH_URL,'smh_corporate_actions'))['chart']['result'][0]
    idx = pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
    x = pd.Series(raw['indicators']['adjclose'][0]['adjclose'],index=idx).loc[:CUT]
    close = pd.Series(raw['indicators']['quote'][0]['close'],index=idx).loc[:CUT]
    assert close.equals(yahoo('SMH').close)
    audit('SMH adj',x,SMH_URL,'US trading date','smh_adj','Yahoo adjusted closes incl 21 Dec 2026 distribution')
    return x


@lru_cache(None)
def move_matched():
    """MOVE observation grid. Require both US par and SPX sessions, plus every other quoted date."""
    raw = yahoo('^MOVE').close
    expected = treasury().index.intersection(yahoo('^GSPC').index)
    expected = expected[expected>=raw.index[0]]
    full = expected.union(raw.index[raw.notna()]).sort_values()
    q = raw.reindex(full)
    audit('MOVE on joint sessions',q,'Yahoo ^MOVE, Treasury par and S&P 500 calendars',
          'joint session dates plus other prints','MOVE_joint',
          'All reported values kept. Missing on a joint US cash and UST day is unknown.')
    return q


@lru_cache(None)
def price(ticker):
    if ticker.startswith('EXTRA_'):
        from t12_freeze import extra
        return extra(ticker[6:])
    if ticker.startswith(('LIVE_','LEGACY_')):
        from long_panel import live, early
        prefix, code = ticker.split('_',1)
        return live(code) if prefix=='LIVE' else early(code)
    if ticker=='SMH_ADJ':
        return smh()
    if ticker=='MOVE_JOINT':
        return move_matched()
    if ticker in ('TWDREF','CADREF'):
        return noon(ticker[:3])
    if ticker.startswith('HOME_'):
        return home(ticker[5:])
    if ticker in ('EURCNH','CNHJPY','SGDCNH'):
        cnh = nyclose('USDCNH')
        pair = {'EURCNH':'EURUSD','CNHJPY':'USDJPY','SGDCNH':'USDSGD'}[ticker]
        other = nyclose(pair).reindex(cnh.index)
        x = cnh*other if ticker=='EURCNH' else (other/cnh if ticker=='CNHJPY' else cnh/other)
        audit(ticker,x,'USDCNH and '+pair+' from clocks.nyclose','17:00 New York',
              'cross_'+ticker,'Matching dates only. USDCNH grid.')
        return x
    if ticker in ['BRL=X','ZAR=X','MXN=X']:
        return ecb_cross(ticker[:-2])
    if ticker == '^TWII':
        q = yahoo(ticker).close.copy()
        for day in ['20261001','20261201']:
            url = f'https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={day}&response=json'
            v = json.loads(get(url,'twse_'+day))
            daily = pd.DataFrame(v['data'],columns=v['fields'])
            daily.index = pd.to_datetime(daily.Date)
            tape = daily.TAIEX.str.replace(',','',regex=False).astype(float)
            audit('TWSE '+day,tape,url,'TWSE local date','twse_audit_'+day)
            month = q.loc[str(tape.index[0])[:7]]
            assert (month.reindex(tape.index) - tape).abs().max()<.01
            assert not month[~month.index.isin(tape.index)].notna().any()
            off = month.index.difference(tape.index)
            assert not len(off) or list(off)==[pd.Timestamp('2026-10-23')]
            q = q.loc[~q.index.isin(off)]
        audit('TAIEX checked',q,'Yahoo ^TWII and TWSE FMTQIK','TWSE local date','TWII_grid',
              'TWSE monthly tape confirms no session on 23 October 2026. All other nulls retained.')
        return q
    if ticker == 'DX-Y.NYB':
        raw = yahoo(ticker).close
        # The feed allocates a wholly empty Sunday before each trading week.
        assert raw[raw.index.weekday>=5].isna().all()
        x = raw[raw.index.weekday<5]
        audit('DXY weekdays',x,'Yahoo DX-Y.NYB','vendor date, weekdays','dxy_weekdays',
              'Sunday is outside the weekday session grid. Weekday blanks remain unknown.')
        return x
    if ticker in ['CNH=X','EURUSD=X']:
        return nyclose('USDCNH' if ticker=='CNH=X' else 'EURUSD')
    if ticker == 'TWD=X':
        return twd()
    if ticker.endswith('=X') and ticker[:-2] in ECB_CODES:
        return usd_cross(ticker[:-2])
    if ticker in ['2y','3y','5y','7y','10y']:
        return treasury()[ticker]
    if ticker in ['^VIX','^SKEW','^VVIX']:
        # Explicit blank rows on SPX sessions remain missing. Non-sessions are outside this grid.
        a = yahoo(ticker).close
        idx = yahoo('^GSPC').index
        x = a.reindex(idx[idx >= a.index.min()])
        audit(ticker+' session', x, 'Yahoo '+ticker,'SPX cash date','vol_'+ticker,
              'Cboe direct CSV blocked. Missing SPX session observations retained.')
        return x
    return yahoo(ticker).close


if __name__ == '__main__':
    def read(k):
        try:
            v = price(k)
            print(k, v.first_valid_index(), v.last_valid_index(), v.isna().sum(), flush=True)
        except Exception as e:
            print('failed',k,repr(e), flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(read,['2y','^VIX','^VVIX','^SKEW','CNH=X','EURUSD=X','TWD=X'] + [k+'=X' for k in ECB_CODES]))
