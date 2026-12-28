"""Fed H.10 daily reference histories and a same-date ECB extension. See D13 T05."""
from functools import lru_cache
import io
import xml.etree.ElementTree as ET
import zipfile
import pandas as pd

from common import get, audit, CUT, yahoo

H10='https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip'
EXR_BASE='https://data-api.ecb.europa.eu/service/data/EXR/'
EXR=EXR_BASE+'D.BRL+MXN+ZAR+USD.EUR.SP00.A?format=csvdata&detail=dataonly&endPeriod=2026-12-25'


@lru_cache(None)
def fed():
    terms = {}
    with zipfile.ZipFile(io.BytesIO(get(H10,'H10.zip',timeout=100))) as z, z.open('H10_data.xml') as f:
        for _, elem in ET.iterparse(f):
            if not elem.tag.endswith('}Series'):
                continue
            k = elem.get('SERIES_NAME')
            if '.B.' in k:
                raw = {r.get('TIME_PERIOD'):float(r.get('OBS_VALUE')) if r.get('OBS_STATUS')=='A'
                       else float('nan') for r in elem if r.tag.endswith('}Obs')}
                s = pd.Series(raw,dtype=float,name=k)
                s.index = pd.to_datetime(s.index)
                terms[k] = s.sort_index().loc[:CUT]
            elem.clear()
    return pd.DataFrame(terms)


@lru_cache(None)
def ecb_cross(cc):
    vals = pd.read_csv(io.BytesIO(get(EXR,'exr_more.csv',timeout=110)),parse_dates=['TIME_PERIOD'])
    p = vals.pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE').sort_index().loc[:CUT]
    from common import ROOT
    closed = pd.read_csv(ROOT/'tables'/'ecb_closures.csv',parse_dates=['date']).date
    off = p.index.isin(closed)&p.isna().all(axis=1)
    series = (p[cc]/p.USD).loc[~off]
    audit('USD'+cc+' ECB',series,EXR,'ECB reference date','ecb_'+cc,'units per USD from same-date EUR crosses')
    return series


if __name__=='__main__':
    print(fed().columns.tolist())
    for sym in ['BRL','MXN','ZAR']:
        print(sym,ecb_cross(sym).tail())

# FX histories for monthly scans. Start before ECB EXR with H.10 if available.
FEDMAP = dict(AUD='AL',NZD='NZ',GBP='UK',JPY='JA',CAD='CA',CHF='SZ',SEK='SD',NOK='NO',
              INR='IN',KRW='KO',SGD='SI',MYR='MA',THB='TH',TWD='TA',MXN='MX',
              ZAR='SF',BRL='BZ',CNY='CH',HKD='HK')


@lru_cache(None)
def fed_grid():
    from pandas.tseries.holiday import USFederalHolidayCalendar
    a = fed()
    holidays = USFederalHolidayCalendar().holidays(a.index[0],CUT)
    core = a[['RXI_N.B.JA','RXI_N.B.CA','RXI$US_N.B.UK']]
    return a.loc[~a.index.isin(holidays) | core.notna().any(axis=1)]


@lru_cache(None)
def noon(cc):
    x = fed_grid()['RXI_N.B.'+FEDMAP[cc]]
    end = x.last_valid_index()
    x = x.loc[x.first_valid_index():end]
    h = yahoo(cc+'=X','1h').close.tz_convert('America/New_York')
    h = h.loc[(h.index.hour==11)&(h.index.minute==0)]
    h.index = h.index.tz_localize(None).normalize()
    last = pd.bdate_range(end + pd.Timedelta(days=1),'2026-12-24')
    y = pd.concat([x,h.reindex(last)],verify_integrity=True)
    audit('USD'+cc+' NY noon',y,H10+' then Yahoo '+cc+'=X','Fed H.10 noon, 11:00–12:00 NY hourly close after '+str(end.date()),
          cc+'_noon','US federal closure removed only if JPY, CAD and GBP missing. No daily label shift.')
    return y


def twdref():
    return noon('TWD')


@lru_cache(None)
def home(cc):
    """USD value of one home unit for comparing local assets in their own directions."""
    from clocks import usd_cross, EXR as ECB
    if cc=='TWD':
        return 1/noon('TWD')
    if cc=='EUR':
        from clocks import ecb
        from common import ROOT
        closed = pd.read_csv(ROOT/'tables'/'ecb_closures.csv',parse_dates=['date']).date
        x = ecb().USD
        x = x.loc[~x.index.isin(closed)]
    else:
        x = 1/(ecb_cross(cc) if cc in ('ZAR','MXN','BRL') else usd_cross(cc))
    x = x.loc[x.first_valid_index():]
    note = 'ECB EXR from '+str(x.index[0].date())
    source = EXR if cc in ('ZAR','MXN','BRL') else ECB
    if cc in FEDMAP:
        direct = cc in ('NZD','AUD','GBP')
        key = ('RXI$US' if direct else 'RXI')+'_N.B.'+FEDMAP[cc]
        old = fed_grid()[key]
        old = old.loc[old.index<x.index[0]]
        if old.notna().any():
            old = old.loc[old.first_valid_index():]
            x = pd.concat([old if direct else 1/old,x],verify_integrity=True)
            note = key+' Fed H.10 NY noon to '+str(old.index[-1].date())+', '+note
            source = H10+' then '+source
    audit(cc+'USD long',x,source,'Official reference dates','home_'+cc,note)
    return x
