"""One row-level record of the 20 locked forward questions and their fixed transfers."""
from __future__ import annotations

from pathlib import Path
from functools import lru_cache
import json

import numpy as np
import pandas as pd

from protocol import HERE, WORK, stamp, digest
from calendars import blocks, days, DAY, CUT
from detail import (definition, verify_cell, margin, group_case, rates, infer, detail_match,
                    rate_summary, movement, ERAS)
from panels_b import check_lock, decisions, state_symbol, state_values, calculate_state
from counterparts import (counterpart, realised, close_series, required_state, ODD, EVEN, US,
                          NO_MARKET, NO_PATH, NO_SIGNAL)
from corrections import stats
from grid import SPLIT_STATES, DOLLARS, ISO_MAP, WINDOWS
from inference import TOL
from forward import describe


def split_names(p):
    return ['all',*ERAS,*SPLIT_STATES]+(['same_state'] if p.definition.state!='all' else [])


def role_list(d):
    yield 'discovery',[US]
    yield 'even',EVEN
    yield 'odd',ODD
    yield 'early',[US]
    if d.target.instrument in DOLLARS:
        yield 'AUD',['AUS']
        yield 'JPY',['JPN']


def matching_profile(d,role,iso,base):
    if role=='discovery':
        return base
    alias=counterpart(d,iso,direct=role in ('AUD','JPY'))
    return realised(alias) if alias else None


def as_date(day):
    return pd.Timestamp(day).date().isoformat() if pd.notna(day) else ''


def quant(values):
    return np.quantile(values,[.25,.5,.75]) if len(values) else np.full(3,np.nan)


def backdrop(d):
    def get(s):
        return required_state(s,d.target,d.start,d.end)
    bull,high=get('bull'),get('high_vix')
    trend=np.select([bull==1,bull==0],['bull','bear'],default='trend unknown')
    fed=np.select([get(k)==1 for k in ('hiking','cutting','pause')],
                  ['hiking','cutting','pause'],default='unknown')
    stress=np.select([high==1,high==0],['high','low'],default='unknown')
    return trend,fed,stress


def failure_description(market,trend,fed,vix,move,ever):
    if move==0:
        path='finished flat'
    elif move>0:
        path='ended higher'
    else:
        path='ended lower'
    history='gave back a favourable move' if ever else 'never closed on the indicated side'
    return f'SPX {trend}, Fed {fed}, VIX {vix}. {market} {history} and {path}.'


def episode_rows(p,m,qid,role,iso):
    out=[]
    if not m.total:
        return out
    d,t,f=p.definition,p.definition.target,p.path
    x=close_series(p)
    trend,fed,stress=backdrop(d)
    stamp=p.releases
    stamp_block=blocks(p.dates)
    unit='bp' if t.family=='yield' else 'pct'
    for i,expected in zip(np.flatnonzero(m.case),m.expectation,strict=True):
        j=f.start[i]
        path=x.iloc[j:j+1+t.horizon]
        assert len(path)==1+t.horizon and path.index[-1]==f.stop[i]
        prices=path.to_numpy()
        changes=100*(prices-prices[0]) if unit=='bp' else 100*(prices/prices[0]-1)
        assert abs(f.change[i]-changes[-1])<1e-9
        hit=bool(p.hits[i])
        fav=np.flatnonzero(changes*t.sign>0)
        first=path.index[fav[0]] if len(fav) else pd.NaT
        lack='' if hit else failure_description(t.instrument,trend[i],fed[i],stress[i],f.change[i],len(fav)>0)
        out.append(dict(id=qid,cell=d.cell,sample=role,economy=iso,market=t.instrument,
            sign=t.sign,horizon=t.horizon,decision=as_date(p.dates[i]),entry=as_date(path.index[0]),
            end=as_date(path.index[-1]),turn_1=as_date(p.latest[0][i]),
            turn_2=as_date(p.latest[1][i]) if len(p.latest)>1 else '',age_days=(p.dates[i]-stamp[i]).days,
            phase=p.phase[i],trend=trend[i],fed=fed[i],vix=stress[i],time_block=stamp_block[i],
            hit=hit,matched=expected,change=f.change[i],unit=unit,
            favourable_extreme=np.max(changes*t.sign),adverse_extreme=np.min(changes*t.sign),
            first_favourable=as_date(first),sessions_to_first=int(fav[0]) if len(fav) else np.nan,
            days_to_first=(first-p.dates[i]).days if len(fav) else np.nan,
            release_to_first=(first-stamp[i]).days if len(fav) else np.nan,reason=lack))
    return out


def concentration(out,episodes,rows):
    local=np.array([r['lift_pp'] for r in rows if r['n_episodes']>0])
    out.update(positive_markets=int((local>100*TOL).sum()),
               equal_country_lift_pp=local.mean() if len(local) else np.nan,
               median_country_lift_pp=np.median(local) if len(local) else np.nan)
    if not episodes:
        out.update(equal_time_lift_pp=np.nan,drop_best_block_lift_pp=np.nan,
                   biggest_block_share=np.nan,positive_blocks=0)
        return
    ids=np.array([r['time_block'] for r in episodes])
    diff=np.array([r['hit']-r['matched'] for r in episodes],dtype=float)
    cnt=np.bincount(ids)
    total=np.bincount(ids,weights=diff)
    eligible=cnt>0
    biggest=np.argmax(np.where(eligible,total,-np.inf))
    remain=ids!=biggest
    assert abs(diff.mean()*100-out['lift_pp'])<1e-8
    assert int(eligible.sum())==out['n_time_blocks']
    out.update(equal_time_lift_pp=100*np.mean(total[eligible]/cnt[eligible]),
               drop_best_block_lift_pp=100*diff[remain].mean() if remain.any() else np.nan,
               biggest_block_share=float(cnt.max()/len(ids)),positive_blocks=int((total>TOL).sum()))


def summarise_label(row,role,pairs):
    """Each country enters once. Its case and control mass stay within that country."""
    empty=dict(n_events=0,n_episodes=0,hits=0,n_base=0,base_hits=0,expected=0.,free=0,multiyear=0)
    counts=empty.copy()
    local,episodes,scores,dates=[],[],[],[]
    moves,exposures=[],[]
    sign=None
    for iso,p in pairs:
        r=dict(id=row.id,cell=row.cell,sample=role,economy=iso)
        if p is None:
            local.append(dict(**r,market='',status=NO_MARKET,**rates(empty)))
            continue
        d=p.definition
        m=margin(p)
        actual=group_case(m,p)
        for k,v in actual.items():
            counts[k]+=v
        if not len(d.signal.clock) or (d.confirm and not len(d.confirm.clock)):
            status=NO_SIGNAL
        elif not np.isfinite(p.path.change).any():
            status=NO_MARKET
        elif not actual['n_base']:
            status=NO_PATH
        elif not m.total:
            status='no eligible onset'
        else:
            status='observed'
        local.append(dict(**r,market=d.target.instrument,sign=d.target.sign,status=status,**rates(actual)))
        sign=d.target.sign
        scores.append(detail_match(p,m,'Q',row.id,role,iso))
        dates.extend(p.dates[m.case])
        episodes.extend(episode_rows(p,m,row.id,role,iso))
        if m.total:
            moves.append(p.path.change[m.mass>0])
            exposures.append(m.mass[m.mass>0])
    out=dict(id=row.id,cell=row.cell,sample=role,market=row.market,sign=row.target_sign,
             quote_sign=sign,horizon=row.horizon,**rates(counts),**infer(scores,pd.DatetimeIndex(dates)))
    out.update(n_markets=len(local),n_markets_used=sum(r['n_episodes']>0 for r in local),
               n_markets_covered=sum(r['n_base']>0 for r in local),n_false=out['n_episodes']-out['hits'])
    concentration(out,episodes,local)
    out['enough']=bool(out['n_episodes']>=10 and out['multiyear']>=5 and out['n_time_blocks']>=5)
    out['positive_transfer']=bool(out['enough'] and out['lift_pp']>TOL*100)
    out['grade_sample']=role=='odd'
    raw=np.array([r['change'] for r in episodes])
    hit=np.array([r['hit'] for r in episodes],bool)
    for prefix,values in [('raw',raw),('false',raw[~hit])]:
        q=describe(values,np.ones(len(values)),sign or 1)
        for k in ('p25','median','p75','positive_share'):
            out[prefix+'_'+k]=q[k]
    out['matched_move_median']=describe(np.concatenate(moves),np.concatenate(exposures),sign)['median'] if moves else np.nan
    assert len(episodes)==out['n_episodes'] and out['hits']==int(hit.sum())
    assert abs(sum(e['matched'] for e in episodes)-out['expected'])<1e-8
    return out,local,episodes


def discovery_details(p,row):
    rates_by=[]
    for key in split_names(p):
        rates_by.append(dict(id=row.id,cell=row.cell,sample=key,**rate_summary(p,key)))
    raw=movement(p)
    if row.state=='all':
        state_only=np.nan
    else:
        state_only=next(r['base'] for r in rates_by if r['sample']=='same_state')
    raw['state_only']=state_only
    assert abs(rates_by[0]['lift_pp']-row.lift_pp)<1e-8
    assert raw['n_false']==row.n_episodes-row.hits
    return dict(id=row.id,cell=row.cell,**raw),rates_by


def evaluate_question(row,*,discovery_only=False):
    d=definition(int(row.cell))
    base=verify_cell(int(row.cell),stats()[row.cell],True)
    summary,detail,episodes=[],[],[]
    market,periods=discovery_details(base,row)
    for sample,countries in role_list(d):
        if discovery_only and sample!='discovery':
            continue
        pairs=[(iso,matching_profile(d,sample,iso,base)) for iso in countries]
        score,local,ep=summarise_label(row,sample,pairs)
        if sample=='discovery':
            assert abs(score['placebo_p']-row.placebo_p)<1e-10
            assert abs(score['matched_move_median']-market['matched_move_median'])<1e-10
            assert abs(score['raw_median']-market['move_median'])<1e-10
        summary.append(score)
        detail.extend(local)
        episodes.extend(ep)
    return dict(odds_comparisons=summary,transfer_markets=detail,odds_episodes=episodes,
                odds_splits=periods,odds_moves=[market])


def emit(path,frame):
    with path.open('x') as f:
        frame.to_csv(f,index=False,float_format='%.15g',lineterminator='\n')


def primary():
    check_lock()
    root=WORK/'confirmation'/'questions'
    root.mkdir(parents=True,exist_ok=True)
    reports={}
    questions=pd.read_csv(HERE/'shortlist.csv')
    for row in questions.itertuples():
        path=root/(row.id+'.json')
        if path.exists():
            raise FileExistsError('Question already measured '+row.id)
        result=evaluate_question(row)
        with path.open('x') as f:
            json.dump(result,f,default=lambda z:z.item() if isinstance(z,np.generic) else str(z))
        print(stamp(),'captured',row.id,flush=True)
        for name,records in result.items():
            reports.setdefault(name,[]).extend(records)
    frames={k:pd.DataFrame(v) for k,v in reports.items()}
    for name,frame in frames.items():
        emit(HERE/(name+'.csv'),frame)
    ep=frames['odds_episodes']
    keep=['id','cell','sample','economy','market','sign','horizon','decision','entry','end','turn_1',
          'turn_2','change','unit','reason']
    failures=ep.loc[~ep.hit,keep]
    assert failures.reason.str.len().min()>20
    emit(HERE/'failures.csv',failures)
    return frames


def discovery_audit():
    x=pd.read_csv(HERE/'shortlist.csv')
    reports=[evaluate_question(r,discovery_only=True) for r in x.itertuples()]
    print('Verified on discovery inputs only',len(reports),sum(len(d['odds_episodes']) for d in reports),
          flush=True)


if __name__=='__main__':
    discovery_audit()
