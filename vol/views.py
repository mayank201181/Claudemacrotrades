"""Publish compact, single-request table projections of public Vol aggregates."""
from __future__ import annotations

import base64
import gzip
import json
from collections import defaultdict
from pathlib import Path

from .engine import TENORS

HIST=('full','10Y','5Y','2Y','1Y')
FIELDS=('ratio','range','iv','rv','iv_rv')
# The RV column shows close-to-close RV over the window (the same RV that IV/RV divides by).
SRC={'rv':'classic_rv'}
EPOCHS=('2Y','1Y','6M','3M')
METRICS=('range','terminal_abs','terminal_hit','touch_up','touch_down','touch_either','no_touch',
         'touch_up_1_5','touch_down_1_5','touch_either_1_5','no_touch_1_5')
GROUPS={'short':(5,10),'gamma':(21,42,63),'vega':(126,252)}
SNAP_COLS=('symbol','mark','start','end','observed_at','iv_date','entry_iv_date','iv_n','iv_first','iv_hist_n',
           'iv_status','ratio_now','values','ranks','counts','firsts')
TERM_COLS=('symbol','levels','slopes')
SWAP_COLS=('symbol','n','mean_variance_pnl','positive_rate','positive_hits','positive_neff','first_entry','last_entry','last_expiry','iv_first','iv_last')
RANK_COLS=('symbol','metric','full','recent','delta','change_pct','lo','hi','sig','n','neff','end','unit','reading')


def encode(rows):
    serial=json.dumps(rows,allow_nan=False,separators=(',',':')).encode()
    return base64.b64encode(gzip.compress(serial,compresslevel=6,mtime=0)).decode('ascii')


def write(path,as_of,cols,rows,**extra):
    doc=dict(v=1,as_of=as_of,columns=cols,codec='gzip+base64+json',data=encode(rows),**extra)
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(doc,allow_nan=False,separators=(',',':'))+'\n')


def write_views(out:Path,metadata:list[dict],result:dict)->dict:
    out=Path(out);dates=set();snaps=defaultdict(list);swaps=defaultdict(list);terms=defaultdict(list)
    for info in sorted(metadata,key=lambda x:x['symbol']):
        symbol=info['symbol'];detail=json.loads((out/'assets'/(symbol+'.json')).read_bytes());dates.add(detail['as_of'])
        for key,d in detail['tenors'].items():
            t=int(key);iv=d.get('iv_info') or {};sw=d.get('swap') or {}
            swaps[t].append([symbol]+[sw.get(k) for k in SWAP_COLS[1:]])
            for mark,k,pk in [('completed','current','percentiles'),('provisional','provisional','provisional_percentiles')]:
                curr=d.get(k)
                if not curr:continue
                pct=d.get(pk) or {}
                hist=[[(pct.get(SRC.get(f,f)) or {}).get(h) or {} for f in FIELDS] for h in HIST]
                snaps[t].append([symbol,mark,curr.get('start'),curr.get('end'),curr.get('observed_at'),curr.get('iv_date'),
                                curr.get('entry_iv_date'),curr.get('iv_n'),iv.get('history_start'),iv.get('history_n'),iv.get('status'),curr.get('ratio_now'),
                                [curr.get(SRC.get(f,f)) for f in FIELDS],*[[[r.get(attr) for r in row] for row in hist] for attr in ('p','n','first')]])
        for name,ts in GROUPS.items():
            levels=[]
            for t in ts:
                d=detail['tenors'].get(str(t),{});curr=d.get('current') or {};p=d.get('percentiles') or {}
                levels.append([curr.get('iv'),curr.get('classic_rv'),curr.get('iv_rv'),curr.get('iv_date'),curr.get('end'),
                               [[((p.get(k) or {}).get(h) or {}).get('p') for k in ('iv','classic_rv','iv_rv')] for h in HIST]])
            slopes=[]
            for l in detail.get('slopes',[]):
                if l['group']==name:
                    ps=l.get('pct') or {}
                    slopes.append([l['short'],l['long'],l['metric'],l.get('value'),l.get('date'),[(ps.get(h) or {}).get('p') for h in HIST]])
            terms[name].append([symbol,levels,slopes])
    if len(dates)!=1:raise ValueError('Asset sharding requires one published as-of date')
    as_of=dates.pop()
    for t in TENORS:
        write(out/'snap'/f'{t}.json',as_of,SNAP_COLS,snaps[t],tenor=t,histories=HIST,fields=FIELDS)
        write(out/'swap'/f'{t}.json',as_of,SWAP_COLS,swaps[t],tenor=t)
    for name,ts in GROUPS.items():
        write(out/'term'/(name+'.json'),as_of,TERM_COLS,terms[name],group=name,tenors=ts,histories=HIST,rv_basis="classic_rv")
    ranks=defaultdict(list)
    for r in result['evolving']:
        if r['delta'] is not None and r['delta']!=0:ranks[r['tenor'],r['cohort'],r['metric']].append(r)
    for t in TENORS:
        for cohort in EPOCHS if t<=21 else EPOCHS[:2]:
            rows=[]
            for metric in METRICS:
                rset=ranks[t,cohort,metric];change='change_pct' if metric in ('range','terminal_abs') else 'delta'
                for direction in (1,-1):
                    selected=(r for r in rset if r[change] is not None and direction*r[change]>0)
                    best=sorted(selected,key=lambda r:(-direction*r[change],r['symbol']))[:30]
                    rows.extend([[r.get(c) for c in RANK_COLS] for r in best])
            write(out/'ranks'/f'{t}_{cohort}.json',as_of,RANK_COLS,rows,tenor=t,cohort=cohort)
    return {'views':{'tenors':list(TENORS),'histories':HIST,'snapshot_fields':FIELDS,'evolving_metrics':METRICS,
                     'paths':{'snap':'snap/{tenor}.json','term':'term/{group}.json','swap':'swap/{tenor}.json',
                              'evolving':'ranks/{tenor}_{cohort}.json','asset':'assets/{symbol}.json'}}}
