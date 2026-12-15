"""Strict aggregate allow-list. Reject unsupported objects even deep in historical rows."""
import json
import math
import sys
from datetime import datetime, date, timezone
from pathlib import Path
from .build import SCOPE, FINDING, LABEL
from .engine import PAIRS, CLOCKS, deadline

BUCKETS = {'Japan','Europe','total','hedged','global_us'}


def require(valid):
    if not valid:
        raise ValueError('Invalid aggregate schema or reconciliation')


def keys(obj, fields):
    require(isinstance(obj, dict) and set(obj)==set(fields.split()))


def validate(doc):
    keys(doc,'version generated_utc as_of week_end verdict scope finding origins daily weekly thresholds')
    require(type(doc['version']) is int and doc['version']==1 and doc['scope']==SCOPE and
            doc['verdict']==LABEL and doc['finding']==FINDING and doc['thresholds']==dict(low=None,high=None))
    t = datetime.fromisoformat(doc['generated_utc'])
    require(t.tzinfo and t.utcoffset()==timezone.utc.utcoffset(t))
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
                require(abs(s['total']['value']-sum(s[k]['value'] for k in CLOCKS))<3e-8)
        require(rows[-1]['series']['total']['value'] is not None)


def unique(items):
    d = dict(items)
    require(len(d)==len(items))
    return d


def audit(path):
    validate(json.loads(Path(path).read_bytes(),object_pairs_hook=unique))


if __name__=='__main__':
    audit(sys.argv[1])
