"""Strict schemas for A44 aggregate tables and monthly rolling statistics."""
from __future__ import annotations

import base64
from datetime import date
import gzip
import io
import json
import math
import re

import numpy as np

from attention.score import validate_forward
from .audit_output import (RAW_KEY, bounded_list, check_string, fields, numeric,
                           require, symbols)
from .mechanical import REASONS, shared_components

COHORTS = ['full', '2Y', '1Y', '6M', '3M']
TENORS = [21, 63, 126]
METRICS = ['excess', 'joint', 'conditional', 'lift']
EV_COLS = 'ci ti si side move target end n a c j effJ effC rho nr dlift dcond liftlo lifthi condlo condhi dexc exclo exchi djoint jointlo jointhi stale'.split()
CHART_COLS = 'ord side ti month n a c j rho nr'.split()
RANK = 'a adir b bdir amove bmove tenor cohort metric full recent delta lo hi sig n neff end related reading jf jr exf exr rf rr ac bc'.split()
RANK_LIMIT = 150
ATTENTION = ('a adir b bdir amove bmove tenor cohort signal signals score jf jr dj dleg exf exr dex rf rr drho pj px hits win '
             'neff zj zx end related ac bc why').split()
ATTENTION_SIGNALS = ['joint_surge', 'joint_drop', 'correl_rise', 'correl_fall', 'rho_flip', 'extreme']
IMPLIED = ('a adir b bdir tenor amove bmove status reason quote_date expiry cross age_days iv_a iv_b iv_cross '
           'n_a n_b n_cross rho t_years implied_joint forward_joint forward_ratio_a forward_ratio_b related spot_timing value_date realised_end '
           'realised_full realised_2y realised_1y gap_full gap_2y gap_1y').split()


def ranks(items, limit, assets, compact=False):
    for row in bounded_list(items, limit):
        fields(row,RANK,['a','adir','b','bdir','delta','sig','reading'])
        require(row['a'] in assets and row['b'] in assets and row['a']!=row['b'], 'unknown rank symbols')
        require(row['adir'] in ('up','down') and row['bdir'] in ('up','down'), 'invalid rank direction')
        require(type(row['sig']) is bool and numeric(row['delta']), 'invalid change evidence')


def related(doc, assets):
    fields(doc,'pairs reasons shared',['pairs','reasons'],['pairs','reasons','shared'])
    if 'shared' in doc:
        require(doc['shared'] == shared_components(assets), 'unverified shared spread components')
    require(doc['reasons']==REASONS, 'unknown mechanical reason code')
    for k, codes in doc['pairs'].items():
        a,b=k.split('__')
        require(a in assets and b in assets and a<b,'invalid mechanical pair')
        require(isinstance(codes,list) and codes and set(codes)<=REASONS.keys() and len(set(codes))==len(codes),'unknown exclusion codes')


def grid(rows):
    for row in rows:
        yield tuple(row)


def unpack(doc, columns, maximum):
    require(doc['codec']=='gzip+base64+json' and columns==doc['columns'],'unexpected derived row schema')
    data=base64.b64decode(doc['data'],validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
        raw=f.read(5_000_001)
    require(len(raw)<=5_000_000 and not RAW_KEY.search(raw),'unapproved encoded data')
    # A numerical matrix with the prescribed dimensions is the only allowed payload.
    require(not re.search(rb'["{}]|NaN|Infinity',raw),'invalid encoded numeric table')
    records=bounded_list(json.loads(raw),maximum)
    if not records:return np.empty((0,len(columns)))
    data=np.asarray(records,dtype=float)
    require(data.ndim==2 and data.shape[1]==len(columns) and not np.isinf(data).any(),'invalid numeric table')
    return data


def category(v, lo, hi):
    return np.isfinite(v) & (v==np.floor(v)) & (v>=lo) & (v<=hi)


def counts(table, offsets):
    n,a,c,j=(table[:,i] for i in offsets)
    require(all(category(x,0,1_000_000).all() for x in (n,a,c,j)), 'invalid aggregate counts')
    require(((j<=a)&(j<=c)&(a<=n)&(c<=n)&(a+c-j<=n)).all(), 'inconsistent co-hit counts')


def cell_doc(doc, stem, assets):
    nested='candidates candidate_status tenors cohorts columns data'.split()
    fields(doc, ['v','as_of','build_id','anchor','direction','unit','anchor_move','codec',*nested],
           ['anchor','direction',*nested],nested)
    require(stem==doc['anchor']+'_'+doc['direction'] and doc['direction'] in ('up','down') and doc['anchor'] in assets, 'invalid evolving filename')
    c=doc['candidates'];symbols(c)
    statuses=bounded_list(doc['candidate_status'],len(c))
    require(len(statuses)==len(c),'wrong number of freshness stamps')
    for state in statuses:fields(state,'status end')
    require(set(c)<=assets-{doc['anchor']} and doc['tenors']==TENORS and doc['cohorts']==COHORTS,'invalid evolving grid')
    t=unpack(doc,EV_COLS,len(c)*11)
    if len(t):
        ci,ti,si=(t[:,i] for i in range(3))
        require((category(ci,0,len(c)-1)&category(ti,0,2)&category(si,0,4)&((ti==0)|(si<3))).all(),'invalid horizon or candidate')
        require(len(np.unique((ci*3+ti)*5+si))==len(t),'duplicate evolving cell')
        require((np.isin(t[:,3],[-1,1]) & np.isin(t[:,-1],[0,1])).all(),'invalid side/staleness')
        counts(t,(7,8,9,10))
        rho=t[:,13]
        require((np.isnan(rho)|(abs(rho)<=1.00000001)).all(),'invalid daily correlation')
    return len(t)


def chart_doc(doc,stem,assets):
    a,b=stem.split('__')
    nested=['columns','data','tenors']
    fields(doc,['v','as_of','statistics_as_of','a','b','tenors','build_id','columns','data','codec','end','status','stale'],['a','b',*nested],nested)
    require(a in assets and b in assets and a<b and (a,b)==(doc['a'],doc['b']) and doc['tenors']==TENORS,'invalid rolling chart')
    current=doc['as_of'][:7].replace('-','')
    maximum=(int(current[:4])-2004)*12*12
    t=unpack(doc,CHART_COLS,maximum)
    if len(t):
        order,side,tenor,month=(t[:,i] for i in range(4))
        require((category(order,0,1)&np.isin(side,[-1,1])&category(tenor,0,2)&category(month,200501,int(current))&category(month%100,1,12)).all(),'chart has non-monthly coordinates')
        require(len(np.unique(((order*2+(side==1))*3+tenor)*1_000_000+month))==len(t),'more than one observation per contract/month')
        counts(t,(4,5,6,7))
        require((np.isnan(t[:,8])|(abs(t[:,8])<=1.00000001)).all(),'invalid rolling correlation')
    return len(t)


def rank_doc(doc,stem,assets):
    fields(doc,'v as_of build_id tenor cohort metric counts unrelated all',['tenor','cohort','metric','unrelated','all'],['counts','unrelated','all'])
    if 'counts' in doc:
        fields(doc['counts'],'unrelated all',[],['unrelated','all'])
        for group in doc['counts'].values():
            fields(group,'strengthening breaking_down',[],['strengthening','breaking_down'])
            require(all(type(v) is int and v>=0 for v in group.values()),'invalid ranking counts')
    require(stem==f"{doc['tenor']}_{doc['cohort']}_{doc['metric']}" and doc['tenor'] in TENORS and doc['metric'] in METRICS and doc['cohort'] in COHORTS[1:], 'invalid change ranking')
    require(doc['tenor']==21 or doc['cohort'] not in ['6M','3M'],'underpowered tenor/span')
    for tag in ('unrelated','all'):
        group=doc[tag];fields(group,'strengthening breaking_down',['strengthening','breaking_down'],['strengthening','breaking_down'])
        for k,rows in group.items():ranks(rows,RANK_LIMIT,assets)


def attention_doc(doc,stem,assets):
    nested=['signals','labels','counts','totals','rows','related_rows']
    fields(doc,['v','as_of','build_id','cohort',*nested],['cohort','rows'],nested)
    require(stem==doc['cohort'] and doc['cohort'] in COHORTS[1:],'invalid attention cohort')
    require(doc['signals']==ATTENTION_SIGNALS,'unknown attention signals')
    fields(doc['labels'],ATTENTION_SIGNALS,ATTENTION_SIGNALS)
    for group in ('counts','totals'):
        fields(doc[group],'unrelated related',[],['unrelated','related'])
    for k,v in doc['totals'].items():require(type(v) is int and v>=0,'invalid attention totals')
    for k,v in doc['counts'].items():
        fields(v,ATTENTION_SIGNALS)
        require(all(type(n) is int and n>=0 for n in v.values()),'invalid attention counts')
    for key,limit in (('rows',200),('related_rows',40)):
        for row in bounded_list(doc.get(key,[]),limit):
            fields(row,[*ATTENTION,'fwd'],['a','adir','b','bdir','tenor','signal','signals','score','why'],['signals','fwd'])
            validate_forward(row,doc['as_of'])
            require(row['a'] in assets and row['b'] in assets and row['a']!=row['b'],'unknown attention symbols')
            require(row['adir'] in ('up','down') and row['bdir'] in ('up','down') and row['tenor'] in TENORS,'invalid attention contract')
            require(row['signal'] in ATTENTION_SIGNALS and isinstance(row['signals'],list) and row['signals']
                    and set(row['signals'])<=set(ATTENTION_SIGNALS) and row['signal']==row['signals'][0],'invalid attention signal')
            require(numeric(row['score']) and 0<=row['score']<=100 and type(row['related']) is bool,'invalid attention score')
            require((row['related'] if key=='related_rows' else not row['related']),'attention list mixes related pairs')


def corr_shift_doc(doc,assets):
    enriched = 'adjustment' in doc
    keys = 'v as_of build_id recent base pairs significant unrelated all email'
    if enriched:
        keys += ' adjustment calendar'
    fields(doc,keys,['unrelated','all'],['unrelated','all','email','calendar','adjustment'])
    for sec in bounded_list(doc.get('email',[]),6):
        fields(sec,'title lines',['title','lines'],['lines'])
        for line in bounded_list(sec['lines'],50):check_string(line)
    require(doc['recent']==20 and doc['base']==250 and type(doc['pairs']) is int,'invalid correlation shift header')
    extra = ['intervals','lag20','lag250','bh','by','flip'] if enriched else []
    if enriched:
        family = doc['adjustment']
        counts = ['nominal', 'bh', 'by', 'flips', 'flips_by', 'shared']
        names = counts + ['first_end', 'last_end']
        fields(family, names, names)
        require(all(type(family[k]) is int and 0 <= family[k] <= doc['pairs'] for k in counts)
                and family['flips_by'] <= family['by'] <= family['bh'] <= family['nominal']
                and family['flips_by'] <= family['flips'], 'invalid family counts')
        require(family['shared'] <= len(shared_components(assets)), 'impossible shared pair count')
        if doc['pairs']:
            first, last = family['first_end'], family['last_end']
            require(all(type(d) is str and date.fromisoformat(d).isoformat()==d for d in (first,last,doc['as_of']))
                    and first <= last <= doc['as_of'], 'invalid family endpoints')
        calendar = bounded_list(doc['calendar'], 27000)
        for interval in calendar:
            require(len(bounded_list(interval, 2)) == 2 and
                    all(type(v) is str and date.fromisoformat(v).isoformat() == v for v in interval)
                    and interval[0] < interval[1] <= doc['as_of'], 'invalid paired dates')
    for tag in ('unrelated','all'):
        for r in bounded_list(doc[tag],50):
            fields(r,'a b r250 r20 delta p sig n20 n250 end related'.split() + extra, extra, extra[:3])
            require(r['a'] in assets and r['b'] in assets and r['a']<r['b'],'unknown correlation shift symbols')
            require(all(numeric(r[k]) and -1<=r[k]<=1 for k in ('r250','r20','p')) and abs(r['delta'])<=2,'invalid correlation shift value')
            require(type(r['sig']) is bool and type(r['related']) is bool and type(r['n20']) is int and type(r['n250']) is int,'invalid correlation shift flag')
            if not enriched:
                continue
            require(type(r['flip']) is bool and numeric(r['bh']) and numeric(r['by'])
                    and 0 <= r['bh'] <= r['by'] <= 1 and 0 <= r['p'] <= r['bh']+5.1e-7,
                    'invalid adjusted probabilities')
            product = r['r250'] * r['r20']
            require((not product or r['flip'] == (product<0))
                    and abs(r['r20']-r['r250']-r['delta']) < .00016, 'invalid shift sign or change')
            slots = bounded_list(r['intervals'], 270)
            require(len(slots) == 270 and (r['n250'], r['n20']) == (250, 20)
                    and all(type(x) is int and 0 <= x < len(calendar) for x in slots), 'invalid interval index')
            days = [calendar[x] for x in slots]
            require(all(a[1] <= b[0] for a, b in zip(days, days[1:])) and
                    family['first_end'] <= r['end'] == days[-1][1] <= family['last_end'], 'unmatched shift date')
            for label, block in [('lag250', days[:250]), ('lag20', days[250:])]:
                lag = r[label]
                rho = ['same', 'a_leads', 'b_leads']
                fields(lag, ['n', 'gaps', *rho], ['n', 'gaps', *rho], ['gaps'])
                gaps = bounded_list(lag['gaps'], len(block))
                require(all(type(j) is int and 0 <= j < len(block) for j in gaps)
                        and sorted(set(gaps)) == gaps, 'invalid gap index')
                adjacent = sum(a[1] == b[0] and i not in gaps and i+1 not in gaps
                               for i, (a, b) in enumerate(zip(block, block[1:])))
                require(type(lag['n']) is int and lag['n'] == adjacent
                        and all(lag[k] is None or (lag['n'] >= 8 and numeric(lag[k]) and abs(lag[k]) <= 1)
                                for k in rho), 'invalid lag comparison')


def aggregate_coverage(doc):
    # Coverage is metadata: exact scalar counts/date stamps and short reason-count dictionaries only.
    require(type(doc) is dict and len(doc)<=60, 'invalid coverage')
    for k,v in doc.items():
        require(re.fullmatch('[A-Za-z][A-Za-z_0-9]{0,55}',k) and not RAW_KEY.search(json.dumps({k:0}).encode()),'invalid coverage field')
        if isinstance(v,dict):
            require(len(v)<=120 and all(isinstance(code,str) and len(code)<=100 and type(n) is int and n>=0 for code,n in v.items()),'invalid coverage count breakdown')
        elif isinstance(v,list):
            require(len(v)<=120 and all(isinstance(s,str) and re.fullmatch('[A-Z0-9_/-]{1,20}',s) for s in v),'invalid coverage symbols')
        elif isinstance(v,str):check_string(v)
        else:require(type(v) in (int,bool) or v is None or numeric(v),'invalid coverage datum')


def ev_index(doc,assets):
    nested='coverage tenors cohorts metrics defaults strengthening breaking_down'.split()
    fields(doc,['v','as_of','build_id','draws','seed',*nested],nested,nested)
    require(doc['tenors']==TENORS and doc['cohorts']==COHORTS and doc['metrics']==METRICS,'invalid Evolving settings')
    fields(doc['defaults'],'tenor cohort metric related')
    aggregate_coverage(doc['coverage'])
    for group in ['strengthening','breaking_down']:ranks(doc[group],50,assets)


def implied_items(items,limit,assets,compact=False):
    for row in bounded_list(items,limit):
        fields(row,IMPLIED,['a','adir','b','tenor','status'])
        require(row['a'] in assets and row['b'] in assets and row['a']!=row['b'] and row['adir'] in ('up','down') and row['tenor'] in TENORS,'invalid implied contract')
        for k in ('iv_a','iv_b','iv_cross','rho','implied_joint','forward_joint','realised_full','realised_2y','realised_1y'):
            v=row.get(k)
            if v is None:continue
            require(numeric(v),'invalid implied statistic')
            if k=='rho':require(-1<=v<=1,'invalid implied rho')
            elif not k.startswith('iv'):require(0<=v<=1,'invalid probability')
        if row['status']=='ok' and not compact:
            require(all(row.get(k) is not None for k in ('iv_a','iv_b','iv_cross','rho','implied_joint','quote_date','expiry')), 'unsubstantiated implied figure')


def implied_index(doc,assets):
    nested=['coverage','usd_symbols','top','top_related','eligible','top_abs','eligible_pages']
    fields(doc,['v','as_of','build_id','max_age_days',*nested],['coverage','usd_symbols','top'],nested)
    pages=bounded_list(doc.get('eligible_pages',[]),100)
    require(all(v==f'implied/rank_{i+1}.json' for i,v in enumerate(pages)), 'unknown implied ranking page')
    symbols(doc['usd_symbols']);require(set(doc['usd_symbols'])<=assets,'unknown option symbols')
    aggregate_coverage(doc['coverage'])
    for k in ('top','top_related','eligible','top_abs'):implied_items(doc.get(k,[]),100,assets)


def implied_shard(doc,stem,assets):
    fields(doc,'v as_of build_id a adir rows',['a','adir','rows'],['rows'])
    require(stem==doc['a']+'_'+doc['adir'] and doc['a'] in assets and doc['adir'] in ('up','down'),'invalid implied filename')
    implied_items(doc['rows'],3*len(assets),assets)
