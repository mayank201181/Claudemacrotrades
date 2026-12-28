"""C12 state attribution and nearest historic paths for each D14 event book.

Run after the dated ledgers have been frozen. The group variable is assigned
by the topic study, never by this program. Control dates are defined below.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import warnings

import numpy as np
import pandas as pd

from common import ROOT, CUT
from markets import price, treasury
from paths import paths
from states import panel, nearest, conditions
from event_stats import summarize

OUT = ROOT/'tables'
# Contract identities follow the CFTC futures-only files. No managed-money substitution.
TFF = {'ZT=F':'042601','ZF=F':'044601','ZN=F':'043602','ZB=F':'020601',
       '2y':'042601','5y':'044601','10y':'043602','^NDX':'20974+','^GSPC':'13874+',
       '^DJI':'12460+','^RUT':'239742','^N225':'240743','^VIX':'1170E1',
       'CNH=X':'082744','EURUSD=X':'099741','JPY=X':'097741','CAD=X':'090741',
       'CHF=X':'092741','GBP=X':'096742','NZD=X':'112741','AUD=X':'232741',
       'BRL=X':'102741','MXN=X':'095741','ZAR=X':'122741','DX-Y.NYB':'098662',
       'BTC-USD':'133741','AUDUSD=X':'232741','NZDUSD=X':'112741','GBPUSD=X':'096742'}
TFF.update({'HOME_'+k[:-2]:v for k,v in TFF.items() if k.endswith('=X') and len(k)==5})
TFF['HOME_EUR']='099741'
TFF['CADREF']=TFF['CAD=X']
DEFAULT = {
    1:'ZT=F ZN=F EURUSD=X', 2:'^SOX ^NDX ^KS11 ^TWII ^HSCE CNH=X KRW=X TWD=X',
    3:'ZS=F ZM=F ZC=F BRL=X', 4:'^SOX ^GSPC SMH_ADJ ^KS11 ^TWII KRW=X TWDREF ^N225 ^SPXEW RSP',
    5:'^GSPC ^VIX', 6:'KRW=X TWDREF THB=X SGD=X MYR=X IDR=X PHP=X INR=X',
    7:'CNH=X EURCNH CNHJPY SGDCNH', 8:'ZT=F ZN=F ^GSPC DX-Y.NYB',9:'2y 5y 7y',10:'AUD=X',11:'JPY=X',12:'GC=F'}
FIRST = {1:'2007',2:'2017',3:'2018',4:'1995',5:'2008',6:'2005',7:'2015',
         8:'2005',9:'2003',10:'2005',11:'2003',12:'1990'}
HORIZONS = {1:(0,1),4:(5,20),5:(5,10),6:(5,20),7:(0,1,2,4,19),8:(0,1),9:(0,1),12:(5,20)}
EPISODES = {4,5,6,12}
ASIA = set('^KS11 ^TWII ^HSCE ^N225 ^AXJO ^HSI ^STI ^JKSE ^KLSE ^NSEI ^SET.BK KRW=X TWD=X TWDREF'.split())
US_CLOSE = set('^GSPC ^NDX ^SOX ^DJI ^RUT ^VIX RSP ^SPXEW SMH SMH_ADJ CNH=X EURUSD=X BTC-USD EURCNH CNHJPY SGDCNH'.split())
YIELDS = {'2y','3y','5y','7y','10y'}


def write(frame, name):
    frame.to_csv(OUT/name,index=False,date_format='%Y-%m-%d',float_format='%.9g',lineterminator='\n')


@lru_cache(None)
def market(asset):
    x = price(asset).astype(float).rename('close')
    assert x.index.is_monotonic_increasing and x.index.is_unique
    is_rate = asset in YIELDS
    symbol=asset.removeprefix('LIVE_').removeprefix('LEGACY_')
    pre = panel(x,TFF.get(symbol),symbol not in US_CLOSE and not is_rate)
    if is_rate:
        for k,n in [('week',5),('month',21)]:
            pre[k] = (x.diff(n)*100).where(x.rolling(n+1).count()==n+1)
        vol = x.diff().rolling(20).std()
        pre['rv'] = vol/vol.shift().rolling(252).median().replace(0,np.nan)
    return x,pre,'bp' if is_rate else 'pct'


def groups(topic, pool, event):
    """Avoid multiplying an event when the same session carries several labels."""
    unique = event[~event.index.duplicated()].sort_index()
    if topic in (1,8,9):
        pool = unique
        label = 'all releases' if topic!=9 else 'all sales'
    elif topic==10:
        pool = unique
        label = 'paired statements after a hike, by bank'
        event = event[event.group.ne('baseline')]
    elif topic==6:
        ledger = pd.read_csv(OUT/'06_formation.csv',parse_dates=['date'])
        view = ledger[ledger.asset.eq(event.asset.iloc[0]) & ledger.valid &
                      ledger.group.isin(['strong','weak']) & ledger.month.lt('2026-12')].set_index('date')
        assert not len(view.index.difference(pool.index))
        pool = pool.loc[view.index].assign(side=view.group)
        label = 'valid complete month ends in strongest or weakest third'
    elif topic==12:
        calendar = pd.read_csv(OUT/'12_signal.csv',parse_dates=['date'])
        dates = calendar.loc[calendar.asset.eq(event.asset.iloc[0]) & calendar.dec,'date']
        assert not len(pd.DatetimeIndex(dates).difference(pool.index))
        pool = pool.loc[dates]
        label = 'all eligible December closes on the same series'
    else:
        label = 'all sessions'
    selected = event[~event.group.isin(['ordinary','no survey','baseline'])]
    final = selected[~selected.index.duplicated()]
    yield 'combined',final,pool,label
    for key,q in event.groupby('group',sort=True):
        if key not in ('no survey','baseline'):
            side, name = pool, label
            if topic==6:
                side = pool[pool.side.eq(key)]
                name = 'valid completed months in the same third'
            if topic==2 and key=='start_shut':
                closed = pd.date_range(FIRST[2], CUT).difference(price('^NDX').index)
                slots = np.unique(pool.index.searchsorted(closed))
                side = pool.iloc[slots[slots<len(pool)]]
                name = 'all local marks on or after US non-sessions'
            if topic==2 and key=='start_open':
                slots = np.unique(pool.index.searchsorted(price('^NDX').loc[FIRST[2]:].index))
                side = pool.iloc[slots[slots<len(pool)]]
                name = 'all local marks on or after US sessions'
            yield str(key),q[~q.index.duplicated()],side,name


def prelegs(record, vals, series, field, when, n, unit):
    if pd.isna(when) or pd.isna(vals[field]) or when.month > 2:
        return
    stop = series.index.get_loc(when)
    if stop<n or series.index[stop-n].year==when.year:
        return
    piece = series.iloc[stop-n:stop+1]
    assert piece.notna().all()
    j = int((piece.index.year<when.year).sum())-1
    def leg(a,b):
        return 100*((b-a) if unit=='bp' else (b/a-1))
    assert np.isclose(leg(piece.iloc[0],piece.iloc[-1]),vals[field],atol=1e-6)
    yield dict(**record,field=field,unit=unit,lookback=n,start=piece.index[0],dec_close=piece.index[j],
               end=when,to_dec=leg(piece.iloc[0],piece.iloc[j]),from_dec=leg(piece.iloc[j],piece.iloc[-1]))


def book(topic, events, asset):
    x, pre, unit = market(asset)
    h = HORIZONS.get(topic,(0,1,2))
    signal = topic in EPISODES
    # For a signal H prices are measured after its close. Dated shocks start a close earlier.
    if signal:
        base = paths(x,tuple(i-1 for i in h),unit).shift(-1)
        base = base.rename(columns={k:k.replace('d'+str(i-1),'d'+str(i),1)
                                   for i in h for k in base if k.split('_')[0]=='d'+str(i-1)})
        base['d0_date'] = base.index
        base['pre'] = base.index
    else:
        base = paths(x,h,unit)
    if topic in (1,8):
        gap = (base.d1_date-base.d0_date).dt.days
        cols = ['d1','d1_px','d1_dec','d1_jan']
        base.loc[~gap.between(1,2),cols] = np.nan
    base['state_date'] = x.index.to_series().shift()
    base = base.join(pre.shift()).loc[FIRST[topic]:]
    base['asset'] = asset
    base['unit'] = unit
    first = events.date
    if topic == 3 and asset == 'BRL=X':
        first = pd.to_datetime(events.brl_date)
    if asset in ASIA and 'asia_date' in events:
        first = pd.to_datetime(events.asia_date).fillna(first)
    # An Asian close earlier on the day of a US close signal is the last available Asian mark.
    if topic == 4 and asset in ASIA:
        idx = base.index.searchsorted(first,'right') - 1
    else:
        idx = base.index.searchsorted(first,'left')
    d = base.index.take(np.clip(idx,0,len(base)-1))
    good = (idx>=0)&(idx<len(base)) & (abs(d-first.to_numpy())<=pd.Timedelta(days=11))
    if topic in (1,8,9):
        good &= d==first.to_numpy()
    ev = base.loc[d[good]].copy()
    ev['source_date'] = events.date.to_numpy()[good]
    ev['group'] = events.group.to_numpy()[good]
    ev.index.name='anchor'
    ev = ev.sort_index()
    # For signals observed on the last mark take the setup just before that signal.
    target_date = pre.index[-2 if signal and pre.index[-1] in ev.index else -1]
    if topic==4:
        # A local Asian mark can already exist on 25 Dec. Keep the comparison pre-signal.
        latest = ev[ev.source_date.eq(events.date.max())]
        if len(latest) and events.date.max()==pd.Timestamp('2026-12-24'):
            target_date = latest.state_date.iloc[0]
    target = pre.loc[target_date]
    if topic==12 and asset.startswith('LEGACY_') and asset!='LEGACY_CC=F':
        # The old contract file is for historical paths. Rank it to the current live instrument.
        live_key=asset.replace('LEGACY_','LIVE_',1)
        _,live_states,_=market(live_key)
        target_date=live_states.index[-1]
        target=live_states.iloc[-1]
    targetrow = dict(asset=asset,as_of=target_date,unit=unit,**target.to_dict())
    windows = {}
    for i in h:
        end = f'+{i} local closes' if signal else ('D0 close' if not i else f'D0 +{i} local closes')
        start = 'qualifying close' if signal else 'previous close'
        if topic==7 and i>2:
            end += f' ({i+1} sessions, background, not caused by the event)'
        windows['d'+str(i)] = f'{start} to {end} ({unit})'
    rows, neighbours, ex_ante = [],[],[]
    for group,subset,control,label in groups(topic,base,ev):
        selections = [('all',pd.Series(True,index=subset.index)),*conditions(subset)]
        # Same-state references sit alongside the full comparable-date base.
        controls = dict(conditions(control))
        for split, mask in selections:
            sample = subset.loc[mask]
            matched = control if split=='all' else control.loc[controls.get(split,control.index.isna())]
            for k,rule in windows.items():
                row = summarize(sample,control,k,rule,split,asset)
                y = matched[k].dropna()
                row.update(matched_n=len(y),matched_above=int(y.gt(0).sum()),
                           matched_median=y.median() if len(y) else np.nan,
                           matched_abs_median=y.abs().median() if len(y) else np.nan,
                           abs_median=sample[k].abs().median() if row['n'] else np.nan,
                           base_abs_median=control[k].abs().median() if row['base_n'] else np.nan)
                rows.append(dict(group=group,reference=label,**row))
                if split=='all' and sample[k+'_turn'].notna().any():
                    for suffix,desc in [('_dec','start to last December close'),('_jan','last December close to end')]:
                        rec = summarize(sample,control,k+suffix,rule+' / '+desc,split,asset)
                        leg = k+suffix
                        rec.update(matched_n=rec['base_n'],matched_above=rec['base_above'],
                                   matched_median=rec['base_median'],
                                   matched_abs_median=control[leg].abs().median() if rec['base_n'] else np.nan,
                                   abs_median=sample[leg].abs().median() if rec['n'] else np.nan,
                                   base_abs_median=control[leg].abs().median() if rec['base_n'] else np.nan)
                        rows.append(dict(group=group,reference=label+' crossing year-end',**rec))
        # Also rank without looking at availability of any outcome, even if forward
        # marks are absent. Leave the blank in place for inspection.
        before = subset.loc[subset.index<target_date]
        if not before.empty:
            z = nearest(before,target,scale=control if topic in (6,10,12) else None).copy()
            if len(z):
                z['comparison'] = group
                z['rank'] = np.arange(1,len(z)+1)
                z['as_of'] = target_date
                ex_ante.append(z.reset_index())
        eligible = subset[subset[list(windows)].notna().all(axis=1) & (subset.index<target_date)]
        if not eligible.empty:
            # Scale rare guidance changes against the same bank's entire paired statement book.
            scale = control if topic in (6,10,12) else None
            close = nearest(eligible,target,scale=scale).copy()
            close['comparison'] = group
            close['rank'] = np.arange(1,len(close)+1)
            close['as_of'] = target_date
            neighbours.append(close.reset_index())
    if topic==5:
        # The only three-way hit was one session earlier than the latest two-way setup.
        hit = ev[ev.group.eq('ABC') & ev.index.to_series().eq(pd.Timestamp('2026-12-23'))]
        assert len(hit)==1
        dt = hit.state_date.iloc[0]
        earlier = pre.loc[dt]
        for label,sub in [('all dates',base),('two or more',ev[ev.group=='two_plus'])]:
            valid = sub[sub[list(windows)].notna().all(axis=1) & (sub.index<dt)]
            q = nearest(valid,earlier).copy()
            q['comparison'] = 'pre-23 Dec context only / '+label
            q['rank'] = np.arange(1,len(q)+1)
            q['as_of'] = dt
            q.index.name = 'anchor'
            neighbours.append(q.reset_index())
    if topic==10:
        all_paired = ev[ev[list(windows)].notna().all(axis=1) & (ev.index<target_date)]
        close = nearest(all_paired,target,scale=ev).copy()
        close['comparison'] = 'all paired decisions including unchanged guidance'
        close['rank'] = np.arange(1,len(close)+1)
        close['as_of'] = target_date
        neighbours.append(close.reset_index())
        ev = ev[ev.group.ne('baseline')]
    legs = []
    for dt, r in ev[~ev.index.duplicated()].iterrows():
        record = dict(asset=asset,anchor=dt)
        for n,field,yfield in [(5,'week','y2w'),(21,'month','y2m')]:
            legs.extend(prelegs(record,r,x,field,r.state_date,n,unit))
            legs.extend(prelegs(record,r,treasury()['2y'],yfield,r.yield_date,n,'bp'))
    return ev.reset_index(),pd.DataFrame(rows),neighbours,targetrow,legs,ex_ante


def run(topic):
    file = OUT/f'{topic:02}_events.csv'
    inputs = pd.read_csv(file,parse_dates=['date'])
    inputs['group'] = inputs.group.fillna('all events')
    if topic == 2:
        # Use actual venue-specific D0 mappings, including timestamp exceptions.
        from t02 import ASSETS
        rows = pd.read_csv(OUT/'02_windows.csv',parse_dates=['to_close'])
        rows = rows[~rows.id.str.startswith('G') & rows.phase.isin(['notice','start','answer']) &
                    rows.sessions.eq(1)].copy()
        rows['asset'] = rows.asset.map(ASSETS)
        rows['group'] = np.where(rows.phase.eq('start'),'start_'+rows.group,
                                  rows.phase.replace({'notice':'announce'}))
        inputs = rows[['to_close','asset','group']].rename(columns={'to_close':'date'}).drop_duplicates()
    if topic==10:
        screen = pd.read_csv(OUT/'10_screen.csv',parse_dates=['date'])
        extra = screen.loc[screen.paired & screen.group.eq('ordinary'),['date','bank']]
        extra = extra.merge(inputs[['bank','asset']].drop_duplicates(),on='bank')
        inputs = pd.concat([inputs,extra.assign(group='baseline')],ignore_index=True)
    if topic==1:
        inputs = inputs[inputs.group.ne('no survey')]
    if 'asset' not in inputs:
        inputs['asset'] = [DEFAULT[topic].split()]*len(inputs)
        inputs = inputs.explode('asset')
    frames,stats,near,targets,turns,prior = [],[],[],[],[],[]
    for asset,t in inputs.groupby('asset'):
        p,q,r,u,v,ranked = book(topic,t.copy().reset_index(drop=True),asset)
        frames.append(p)
        stats.append(q)
        near.extend(r)
        prior.extend(ranked)
        targets.append(u)
        turns.extend(v)
        print(topic,asset,len(p),len(q),sum(map(len,r)),flush=True)
    if not frames:
        raise ValueError('Empty ledger')
    key = f'{topic:02}_'
    write(pd.concat(frames,ignore_index=True),key+'state_paths.csv')
    write(pd.concat(stats,ignore_index=True),key+'splits.csv')
    write(pd.concat(near,ignore_index=True) if near else pd.DataFrame(columns=['asset','anchor','rank']),key+'nearest.csv')
    write(pd.concat(prior,ignore_index=True) if prior else pd.DataFrame(columns=['asset','anchor','rank']),key+'prior_nearest.csv')
    write(pd.DataFrame(targets),key+'targets.csv')
    cols = ['asset','anchor','field','unit','lookback','start','dec_close','end','to_dec','from_dec']
    write(pd.DataFrame(turns,columns=cols),key+'formation_turns.csv')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('topics',type=int,nargs='+')
    for num in cli.parse_args().topics:
        run(num)
