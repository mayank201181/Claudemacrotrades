"""Freeze claims dates without looking at outcomes. Run before t01_scan.py."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import pandas as pd
from common import ROOT, INPUTS, gitfile, get

D = ROOT/'tables'
W = ROOT/'.work'/'01'
W.mkdir(parents=True,exist_ok=True)
NY = 'America/New_York'
RADAR = 'https://raw.githubusercontent.com/omoissy/claims-radar/4e27b1f8a422b367c67d28ae90b8c36179b595a6/'
FILES = {'ff.csv': 'https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv',
         'vintages.parquet':RADAR+'data/sample/release_vintages.parquet',
         'eta539_snapshot.parquet':RADAR+'data/sample/eta539_snapshot.parquet',
         'official_notices.csv':RADAR+'data/sample/official_notices.csv',
         'state_comments.parquet':RADAR+'data/sample/state_comments.parquet',
         'events.csv':RADAR+'data/labels/events.csv',
         'docs.md':RADAR+'docs/data-sources.md'}
TV='us_surveys/us_calendar_tradingview_20261226.csv'
DAY = pd.Timedelta(days=1)

def save(q, name):
    q.to_csv(D/f'01_{name}.csv',index=False,float_format='%.6f',date_format='%Y-%m-%d',lineterminator='\n')

def inputs():
    receipts=[]
    for k,url in FILES.items():
        path=W/k
        if not path.exists():
            path.write_bytes(get(url,'01_'+k))
        receipts.append([k,url,sha256(path.read_bytes()).hexdigest()])
    raw=gitfile(INPUTS,TV)
    (W/'tv.csv').write_bytes(raw)
    receipts.append(['tv.csv',f'https://github.com/mayank201181/Claudemacrotrades/blob/{INPUTS}/{TV}',sha256(raw).hexdigest()])
    out=pd.DataFrame(receipts,columns=['file','url','sha256'])
    if (D/'01_sources.csv').exists():
        assert out.equals(pd.read_csv(D/'01_sources.csv'))
    save(out,'sources')

def releases():
    f=pd.read_csv(W/'ff.csv',names=['utc','ccy','impact','event','actual','cons','prev'],dtype=str)
    f=f[(f.ccy=='USD')&(f.event=='Unemployment Claims')].copy()
    f['source']='FF'
    t=pd.read_csv(W/'tv.csv')
    t=t[(t.title=='Initial Jobless Claims') & t.actual.notna() & (t.date>'2026-12-04')].copy()
    t=t.rename(columns={'date':'utc','forecast':'cons','previous':'prev'})
    t['source']='TV'
    f=pd.concat([f,t],ignore_index=True)[['utc','actual','cons','prev','source']]
    stamps=pd.to_datetime(f.utc,utc=True,format='mixed').dt.tz_convert(NY)
    f['date']=stamps.dt.tz_localize(None).dt.normalize()
    f['clock_ET']=stamps.dt.strftime('%H:%M')
    assert f.date.is_unique and f.date.is_monotonic_increasing
    assert f[f.date.diff().dt.days.gt(9)].date.tolist()==[pd.Timestamp('2025-11-18')]
    assert str(f.date.max().date())=='2026-12-23'
    return f

def roster():
    f=releases()[['date','clock_ET']].copy()
    f['week']=f.date-pd.to_timedelta((f.date.dt.weekday-5)%7,unit='D')
    f.loc[f.date.eq('2025-11-18'),'week']=pd.NaT
    v=pd.read_parquet(W/'vintages.parquet', columns=['state','metric','week_ending','release_date','status','estimate_note','event_note','source_url'])
    v=v[v.metric.eq('initial_claims')&~v.status.eq('revised')].copy()
    assert not v.duplicated(['state','release_date']).any()
    assert v.release_date.nunique()==590
    d=f.date
    daily=pd.DataFrame({'date':d})
    daily['vintage_present']=d.isin(v.release_date)
    daily['source_n']=d.map(v.groupby('release_date').size()).fillna(0).astype(int)
    daily['calendar_gap_days']=d.diff().dt.days
    daily['bad_week']=d.isin(v.loc[v.week_ending.dt.weekday.ne(5),'release_date'])
    assert set(v.release_date)-set(d)=={pd.Timestamp('2018-01-03')}
    save(daily,'calendar_audit')
    notes=pd.read_parquet(W/'state_comments.parquet',columns=['comment'])
    assert not notes.comment.str.contains('backlog|fraud|reporting|processing|delay|cyber|upgrad|system|holiday|shutdown',case=False,na=False).any()
    # Each disaster label is a *context*, not a filing failure. One hurricane can affect several states.
    labels=pd.read_csv(W/'events.csv',parse_dates=['start_date','end_date','window_start','window_end'])
    labels=labels[labels.event_type.isin(['reporting_disruption','disaster'])]
    assert labels.event_type.value_counts().to_dict()=={'disaster':23,'reporting_disruption':4}
    rows=[]
    def attach(mask,state,kind,ident,meta):
        for day in d[mask]:
            rows.append([day,state,kind,ident,meta])
    for p in labels.itertuples():
        if p.event_type=='reporting_disruption':
            first=p.window_start
            last=p.end_date+((5-p.end_date.weekday())%7)*DAY
            attach(f.week.between(first,last),p.state,'cutover',p.event_id,p.source_note)
            for n in (1,2):
                attach(f.week.eq(last+7*n*DAY),p.state,'return'+str(n),p.event_id,p.source_note)
        else:
            attach(f.week.between(p.window_start,p.window_end),p.state,'storm',p.event_id,p.source_note)
    # Capture all surviving estimate/disaster flags even outside the curated labels.
    for p in v[(v.status.eq('estimated')|v.event_note.notna()) & v.release_date.isin(d)].itertuples():
        if p.status=='estimated':
            attach(d.eq(p.release_date),p.state,'estimated',p.source_url,p.estimate_note)
        if pd.notna(p.event_note):
            attach(d.eq(p.release_date),p.state,'footnote',p.source_url,p.event_note)
    # First two non-estimated state prints after consecutive estimates. Missing vintage breaks the chain.
    for state,a in v[v.release_date.isin(d)].groupby('state'):
        b=a.set_index('release_date').status.reindex(d)
        for n in (1,2):
            ok=b.shift(n).eq('estimated')
            for j in range(n):
                ok &= b.shift(j).eq('advance') & b.index.to_series().diff().shift(j).dt.days.between(6,8)
            attach(ok.to_numpy(),state,'postEstimate'+str(n),state,'advance after estimates')
    # Coarse month fixed from the brief. Exact 2013 cutover/recovery days not proved.
    attach(d.between('2013-09-01','2013-09-30'),'CA/NV','upgrade proxy','2013-09','whole September release month, unverified timing')
    attach(d.between('2013-10-01','2013-10-16'),'CA/NV','postUpgrade proxy','2013-10','first two October releases, shutdown overlaps')
    for start,end in [('2013-10-01','2013-10-17'),('2018-12-22','2019-01-25'),('2025-10-02','2025-11-13')]:
        attach(d.between(start,end),'US','shutdown',start,'release date during shutdown')
        attach(d.between(pd.Timestamp(end)+DAY,pd.Timestamp(end)+15*DAY),'US','postShutdown',start,'15 calendar days from end')
    attach(d.between('2026-12-17','2026-12-23'),'MD','MD current','BEACON','possibly affected, no restoration date')
    cases=pd.DataFrame(rows,columns=['date','state','type','id','evidence'])
    save(cases,'cases')
    f['flags']=d.map(cases.groupby('date').type.apply(lambda a:'|'.join(sorted(set(a))))).fillna('')
    f['season']=''
    for y in range(2007,2027):
        for m,label in [(1,'first Jan'),(12,'last Dec')]:
            if m==12 and y==2026:continue
            q=f.index[(d.dt.year==y)&(d.dt.month==m)]
            f.loc[q[-1] if m==12 else q[0],'season']=label
    f['group']='ordinary'
    for regex,label in [('postEstimate|return','after'),('storm|footnote','storm'),('estimated','estimated'),
                        ('[Ss]hutdown|[Uu]pgrade','special'),('cutover','cutover'),('MD current','MD current')]:
        f.loc[f['flags'].str.contains(regex),'group']=label
    f.loc[f.season.ne(''),'group']=f.season
    f.loc[f.date.eq('2025-11-18'),'group']='no survey'
    f=f[['date','group','season','flags','week','clock_ET']]
    if (D/'01_events.csv').exists():
        old=pd.read_csv(D/'01_events.csv',parse_dates=['date','week'],keep_default_na=False)
        assert old[['date','group','flags','season']].equals(f[['date','group','flags','season']])
    save(f,'events')
    return f,cases

if __name__=='__main__':
    inputs()
    f,cases=roster()
    print(f.group.value_counts(),cases.type.value_counts())
