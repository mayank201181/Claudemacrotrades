"""Independent check of the 12 missing NY euro closes from topic 12's captured tape.

Run after t12_inputs if refreshing raw sources. The saved tail lets t03_state
run in topic order. The original event-time marks never use this file.
"""
from hashlib import sha256
import json
import pandas as pd
from t03_state import OUT, NY, END, oanda


def audit_tail():
    src = pd.read_csv(OUT/'t12_sources.csv').set_index('file').loc['EURUSD.json']
    raw = (OUT.parent/'.cache/t12/EURUSD.json').read_bytes()
    assert sha256(raw).hexdigest()==src.sha256
    q, = json.loads(raw)['chart']['result']
    assert q['meta']['symbol']=='EURUSD=X'
    t = pd.to_datetime(q['timestamp'],unit='s',utc=True).tz_convert(NY)
    quotes = pd.DataFrame(q['indicators']['quote'][0],index=t)
    h = quotes[(t.hour==16)&(t.minute==0)&(t.second==0)].copy()
    h['bar_open_utc']=h.index.tz_convert('UTC')
    h.index = h.index.tz_localize(None).normalize()
    assert h.index.is_unique
    old = oanda()
    overlap=((old/h.close-1)*10000).abs().dropna()
    assert len(overlap)>300 and overlap.quantile(.95)<20
    missing=old.loc['2026-12-11':END]
    assert len(missing)==12 and missing.isna().all() and old.last_valid_index()==pd.Timestamp('2026-12-10')
    x=h.loc[missing.index].copy()
    assert x.close.between(x.low,x.high).all() and x.high.gt(x.low).all()
    x['prior_overlap_n']=len(overlap)
    x['abs_p95_bp']=overlap.quantile(.95)
    x['archive_sha256']=src.sha256
    x[['bar_open_utc','close','prior_overlap_n','abs_p95_bp','archive_sha256']].to_csv(
        OUT/'t03_recent_ny.csv',index_label='date',float_format='%.10g')


if __name__=='__main__':
    audit_tail()
