"""Freeze all January clocks, including unavailable and pending outcomes."""
import json
from io import BytesIO
import exchange_calendars as xc
import pandas as pd
from t06_inputs import DIR,O,D12,blob

GRID=xc.get_calendar('XNYS',start='2007-01-01',end='2027-03-01').sessions


def calendar():
    rules={r['id']:r.get('roll_business_days') for r in json.loads((DIR/'rules.json').read_text())['indexes']}
    clock=pd.read_csv(BytesIO(blob(D12,'research/d12/tables/t6_calendar.csv')))
    clock=clock[clock.year.between(2010,2027)]
    assert len(clock)==36 and not clock.duplicated(['index','year']).any()
    assert clock.groupby('index').size().to_dict()=={'BCOM':18,'GSCI':18}
    rows=[]
    for row in clock.to_dict('records'):
        y=row['year']
        days=GRID[(GRID.year==y)&(GRID.month==1)]
        ix='SPGSCI' if row['index']=='GSCI' else 'BCOM'
        seq=days[[d-1 for d in rules[ix]]]
        assert seq.strftime('%Y-%m-%d').tolist()==[row[f'd{i}'] for i in range(5)]
        k=GRID.get_loc(seq[0])
        rows.append(dict(**row,lead_start=GRID[k-11],year_close=GRID[GRID.year==y-1][-1],
                         pre=GRID[k-1],lag_end=GRID[k+14]))
    return pd.DataFrame(rows)


if __name__=='__main__':
    dates=calendar()
    dates.to_csv(O/'t06_calendar.csv',index=False)
    print(dates[dates.year==2027].to_string(index=False))
