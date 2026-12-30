"""Execute the frozen tests from public inputs. No network access required."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from basket import Basket, SHARDS
from proxy_hours import proxy_tests
from hour_fades import hour_fades
from calendar_tests import fatigue, recurrence, spx_calendar, usable
from inference import Collector, grades
from panel import (BREAK, CUT, OFFSETS, as_string, control_measures, hourly,
                   positioning, stock_bond, tape)
from rules import (ASSET, CLASSES, DAILY, DATA, DAY, DRAWS, HORIZONS, KINDS, MARKETS,
                   PERIODS, ROOT, STATES, STUDY, event_frame, shifts, sign, write_csv)


def stamps(values):
    return pd.to_datetime(values, unit='m', utc=True).strftime('%Y-%m-%dT%H:%MZ').to_numpy()


def study_inputs():
    STUDY.mkdir(exist_ok=True,parents=True)
    events = event_frame()
    t, offsets = shifts(events)
    np.save(STUDY/'time.npy',t)
    np.save(STUDY/'tired.npy',fatigue(events,t,spx_calendar()[0]))
    np.save(STUDY/'sb.npy',stock_bond(t))
    write_csv(pd.DataFrame(offsets, columns=['weeks_early','weeks_late']), 'shifts.csv')
    return events,t


def inputs():
    return tuple(np.load(STUDY/(key+'.npy'),mmap_mode='r') for key in ('time','tired','sb'))


def signed_window(events, name, label, store, collector, side, j, valid,
                  values, matched, charge, basket, flags=None):
    # Work in date clusters within kind, never pooled market observations.
    c, up, down, counts, amount = matched
    z = np.where(valid, values[j], np.nan)
    ctrl = np.where(np.isfinite(z), c[j], np.nan)
    wins = np.where(side[None,:] > 0, up[j],down[j])
    gross = z*side
    other = ctrl*side
    hit = np.where(np.isfinite(gross),(gross > 0).astype(float),np.nan)
    fee = np.where(np.isfinite(z[0]),charge[j[0]],np.nan)
    bfee = np.where(np.isfinite(ctrl[0]),amount[j[0]],np.nan)
    basket.add(label,gross,other,hit,wins,fee,bfee)
    store[label+'_z'] = z[0]
    store[label+'_matched_z'] = ctrl[0]
    store[label+'_n_controls'] = np.where(np.isfinite(z[0]), counts[j[0]], 0)
    store[label+'_base_hit'] = np.where(np.isfinite(z[0]), wins[0], np.nan)
    store[label+'_cost_z'] = fee
    store[label+'_control_cost_z'] = bfee
    store[label+'_net_z'] = gross[0]-fee
    targets = [(label,None)]
    if flags:
        targets += list(flags.items())
    for kind,g in events.groupby('kind'):
        span = slice(g.index[0],g.index[-1]+1)
        for test, state in targets:
            flag = None if state is None else state[:,span]
            for measure, actual, base in [('median',gross,other), ('hit',hit,wins)]:
                collector.evaluate(g,name,test,measure,actual[:,span],base[:,span],
                                   gross[0,span],fee[span],flag,bfee[span],z[0,span])


def run_market(name, basket):
    records = event_frame()
    ts,tired,rho = inputs()
    collect = Collector()
    public = records.t[records.precision.ne('retrospective')].to_numpy()
    exact = records.precision.eq('minute').to_numpy()
    side = np.array([sign(r.kind,name,r.entity,r.polarity) for r in records.itertuples()])
    series = tape(name,public)
    idx, live = series.at(ts)
    legal = usable(records,ts)
    live &= legal & ~((ts < BREAK) & (series.bell[idx] >= BREAK))
    extreme = positioning(name,ts)
    flags = dict(tired=tired, extreme=np.abs(extreme),
                 positive_sb=np.where(np.isfinite(rho),(rho > 0).astype(float),np.nan))
    store = dict(id=records.id, kind=records.kind, date=records.date, time_utc=records.time_utc,
                 precision=records.precision, entity=records.entity, market=name, expected=side,
                 tired=tired[0], cot_tail=extreme[0], stock_bond_corr=rho[0])
    # Preserve exact timestamps only when the release is actually clocked.
    h, avail, q, control, fee, origin, ids, sources = hourly(series,ts,exact,public)
    signed_window(records,name,'h1',store,collect,side,h,avail & legal,q,control,fee,basket)
    has_hour = np.isfinite(store['h1_z'])
    store['hour_source_row'] = np.where(has_hour,sources[h[0]],0)
    candidates = ids[h[0]].copy()
    candidates[~has_hour] = -1
    nums = sorted(set(candidates.ravel())-{-1})
    label = dict(zip(nums,stamps(origin[nums]))) if nums else {}
    store['hour_controls'] = ['|'.join(label[i] for i in row if i >= 0) for row in candidates]
    fades = hour_fades(series,origin,q,sources,public)
    store['h1_half_by_5'] = np.full(len(records),np.nan)
    store['h1_half_control'] = np.full(len(records),np.nan)
    store['h1_fade_controls'] = ['']*len(records)
    if fades is not None:
        outcome, base, ctrls = fades
        u = np.where(avail & legal, outcome[h], np.nan)
        b = np.where(avail & legal, base[h], np.nan)
        store['h1_half_by_5'] = u[0]
        store['h1_half_control'] = b[0]
        cand = ctrls[h[0]].copy()
        cand[~np.isfinite(u[0])] = -1
        nums = sorted(set(cand.ravel())-{-1})
        dates = dict(zip(nums,stamps(origin[nums]))) if nums else {}
        store['h1_fade_controls'] = ['|'.join(dates[i] for i in row if i>=0) for row in cand]
        for _,g in records.groupby('kind'):
            sl = slice(g.index[0],g.index[-1]+1)
            collect.evaluate(g,name,'h1_fade','probability',u[:,sl],b[:,sl],
                             store['h1_z'][sl]*side[sl],store['h1_cost_z'][sl],quoted=store['h1_z'][sl])
        del u, b, ctrls, outcome, base
    del h, avail, q, control, fee, origin, ids, sources, fades
    i = idx[0]
    j = series.ctrl[i].copy()
    j[~live[0]] = -1
    store['control_closes'] = as_string(series.labels,j)
    for label in DAILY:
        signed_window(records,name,label,store,collect,side,idx,live,
                      series.values[label],series.matched[label],series.fee,basket,
                      flags if label == 'close' else None)
        end = (i+OFFSETS[label]).clip(0,len(series.bell)-1)
        if label != 'late':
            store[label+'_utc'] = np.where(np.isfinite(store[label+'_z']),stamps(series.bell[end]),'')
    store['big_close'] = np.where(np.isfinite(store['close_z']), (np.abs(store['close_z'])>=2).astype(float),np.nan)
    store['previous_close_utc'] = np.where(np.isfinite(store['close_z']),stamps(series.bell[i-1]),'')
    store['close_available_utc'] = np.where(np.isfinite(store['close_z']),stamps(series.pub[i]),'')
    store['close_age_hours'] = np.where(legal[0], (series.bell[i]-series.active[i])/60, np.nan)
    # A later confirmation is event history only. Do not let it create
    # real-time evidence or enter the ranks, matches, states or null.
    retrospect = records.precision.eq('retrospective').to_numpy()
    store['after_operation_z'] = np.where(retrospect & series.at(ts[0])[1], series.values['close'][i], np.nan)
    store['after_operation_cost_z'] = np.where(np.isfinite(store['after_operation_z']), series.fee[i],np.nan)
    # Inspect the sparse last-active-hour alternative separately from strict quotes.
    store['asof_close_z'] = np.where(live[0] & (series.pub[i] <= CUT)
                            & ~((ts[0]<BREAK)&(series.pub[i]>=BREAK)),series.dx[i]/series.normal[i],np.nan)
    store['asof_cost_z'] = np.where(np.isfinite(store['asof_close_z']),series.fee[i],np.nan)
    v = np.where(live, series.values['fade'][idx],np.nan)
    b = np.where(live,series.matched['fade'][idx],np.nan)
    basket.add('fade',v,b,v,b,0.,0.)
    store['half_by_5'] = v[0]
    store['half_control'] = np.where(np.isfinite(v[0]),b[0],np.nan)
    store['first_half_day'] = np.where(np.isfinite(v[0]), series.first_half[i],np.nan)
    j = series.fade_ctrl[i].copy()
    j[~np.isfinite(v[0])] = -1
    store['fade_controls'] = as_string(series.labels,j)
    for kind,g in records.groupby('kind'):
        span = slice(g.index[0],g.index[-1]+1)
        collect.evaluate(g,name,'fade','probability',v[:,span],b[:,span],
                         store['close_z'][span]*side[span],store['close_cost_z'][span],
                         quoted=store['close_z'][span])
    pd.DataFrame(store).to_parquet(STUDY/(name+'.parquet'),index=False)
    # Keep the full-precision inputs to the joint multiple-testing step.
    for suffix,rows in (('tests',collect.tests), ('robust',collect.robust), ('thin',collect.thin)):
        pd.DataFrame(rows).to_parquet(STUDY/f'{name}_{suffix}.parquet',index=False)
    return name


def run_shard(k):
    container = Basket(inputs()[0].shape)
    for m in MARKETS[k::SHARDS]:
        print(run_market(m,container),flush=True)
    container.save(k)


def late_share(moves):
    out = []
    for (kind,market), x in moves.groupby(['kind','market'],sort=True):
        for p in PERIODS:
            mask = {'all':x.date.notna(),'early':x.date.lt('2019'),'late':x.date.ge('2019')}[p]
            y = x.loc[mask].dropna(subset=['late_z','late_matched_z','d5_z','d5_matched_z'])
            first = y.expected*y.close_z
            late = y.expected*y.late_z
            total = y.expected*y.d5_z
            w = y.expected*y.late_matched_z
            tail = (late > 0) & (late > first.abs())
            if len(y) and not np.allclose(first+late,total,atol=1e-7):
                raise ValueError('Broken cumulative partition')
            out.append(dict(kind=kind,market=market,period=p,n=len(y),mean_close=first.mean(),
                            mean_late=late.mean(),mean_d5=total.mean(),median_late=late.median(),
                            median_matched_late=w.median(),late_hit=(late>0).mean(),
                            matched_hit=y.late_base_hit.mean(),
                            aggregate_share=late.mean()/total.mean() if total.mean() >= .1 else np.nan,
                            share_late_dominates=tail.mean(),cost_z=y.late_cost_z.median(),
                            net_late_z=(late-y.late_cost_z).median()))
    return pd.DataFrame(out)


def class_stress(moves):
    """One equal-weight observation per UTC date after each asset removal."""
    def middle(x):
        return x.median() if x.notna().any() else np.nan
    rows = []
    x = moves.copy()
    x['asset'] = x.market.map(ASSET)
    x['positive_sb'] = np.where(x.stock_bond_corr.notna(), (x.stock_bond_corr>0).astype(float), np.nan)
    for h in (*HORIZONS,'fade'):
        if h == 'fade':
            y = x.dropna(subset=['half_by_5','half_control']).copy()
            y['hit'], y['control'] = y.half_by_5, y.half_control
            y['z'], y['base'], y['cost'] = np.nan, np.nan, np.nan
        else:
            y = x.dropna(subset=[h+'_z',h+'_matched_z']).copy()
            y['z'] = y.expected*y[h+'_z']
            y['base'] = y.expected*y[h+'_matched_z']
            y['hit'] = (y.z > 0).astype(float)
            y['control'] = y[h+'_base_hit']
            y['cost'] = y[h+'_cost_z']
        y['net'] = y.z-y.cost
        for omit in ('none', *CLASSES):
            t = y.loc[y.asset != omit]
            fields = ['z','base','hit','control','cost','net','tired','positive_sb']
            groups = t.groupby(['kind','date'])[fields]
            daily = groups.mean().loc[groups.size() >= 3].reset_index()
            for kind, g in daily.groupby('kind'):
                for period in PERIODS:
                    u = g if period=='all' else g[g.date.lt('2019') == (period=='early')]
                    targets = [(h,u,None)]
                    if h == 'close':
                        targets += [(s,u[u[s] == 1],u[u[s] == 0]) for s in ['tired','positive_sb']]
                    for test,v,ref in targets:
                        item = dict(kind=kind,window=test,omit=omit,period=period,dates=len(v),
                                    median_date_z=middle(v.z),median_control_z=middle(v.base),
                                    mean_hit=v.hit.mean(),control_hit=v.control.mean(),cost_z=middle(v.cost),
                                    median_net_z=middle(v.net))
                        dz = item['median_date_z']-item['median_control_z']
                        dh = item['mean_hit']-item['control_hit']
                        if ref is not None:
                            item.update(reference_n=len(ref),ref_median_z=middle(ref.z),ref_control_z=middle(ref.base),
                                        ref_mean_hit=ref.hit.mean(),ref_control_hit=ref.control.mean(),
                                        ref_cost_z=middle(ref.cost),ref_net_z=middle(ref.net))
                            dz -= item['ref_median_z']-item['ref_control_z']
                            dh -= item['ref_mean_hit']-item['ref_control_hit']
                        item.update(median_effect=dz,hit_effect=dh)
                        rows.append(item)
    return pd.DataFrame(rows)


def combine(events, t):
    calendar = Collector()
    write_csv(recurrence(events,t,calendar),'second_round.csv')
    proxy_tests(events,t,calendar)
    basket = Basket(t.shape)
    basket.reduce()
    _, tired, rho = inputs()
    basket.evaluate(events, calendar, tired, rho)
    del basket
    def read(tag):
        return pd.concat([pd.read_parquet(STUDY/(m+tag+'.parquet')) for m in MARKETS], ignore_index=True)
    moves = read('').sort_values(['kind','market','date'])
    more = read('_tests').to_dict('records')
    results = grades(more+calendar.tests).sort_values(['kind','market','test','measure'])
    assert results.id.is_unique
    write_csv(results,'tests.csv')
    write_csv(moves,'moves.csv')
    write_csv(late_share(moves),'late.csv')
    write_csv(class_stress(moves),'asset_drops.csv')
    thin = pd.concat([read('_thin'),pd.DataFrame(calendar.thin)],ignore_index=True)
    write_csv(thin.sort_values(['id','period','arm']),'thin.csv')
    robust = pd.concat([read('_robust'),pd.DataFrame(calendar.robust)],ignore_index=True)
    write_csv(robust.sort_values('id'),'robustness.csv')
    print('Dates, markets, primary family, all rows',events.date.nunique(),len(MARKETS),
          int(results.eligible.sum()),len(results),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--combine-only', action='store_true', help='Reuse the exact analysis cache')
    args = parser.parse_args()
    events, t = study_inputs()
    if not args.combine_only:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(run_shard,range(SHARDS)))
    combine(events,t)
