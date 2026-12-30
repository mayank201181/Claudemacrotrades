"""Verify ECB non-publication dates against python-holidays XECB before analysis."""
import holidays
import pandas as pd
from clocks import ecb
from common import ROOT

if __name__=='__main__':
    cal = holidays.ECB(years=range(1999,2027))
    q = ecb()
    closed = q[q.isna().all(axis=1)].index
    assert all(d.date() in cal for d in closed)
    df = pd.DataFrame({'date':closed, 'closure':[cal[d.date()] for d in closed],
                       'source':'python-holidays '+holidays.__version__+' ECB vs all-null ECB reference panel'})
    df.to_csv(ROOT/'tables'/'ecb_closures.csv',index=False)
