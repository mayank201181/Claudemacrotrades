"""Calendar-level state and second-round tests. No market is a replicate."""
from __future__ import annotations
import numpy as np
import pandas as pd

from rules import DAY, ROOT, WORK, ROUND, minutes
from panel import FIRST, BREAK, CUT, time_grid, daily_controls, scales, increments


def spx_calendar():
    x = pd.read_csv(WORK/'bars/SPX.csv', index_col='date', parse_dates=True)
    bell, pub = time_grid(x)
    return bell, scales(increments(x), pub, np.r_[bell[0],bell[:-1]+1], 2.)


def usable(events, t):
    era = events.year.to_numpy()[None,:] < 2019
    return ((t >= FIRST) & (t <= CUT) & (era == (t < BREAK))
            & events.precision.ne('retrospective').to_numpy()[None,:])


def fatigue(events, t, sessions):
    """Count earlier public headlines since the twentieth prior US close.
    Sort anew on every circular rotation so week-wrap gaps do not leak state.
    """
    valid = usable(events,t)
    out = np.full(t.shape, np.nan)
    for _, g in events.groupby('kind'):
        ix = g.index.to_numpy()
        q = np.where(valid[:,ix], t[:,ix], CUT+100*DAY)
        order = np.argsort(q, axis=1)
        sorted_q = np.take_along_axis(q,order,1)
        count = np.searchsorted(sessions,sorted_q,side='right')
        # Determine the 1st, 2nd, 3rd or 4th-plus public occurrence.
        rank = np.zeros_like(q, dtype=np.int8)
        for gap in (1,2,3):
            rank[:,gap:] += (count[:,gap:] - count[:,:-gap]) < 20
        inv = np.argsort(order,axis=1)
        rank = np.take_along_axis(rank,inv,axis=1)
        out[:,ix] = np.where(valid[:,ix] & (rank < 3), (rank > 0).astype(float), np.nan)
    return out


def answers(kind, entity, events, policy):
    """A mechanical possible policy response, never an attribution of motive."""
    def actions(bank, direction=0):
        return policy.t[(policy.entity == bank) & ((direction == 0) | (policy.change_bp*direction > 0))]
    def other(k, words=None):
        mask = events.kind.eq(k)
        if words:
            mask &= events.description.str.contains(words,case=False,regex=True)
        return events.t[mask]
    if kind == 1:
        ans = other(2, r'sanction|reserve|waiv|license|licence|embargo|cease.?fire|truce|stock|strategic|ban')
    elif kind == 2:
        ans = other(1, r'sanction|embargo|ban|licen[cs]|restriction|government|waiv')
    elif kind in (3,4):
        ans = actions('Fed', 1 if kind==3 else -1)
    elif kind in (5,6):
        ans = actions(entity, -1 if kind==5 else 1)
    elif kind == 7:
        bank = {'US':'Fed','USA':'Fed','FR':'ECB','France':'ECB','JP':'BoJ','Japan':'BoJ',
                'UK':'BoE','GB':'BoE'}.get(entity)
        if bank is None:
            raise ValueError('Map fiscal issuer ' + entity)
        ans = actions(bank,-1)
    elif kind == 8:
        ans = actions('Fed',-1)
    elif kind in (9,10):
        ans = other(19-kind)
    elif kind == 11:
        ans = actions('PBoC',-1)
    elif kind == 12:
        # A distinct policy action outside the FX chronology.
        if entity in ('JPY','JP'):
            ans = actions('BoJ')
        elif entity in ('CNH','KRW','INR','IDR','MYR'):
            ans = actions(entity)
        else:
            return None
    return np.sort(ans.to_numpy())


def next_dates(t, targets, sessions):
    """From the following UTC date through the 20th subsequent US close."""
    j = np.searchsorted(sessions, t, side='right')+19
    # Only later calendar days count. A same-day answer is not a second date.
    k = np.searchsorted(targets, (t//DAY+1)*DAY, side='left')
    future = np.r_[targets, CUT+400*DAY][k]
    last = sessions[np.minimum(j,len(sessions)-1)]
    valid = (t >= FIRST) & (j < len(sessions)) & (last <= CUT) & ~((t < BREAK) & (last >= BREAK))
    return np.where(valid, (future <= last).astype(float), np.nan), np.where(valid & (future <= last), future, -1)


def recurrence(events, times, collector):
    days, scale = spx_calendar()
    policy = pd.read_csv(ROOT/'policy.csv')
    policy['t'] = minutes(policy.date + ' ' + policy.time_utc)
    support = pd.read_csv(ROOT/'sources/asia_policy_coverage.csv').set_index('entity')
    # PBoC broad RRR archive starts in January 2007. The edition was
    # generated on 25 Dec 2026, despite the last step falling in May 2025.
    support.loc['PBoC', ['first','last']] = ['2007-01-05','2026-12-24']
    known = events.loc[events.precision.ne('retrospective')]
    allow = usable(events,times)
    ctrl, _ = daily_controls(days,scale,known.t.to_numpy(), np.ones(len(days), bool))
    rows = []
    for kind, g in events.groupby('kind'):
        ig = g.index.to_numpy()
        t = times[:,ig]
        valid = allow[:,ig]
        first = np.searchsorted(days,t,side='right').clip(0,len(days)-1)
        lags = ctrl[first]
        # Keep exact weekday and UTC clock relative to the reference session.
        u = t[:,:,None] - (days[first][:,:,None]//DAY-days[lags]//DAY)*DAY
        previous_end = np.searchsorted(days,u,side='right')+19
        past = (previous_end < len(days)) & (days[np.minimum(len(days)-1,previous_end)] < t[:,:,None])
        lags = np.where(past & ~np.isin(u//DAY,known.t.to_numpy()//DAY), lags, -1)
        same = known.t.loc[known.kind.eq(kind)].to_numpy()
        outcomes = {k:np.full(t.shape,np.nan) for k in ROUND}
        baselines = {k:np.full(t.shape,np.nan) for k in ROUND}
        links = {k:np.full(t.shape[1],-1,dtype='int64') for k in ROUND}
        for entity in g.entity.unique():
            on = g.entity.to_numpy() == entity
            replies = answers(kind,entity,known,policy)
            calendars = {'same_kind':same, 'policy':replies,
                         'either':np.union1d(same,replies) if replies is not None else None}
            for k, targets in calendars.items():
                if targets is None:
                    continue
                value, when = next_dates(t[:,on],targets,days)
                null,_ = next_dates(u[:,on,:],targets,days)
                bank = 'PBoC' if kind == 11 else entity
                if kind in (11,12) and k != 'same_kind' and bank in support.index:
                    start, end = minutes(support.loc[bank, ['first','last']].tolist())
                    def covered(a):
                        j = np.searchsorted(days,a,side='right') + 19
                        return (a >= start) & (j < len(days)) & (days[np.minimum(j,len(days)-1)] < end+DAY)
                    value = np.where(covered(t[:,on]),value,np.nan)
                    null = np.where(covered(u[:,on,:]),null,np.nan)
                    when = np.where(np.isfinite(value),when,-1)
                ok = (lags[:,on,:] >= 0) & np.isfinite(null)
                n = ok.sum(axis=2)
                base = np.sum(np.where(ok,null,0.),axis=2) / np.where(n,n,np.nan)
                outcomes[k][:,on] = np.where(valid[:,on],value,np.nan)
                baselines[k][:,on] = np.where(valid[:,on],base,np.nan)
                links[k][on] = np.where(valid[0,on],when[0],-1)
        item = g[['id','kind','date','entity','precision']].copy()
        item['matched_origins'] = ['|'.join(pd.to_datetime(v[idx>=0],unit='m',utc=True).strftime('%Y-%m-%d'))
                                   for idx,v in zip(lags[0],u[0])]
        for k in ROUND:
            v, b = outcomes[k],baselines[k]
            item[k] = v[0]
            item[k+'_control'] = b[0]
            item[k+'_next'] = [pd.Timestamp(int(j),unit='m',tz='UTC').strftime('%Y-%m-%d') if j>=0 else ''
                               for j in links[k]]
            collector.evaluate(g,'NEWS',k,'probability',v,b)
        rows.append(item)
    return pd.concat(rows,ignore_index=True)
