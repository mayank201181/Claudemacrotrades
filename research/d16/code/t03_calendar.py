"""Keep 30 December Spain verification apart from the 29 December snapshot."""
import json
from hashlib import sha256

import pandas as pd
import requests
from t03_inputs import OUT, CACHE

POST = 'https://raw.githubusercontent.com/catchymangos/-trmnl-fxstreet-calendar/ad34da595383a5feb5981497a7f54fee4f9e98da/docs/calendar.json'
POST_HASH = 'd316e08bad6a6ca49111da01699a818996bff94d022434a75c0fe760a58d7bbc'


def fetch(path,url,digest):
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        r = requests.get(url,allow_redirects=False,timeout=40)
        assert r.status_code == 200 and sha256(r.content).hexdigest() == digest
        path.write_bytes(r.content)
    assert sha256(path.read_bytes()).hexdigest() == digest
    return json.loads(path.read_bytes())


if __name__=='__main__':
    rows = []
    receipts = pd.read_csv(OUT/'t01_sources.csv').set_index('file')
    times = pd.read_csv(OUT/'t01_future.csv').groupby('receipt').snapshot_utc.first()
    for source in ['fxs','fflive','tv','mfb','fxs_post']:
        if source=='fxs_post':
            url, digest, ts = POST, POST_HASH, '2026-12-30T13:43:08Z'
            path = CACHE/'catchymangos.json'
        else:
            url,digest = receipts.loc[source+'.json',['url','sha256']]
            ts = times[source]
            path = CACHE.parent/'t01'/(source+'.json')
        data = fetch(path,url,digest)
        for z in data if isinstance(data,list) else data['events']:
            title = z.get('title',z.get('name'))
            tm = z.get('date_utc',z.get('datetime',z.get('date')))
            if tm.startswith('2026-12-30T08:00') and (z['country']=='ES' and 'Consumer Price' in title and 'YoY' in title or 'Spanish Flash CPI' in title):
                country = 'ES'
            elif tm.startswith('2027-01-06T10:00') and source!='fxs_post' and z['country'] in ('EUR','EMU','EU') and ('Inflation Rate YoY' in title or 'CPI Flash Estimate y/y' in title or 'Consumer Prices (YoY)' in title):
                country = 'EA'
            else:
                continue
            rows.append(dict(vintage_utc=ts,source=source,country=country,title=title,time_utc=tm,
                             actual=z['actual'],calendar=z.get('consensus',z.get('forecast')),prior=z.get('previous'),
                             url=url,digest=digest))
    panel = pd.DataFrame(rows)
    assert len(panel[panel.country=='ES'])==5 and len(panel[panel.country=='EA'])==8
    assert not panel.loc[panel.source=='fxs_post','country'].eq('EA').any()
    panel.to_csv(OUT/'t03_calendar.csv',index=False)
    print(panel.iloc[:,:8].to_string(index=False))
