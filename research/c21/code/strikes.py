"""Cornell ILR Labor Action Tracker as actually archived BEFORE each NFP.

No code from the archive is executed. Old deployments contain a JSON array
with a JavaScript assignment prefix. Use only public dates and aggregate counts.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import time
import pandas as pd
import requests
from design import ASOF
from sources import CACHE,D,T,save
from events import survey

API='https://api.github.com/repos/ilrWebServices/StrikeSiteTracker/commits'
RAW='https://raw.githubusercontent.com/ilrWebServices/StrikeSiteTracker/'
STORE=CACHE/'ilr'


def get_one(rec):
    period,deadline,old=rec
    item=STORE/(period+'.json')
    if old:
        rev=old['sha']
        stamp=pd.Timestamp(old['commit_utc'])
    else:
        url=API+'?sha=gh-pages&until='+deadline.strftime('%Y-%m-%dT%H:%M:%SZ')+'&per_page=1'
        h=requests.get(url,timeout=45)
        h.raise_for_status()
        if not h.json():
            return dict(period=period,cutoff=deadline,status='no deployment')
        meta=h.json()[0]
        stamp=pd.Timestamp(meta['commit']['committer']['date'])
        rev=meta['sha']
    assert stamp<deadline
    if item.is_file():
        data=item.read_bytes()
        file='geodata.js' if data.startswith(b'window.') else 'labor_actions.json'
    else:
        candidates=['geodata.js','labor_actions.json']
        if period>='2025-05':
            candidates.reverse()
        for file in candidates:
            r=requests.get(RAW+rev+'/'+file,timeout=60)
            if r.status_code==404:
                continue
            r.raise_for_status()
            data=r.content
            item.write_bytes(data)
            break
        else:
            return dict(period=period,cutoff=deadline,status='no action table',commit_utc=stamp,sha=rev)
    digest=sha256(data).hexdigest()
    if old:
        assert digest==old['sha256']
    js=json.loads(data.decode('utf-8-sig').strip().removeprefix('window.geodata=').rstrip(';'))
    if isinstance(js,dict):
        rows=[(r.get('Action_type'),r.get('Employer'),r.get('Start_date'),r.get('End_date'),
               r.get('Approximate_Number_of_Participants')) for r in js.values()]
    else:
        rows=[(r.get('Strike or Protest') or r.get('Strike or protest or lockout?') or
               r.get('Strike or Protest or Lockout'),r.get('Employer'),r.get('Start Date'),r.get('End Date'),
               r.get('Approximate Number of Participants') or r.get('approx # Employees Participating')
               or r.get('Approximate  Number of Employees')) for r in js]
    s=pd.DataFrame(rows,columns=['kind','firm','start','end','size']).drop_duplicates(['firm','start','end'])
    s=s[s.kind=='Strike'].copy()
    s['start']=s.start.astype(str).str.replace(r'^21-', '2021-',regex=True)
    s['start']=pd.to_datetime(s.start,errors='coerce',format='mixed')
    s['end']=pd.to_datetime(s.end,errors='coerce',format='mixed')
    s['people']=pd.to_numeric(s['size'].astype(str).str.replace(',','',regex=False),errors='coerce')
    en=survey(period)
    be=en-pd.Timedelta(days=6)
    begun=s.start.between(be,en)
    overlaps=(s.start<=en)&(s.end>=be)
    full=(s.start<=be)&(s.end>=en)
    unresolved=(s.start<=en)&s.end.isna()
    recent=unresolved&(s.start>=be-pd.Timedelta(days=35))
    assert (s.start.dt.year>=2021).sum()>0
    row=dict(period=period,cutoff=deadline,status='ok',commit_utc=stamp,sha=rev,file=file,
             sha256=digest,url=RAW+rev+'/'+file,observed_strikes=len(s),survey_end=en,
             last_in_file=s.start.max(),begun=int(begun.sum()),overlap_closed=int(overlaps.sum()),
             full_closed=int(full.sum()),open_end=int(unresolved.sum()),recent_open=int(recent.sum()),
             large_closed=int((full&(s.people>=1000)).sum()),large_open=int((recent&(s.people>=1000)).sum()),
             any_seen=int((overlaps|recent).any()),large_seen=int(((full|recent)&(s.people>=1000)).any()))
    return row


def run():
    STORE.mkdir(exist_ok=True)
    f=pd.read_csv(D/'events.csv',parse_dates=['time_utc'])
    p=f[(f.release=='NFP') & (f.period>='2021-01')]
    file=D/'strike_vintages.csv'
    old=pd.read_csv(file).set_index('period').to_dict('index') if file.exists() else {}
    queue=[(r.period,min(r.time_utc,pd.Timestamp(ASOF))-pd.Timedelta(seconds=1),old.get(r.period) if old.get(r.period,{}).get('status')=='ok' else None)
           for r in p.itertuples()]
    def try_one(rec):
        for trial in range(3):
            try:
                return get_one(rec)
            except (requests.RequestException,ValueError,AssertionError) as e:
                if trial==2:
                    print(rec[:2],repr(e),flush=True)
                    return dict(period=rec[0],cutoff=rec[1],status='unavailable')
                time.sleep(2+trial)
    with ThreadPoolExecutor(3) as pool:
        data=pd.DataFrame(pool.map(try_one,queue))
    print(data.status.value_counts())
    save(data,'strike_vintages',D)


if __name__=='__main__':
    run()
