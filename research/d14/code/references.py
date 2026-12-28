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
