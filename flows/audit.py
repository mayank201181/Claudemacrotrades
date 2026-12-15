"""Strict aggregate allow-list. Reject unsupported objects even deep in historical rows."""
import json
import math
from .expansion import catalogue, ROOT
import sys
from datetime import datetime, date, timezone
from pathlib import Path
from .build import scope, FINDING, LABEL
from . import diagnostics as diag
from .engine import PAIRS, CLOCKS, deadline

BUCKETS = {'Japan','Europe','total','hedged','global_us'}


def require(valid):
    if not valid:
        raise ValueError('Invalid aggregate schema or reconciliation')


def keys(obj, fields):
    require(isinstance(obj, dict) and set(obj)==set(fields.split()))


def validate(doc):
    # A later first release may have been written by the pre-diagnostic version.
    fields = 'version generated_utc as_of week_end verdict scope finding origins daily weekly thresholds coverage'
    if 'issuer_http' in doc or 'excluded_issuers' in doc:
        fields += ' issuer_http excluded_issuers'
    keys(doc, fields)
    with diag.stage('audit_http'):
        excluded = doc.get('excluded_issuers', [])
        require(isinstance(excluded, list) and excluded == sorted(set(excluded))
                and set(excluded) <= {'amone', 'amova', 'smdam'})
        if 'issuer_http' in doc:
            diag.validate_counts(doc['issuer_http'])
    require(type(doc['version']) is int and doc['version']==1 and doc['scope']==scope(excluded) and
            doc['verdict']==LABEL and doc['finding']==FINDING and doc['thresholds']==dict(low=None,high=None))
    t = datetime.fromisoformat(doc['generated_utc'])
    require(t.tzinfo and t.utcoffset()==timezone.utc.utcoffset(t))
    with diag.stage('audit_coverage'):
        check_coverage(doc, t)
    with diag.stage('audit_origins'):
        check_origins(doc, t)
    with diag.stage('audit_series'):
        check_series(doc, t)


def unique(items):
    d = dict(items)
    require(len(d)==len(items))
    return d


def audit(path):
    with diag.stage('audit_json'):
        doc = json.loads(Path(path).read_bytes(),object_pairs_hook=unique)
    with diag.stage('audit_schema'):
        validate(doc)


def check_coverage(doc, t):
    cov = doc['coverage']
    keys(cov,'as_of classes Japan Europe total unhedged hedged pct prospective private_ready mufg')
    require(cov['as_of']==doc['as_of'] and type(cov['classes']) is int and 0<cov['classes']<=5000)
    for key in ('total','Japan','Europe','unhedged','hedged','pct'):
        v = cov[key]
        require(type(v) in (float,int) and math.isfinite(v) and 0<=v<=100000)
    require(abs(cov['Japan']+cov['Europe']-cov['total'])<1e-7 and
            abs(cov['hedged']+cov['unhedged']-cov['total'])<1e-7 and
            abs(cov['pct']-cov['total']/16.)<1e-7)
    require(type(cov['private_ready']) is bool and isinstance(cov['prospective'],dict))
    require(cov['private_ready'] or not cov['prospective'])
    eligible = {f['id'] for f in catalogue(ROOT/'prospective.csv') if f['enabled']=='yes'}
    for key,x in cov['prospective'].items():
        keys(x,'start last active')
        first,last=date.fromisoformat(x['start']),date.fromisoformat(x['last'])
        require(key in eligible and first<=last<=t.date() and first.weekday()<5 and last.weekday()<5 and
                type(x['active']) is bool and x['active']==(last>first))
    m = cov['mufg']
    keys(m,'registered failed refused')
    require(type(m['refused']) is bool and type(m['registered']) is int and type(m['failed']) is int
            and 0<=m['failed']<=m['registered']<1000)


def check_origins(doc, t):
    require(set(doc['origins'])==set(PAIRS))
    for k,pair in PAIRS.items():
        r = doc['origins'][k]
        keys(r,'as_of due next_due_utc stale_days status pair')
        require(r['pair']==pair)
        if k in CLOCKS:
            stamp = date.fromisoformat(r['as_of'])
            require(stamp<=t.date() and r==dict(**deadline(*CLOCKS[k],stamp,t),pair=pair))
        else:
            require(r==dict(pair=pair,as_of=None,due=None,next_due_utc=None,stale_days=None,status='unavailable'))


def check_series(doc, t):
    for freq, tail in [('daily','as_of'),('weekly','week_end')]:
        w = freq=='weekly'
        rows = doc[freq]
        require(isinstance(rows,list) and 0<len(rows)<=15000 and rows[-1]['date']==doc[tail])
        prev = None
        for row in rows:
            keys(row,'date series dxy' if w else 'date series')
            stamp = date.fromisoformat(row['date'])
            require(stamp.isoformat()==row['date'] and stamp<=t.date() and stamp.weekday()<=4)
            require(prev is None or (stamp>prev and (not w or (stamp-prev).days==7)))
            prev = stamp
            if w:
                index = row['dxy']
                require(stamp.weekday()==4 and (index is None or type(index) in (int,float) and 0<index<1000))
            s = row['series']
            require(set(s)==BUCKETS)
            for k, stats in s.items():
                fields='value pct z'
                if w:
                    fields+=' avg4 pct4 z4'
                    if k in CLOCKS:
                        fields+=' fx_pct fx_rank'
                keys(stats,fields)
                for key,x in stats.items():
                    if x is not None:
                        require(type(x) in (float,int) and math.isfinite(x) and abs(x)<1000)
                        if key in ('pct','pct4','fx_rank'):
                            require(0<=x<=100)
                require((stats['value'] is None)==(stats['pct'] is None))
            if s['total']['value'] is not None:
                with diag.stage('audit_accounting'):
                    require(abs(s['total']['value']-sum(s[k]['value'] for k in CLOCKS))<3e-8)
        require(rows[-1]['series']['total']['value'] is not None)


if __name__=='__main__':
    diag.guarded(lambda: audit(sys.argv[1]), 'audit_schema')
