"""Freeze Singapore decision dates and policy direction independently of post-event returns."""
from base64 import b64decode
from gzip import decompress
from io import BytesIO
from hashlib import sha256
import json

import pandas as pd
from t09_inputs import D, W, blob, MAIN


def roster():
    decisions=pd.read_csv(W/'decisions.csv',parse_dates=['date']).set_index('date').sort_index().loc['2011':'2026']
    assert decisions.index.is_unique
    assert decisions.groupby(decisions.index.year).size().to_dict()=={
        year:(4 if year>=2024 or year==2022 else 3 if year==2015 else 2) for year in range(2011,2027)}
    assert decisions[decisions.off_cycle].index.strftime('%Y-%m-%d').tolist()==['2015-01-28','2022-01-25','2022-07-14']
    other=pd.read_csv(BytesIO(blob(MAIN,'research/c47_inputs/events.csv'))).query("type=='SG_MAS'")
    assert other.utc.str[11:].eq('00:00Z').all()
    assert decisions.loc['2014-10':].index.equals(pd.to_datetime(other.utc.str[:10]).sort_values().pipe(pd.DatetimeIndex))
    archive=json.loads(blob(MAIN,'nextdays/history/SG_MAS.json'))
    notes=json.loads(decompress(b64decode(archive['data'])))[0]
    note={pd.Timestamp(r[0][:10]):r[7] for r in notes if '2011'<=r[0][:4]<='2026'}
    assert sorted(note)==list(decisions.index)
    for d,r in decisions.iterrows():
        text=note[d].lower()
        if r.stance=='tighten':
            assert 'raised' in text or 'higher' in text
        elif r.stance=='ease':
            assert 'lower' in text or 'set to zero' in text
        else:
            assert r.stance=='unchanged' and 'unchanged' in text
    assert decisions.index.to_series().diff().dt.days.max()<=210
    z=decisions[['stance','off_cycle','slope_change','centre_change','width_change','statement_url']].copy()
    z['utc_date_only']=z.index<'2014-10-01'
    path=D/'t09_roster.csv'
    contents=z.to_csv(index_label='date').encode()
    if path.exists():
        assert contents==path.read_bytes()
    else:
        path.write_bytes(contents)
    return z


if __name__=='__main__':
    d=roster()
    print(d.stance.value_counts(),d.index.to_series().diff().max(),d.statement_url.isna().sum())
    print(sha256((D/'t09_roster.csv').read_bytes()).hexdigest())
