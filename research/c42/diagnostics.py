"""Readable denominators, disagreements and termination records. No extra selection."""
from itertools import groupby

import numpy as np
import pandas as pd

from name_day import NAMES, TERMS, factors
from panel import MARKETS, COL
from score import save


def blocks(p, l):
    return {"early": p.early & l.active, "late": ~p.early & l.active, "all": l.active}


def ratio(a,b):
    return a/b if b else np.nan


def agreement(p, l, targets):
    rows, comparison, labels, events = [], [], [], []
    admitted = targets["calendar"]
    any_date = np.array(list(map(bool,admitted)))
    single = np.array([len(a)==1 for a in admitted])
    for era, scope in blocks(p,l).items():
        for method, pred in (("rule", l.name), ("cluster", l.stat)):
            labeled = pred!="unnamed"
            both = l.named & (l.stat!="unnamed")
            correct = np.array([a in names for a,names in zip(pred, admitted)])
            comparison.append(dict(period=era, method=method, n=scope.sum(), named=(scope&labeled).sum(),
                                   unnamed=(scope&~labeled).sum(), both_named=(scope&both).sum(),
                                   same_name=(scope&both&(l.name==l.stat)).sum(), event_dates=(scope&any_date).sum(),
                                   event_hits=(scope&correct).sum(), single_dates=(scope&single).sum(),
                                   single_hits=(scope&single&correct).sum()))
            for name in (*NAMES,"unnamed"):
                idx = (pred==name) & scope
                labels.append(dict(period=era, method=method, name=name, count=idx.sum(),
                                   share=idx.sum()/scope.sum(), up=(idx&(l.side==1)).sum() if method=="rule" else None,
                                   down=(idx&(l.side==-1)).sum() if method=="rule" else None))
            for family, stories in targets.items():
                observed = np.array([bool(s) for s in stories]) & scope
                hit = np.array([v in s for v,s in zip(pred,stories)]) & observed
                allowed = {n for s in stories for n in s}
                # Independent label drawn with the same era's empirical
                # frequencies. Unnamed is a miss, even on quiet event dates.
                def chance(mask):
                    prior = {name:(mask&(pred==name)).sum()/mask.sum() for name in NAMES}
                    return sum(sum(prior[n] for n in sorted(stories[i]))
                               for i in np.flatnonzero(observed & mask))
                unconditional = chance(scope)
                # Keep the unstratified comparison, but the combined headline
                # uses each event's own era, as in the formal hurdle.
                expected = (chance(scope & p.early) + chance(scope & ~p.early)
                            if era == "all" else unconditional)
                predict = np.isin(pred, list(allowed)) & scope
                count = int(observed.sum())
                precision_n = int((predict&any_date).sum())
                rows.append(dict(period=era, method=method, family=family, dates=count,
                                 hits=hit.sum(), agreement=ratio(hit.sum(),count),
                                 expected_hits=expected, random_share=ratio(expected,count),
                                 unstratified_share=ratio(unconditional,count),
                                 unclassified=(observed & ~labeled).sum(), forecast_dates=predict.sum(),
                                 hit_per_forecast=ratio(hit.sum(),predict.sum()),
                                 forecast_on_calendar=precision_n, precision_on_calendar=ratio(hit.sum(),precision_n),
                                 exclusive_dates=(observed&single).sum(), exclusive_hits=(hit&single).sum()))
        for i in np.flatnonzero(scope&any_date) if era!="all" else ():
            events.append(dict(date=p.days[i], period=era, expected="|".join(sorted(admitted[i])),
                               rule=l.name[i], cluster=l.stat[i], rule_hit=int(l.name[i] in admitted[i]),
                               cluster_hit=int(l.stat[i] in admitted[i]), confidence=l.rows[i]["confidence"]))
    save(pd.DataFrame(rows),"agreement.csv")
    save(pd.DataFrame(comparison),"methods.csv")
    save(pd.DataFrame(labels),"frequency.csv")
    save(pd.DataFrame(events),"event_days.csv")


def break_reason(l, i):
    if i == len(l.name):
        return "censored"
    if not l.active[i]:
        return "insufficient"
    n = l.name[i-1]
    if l.name[i] == n:
        return "same family"
    x = factors(dict(zip(MARKETS, l.z[i])))[0]
    ts = TERMS[n]
    if any(k not in x for k, _ in ts[:2]):
        return "missing anchor"
    a, b = [x[k]*s for k,s in ts[:2]]
    if a*b<0:
        return "anchors disagree"
    if min(abs(a),abs(b))<.35 or max(abs(a),abs(b))<1:
        return "anchors too small"
    if sum(x.get(k,0.)*s*np.sign(a)>=.10 for k,s in ts[2:]) < 2:
        return "confirmations lost"
    return "another name scored higher"


def runs(p,l,targets):
    result, summary, triggers = [], [], []
    for name, g in groupby(range(p.n), key=lambda i:l.name[i]):
        ids = list(g)
        if name not in NAMES:
            continue
        i, j = ids[0], ids[-1]+1
        result.append(dict(name=name, start=p.days[i], last=p.days[j-1], length=len(ids),
                           first_polarity=l.side[i], flips=(np.diff(l.side[i:j])!=0).sum(),
                           end_reason=break_reason(l,j), next_name=l.name[j] if j<p.n else "",
                           next_day=p.days[j] if j<p.n else None,
                           next_events="|".join(sorted(targets["calendar"][j])) if j<p.n else "",
                           censored=int(j==p.n)))
    save(pd.DataFrame(result), "runs.csv")
    for era, scope in blocks(p,l).items():
        for name in ("pooled", *NAMES):
            starts = [r for r in result if (name=="pooled" or name==r["name"])
                      and scope[p.days.get_loc(r["start"])]]
            finished = [r for r in starts if not r["censored"] and scope[p.days.get_loc(r["next_day"])]]
            spans = [r["length"] for r in finished]
            for length in (1, 3, 5, 10):
                pos = np.flatnonzero(scope & (l.age==length) & ((l.name==name) if name!="pooled" else l.named))
                pos = pos[pos<p.n-1]
                pos = pos[scope[pos+1]]
                same = l.name[pos+1] == l.name[pos]
                steady = same & (l.side[pos+1]==l.side[pos])
                summary.append(dict(period=era,name=name,day=length,starts=len(starts),
                                    completed=len(spans),mean_completed=np.mean(spans) if spans else np.nan,
                                    max_completed=max(spans,default=0),reached=len(pos),continued=same.sum(),
                                    same_polarity=steady.sum(),p_continue=ratio(same.sum(),len(pos)),
                                    p_same_side=ratio(steady.sum(),len(pos))))
                for i in pos:
                    if era!="all" and name!="pooled" and length>1:
                        triggers.append(dict(period=era, date=p.days[i], name=name, day=length,
                                             next_name=l.name[i+1], next_polarity=l.side[i+1],
                                             reason=break_reason(l,i+1), continued=int(l.name[i]==l.name[i+1])))
    save(pd.DataFrame(summary),"run_lengths.csv")
    save(pd.DataFrame(triggers),"run_dates.csv")


def splits(p,l):
    rows = []
    for rate, other, rel in (("US10Y", "SPX", 1), ("REAL10", "GOLD", -1)):
        a, b = COL[rate], COL[other]
        x,y = p.z[:,a],p.z[:,b]
        ids = np.flatnonzero(l.active & (x*y*rel<0) & (np.abs(x)>=.75) & (np.abs(y)>=.75))
        for i in ids:
            side = np.sign(x[i])
            u, v = side*rel*p.y[5][i,b], -side*p.y[5][i,a]
            winner = ("missing" if not np.isfinite(u+v) else "both" if u>0 and v>0
                      else rate if u>0 else other if v>0 else "neither")
            rows.append(dict(date=p.days[i], rate=rate, other=other, rate_z=x[i], other_z=y[i],
                             winner=winner, rate_story_gross=u, rate_story_cost=p.cost[i,b],
                             rate_story_net=u-p.cost[i,b], other_story_gross=v, other_story_cost=p.cost[i,a],
                             other_story_net=v-p.cost[i,a]))
    save(pd.DataFrame(rows),"splits.csv")


def run(p, l, targets):
    agreement(p,l,targets)
    runs(p,l,targets)
    splits(p,l)
