"""Check calendar triplets and continuation marks, selected weekly cases and provenance from C04."""
from collections import Counter
import csv
import io
import json
import re
import subprocess

import numpy as np
import pandas as pd
import exchange_calendars as xc
from books import INDEX,META,get,values

REF='08c2989f3e15f18dacade5fdb538ee58a260e86b'
def original(name):
    return subprocess.check_output(['git','show',REF+':research/c04/phase5/'+name]).decode()

def archive(pages):
    edition=INDEX['summary']['archive']
    clock=json.loads(original('clock.json'))
    checks=Counter()
    for key in ('through','sessions','first_five','first_month_end','prior_5','prior_20'):
        assert edition[key]==clock[key]
        checks['clock_fields']+=1
    assert edition['as_of']==clock['spx_close']
    lookup={row['scenario']:row for row in csv.DictReader(io.StringIO(original('daily_cases.csv'))) if row['sample']=='BOTH'}
    for block in edition['cases']:
        row=lookup[block['id']]
        for field,key in [('n','n'),('final','final'),('five','next_5'),('low','min_pct')]:
            assert abs(block[field]-float(row[key]))<1e-8
            checks['summary_fields']+=1
    early={r['condition']:r for r in csv.DictReader(io.StringIO(original('early_conditions.csv')))
           if r['sample']=='BOTH' and int(r['day'])==5 and r['initial_spx']=='All'}
    for entry in edition['tells']:
        row=early[entry['label']]
        for field,key in [('yes_n','yes'),('no_n','no'),('yes','median_yes'),('no','median_no')]:
            assert abs(entry[field]-float(row[key]))<1e-8
            checks['fifth_close_fields']+=1
    doc=json.loads(re.search(r'<script type="application/json" id="book">(.*?)</script>',original('brief.html'),re.S)[1])
    for p in doc['pages']:
        key='archive-'+p['key']
        if key not in pages:continue
        for row,src in zip(pages[key]['lines'],p['lines'],strict=True):
            for k in ['start','end','through','y','x','zero']:
                assert row[k]==src[k]
            checks['line_triplets_and_values']+=1
    return dict(source_commit=REF,**checks)

def weekly(pages):
    report=INDEX['summary']
    d,p,_=values('SPX')
    dates=pd.DatetimeIndex(d)
    v=pd.Series(p,index=dates)
    stamp=pd.Timestamp(report['as_of'])
    calendar=xc.get_calendar('XNYS',start=stamp-pd.Timedelta(days=14),end=stamp+pd.Timedelta(days=78))
    sessions=calendar.sessions_in_range(stamp,(stamp.to_period('M')+1).end_time.normalize())
    h=len(sessions)-1
    assert h==report['sessions'] and report['through']==str(sessions[-1].date()) and report['first_five']==str(sessions[5].date())
    vol=v.pct_change().rolling(60).std().to_numpy()*100
    assert abs(report['threshold']-vol[-1]*np.sqrt(h))<2e-5
    assert report['sample']=='BOTH'
    gate=np.ones(len(v),bool)
    for length in (5,20):
        move=v.pct_change(length).to_numpy()
        gate &= (move<=move[-1]) & (move/vol<=move[-1]/vol[-1])
    breaks=np.r_[0,np.cumsum(np.diff(d)>np.timedelta64(14,'D'))]
    selected=[]
    for i in np.flatnonzero(gate):
        if i+60>=len(v)-61 or breaks[i-60]!=breaks[i+h]:continue
        if not selected or i-selected[-1]>=60:selected.append(i)
    seen=[]
    mismatch=0
    maximum=0
    for block in report['cases']:
        lines=[row for key in block['pages'] for row in pages[key]['lines'][1:]]
        assert len(lines)==block['n']
        for row in lines:
            i=dates.get_loc(row['end'])
            seen.append(i)
            expected=100*(p[i-20:i+h+1]/p[i]-1)/vol[i]
            maximum=max(maximum,np.max(abs(expected-row['y'])))
            group='Rebound' if expected[-1]>=0 else 'Worse' if expected[-1]<=-np.sqrt(h) else 'Continue'
            mismatch+=group!=block['id']
            assert np.array_equal(d[i-20:i+h+1],np.array(row['dates'],dtype='datetime64[D]'))
    assert sorted(seen)==selected and report['n']==len(selected)
    a=np.array(selected)
    remaining=(p[a+h]/p[a+5]-1)*100
    week=p[a[:,None]+np.arange(1,6)]
    flags=[week[:,-1]>week.mean(axis=1),week.min(axis=1)>=p[a[:,None]+np.arange(-4,1)].min(axis=1)]
    checkpoint=0
    for f,row in zip(flags,report['tells']):
        for side,mask in [('yes',f),('no',~f)]:
            assert row[side+'_n']==mask.sum()
            assert abs(row[side]-np.median(remaining[mask]))<1e-5
            checkpoint+=1
    return dict(reference=report['as_of'],through=report['through'],sessions=h,weekly_cases=len(selected),
                classification_mismatches=mismatch,maximum_path_difference=maximum,post_checkpoint_medians=checkpoint,
                calendar_gaps=int(breaks[-1]))

def monthly(pages):
    out=Counter()
    issues=[]
    capex=0
    max_diff=0
    skipped=[]
    for page in pages:
        p=page['id']
        for n,line in enumerate(page['lines']):
            a,b,c=(line[k] for k in ('start','end','through'))
            x,y,z=line['x'],line['y'],line['zero']
            assert a<=b<=c and len(x)==len(y) and x[z]==0
            assert (x[-1]==0 and c==b) if not n else (x[-1]>0 and c>b)
            if 'dates' in line:
                stamps=line['dates']
                assert len(stamps)==len(x) and (a,b,c)==(stamps[0],stamps[z],stamps[-1])
                assert all(d is not None or val is None for d,val in zip(stamps,y))
                out['dated_lines']+=1
                out['missing_points']+=sum(v is None for v in y)
            else:out['boundary_dates_only']+=1
            out['calendar_triplets']+=1
            if page['clock']=='Months from match':
                start=pd.Period(a,'M')
                assert pd.Period(b,'M')-x[z]+x[0]==start
                assert pd.Period(b,'M')+x[-1]==pd.Period(c,'M')
                if n and p.startswith('macro-'):
                    assert pd.Period(c,'M')<pd.Period(page['lines'][0]['start'],'M')
            if p.startswith('macro-') and '-input-' not in p:
                symbol=p.split('-',2)[2]
                if symbol not in META or not META[symbol].get('packed'):
                    if n==0:skipped.append(p)
                    continue
                days,q,_=values(symbol)
                positions=np.searchsorted(days,np.array(line['dates'],dtype='datetime64[D]'))
                assert np.array_equal(days[positions],np.array(line['dates'],dtype='datetime64[D]'))
                diffs=q[positions]-q[positions[z]]
                if page['unit']=='%':diffs*=100/abs(q[positions[z]])
                elif page['unit']=='vol points':
                    # Published VIX removes the scale. Verify direction separately.
                    assert np.array_equal(np.sign(diffs),np.sign(y))
                    out['vix_sign_checks']+=len(y)
                    continue
                elif page['unit']!='bp':raise ValueError('Unexpected unit')
                error=np.max(abs(diffs-y))
                max_diff=max(error,max_diff)
                if error>2e-5:issues.append(p)
                out['market_overlay_points']+=len(y)
            if p.startswith('capex-') and not page.get('fixed') and n:
                value=np.array(y[:z+1])
                other=np.array(page['lines'][0]['y'])
                key='distance' if n==1 else 'marker_distance'
                assert abs(np.sqrt(((value-other)**2).mean())-page[key])<2e-6
                capex+=1
    offset={p['id']:[p['subtitle'][:7],p['lines'][0]['end'][:7]] for p in pages if p['id'].startswith('macro-')
            and p['lines'][0]['end'][:7]!=p['subtitle'][:7]}
    return dict(counts=out,macro_clock_exceptions=offset,nonpacked_market_overlays=skipped,
                capex_distances=capex,maximum_market_error=max_diff,market_errors=sorted(set(issues)))

if __name__=='__main__':
    pages={x:get('analogs',x+'.json')['data'] for x in INDEX['sections']}
    cases={p['id']:p for p in pages['cases']}
    print(json.dumps(dict(archive=archive(cases),weekly=weekly(cases),charts=monthly(sum(pages.values(),[]))),indent=2))
