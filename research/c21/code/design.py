"""C21 pre-specified directions and walk. All features signed before standardisation."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import lean_engine as engine

ROOT = Path(__file__).resolve().parents[1]
ASOF = '2026-12-26T03:45:00Z'
NY = 'America/New_York'
LIVE = {'NFP':'2026-12','U3':'2026-12','AHE':'2026-12','ADP':'2026-12','JOLTS':'2026-11'}
REGIONS = ('M_NY','M_PHL','M_RIC','M_DAL','M_KC','S_NY','S_PHL','S_DAL','S_RIC')
CLAIMS = ('initial_news','continuing_news','late_initial_news','late_continuing_news')
DEMAND = (*REGIONS,'ism_m','ism_s','labor_gap','hiring','cuts','weekly_adp')
Rule = engine.Rule
RULES = {
    'NFP': [Rule('news','value',(*CLAIMS,'adp_news','jolts_news')),
            Rule('demand','value',DEMAND,2),
            Rule('adp_only','value',('adp_news',))],
    'U3': [Rule('rounding','flag',('rounding_bp',)),
           Rule('slack','value',('insured_change','insured_news','late_insured_news',
                                 'inverse_gap','participation_reversal')),
           Rule('inertia','direct',('unrounded',))],
    'AHE': [Rule('calendar','value',('short_interval','fifteenth'),2),
            Rule('pay','value',('short_hours','wage_tracker','pay_plans')),
            Rule('giveback','value',('prior_wage_miss','prior_wage_roundup'))],
    'ADP': [Rule('claims','value',CLAIMS),
            Rule('business','value',DEMAND[:-1],2),
            Rule('weekly','bridge',('weekly_month',))],
    'JOLTS': [Rule('hiring','value',('payroll_news','adp_news')),
              Rule('vacancies','value',(*DEMAND[:-1],'initial_news','continuing_news'),2),
              Rule('season','season')],
}
VINTAGE = {**{k:k+'_revised' for k in REGIONS}, **{k:k+'_revised' for k in
           ('unrounded','rounding_bp','insured_change','participation_reversal',
            'short_hours','prior_wage_roundup','wage_tracker')}}
PARTS = ['full','2010-18','2019-26','2020-21','December','January']
SEED, DRAWS = 20261226, 10000


def cutoff26(period, release):
    d = pd.Period(period,'M') + int(release=='JOLTS')
    return pd.Timestamp(str(d)+'-26T03:45Z')


def walk(events, inputs, asof=ASOF, *, early=False, exclude=(), audits=True):
    """Features may have several publication rows. The last eligible one wins."""
    panels, tape = [], []
    for code, rules in RULES.items():
        t = events.loc[events.release.eq(code)].copy()
        x = inputs.loc[inputs.target.eq(code)].copy()
        if early:
            x = x[engine.clock(x.time_utc) <= x.period.map(lambda p:cutoff26(p,code))]
        # The data builder stores the sign, including negative signs, in actual.
        # A revision experiment changes only the named cells, never the target.
        params = dict(zone=NY,as_of=asof,exclude=exclude,start=2010)
        p,l = engine.walk(t,x,rules,**params)
        panels.append(p)
        tape.append(l)
        if audits:
            for r in rules:
                if not set(r.inputs).intersection(VINTAGE):
                    continue
                audit = Rule(r.name+'_revised',r.kind,tuple(VINTAGE.get(k,k) for k in r.inputs),
                             r.minimum,r.sign,r.lead_hours)
                a,b = engine.walk(t,x,[audit],add_repeat=False,**params)
                panels.append(a[a.model==audit.name])
                tape.append(b)
    out = pd.concat(panels,ignore_index=True)
    out['point'] = 'day26' if early else 'final'
    out['run'] = 'ex2020_21' if exclude else 'all'
    return out,pd.concat(tape,ignore_index=True)


def masks(g):
    return dict(zip(PARTS,[g.year>=2010, g.year<=2018, g.year>=2019, g.year.isin([2020,2021]),
                           g.season==12, g.season==1]))


def grade(full, early, late, q):
    if full['hits'] < full['wrong']:
        return 'D','wrong signs exceed hits'
    if full['n'] < 20 or min(early['n'],late['n'])<5:
        return 'C','thin history'
    ok = early['gain']>0 and late['gain']>0
    pass_fdr = q<=.10
    why = [label for label,hit in [('early MAE',early['gain']>0),('late MAE',late['gain']>0),
                                   ('pooled q',pass_fdr)] if not hit]
    return ['C','B','A'][int(ok)+int(pass_fdr)], ', '.join(why) or 'passes'


def selections(g):
    """All screens are fixed here. Use entire year pools, not just selected calls."""
    active = g.lean.where(g.ready,0)
    if not active.any():
        return {}
    tests = {'full':active}
    for label,keep in [('all',g.ready),('December',g.season.eq(12)),('January',g.season.eq(1)),
                       ('strong',g.raw.abs()>=1.5*g.rule_sd),('unanimous',g.unanimous),
                       ('holiday',g.holiday)]:
        for side,name in [(-1,'below'),(1,'above')]:
            v = active.where(keep & active.eq(side),0)
            if 3<=v.ne(0).sum()<=10:
                tests[label+'_'+name]=v
    if g.model.iat[0]=='adp_only':
        for name,mask in [('legacy',g.period<'2022-08'),('new',g.period>='2022-08')]:
            v=active.where(mask,0)
            if v.any():
                tests[name]=v
    return tests


def placebo(g, tests):
    # Identical C20 conditional shuffle, with a shared seed for a given release.
    return engine._permutation(g,tests,DRAWS,SEED+list(RULES).index(g.release.iat[0]))
