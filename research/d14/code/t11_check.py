"""Independent checks from the raw EUR quotations, deal ledger and source pins."""
from hashlib import sha256
from urllib.parse import quote
import csv
from datetime import datetime, timezone
import gzip
import io
import re
import subprocess
import sys
import unicodedata

import numpy as np
import pandas as pd

from t11 import OUT, ROOT, PEERS, PIN
from t11_freeze import SOURCE, C29, PIN as C29_REF
from common import get

def validate():
    assert sha256((OUT/'11_ledger.csv').read_bytes()).hexdigest()==PIN
    book=pd.read_csv(OUT/'11_ledger.csv').set_index('case')
    d=pd.read_csv(OUT/'11_peer_paths.csv')
    assert len(book)==41 and (book.scope=='minority').sum()==1
    assert d[['case','phase','window']].duplicated().sum()==0
    raw=pd.read_csv(ROOT/'.work/public/ECB_FX.csv').pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE')
    raw['EUR']=1
    raw['MXN']=pd.read_csv(ROOT/'.work/public/t11_mexican_peso.csv').set_index('TIME_PERIOD').OBS_VALUE
    raw=raw.loc[~raw.index.isin(pd.read_csv(OUT/'ecb_closures.csv').date)].loc['2003':]
    leg={}
    for ccy,names in PEERS.items():
        crosses=raw[names.split()].div(raw[ccy],axis=0)
        leg[ccy]=crosses.prod(axis=1,skipna=False)**(1/len(names.split()))
        assert leg[ccy].notna().all()
    turns=pd.read_csv(OUT/'11_peer_turns.csv')
    for row in d.itertuples():
        assert raw.index.get_loc(row.end)-raw.index.get_loc(row.start)==row.horizon
        for ccy,value in [('JPY',row.buyer_bp),(row.target,row.target_bp)]:
            calc=np.log(leg[ccy][row.end]/leg[ccy][row.start])*10000
            assert abs(calc-value)<.001,(row.case,calc,value)
        assert row.both==(row.buyer_bp<0 and row.target_bp>0)
        if row.start[:4]!=row.end[:4]:
            slices=turns[(turns.case==row.case)&(turns.phase==row.phase)&(turns.window==row.window)]
            assert len(slices)>=2 and slices.start.iloc[0]==row.start and slices.end.iloc[-1]==row.end
            assert slices.end[:-1].tolist()==slices.start[1:].tolist()
            assert np.allclose(slices[['buyer_bp','target_bp']].sum(),[row.buyer_bp,row.target_bp],atol=.002)
    a=d[(d.group=='announcement')&(d.window=='+1')]
    assert (len(a),a.target_bp.gt(0).sum(),a.buyer_bp.lt(0).sum(),a.both.sum())==(36,24,17,11)
    assert a[a.target!='USD'].target_bp.gt(0).sum()==7
    ctrl=sum((leg[k].diff(2)>0).sum() for k in a.target)/(len(a)*(len(raw)-2))
    assert abs(ctrl-.486075)<.00001
    c=d[(d.group.isin(['documented','reported'])) & (d.window=='D0')]
    assert len(c)==11 and set(c.loc[c.both==1,'case'])=={'altium','protective'}
    assert pd.read_csv(OUT/'11_peer_nearest.csv').query("leg=='buyer'").groupby('phase').size().eq(5).all()
    print('Paired returns, dates, turn segments, base rate and headline counts pass:',len(d),'windows.')

def verify_sources():
    """Optional retrieval of the primary and secondary dated evidence on the allowlist."""
    rows=[]
    def fetch(code,url):
        raw=get(quote(url,safe=':/%'),'t11_record_'+code,timeout=180)
        rows.append((code,url,sha256(raw).hexdigest()))
        return raw
    for code,url in SOURCE.items():
        if code=='C29': continue
        raw=fetch(code,url)
        if code.startswith('T') and code[1:].isdigit():
            txt=subprocess.check_output(['pdftotext','-layout','-','-'],input=raw).decode()
            txt=re.sub(r'\s+','',unicodedata.normalize('NFKC',txt))
            for anchor in {'T1':['TriPointeHomes','47.00'],'T2':['8,351','2026年5月11日'],
                           'T3':['4,003','2026年5月14日'],'T4':['DigitalBridge','2025年12月29日'],
                           'T5':['DigitalBridge','2026年9月30日','現金31億米ドル'],
                           'T6':['ShriramFinance','2026年4月8日','7,069億円'],'T7':['2,170']}[code]:
                assert anchor in txt,(code,anchor)
        if re.fullmatch('R[1-6]',code):
            buf=gzip.decompress(raw)
            for r in csv.DictReader(open(OUT/'11_ledger.csv')):
                if r['reference'].startswith(code+' '):
                    assert r['reference'].split()[1].encode() in buf
    c29=subprocess.check_output(['git','show',C29_REF+':'+C29],cwd=ROOT)
    rows.append(('C29',SOURCE['C29'],sha256(c29).hexdigest()))
    tracked={u for _,u,_ in rows}
    selected={r['case'] for r in csv.DictReader(open(OUT/'11_ledger.csv')) if r['reference'].startswith('C29 ')}
    for row in csv.DictReader(io.StringIO(c29.decode())):
        if row['case'] not in selected: continue
        for field in ['source','announcement_source','endpoint_source']:
            for j,url in enumerate(row[field].split('|')):
                if url and url not in tracked:
                    fetch(row['case']+'_'+field+str(j),url)
                    tracked.add(url)
    df=pd.DataFrame(rows,columns=['source','url','sha256'])
    df['as_fetched_utc']=datetime.now(timezone.utc).date().isoformat()
    df.to_csv(OUT/'11_source_checks.csv',index=False)

if __name__=='__main__':
    validate()
    if '--sources' in sys.argv: verify_sources()
