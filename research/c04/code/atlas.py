"""Join historical episodes to release context and realised paths, then summarize."""
from pathlib import Path
from functools import lru_cache
import csv
import json
import numpy as np
import pandas as pd
from paths import Tape, DAILY_WINDOWS, HORIZONS, METHODS, BASKET, MAIN, NAMES, alias, bars, best, day

ROOT=Path(__file__).resolve().parents[1]


def table(frame,path,precision='%.10g'):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    frame.to_csv(path,index=False,lineterminator='\n',float_format=precision)


def load_coverage(target):
    parts=[pd.read_csv(target/('coverage_'+key+'.csv')) for key in ('cash','fx','rates')]
    fx=parts[1]
    fx['bar_type']='24 hourly observations to 17:00 New York'
    fx['unit']='quote'
    fx['last_available_utc']=[pd.read_csv(target/'bars'/f'{a.asset}.csv',usecols=['cut_utc']).cut_utc.iat[-1]
                              if a.n else '' for a in fx.itertuples()]
    out=pd.concat(parts,ignore_index=True)
    out['stale_days']=(pd.to_datetime(out.expected)-pd.to_datetime(out['last'])).dt.days.clip(lower=0)
    assert out.asset.is_unique
    return out.set_index('asset')


class Context:
    def __init__(self,target,source=ROOT):
        panel=pd.read_csv(target/'backdrop.csv',parse_dates=['date']).set_index('date')
        self.lookup=panel.to_dict('index')
        lp=Path(source)/'landmarks.csv'
        if lp.is_file():
            events=pd.read_csv(lp,parse_dates=['date']).sort_values('date',kind='stable')
            self.event_days=pd.DatetimeIndex(events.date)
            self.events=events.to_dict('records')
        else:
            self.events=[]
        self.policy=pd.read_csv(target/'policy.csv',parse_dates=['date']).sort_values('date')
        self.policy=self.policy.loc[self.policy.bank.eq('Fed')].copy()
        self.policy['action']=np.sign(self.policy.rate.diff())

    @lru_cache(maxsize=20000)
    def describe(self,date):
        date=pd.Timestamp(date)
        phases=self.lookup.get(date,dict(fed='Unavailable',ecb='Unavailable',recession='Unclassified'))
        parts=['Fed '+phases['fed'].lower(),
               'pre-ECB' if phases['ecb']=='Pre-ECB' else 'ECB '+phases['ecb'].lower(),
               'US '+phases['recession'].lower()]
        landmark=''
        url=''
        dt=''
        if self.events:
            ix=self.event_days.searchsorted(date,side='left')-1
            if ix>=0 and (date-self.event_days[ix]).days<=120:
                event=self.events[ix]
                landmark=event['landmark']
                url=event['url']
                dt=day(event['date'])
            # A dated historical signpost can clarify where the endpoint sits
            # relative to an event. Never feed these ex-post tags into the search.
            after=ix+1
            if after<len(self.events) and (self.event_days[after]-date).days<=21 and (
                    ix<0 or (date-self.event_days[ix]).days>30):
                event=self.events[after]
                age=(self.event_days[after]-date).days
                dt=day(event['date'])
                landmark=(f"{age}d later" if age else 'same day')+' · '+event['landmark']
                url=event['url']
        if not landmark:
            # Use a verified monetary-policy landmark when the event
            # catalogue has no nearby named episode.
            ix=int(self.policy.date.searchsorted(date,side='left'))-1
            if ix>=1 and (date-self.policy.date.iloc[ix]).days<=365:
                r=self.policy.iloc[ix]
                dt=day(r.date)
                landmark='Latest Fed '+('hike' if r.action>0 else 'cut')
                url='https://www.federalreserve.gov/monetarypolicy/openmarket.htm'
        if landmark:
            parts.append(f'{dt} · {landmark}')
        return dict(**phases,landmark_date=dt,landmark=landmark,source_url=url,backdrop=' | '.join(parts))

    def composite(self,tape,i,leg=0):
        x=self.describe(tape.dates[i])
        if x['landmark']:
            return x
        # Avoid assigning an unrelated dated story. Describe the recent
        # price event itself, or the longer position relative to its high.
        q=tape.values[:,leg]
        a=max(i-251, i-tape.region_length(i))
        z=q[a:i+1]
        unit='bp' if tape.rates[leg] else '%'
        swing=(q[i]-q[i-20]) if tape.rates[leg] else 100*(q[i]-q[i-20])/abs(q[i-20])
        tag='new high' if q[i]==z.max() else ('new low' if q[i]==z.min() else
            ('upper half' if q[i]>np.median(z) else 'lower half'))
        event=f'{alias(tape.names[leg])} {swing:+.2f}{unit} over 20 sessions, {tag} of {len(z)} closes'
        return dict(x,landmark=event,backdrop=x['backdrop']+' | '+event)


def working_tape(root,asset):
    return Tape.make(bars(root,asset)) if asset!='BASKET' else Tape.make(pd.concat(
        [bars(root,k) for k in BASKET],axis=1,join='inner'))


def stale(coverage,a):
    return int(coverage.at[a,'stale_days']) if pd.notna(coverage.at[a,'stale_days']) else 0


def query_one(tape,coverage,context,windows=DAILY_WINDOWS):
    """One match list for the basket, with an independent outcome row for each leg."""
    basket=len(tape.names)>1
    turn,kind=tape.turn()
    queried=[(str(w),int(w)) for w in windows]+[('turn',turn)]
    distances=tape.lookup([w for label,w in queried if w])
    records,rows,support=[],[],[]
    t=tape.t
    for label,w in queried:
        valid=bool(w) and tape.usable(w)
        for col,method in enumerate(METHODS):
            eligible=0
            picks=[]
            if valid:
                d=distances[w][:,col]
                eligible=int(np.isfinite(d).sum())
                picks=best(d,tape.spacing)
            if len(picks):
                assert np.all(picks+tape.look<t-max(w,tape.rv))
                assert np.all(np.diff(np.sort(picks))>=tape.spacing)
            support.append(dict(asset='BASKET' if basket else alias(tape.names[0]),window=label,
                sessions=w,method=method,turn=kind if label=='turn' else '',
                as_of=day(tape.dates[t]),current_start=day(tape.dates[t-w]) if valid else '',
                clean_run=tape.region_length()+1,eligible=eligible,retained=len(picks),
                issue=('' if len(picks)==5 else 'No confirmed turn' if not w else
                       'Incomplete current window or scale' if not valid else
                       'Insufficient distinct history after the 60-session follow-through and embargo')))
            if not valid:
                continue
            for leg,a in enumerate(tape.names):
                flag=stale(coverage,a)
                if basket:
                    flag=max(flag,int((pd.Timestamp(coverage.at[a,'expected'])-tape.dates[t]).days))
                name=alias(a)
                unit='bp' if tape.rates[leg] else '%'
                path=tape.normalized(t,w,leg=leg)
                record=dict(asset=('BASKET · ' if basket else '')+name,name=NAMES[a],
                    group='Basket' if basket else MAIN[a],unit=unit,window=label,w=w,method=method,
                    current_start=day(tape.dates[t-w]),as_of=day(tape.dates[t]),stale_days=flag,
                    path=path.tolist(),matches=[],sigma=tape.sigma[t,leg],turn=kind if label=='turn' else '')
                for rank,i in enumerate(picks,1):
                    dist=distances[w][i]
                    start,end=day(tape.dates[i-w]),day(tape.dates[i])
                    f=tape.forward(i,leg)
                    ctx=context.composite(tape,i,leg)
                    norm=tape.normalized(i,w,tape.look,leg)
                    corr=1.-dist[1] if np.isfinite(dist[1]) else np.nan
                    rows.append(dict(asset=name,window=label,method=method,rank=rank,
                        start=start,end=end,distance=dist[col],**{f'next_{h}':f[f'next_{h}'] for h in HORIZONS},
                        unit=unit,backdrop=ctx['backdrop'],as_of=record['as_of'],current_start=record['current_start'],
                        stale_days=flag,frequency='common daily' if basket else 'daily',sessions=w,
                        turn=record['turn'],eligible_dates=eligible,vol_rms=dist[0],correlation=corr,
                        z_euclidean=np.sqrt(2*(w+1)*dist[1]) if np.isfinite(dist[1]) else np.nan,
                        dtw_rms=dist[2],current_daily_vol=tape.sigma[t,leg],**{
                            k:v for k,v in f.items() if k not in ('next_5','next_10','next_20','next_60')},
                        **{k:v for k,v in ctx.items() if k!='backdrop'},
                        **{f'expiry_{h}':day(tape.dates[i+h]) for h in HORIZONS}))
                    record['matches'].append(dict(start=start,end=end,distance=dist[col],corr=corr,
                        backdrop=ctx['backdrop'],path=norm.tolist(),moves=[f[f'next_{h}'] for h in HORIZONS],
                        vols=[f[f'next_{h}_vol'] for h in HORIZONS],dd=f['drawdown_60'],run=f['runup_60']))
                records.append(record)
    return records,rows,support


def spread(df):
    rows=[]
    for key,group in df.groupby(['asset','window','method'],sort=False):
        for h in HORIZONS:
            x=group[f'next_{h}'].to_numpy()
            z=group[f'next_{h}_vol'].to_numpy()
            rows.append(dict(asset=key[0],window=key[1],method=key[2],horizon=h,
                sessions=group.sessions.iloc[0],n=len(x),up=int((x>0).sum()),down=int((x<0).sum()),
                flat=int((x==0).sum()),median=np.median(x),minimum=x.min(),maximum=x.max(),
                unit=group.unit.iloc[0],median_vol=np.median(z),min_vol=z.min(),max_vol=z.max(),
                median_drawdown=group[f'drawdown_{h}'].median(),worst_drawdown=group[f'drawdown_{h}'].min(),
                median_runup=group[f'runup_{h}'].median(),largest_runup=group[f'runup_{h}'].max(),
                as_of=group.as_of.iloc[0]))
    return pd.DataFrame(rows)


def frames(target,output,include_basket=True):
    context=Context(target)
    cov=load_coverage(target)
    records,counts,items,bybasket=[],[],[],[]
    reports={}
    tapes={}
    for key in list(MAIN)+(['BASKET'] if include_basket else []):
        tape=working_tape(target,key)
        tapes[key]=tape
        rr,events,stats=query_one(tape,cov,context)
        counts.extend(stats)
        records.extend(rr)
        (bybasket if key=='BASKET' else items).extend(events)
        if key!='BASKET':
            cov.at[key,'last_clean_run']=tape.region_length()+1
            cov.at[key,'breaks_over_14d']=int(tape.segment[-1])
            age,side=tape.turn()
            cov.at[key,'turn']=side
            if age:
                cov.at[key,'turn_age']=age
        print(key,day(tape.dates[0]),day(tape.dates[-1]),len(events),flush=True)
    for label,data in [('analogs',items),('basket',bybasket)]:
        if data:
            f=pd.DataFrame(data)
            table(f,output/(label+'_now.csv'))
            table(spread(f),output/(label+'_spread.csv'))
            reports[label]=f
    table(pd.DataFrame(counts),output/'search_coverage.csv')
    cov=cov.reset_index()
    cov.asset=cov.asset.map(alias)
    table(cov,output/'coverage.csv')
    return records,tapes,reports,cov
