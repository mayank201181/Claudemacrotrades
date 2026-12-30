"""Extract the three US jobs fields from the four frozen pre-close calendar files."""
import json
from hashlib import sha256
import pandas as pd
from t01_inputs import CACHE,OUT

FIELDS={
    'payrolls_k':['Non Farm Payrolls','Non Farm Payrolls (Dec)','Non-Farm Employment Change','Nonfarm Payrolls'],
    'unemployment_pct':['Unemployment Rate','Unemployment Rate (Dec)'],
    'earnings_mom_pct':['Average Hourly Earnings MoM','Average Hourly Earnings MoM (Dec)',
                        'Average Hourly Earnings m/m','Average Hourly Earnings (MoM)']
}


def clean(x):
    return float(str(x).replace('%','').replace('K','')) if x is not None and str(x).strip() else None


def run():
    receipts=pd.read_csv(OUT/'t01_sources.csv').set_index('file')
    stamps=pd.read_csv(OUT/'t01_future.csv').groupby('receipt').snapshot_utc.first()
    rows=[]
    for name,stamp in stamps.items():
        f=name+'.json'
        raw=(CACHE/f).read_bytes()
        assert sha256(raw).hexdigest()==receipts.at[f,'sha256']
        obj=json.loads(raw)
        for row in obj if isinstance(obj,list) else obj['events']:
            if row.get('country') not in ['US','USD']:
                continue
            title=row.get('title',row.get('name',''))
            clock=row.get('date_utc',row.get('datetime',row.get('date')))
            if not clock or not str(clock).startswith('2027-01-08'):
                continue
            for field,labels in FIELDS.items():
                if title not in labels:
                    continue
                assert pd.Timestamp(clock)==pd.Timestamp('2027-01-08T13:30:00Z')
                assert clean(row.get('actual')) is None
                rows.append(dict(receipt=name,snapshot_utc=stamp,release_utc=clock,title=title,field=field,
                                 calendar_forecast=clean(row.get('forecast',row.get('consensus'))),
                                 previous=clean(row.get('previous')),url=receipts.at[f,'url']))
    a=pd.DataFrame(rows)
    x=a.pivot(index='receipt',columns='field',values='calendar_forecast')
    assert len(a)==12 and x.loc[['fflive','fxs']].isna().all().all()
    assert x.loc['tv',list(FIELDS)].tolist()==[67,4.1,.3]
    assert x.loc['mfb',list(FIELDS)].tolist()==[25,4.1,.2]
    a.to_csv(OUT/'t04_future.csv',index=False,float_format='%.5g')
    print(x)


if __name__=='__main__':
    run()
