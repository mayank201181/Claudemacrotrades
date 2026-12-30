"""Optional independent cash session check. Uses exchange_calendars 4.13.4."""
from pathlib import Path
import exchange_calendars as xc
import pandas as pd

D=Path(__file__).resolve().parents[1]/'tables'
calendar=xc.get_calendar('XNYS', start='2007-01-01', end='2027-01-31')
closed=pd.bdate_range('2007-01-01','2027-01-31').difference(calendar.sessions)
pd.DataFrame(dict(date=closed,venue='XNYS',provider='exchange_calendars',version=xc.__version__)).to_csv(
    D/'05_closures.csv',index=False)
