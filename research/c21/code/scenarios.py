"""Analytic crossings using the frozen final-window rule, always vs the poll.

Scenarios are innovations measured in the indicated native units. All grids
are checked against the live C20 walk, which is the authority for updates.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from design import ASOF,RULES,LIVE,ROOT
from run_lean import MAPPING,RELATIVE,LABELS,kind,UNITS
from sources import D,T,save

LEVELS={'initial_31':[-20,-10,0,10,20],'continuing_31':[-60,-30,0,30,60],
        'initial_07':[-20,-10,0,10,20],'continuing_07':[-60,-30,0,30,60],
        'ism_m':[42,47,52,57,62],'ism_s':[40,45,50,55,60],
        'JOLTS':[-.6,-.3,0,.3,.6],'ADP':[-100,-50,0,50,100],
        'M_DAL':[-20,0,20],'S_DAL':[-20,0,20],'cuts_yoy':[-30,0,30]}
SEQUENCE={'claims31':{'initial_31':0,'continuing_31':0},
          'through5':{'initial_31':0,'continuing_31':0,'JOLTS':0,'ism_m':50},
          'through6':{'initial_31':0,'continuing_31':0,'JOLTS':0,'ism_m':50,'ADP':0},
          'through7':{'initial_31':0,'continuing_31':0,'initial_07':0,'continuing_07':0,'JOLTS':0,'ism_m':50,'ism_s':50,'ADP':0}}
SCENARIOS={'snapshot_on_final_scale':{},**SEQUENCE,
           'firm_hiring':{'initial_31':0,'continuing_31':0,'initial_07':-15,'continuing_07':-40,'ism_m':56,'ism_s':54,'JOLTS':.35,'ADP':75},
           'weak_hiring':{'initial_31':0,'continuing_31':0,'initial_07':15,'continuing_07':40,'ism_m':44,'ism_s':46,'JOLTS':-.35,'ADP':-75},
           'broad_downside':{'initial_31':0,'continuing_31':0,'initial_07':35,'continuing_07':90,'ism_m':40,'ism_s':42,'JOLTS':-.80,'ADP':-165},
           'broad_upside':{'initial_31':0,'continuing_31':0,'initial_07':-35,'continuing_07':-90,'ism_m':60,'ism_s':58,'JOLTS':.80,'ADP':165}}


def initialise():
    today=pd.read_csv(T/'today.csv').query("run=='all' and point=='final'").set_index(['release','model'])
    feature=pd.read_csv(D/'features.csv')
    feature=feature[feature.vintage=='first'].sort_values('time_utc').drop_duplicates(
        ['target','period','series'],keep='last').sort_values('period')
    states={}
    records=[]
    for k,rs in RULES.items():
        a=feature[feature.target==k]
        for r in rs:
            t=today.loc[k,r.name]
            history={}
            now={}
            for name in r.inputs:
                v=a[a.series==name]
                past=v.loc[v.period<LIVE[k],'actual'].dropna().tail(60)
                here=v.loc[v.period==LIVE[k],'actual']
                val=here.iloc[0] if len(here) else np.nan
                center,sd=past.mean(),past.std()
                ok=len(past)>=6 and sd>1e-10
                if ok:
                    history[name]=(center,sd)
                z=np.clip((val-center)/sd,-3,3) if ok and r.kind=='value' else np.nan
                if np.isfinite(z):
                    now[name]=z
                records.append(dict(release=k,model=r.name,feature=name,n=len(past),mean=center,sd=sd,
                                    signed_value=val,z=z))
            states[k,r.name]=(r,t,history,now)
            if r.kind=='value' and len(now)>=r.minimum:
                assert np.isclose(t.raw,.25*t.sd*np.mean(list(now.values())),atol=1e-9),(k,r.name,now,t.raw)
    save(pd.DataFrame(records),'current_inputs')
    return states


def components(state,release,shock):
    r,t,stats,now=state
    updated=now.copy()
    for event,x in shock.items():
        if release=='ADP' and event in ['initial_07','continuing_07','ism_s','cuts_yoy']:
            continue
        for code,k,s in MAPPING[kind(event)]:
            if code==release and k in r.inputs and k in stats:
                mean,sd=stats[k]
                updated[k]=np.clip((x*s-mean)/sd,-3,3)
    return updated


def calc(state,release,shock):
    r,t,stats,now=state
    z=components(state,release,shock)
    if r.kind=='value':
        raw=np.mean(list(z.values()))*t.sd/4 if len(z)>=r.minimum else np.nan
    else:
        raw=t.raw
    call=int(np.sign(raw)) if abs(raw)>t.gate and t.gate>0 else 0
    n=hits=prob=np.nan
    if call!=0:
        n=t['n_'+LABELS[call]]
        hits=t['hits_'+LABELS[call]]
        prob=(hits+1)/(n+2)
    return dict(release=release,model=r.name,reference=RULES[release][0].name==r.name,
                poll=t.consensus,raw=raw,gate=t.gate,mechanical=LABELS[call],
                hits=hits,n=n,p=prob,grade=t.grade,approved=LABELS[call] if t.grade=='A'
                and RULES[release][0].name==r.name else 'none')


def thresholds(states):
    out=[]
    for event in LEVELS:
        typ=kind(event)
        for release,key,sign in MAPPING[typ]:
            if (release=='ADP' and event in ['initial_07','continuing_07','ism_s','cuts_yoy']):
                continue
            for model in RULES[release]:
                if key not in model.inputs:
                    continue
                state=states[release,model.name]
                r,t,stats,now=state
                if key not in stats:
                    continue
                center,sd=stats[key]
                cases={'isolated':{}}
                if event in ['initial_31','continuing_31']:
                    cases['other_claims_on_poll']=SEQUENCE['claims31']
                if event in ['initial_07','continuing_07']:
                    cases['other_claims_on_poll']={'initial_07':0,'continuing_07':0}
                    cases['other_data_on_poll']=SEQUENCE['through7']
                if event in ['ADP','JOLTS','ism_m','ism_s']:
                    cases['prior_data_on_poll']=SEQUENCE[{'JOLTS':'claims31','ADP':'through5',
                                            'ism_m':'claims31','ism_s':'through7'}[event]]
                    if release=='NFP':
                        cases['other_data_on_poll']=SEQUENCE['through7']
                for label,prior in cases.items():
                    d=components(state,release,prior)
                    d.pop(key,None)
                    n=len(d)+1
                    for side in [-1,1]:
                        needed=side*t.gate*n/(t.sd/4)-sum(d.values())
                        native=(center+needed*sd)/sign
                        status='cross'
                        if n<r.minimum or not np.isfinite(needed):
                            status='unavailable'
                        elif side*needed>=3:
                            status='impossible at cap'
                        elif side*needed< -3:
                            status='always'
                        value=native if status=='cross' else np.nan
                        poll={'JOLTS':7.75,'ADP':40,'initial_31':190}.get(event,np.nan)
                        unit='miss' if typ in RELATIVE else 'level'
                        out.append(dict(event=event,release=release,model=model.name,setup=label,
                            side=LABELS[side],criterion='>' if side*sign>0 else '<',threshold=value,
                            basis=unit,unit=UNITS[event],implied_level=poll+value if unit=='miss' else value,
                            z_needed=needed,status=status,n_inputs=n,gate=t.gate))
    return pd.DataFrame(out)


def run():
    states=initialise()
    rows=[]
    for name,shock in SCENARIOS.items():
        for (k,mod),state in states.items():
            row=calc(state,k,shock)
            rows.append(dict(scenario=name,**row,**shock))
    save(pd.DataFrame(rows),'scenarios')
    save(thresholds(states),'thresholds')
    single=[]
    for event,grid in LEVELS.items():
        for x in grid:
            for (release,mod),state in states.items():
                r=state[0]
                if not any(c==release and s in r.inputs for c,s,k in MAPPING[kind(event)]):
                    continue
                if release=='ADP' and event in ['initial_07','continuing_07','ism_s','cuts_yoy']:
                    continue
                single.append(dict(event=event,innovation=x,unit=UNITS[event],
                    basis='miss' if kind(event) in RELATIVE else 'level',**calc(state,release,{event:x})))
    save(pd.DataFrame(single),'single_updates')


if __name__=='__main__':
    run()
