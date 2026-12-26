"""Training-only selections. Holdout data can populate cards but cannot promote a market."""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

from rules import KINDS, MARKETS, ROOT, STATES, WATCH, event_frame, sign, write_csv

CANCEL = {
 1:'If loadings or rerouting replace the lost barrels, the disruption comparison no longer applies.',
 2:'If the ceasefire breaks or the announced supply cannot reach buyers, the relief comparison lapses.',
 3:'A headline surprise with core CPI in line does not qualify.',
 4:'A weak revision with a first payroll print inside the 50k threshold does not qualify.',
 5:'A hawkish statement without a rate or eligible BoE vote surprise is outside this sample.',
 6:'Dovish language without a rate or eligible BoE vote surprise is outside this sample.',
 7:'Extra borrowing to rebuild cash may say little about long-duration issuance.',
 8:'A sector-wide fall without adverse news from an identifiable company is outside this sample.',
 9:'Repeated threats or Chinese retaliation alone are outside this comparison.',
 10:'Talks without a concrete exemption, suspension or agreement are outside this comparison.',
 11:'A negative credit surprise reverses the sign convention. A seasonal loan swing inside the poll band does not qualify.',
 12:'An operation to weaken the local currency reverses the signs. An inferred intervention alone does not qualify.',
}
STATE_TEXT = {'positive_sb':'positive stock–bond correlation', 'extreme':'an extreme CFTC position',
              'tired':'a second or third headline inside 20 sessions'}


def number(x):
    return None if pd.isna(x) or not np.isfinite(x) else float(round(x,6))


def write_json(path, obj):
    (ROOT/path).write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf-8')


def wilson(hit,n):
    if n < 1 or not np.isfinite(hit):
        return -1.
    a = 1.96
    return (hit+a*a/(2*n) - a*math.sqrt(hit*(1-hit)/n+a*a/(4*n*n)))/(1+a*a/n)


def rank_markets(kind, tests):
    """This function deliberately receives only training outcomes."""
    assert set(tests.columns) <= {'test','market','early_n','early_event','early_edge','measure'}
    rows = tests.loc[tests.measure.eq('hit') & tests.test.isin(['h1','close'])]
    rows = rows.loc[rows.market.isin(MARKETS)].set_index(['market','test'])
    scored, rank = [], {}
    for m in MARKETS:
        h = 'h1' if kind in (3,4,5,6) and rows.at[(m,'h1'),'early_n'] >= 5 else 'close'
        v = rows.loc[(m,h)]
        if v.early_n >= 5:
            rank[m] = (h, v.early_edge)
            scored.append((-wilson(v.early_event,v.early_n),-v.early_edge,m,h))
    picks = [(m,h,'early Wilson rank') for _,_,m,h in sorted(scored)[:3]]
    names = WATCH[kind].split()
    for m in names:
        if len(picks) == 3:
            break
        if m not in [r[0] for r in picks]:
            picks.append((m,'close','unranked watchlist fallback'))
    rest = [m for m in names if m not in [r[0] for r in picks]]
    eligible = sorted([(rank[m][1],m,rank[m][0]) for m in rest if m in rank])
    watch = ((eligible[0][1], eligible[0][2], 'weakest remaining early watchlist lift')
             if eligible else (rest[0],'close','unranked watchlist fallback'))
    return picks, watch


def late_names(early):
    x = early.loc[(early.n >= 5) & (early.mean_d5 >= .1) & (early.aggregate_share >= .5)
                  & (early.median_late > 0) & (early.late_hit > early.matched_hit)]
    return (x.assign(lift=x.late_hit-x.matched_hit).sort_values(['lift','market'],ascending=[False,True])
            .market.head(3).tolist())


def fade_names(early):
    x = early.loc[(early.early_n>=5)&(early.early_event>=.5)&(early.early_edge>0)]
    return x.sort_values(['early_edge','market'],ascending=[False,True]).market.head(3).tolist()


def make():
    tests = pd.read_csv(ROOT/'tests.csv')
    events = event_frame()
    legs = pd.read_csv(ROOT/'late.csv')
    cards, ranks = {}, []
    for k,(slug,name) in KINDS.items():
        cs = events.loc[events.kind.eq(k)].sort_values('t',ascending=False)
        t = tests.loc[tests.kind.eq(k)]
        ranked, watch = rank_markets(k,t[['test','market','measure','early_event','early_n','early_edge']])
        rows = t.set_index(['market','test','measure'])
        def summary(m,h,how):
            a = rows.loc[(m,h,'hit')]
            z = rows.loc[(m,h,'median')]
            def stats(p):
                return dict(n=int(a[p+'n']),hit_rate=number(a[p+'event']),matched_hit_rate=number(a[p+'control']),
                            median_move_z=number(z[p+'quoted_z']),median_aligned_z=number(z[p+'event']),
                            matched_aligned_z=number(z[p+'control']),round_trip_z=number(z[p+'cost_z']),
                            median_aligned_net_z=number(z[p+'net_z']))
            signs = {sign(k,m,r.entity,r.polarity) for r in cs.itertuples() if r.precision!='retrospective'}
            direction = ('up' if 1 in signs else 'down') if len(signs)==1 else 'depends on bank or polarity'
            return dict(market=m,window=h,selected_by=how,direction=direction,**stats(''),
                        thin=bool(0<a.n<10),early_thin=bool(0<a.early_n<10),later_thin=bool(0<a.late_n<10),
                        hit_grade=a.grade,hit_q=number(a.q),
                        median_grade=z.grade,median_q=number(z.q),through_2018=stats('early_'),from_2019=stats('late_'))
        top = [summary(*i) for i in ranked]
        watched = summary(*watch)
        watched['early_failed_to_beat_matches'] = bool(watched['through_2018']['n']>=5 and
                                              rows.loc[(watch[0],watch[1],'hit')].early_edge <= 0)
        for i,item in enumerate([*top,watched]):
            ranks.append(dict(kind=k,rank=i+1 if i<3 else 0,**{key:v for key,v in item.items() if not isinstance(v,dict)},
                              early_n=item['through_2018']['n'],later_n=item['from_2019']['n'],
                              early_hit=item['through_2018']['hit_rate'],later_hit=item['from_2019']['hit_rate'],
                              early_base=item['through_2018']['matched_hit_rate'],later_base=item['from_2019']['matched_hit_rate']))
        candidates = legs.loc[legs.kind.eq(k)]
        late = []
        for m in late_names(candidates.loc[candidates.period.eq('early')]):
            a = candidates.loc[candidates.market.eq(m)].set_index('period')
            r = a.loc['late']
            checked = None if r.n < 3 else bool(r.mean_d5>=.1 and r.aggregate_share>=.5 and
                                            r.median_late>0 and r.late_hit>r.matched_hit)
            late.append(dict(**summary(m,'late','early +5 partition'),
                             early_share=number(a.at['early','aggregate_share']),
                             later_share=number(r.aggregate_share),later_check=checked))
        fades = []
        for m in fade_names(t.loc[t.test.eq('fade') & t.market.isin(MARKETS),
                                 ['market','early_n','early_event','early_edge']]):
            r = rows.loc[(m,'fade','probability')]
            fades.append(dict(market=m,n=int(r.n),retraced=number(r.event),matched=number(r.control),
                              early_n=int(r.early_n),early_rate=number(r.early_event),
                              early_control=number(r.early_control),later_n=int(r.late_n),later_rate=number(r.late_event),
                              later_control=number(r.late_control),later_check=(bool(r.late_event>=.5 and r.late_edge>0)
                                                                            if r.late_n>=3 else None),
                              grade=r.grade,q=number(r.q)))
        hour_fades = []
        for item in top:
            m = item['market']
            if (m,'h1_fade','probability') not in rows.index:
                continue
            r = rows.loc[(m,'h1_fade','probability')]
            hour_fades.append(dict(market=m,n=int(r.n),retraced=number(r.event),matched=number(r.control),
                                    early_n=int(r.early_n),early_rate=number(r.early_event),
                                    later_n=int(r.late_n),later_rate=number(r.late_event),grade=r.grade,q=number(r.q)))
        rr = {}
        for test in ('same_kind','policy','either'):
            r = rows.loc[('NEWS',test,'probability')]
            rr[test] = dict(n=int(r.n),rate=number(r.event),matched=number(r.control),
                            early=number(r.early_event),later=number(r.late_event),grade=r.grade,q=number(r.q))
        most = top[0]
        states = []
        for s in STATES:
            v = rows.loc[(most['market'],s,'hit')]
            if min(v.early_n,v.early_ref_n)>=3 and v.early_edge<0:
                states.append(dict(state=STATE_TEXT[s],early_lift_change=number(v.early_edge),
                                   later_lift_change=number(v.late_edge),flagged_dates=int(v.n),
                                   reference_dates=int(v.ref_n),grade=v.grade,q=number(v.q)))
        sentence = 'nothing beyond the obvious'
        # A replication failure is stated only for the preselected leader.
        a,b = most['through_2018'], most['from_2019']
        if min(a['n'],b['n'])>=5 and a['hit_rate']>a['matched_hit_rate'] and b['hit_rate']<=b['matched_hit_rate']:
            which = 'in the first hour' if most['window']=='h1' else 'at the first close'
            sentence = (f'{most["market"]} led the early ranking but from 2019 its expected move {which} occurred '
                      f'on {b["hit_rate"]:.0%} of dates versus {b["matched_hit_rate"]:.0%} of controls.')
        elif most['hit_grade']=='A' and most['market'] not in WATCH[k].split():
            sentence = (f'{most["market"]} led the early ranking and moved as expected on '
                      f'{b["hit_rate"]:.0%} of later dates against {b["matched_hit_rate"]:.0%} of controls.')
        latest = cs.head(3)[['date','time_utc','precision','description','source']].to_dict('records')
        cards[slug] = dict(kind=k,name=name,as_of='2026-12-24',cases=len(cs),
            public_dates=int(cs.precision.ne('retrospective').sum()),minute_clock=int(cs.precision.eq('minute').sum()),
            latest_three=latest,surest_markets=top,watched_market=watched,late_markets=late,
            what_usually_fades=fades,first_hour_fades_for_ranked_fx=hour_fades,what_cancels_it=CANCEL[k],weaker_states_for_leader_at_close=states,
            second_round_20_sessions=rr,one_sentence=sentence,
            reading=('Early ranking only. Fewer than ten dates are descriptive. Nonpositive excess is no advantage. '
                     'Fades are measured from the first close unless labelled first hour. Median move follows the ticker, '
                     'aligned moves follow the hypothesized sign. Later-confirmed dates never enter the tests.'))
    write_json('shock_cards.json',cards)
    write_csv(pd.DataFrame(ranks),'rankings.csv')
    latest_events = events.sort_values('t',ascending=False)
    observed = latest_events[latest_events.precision.ne('retrospective')]
    write_json('today.json',dict(as_of='2026-12-24',cut_utc='2026-12-24T22:00:00Z',live=False,
               note='Dated case library. No current headline was supplied. Archive gaps are not evidence of no news.',
               latest_public_case_by_kind=observed.drop_duplicates('kind')[['kind','id','date','time_utc','precision',
               'description','source']].to_dict('records'),
               cards='shock_cards.json',markets='markets.csv',matched_days='moves.csv'))


if __name__=='__main__':
    make()
