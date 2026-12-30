"""Mainland support announcements. Preserve pending releases, overlaps and pre-close states."""
import json
import numpy as np
import pandas as pd
from clocks import csi,nyclose
from common import ROOT,CACHE,yahoo
from daily import analyze,paths
from event_stats import save,summarize

DATA = ROOT/'data'
PRIORITY = ['disclosure','words','formal','rules','tools','credit','cash']
ASSETS = ['CSI 300','HSCEI','USDCNH']
HS = (0,1,2)


def session_map(q,s,asset,alternate=False):
    """One record per announcement first, including those with no completed mark."""
    t = q.copy()
    report = pd.to_datetime(t.report)
    close = pd.Series('15:00:00',index=q.index)
    if asset=='HSCEI':
        close[:] = '16:00:00'
        # Half days on Christmas and New Year's Eve. None of these entries requires
        # classification near the Lunar New Year's Eve half-day cutoff.
        close.loc[report.dt.strftime('%m-%d').isin(['12-24','12-31'])] = '12:00:00'
    if asset=='USDCNH':
        # Every Beijing timestamp here falls before the same calendar date 17:00 NY close.
        late = pd.Series(False,index=q.index)
    else:
        late = t.clock_bj.ge(close)
        if alternate:
            late = late.where(t.clock_bj.ne('') & t.kind.ne('CCTV'),t.clock_bj.eq(''))
    t['eligible'] = report+pd.to_timedelta(late.astype(int),unit='D')
    k = s.index.searchsorted(t.eligible)
    t['date'] = s.index.take(k.clip(0,len(s)-1))
    t.loc[k>=len(s),'date'] = pd.NaT
    t['priority'] = t.group.map({x:i for i,x in enumerate(PRIORITY)})
    t['asset'] = asset
    t['last_slot'] = s.index[-1]
    assert t.priority.notna().all()
    assert (t.date-t.eligible).dt.days.dropna().between(0,11).all()
    return t


def collapse(t):
    r = t[t.date.notna()].sort_values(['date','priority','report','id'],ascending=[True,False,True,True])
    return r.groupby('date',as_index=False).agg(
        group=('group','first'),leader=('id','first'),ids=('id',lambda x:' '.join(x)),
        groups=('group',lambda x:' '.join(x.unique())),reports=('report',lambda x:' '.join(x.unique())),
        actors=('actor',lambda x:' '.join(x.unique())),n_items=('id','size'),
        role=('role',lambda x:int('yes' in set(x))))


def prior_month(index,pre):
    """Latest index close no later than the asset's own pre-close date."""
    values = (100*(index/index.shift(21)-1)).where(index.rolling(22).count()==22)
    x = values.reindex(pre,method='ffill',tolerance=pd.Timedelta(days=11))
    return x.set_axis(pre.index)


def matched(ev,s,asset,indices,timing):
    base = paths(s,HS).loc['2015':]
    records = []
    for name,series in indices.items():
        field = name.lower().replace(' ','')+'_month'
        base[field] = prior_month(series,base.pre)
        ev[field] = prior_month(series,ev.pre)
        for label,rows in [('all',ev),*list(ev.groupby('group')),
                          ('role only',ev.loc[ev.role.eq(1)&ev.group.eq('formal')]),
                          ('role incl mixed tools',ev.loc[ev.role.eq(1)&ev.group.isin(['formal','tools'])]),
                          ('cash excluding scope change',ev[ev.group.eq('cash')&~ev.ids.str.contains('t03-032')])]:
            for sign in ['all','up','flat or down']:
                def choose(frame):
                    if sign=='all':
                        return frame
                    return frame.loc[frame[field]>0] if sign=='up' else frame.loc[frame[field]<=0]
                for h in HS:
                    desc = f'pre-report close to D0 +{h} session close (%)'
                    r = summarize(choose(rows),choose(base),'d'+str(h),desc,label,asset)
                    r.update(prior_index=name,month_sign=sign,timing=timing)
                    records.append(r)
    return pd.DataFrame(records)


def recent(ev,s,asset,indices):
    """Mechanism-specific language clusters in 2026. Show contemporaneous controls.

    Also take the first speaker and skip the next two reaction sessions so the
    D0 through D0+2 responses do not count any one daily price change twice.
    """
    rows = ev[ev.group.eq('formal')]
    fresh = []
    end = -1
    for date in rows.index:
        slot = s.index.get_loc(date)
        if slot>end:
            fresh.append(date)
            end=slot+2
    base = paths(s,HS)
    out = []
    for start in (2024,2026):
        controls = base[base.index.year>=start].copy()
        for name,frame in [('all formal',rows),('spaced formal',rows.loc[fresh]),
                           ('role only',rows[rows.role.eq(1)]),
                           ('CSRC or PBOC',rows[rows.actors.str.contains('CSRC|PBOC|Joint')])]:
            frame = frame[frame.index.year>=start]
            for index,series in indices.items():
                field = index.lower().replace(' ','')+'_month'
                controls[field] = prior_month(series,controls.pre)
                for sign in ['all','up','flat or down']:
                    def select(x):
                        if sign=='all':
                            return x
                        return x.loc[x[field]>0] if sign=='up' else x.loc[x[field]<=0]
                    sample = select(frame)
                    for h in HS:
                        r = summarize(sample,select(controls),'d'+str(h),
                                      f'last pre close to D0 +{h} sessions (%)',name,asset)
                        r.update(since=start,prior_index=index,month_sign=sign,
                                 all_complete_dates=' '.join(str(x.date()) for x in sample['d'+str(h)].dropna().index))
                        out.append(r)
    return pd.DataFrame(out)


def study():
    q = pd.read_csv(DATA/'t03_sources.csv',dtype=str,keep_default_na=False)
    frames = {name:[] for name in ('paths','stats','nearest','target','turns','pending','map',
                                    'timing_paths','timing_stats','matched','recent')}
    indices = {'CSI 300':csi(),'HSCEI':yahoo('^HSCE').close}
    for asset,s in {**indices,'USDCNH':nyclose('USDCNH')}.items():
        for alternate in ([False] if asset=='USDCNH' else [False,True]):
            sm = session_map(q,s,asset,alternate)
            ev,stats,near,target,turns = analyze(s,collapse(sm),asset,early=asset!='USDCNH',horizons=HS)
            timing = 'alternate' if alternate else 'primary'
            frames['matched'].append(matched(ev,s,asset,indices,timing))
            prefix = 'timing_' if alternate else ''
            frames[prefix+'paths'].append(ev)
            frames[prefix+'stats'].append(stats)
            if not alternate:
                frames['recent'].append(recent(ev,s,asset,indices))
                frames['map'].append(sm[['id','asset','report','clock_bj','eligible','date','group','role']])
                pending = sm.loc[sm.date.isna(),['asset','id','report','clock_bj','eligible','group','actor','last_slot','event']].copy()
                pending['last_close'] = s.iloc[-1]
                pending['reason'] = 'First eligible close beyond data'
                frames['pending'].append(pending)
                frames['nearest'].append(near)
                frames['target'].append(target)
                frames['turns'].append(turns)
    for name,v in frames.items():
        out = pd.concat(v)
        save(out,DATA/f't03_{name}.csv',index=name in ('paths','target','nearest','turns','timing_paths'))
    marks = [json.loads((CACHE/f'{k}.audit').read_text()) for k in ('csi','y_^HSCE_1d','ny_USDCNH','US2Y')]
    pd.DataFrame(marks).to_csv(DATA/'t03_marks.csv',index=False)


if __name__=='__main__':
    study()
