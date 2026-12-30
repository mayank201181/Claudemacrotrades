"""Reconcile the 30y auction-method break and the two missing MOF dates.

Keep the independent source separate. No bridge across missing MOF closes.
"""
from pathlib import Path
from datetime import datetime, timezone
from hashlib import sha256
import json
import subprocess
import pandas as pd
import requests

from t11_roster import OUT,CACHE

ROOT=OUT.parent/'.cache/mof-check'
REPORT='https://www.mof.go.jp/english/policy/jgbs/publication/debt_management_report/2026/esaimu2026.pdf'
URL=('https://raw.githubusercontent.com/fdo2a/fdo2a.github.io/'
     'ad0dd335570c66cd22483f3b7e9b32c78e66c0cd/japan/data/daily/candidate/')
TENORS=['2Y','10Y','30Y']


def observations(x):
    if isinstance(x,list):
        for y in x:
            yield from observations(y)
    elif isinstance(x,dict):
        if x.get('field_id') in ['jgb.'+k+'.yield' for k in TENORS]:
            yield x
        for v in x.values():
            yield from observations(v)


def read(name,url):
    file=ROOT/name
    if not file.exists():
        reply=requests.get(url,timeout=25,allow_redirects=False)
        reply.raise_for_status()
        file.write_bytes(reply.content)
    data=file.read_bytes()
    stamp=datetime.fromtimestamp(file.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')
    return data,dict(file=name,url=url,sha256=sha256(data).hexdigest(),retrieved_utc=stamp)


def run():
    ROOT.mkdir(exist_ok=True,parents=True)
    pdf,source=read('debt.pdf',REPORT)
    assert source['sha256']=='40ba9edaca746454b9f4204cb2c5a53fd12b2df0926ae2e79cabb79bc00084f8'
    pages=subprocess.check_output(['pdftotext','-layout','-','-'],input=pdf).decode().split('\f')
    assert 'conventional (multiple price)' in pages[37]
    assert '07.4 Alteration of auction system for 30-Year Bonds (conventional method)' in ' '.join(pages[124].split())
    sources=[source]
    a=pd.read_csv(OUT/'t11_auctions.csv').query('tenor==30')
    assert (a.date.lt('2007-04-01')==a.avg_price.isna()).all()
    assert (a.date.lt('2007-04-01')==a.avg_yield.isna()).all()
    assert a[a.date.ge('2007-04-01')].date.iloc[0]=='2007-04-17'
    # Neither a missing average bid nor a common price justifies a zero bid tail.
    mof=pd.read_csv(CACHE/'short.csv',encoding='cp932',skiprows=1,index_col=0,na_values='-')
    mof=mof[mof.index.astype(str).str.match('2026/12/')]
    mof.index=pd.to_datetime(mof.index)
    lines=[]
    for day in pd.bdate_range('2026-12-17','2026-12-29'):
        name=day.strftime('%Y-%m-%d')+'.json'
        data,source=read(name,URL+name)
        sources.append(source)
        doc=json.loads(data)
        assert doc['session']==name[:10]
        for x in observations(doc):
            tenor=x['field_id'].split('.')[1]
            usable=x['status']=='current' and x['observation_date']==name[:10] and x['source_id']=='naver:jgb'
            obs=x['value'] if usable else None
            level=mof.loc[day,tenor] if day in mof.index else None
            lines.append(dict(session=day.date(),tenor=tenor,archived_date=x['observation_date'],
                              source=x['source_id'],status=x['status'],naver_pct=obs,mof_pct=level,
                              difference_bp=100*(obs-level) if obs and level else None,
                              snapshot_utc=doc['ran_at']))
    t=pd.DataFrame(lines)
    assert len(t)==27 and not t.duplicated(['session','tenor']).any()
    assert t.naver_pct.count()==24 and t.difference_bp.count()==18
    assert t.loc[t.status=='stale','naver_pct'].isna().all()
    t.to_csv(OUT/'t11_crosscheck.csv',index=False,float_format='%.6g')
    pd.DataFrame(sources).to_csv(OUT/'t11_crosscheck_sources.csv',index=False)
    print(t.groupby('tenor').difference_bp.agg(['count','min','max']))
    print(t.tail(6).iloc[:,:7].to_string(index=False))


if __name__=='__main__':
    run()
