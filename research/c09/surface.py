"""Neighbourhoods, all-family summaries and the frozen discretionary usefulness order."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
import json
import re

import numpy as np
import pandas as pd

from build_sweep import HERE, ARCHIVE, STATS, grid
from signals import US, FOCAL, WINDOWS, catalogue
from grid import (descriptor, lookup, question, TARGETS, DUPLICATES, LABELS, ASSETS,
                  EQUITIES, DOLLARS, RATES_US, METALS, ISO_MAP)
from corrections import stats, corrections, TOL, N_B, batch_ranges
from detail import definition, verify_cell, rate_summary, ERAS, profile

ANCHORS={
    'L1':('PMI_USA',1,'IP_USA','macro','trough'),
    'L2':('curve2',1,'SPX','equity10','stabilisation'),
    'L3':('IP_USA',-1,'DXY','sigma20','peak'),
}
NEIGHBOURS=ARCHIVE/'near.npy'
UTILITY=ARCHIVE/'utility.npy'
CHOICES=ARCHIVE/'locked_questions.csv'
NEAR=np.dtype([(n,'<i4') for n in ['measured','positive','strong','strong_positive']])


def event_family(t):
    if t.family.startswith('equity'):
        return 'equity'
    if t.family.startswith('sigma'):
        return 'sigma'
    return t.family


@lru_cache(1)
def expanded():
    """Dimension joins occupy two integer arrays. The full grid need never be a DataFrame."""
    d=grid()
    i=np.repeat(np.arange(len(d),dtype=np.int32),d['size'].values)
    table=np.full((len(lookup()),int(d['size'].max())),-1,dtype=np.int16)
    for menu,targets in lookup().items():
        table[menu,:len(targets)]=targets
    slot=np.arange(len(i),dtype=np.int32)-d.first_cell.to_numpy(dtype=np.int32)[i]
    t=table[d.menu.to_numpy(dtype=np.int16)[i],slot]
    assert len(t)==N_B and t.min()>=0
    return i,t


def group_ids():
    plan=grid()
    idx,target=expanded()
    c=catalogue()
    code=pd.factorize(c.series,sort=True)[0]+1
    left=code[plan.signal]*2+plan.side.lt(0).to_numpy()
    right=np.where(plan.confirm>=0,code[plan.confirm]*2+plan.side2.lt(0).to_numpy(),0)
    lo,hi=np.minimum(left,right),np.maximum(left,right)
    state=pd.factorize(plan.state,sort=True)[0]
    condition=(lo*(code.max()*2+2)+hi)*(state.max()+1)+state
    def key(t):
        return (t.economy,t.mode,event_family(t),t.instrument,t.event,t.sign)
    keys=sorted(set(map(key,TARGETS)))
    tcode=np.array([keys.index(key(t)) for t in TARGETS],dtype=np.int32)
    raw=condition[idx]*len(keys)+tcode[target]
    unique,g=np.unique(raw,return_inverse=True)
    return g.astype(np.int32),len(unique)


def lift_pp(s):
    return 100*(s['hits']-s['expected'])/np.where(s['n']>0,s['n'],np.nan)


def eligible(s):
    return (s['n']>=2)&(s['multi']>0)


def better(s):
    return (s['hits']-s['expected'])>(TOL*s['n'])


def neighbors():
    data=stats()
    group,n=group_ids()
    out=np.lib.format.open_memmap(NEIGHBOURS,mode='w+',dtype=NEAR,shape=(N_B,))
    good=better(data)
    for key,mask in (('measured',eligible(data)),('strong',data['obs_qualifies'].astype(bool))):
        total=np.bincount(group[mask],minlength=n)
        positive=np.bincount(group[mask&good],minlength=n)
        out[key]=total[group]-mask
        name='positive' if key=='measured' else 'strong_positive'
        out[name]=positive[group]-(mask&good)
        assert (out[name]>=0).all() and (out[name]<=out[key]).all()
    out.flush()
    return n


@lru_cache(1)
def nearby():
    return np.load(NEIGHBOURS,mmap_mode='r')


def fractions(a):
    n=int(a['measured'])
    k=int(a['positive'])
    s=int(a['strong'])
    h=int(a['strong_positive'])
    return dict(neighbours=n,agree=k,share_positive=k/n if n else np.nan,
                majority=n>=5 and 2*k>n,rankable_neighbours=s,rankable_agree=h,
                rankable_positive=h/s if s else np.nan)


def factor_tables():
    q=catalogue()
    clarity=np.where(q.origin.eq('joint'),.75,
             np.where(q['transform'].eq('level')&q.rule.isin(['C08','mean','50']),1.,.9))
    d=grid()
    a,b=d.signal.to_numpy(),d.confirm.to_numpy()
    simple=np.where(b<0,clarity[a],.9*np.minimum(clarity[a],clarity[b]))
    iso=q.economy.to_numpy()[a]
    return simple,iso


def scoring():
    s,c,near=stats(),corrections(),nearby()
    idx,tg=expanded()
    simple,iso=factor_tables()
    isforward=np.array([t.mode=='forward' for t in TARGETS])
    us_only=np.array([t.family in ('yield','metal') for t in TARGETS])
    us_tgt=np.array([t.economy==US for t in TARGETS])
    home=(iso==US)
    abroad=(~home)&(iso!='WLD')
    pos=np.array([n.bit_count() for n in range(8)])
    out=np.lib.format.open_memmap(UTILITY,mode='w+',dtype='<f8',shape=(N_B,))
    for _,a,b in batch_ranges():
        sl=slice(a,b)
        v=s[sl]
        eligible_now=better(v)&(v['obs_qualifies']==1)&isforward[tg[sl]]
        ids=np.nonzero(eligible_now)[0]+a
        t=tg[ids]
        rows=idx[ids]
        o=near[ids]
        n=s['n'][ids]
        lift=(s['hits'][ids]-s['expected'][ids])/(n+10.)
        repeat=.25+.25*pos[s['era_pos'][ids]]
        robust=.4+.6*o['positive']/np.where(o['measured']>=5,o['measured'],np.inf)
        breadth=np.minimum(1.,np.sqrt(n/30.))*(.75+.25*s['multi'][ids]/n)
        evidence=(1+.10*(1-(c['select_ex'][ids]+1.)/1001)+.05*(1-c['q'][ids])
                  +.05*(1-(c['rw_ex'][ids]+1.)/2001))
        transferable=np.where(us_only[t],.65,np.where(home[rows],1.,
                              np.where(abroad[rows]&us_tgt[t],.6,.8)))
        out[sl]=0
        out[ids]=lift*repeat*robust*breadth*evidence*simple[rows]*transferable
        assert np.all(out[ids]>0)
    out.flush()


def source_group(name):
    """Mirror collapse and country-neutral caps for domestic indicator types."""
    for primary,alias in DUPLICATES:
        if name in (primary,alias):
            name=primary
    if name=='curve2':
        return 'curve'
    if name.startswith('pw_exp_') or name.startswith('pw_imp_'):
        return name[:6]
    if name.startswith('indeed_'):
        return 'indeed'
    return re.sub(r'_[A-Z]{3}$','',name)


def overlap(a,b):
    return len(a&b)/min(len(a),len(b))


def conditions(cell):
    r,t=question(cell)
    x=descriptor()[int(r.signal)]
    y=descriptor().get(int(r.confirm))
    lo,hi,_=WINDOWS[int(r.window)]
    return dict(cell=int(cell),batch=int(r.batch),economy=x.economy,
        signal=int(r.signal),series=x.series,transform=x.transform,rule=x.rule,side=int(r.side),
        confirm=int(r.confirm),second=y.series if y else '',second_transform=y.transform if y else '',
        second_rule=y.rule if y else '',side2=int(r.side2),window=int(r.window),from_days=lo,to_days=hi,
        state=r.state,target_iso=t.economy,market=t.instrument,target_family=t.family,event=t.event,
        target_sign=t.sign,horizon=t.horizon)


def correction_fields(s,c):
    return dict(placebo_p=s['p'],bh_q=c['q'],rw_p=(1.+c['rw_ex'])/2001,
                selection_p=(1.+c['select_ex'])/1001,rotation_n=s['rot_n'],
                marginal_rotation_p=(1.+s['rot_ex'])/1001 if s['obs_qualifies'] else 1.,
                deflated_score_prob=c['deflated'],state_perm_rankable=s['perm_n'],
                state_perm_p=(1+s['perm_ex'])/1001 if s['obs_qualifies'] and s['perm_n'] else np.nan)


def choose():
    s,c,near=stats(),corrections(),nearby()
    utility=np.load(UTILITY,mmap_mode='r')
    ids=np.flatnonzero(utility>0)
    order=ids[np.lexsort((ids,-s['n'][ids],-utility[ids]))]
    source_count=Counter()
    target_count=Counter()
    pairs=set()
    histories=[]
    joint_count=0
    picked=[]
    exclusions=Counter()
    for seq,cell in enumerate(order,1):
        item=conditions(int(cell))
        groups={source_group(name) for name in (item['series'],item['second']) if name}
        family=item['target_family']
        joint=item['series'].startswith('joint_')
        if any(source_count[src]>=2 for src in groups):
            exclusions['source']+=1; continue
        if any((src,family) in pairs for src in groups):
            exclusions['source_asset']+=1; continue
        if target_count[item['market']]>=6:
            exclusions['ticker']+=1; continue
        if joint and joint_count>=2:
            exclusions['joint']+=1; continue
        p=verify_cell(int(cell),s[cell],True)
        months=set(p.dates[p.cases].to_period('M'))
        if any(family==f and overlap(months,prev)>.6 for f,prev in histories):
            exclusions['overlap']+=1; continue
        assert len(months)==s['n'][cell]
        profiles=dict()
        for key in ERAS:
            cut=rate_summary(p,key)
            profiles.update({key+'_'+name:cut[name] for name in ('n_episodes','hit_rate','matched','lift_pp')})
        rates=rate_summary(p)
        picked.append(dict(id=f'Q{len(picked)+1:02d}',discovery_rank=len(picked)+1,raw_order=seq,
            utility=utility[cell],**item,**rates,**correction_fields(s[cell],c[cell]),
            **fractions(near[cell]),**profiles,usable_era_bits=s['era_ok'][cell],positive_era_bits=s['era_pos'][cell]))
        histories.append((family,months))
        source_count.update(groups)
        target_count.update([item['market']])
        pairs.update((g,family) for g in groups)
        joint_count+=int(joint)
        if len(picked)==20:
            break
    assert len(picked)<=20 and len(picked)>0
    frame=pd.DataFrame(picked)
    frame.to_csv(CHOICES,index=False,float_format='%.15g',lineterminator='\n')
    log=dict(forward_candidates=int(len(order)),through_rank=int(frame.raw_order.iloc[-1]),
             taken=len(frame),skipped=dict(exclusions))
    assert log['taken']+sum(log['skipped'].values())==log['through_rank']
    (HERE/'shortlist_selection.json').write_text(json.dumps(log,indent=2,sort_keys=True)+'\n')
    return frame


def dist(x):
    base=lift_pp(x)
    out={'cells':len(x),'with_episodes':int((x['n']>0).sum())}
    for key,ok in [('all_n',x['n']>0),('measured',eligible(x)),('rankable',x['obs_qualifies'].astype(bool))]:
        y=base[ok]
        q=np.quantile(y,[.1,.25,.5,.75,.9]) if len(y) else [np.nan]*5
        out[key]=int(ok.sum())
        out[key+'_n_positive']=int((y>TOL*100).sum())
        out[key+'_share']=out[key+'_n_positive']/len(y) if len(y) else np.nan
        out.update({key+'_'+quant:v for quant,v in zip(('p10','p25','median','p75','p90'),q)})
        out[key+'_n_median']=np.median(x['n'][ok]) if len(y) else np.nan
    return out


def distribution_tables():
    s=stats()
    idx,target=expanded()
    event=np.array([t.mode=='event' for t in TARGETS])
    masks=event[target]
    rows=[]
    for b,first,last in batch_ranges():
        for mode in ('event','forward','both'):
            selected=s[first:last]
            if mode!='both':
                keep=masks[first:last]
                selected=selected[keep if mode=='event' else ~keep]
            if len(selected):
                rows.append(dict(batch=b,family=LABELS[b-1],mode=mode,**dist(selected)))
    for mode in ('event','forward','both'):
        sub=s if mode=='both' else s[masks if mode=='event' else ~masks]
        rows.append(dict(batch=0,family='All batches',mode=mode,**dist(sub)))
    pd.DataFrame(rows).to_csv(HERE/'distributions.csv',index=False,float_format='%.10g')


def surfaces():
    """All single-source US questions by source, target, sign and event or direction."""
    s=stats()
    idx,target=expanded()
    plan=grid()
    stop=int(plan.loc[plan.batch==4,'first_cell'].min())
    r=idx[:stop]
    tv=pd.DataFrame([dict(market=t.instrument,mode=t.mode,family=event_family(t),
                     event=t.event,sign=t.sign,depth=t.family) for t in TARGETS])
    labels=tv.iloc[target[:stop]].reset_index(drop=True)
    labels['series']=catalogue().series.to_numpy()[plan.signal.to_numpy()[r]]
    labels['side']=plan.side.to_numpy()[r]
    fields=['series','side','market','mode','family','event','sign']
    out=[]
    focus=[]
    for values,groupidx in labels.groupby(fields,sort=True,dropna=False).indices.items():
        row=dict(zip(fields,values))
        out.append(dict(**row,**dist(s[groupidx])))
        for lead,(name,side,market,family,event) in ANCHORS.items():
            if (row['series'],row['side'],row['market'],row['event'])!=(name,side,market,event):
                continue
            assert row['mode']=='event'
            section=labels.iloc[groupidx].copy()
            section['transform']=catalogue()['transform'].to_numpy()[plan.signal.to_numpy()[r[groupidx]]]
            section['rule']=catalogue().rule.to_numpy()[plan.signal.to_numpy()[r[groupidx]]]
            section['window']=plan.window.to_numpy()[r[groupidx]]
            for field in ('all','transform','rule','depth','window'):
                bins=(section.groupby(field,sort=True).indices.items() if field!='all' else
                      [('all',np.arange(len(section)))])
                for value,slots in bins:
                    cells=groupidx[slots]
                    focus.append(dict(lead=lead,dimension=field,value=value,**dist(s[cells])))
            k=(section['depth'].eq(family)&section['rule'].eq('C08')&
               section['transform'].eq('level')&section['window'].eq(1))
            original=int(section[k].index.item())
            assert conditions(original)['market']==market
            x=s[original]
            focus.append(dict(lead=lead,dimension='anchor',value=original,**dist(s[[original]]),
                              **fractions(nearby()[original]),**correction_fields(x,corrections()[original])))
    pd.DataFrame(out).to_csv(HERE/'surface.csv',index=False,float_format='%.10g')
    pd.DataFrame(focus).to_csv(HERE/'anchor_neighbours.csv',index=False,float_format='%.10g')


if __name__=='__main__':
    print('Neighbour groups',neighbors(),flush=True)
    scoring()
    print('Scored all eligible prospective rows',flush=True)
    frame=choose()
    print('Number locked locally',len(frame),flush=True)
    distribution_tables()
    surfaces()
