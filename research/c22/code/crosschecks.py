"""Additional public-source and precision checks. Standalone after the one-time captures."""
import json
import hashlib
from urllib.parse import parse_qs,urlsplit

import numpy as np
import pandas as pd

from calendar_data import C, T, save, TV
from replay import read
from vintages import digest


def weekly_capture():
    # For older weeks the first public GASREGW file available here is 31 Dec 2009.
    x=json.load((C/'weekly_jobs.json').open())
    records,queries=[],[]
    for name,url in sorted(x.items()):
        if name in ['weekly_jul','weekly_2006','weekly_2007','weekly_2008','weekly_2009']:
            continue
        grid=[[a.strip() for a in r.strip()[1:-1].split('|')] for r in (C/'vint'/(name+'.txt')).read_text().splitlines()
              if r.startswith('| ') and '---' not in r]
        stamps=parse_qs(urlsplit(url).query)['vintage_date'][0].split(',')
        assert grid[0]==['observation_date']+['GASREGW_'+i.replace('-','') for i in stamps]
        obs=[]
        for r in grid[1:]:
            assert len(r)==len(stamps)+1
            if r[0]<'2009-11-01':
                continue
            for v,a in zip(stamps,r[1:]):
                if a in ('','.','NA'):
                    continue
                if name=='weekly_jul2' and (r[0]!='2013-07-29' or v!='2013-08-05'):
                    continue
                if name=='weekly_prior' and v!='2009-12-31':
                    continue
                obs.append((r[0],v,float(a)))
        queries.append(dict(query=name,url=url,n=len(obs),sha256=digest(obs)))
        records.extend([(name,*r) for r in obs])
    save(pd.DataFrame(queries),'weekly_sources')
    z=pd.DataFrame(records,columns=['query','day','vintage','price'])
    assert z.day.is_unique
    save(z,'weekly_gas')


def weekly():
    d=read('weekly_gas')
    for r in read('weekly_sources').itertuples():
        g=d[d['query']==r.query].drop(columns='query')
        assert len(g)==r.n and digest(list(g.itertuples(index=False,name=None)))==r.sha256
    d['day']=pd.to_datetime(d.day)
    d['vintage']=pd.to_datetime(d.vintage)
    assert d.day.is_unique and (d.day<=d.vintage).all()
    assert list(d.day.sort_values())==list(pd.date_range('2009-11-02','2026-11-30',freq='W-MON'))
    return d


def gdp_precision():
    a=read('targets').query('release=="gdp" and actual==actual').copy()
    cells=read('vintage_cells')
    v=cells[cells.series.eq('GDPC1')].set_index(['vintage','period']).value
    g=cells[cells.series.eq('A191RL1Q225SBEA')].set_index(['vintage','period']).value
    b=read('gdp_clock_audit').set_index('period').track_first
    rows=[]
    for r in a.itertuples():
        stamp=str(r.time_utc.date())
        period=pd.Period(r.period,freq='M')
        q,prev=str(period-2),str(period-5)
        y,w=v[stamp,q],v[stamp,prev]
        pct=lambda x,z: 100*((x/z)**4-1)
        # Even on the early one-decimal index levels the reported rate
        # must intersect the interval implied by the vintage's precision.
        tol=.05
        lo,hi=pct(y-tol,w+tol),pct(y+tol,w-tol)
        reported=g.get((stamp,q),np.nan)
        track=b.get(r.period,np.nan)
        assert r.actual-.05<=hi and r.actual+.05>=lo
        assert pd.isna(reported) or abs(reported-r.actual)<1e-8
        assert pd.isna(track) or lo<=track<=hi
        rows.append(dict(period=r.period,time_utc=r.time_utc,actual=r.actual,consensus=r.consensus,
                   a191rl1q225sbea=reported,gdpc1=y,prior=w,implied=pct(y,w),lo=lo,hi=hi,
                   track=track,level_rounds_to_print=abs(pct(y,w)-r.actual)<.05))
    save(pd.DataFrame(rows),'gdp_precision')


def current_polls():
    tv=json.load((C/'tvnew.json').open())
    tm=pd.Timestamp(tv['fetched'],unit='s',tz='UTC')
    assert tm==pd.Timestamp('2026-12-26T09:58:21Z')
    m=json.load((C/'mfb.json').open())
    fx=json.load((C/'fxs.json').open())
    fxs_end=max(i['date_utc'] for i in fx)
    mfb_end=max(i['datetime'] for i in m['events'])
    rows=[]
    for r in read('calendar').itertuples():
        g=[i for i in tv['events'] if i['country']=='US' and i['title']==TV[r.release] and pd.Timestamp(i['date'])==r.time_utc]
        assert len(g)<=1 and (not g or g[0].get('forecast') is None)
        assert pd.isna(r.consensus) and max(pd.Timestamp(fxs_end),pd.Timestamp(mfb_end))<r.time_utc
        rows.append(dict(release=r.release,time_utc=r.time_utc,expected_label=TV[r.release],staged=r.source,
           staged_snapshot=r.calendar_snapshot,new_snapshot=tm,matching_rows=len(g),poll=g[0].get('forecast') if g else None,
           last=g[0].get('previous') if g else None,mfb_asof=m['updated_at'],mfb_end=mfb_end,
           fxs_asof='2026-12-26T02:01:52Z',fxs_end=fxs_end))
    save(pd.DataFrame(rows),'poll_checks')


if __name__=='__main__':
    import sys
    if '--capture' in sys.argv:
        weekly_capture()
    weekly()
    gdp_precision()
    current_polls()
