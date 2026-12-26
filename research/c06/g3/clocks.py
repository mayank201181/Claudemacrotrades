"""Test published deadlines around shortened sessions and the daily 17:00 NY roll."""
from datetime import datetime
import json
import exchange_calendars as xc
import pandas as pd
from books import INDEX

def main():
    clocks=INDEX['clocks']
    last=pd.Timestamp(INDEX['cutoff'])
    calendar=xc.get_calendar('XNYS',start=last.date()-pd.Timedelta(days=12),end=last.date()+pd.Timedelta(days=45))
    early=[]
    for t,label in clocks['US'][1:]:
        bell=calendar.session_close(pd.Timestamp(label))
        due=pd.Timestamp(t,unit='s',tz='UTC')
        assert due>=bell
        if due!=bell:early.append(dict(label=label,bell_utc=bell.isoformat(),admission_utc=due.isoformat()))
    rolls=clocks['FX'][1:]
    assert all(pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d %H:%M')==label+' 17:00'
               for t,label in rolls)
    print(json.dumps(dict(us_checked=len(clocks['US'])-1,short_sessions=early,fx_1700=len(rolls)),indent=2))
if __name__=='__main__':main()
