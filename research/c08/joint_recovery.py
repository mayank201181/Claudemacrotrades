"""Joint equity-up and dollar-down terminal hits on frozen, observable stabilisations."""
from __future__ import annotations

import numpy as np
import pandas as pd

import panel
import regimes
import stabilisation as v1
from joint_market import recovery_contracts, TENORS
from joint_common import _eff, count, rates, midrank, two_sided
from joint_freeze import verify_v2, OUT
from snapshots import ROOT, STUDY, DRAWS, sha


def usd_side(pair):
    if pair=="DXY" or pair.startswith("USD"):
        return -1
    if pair.endswith("USD"):
        return 1
    raise ValueError("No direct dollar leg")


def matched(q, phase, eligible, events, controls, tenor, generator):
    """Preserve trading session distance across holes in terminal eligibility."""
    pos = q.obs_ix.to_numpy(int)
    raw = np.flatnonzero(eligible & q.index.isin(events))
    phased = raw[phase[raw]!=""]
    kept = v1.disjoint(pos[phased],tenor)
    cases = np.searchsorted(pos,kept)
    out = dict(n_calendar=len(events), n_raw=len(raw), n_no_phase=len(raw)-len(phased),
               n_overlap=len(phased)-len(cases), n_unmatched=len(cases), controls=0, min_controls=0,
               exact_sets=np.nan, unique_draws=0, draws=0, matched_dates="", reason="")
    if not len(cases):
        out["reason"] = "no_event" if not len(events) else "no_forward" if not len(raw) else "no_phase"
        return out,None
    use = eligible & controls & (phase!="")
    for i in raw:
        use &= np.abs(pos-pos[i])>=tenor
    month = q.index.month.to_numpy()
    strata = {}
    for i in cases:
        strata.setdefault((month[i],phase[i]),[]).append(i)
    selected, pools = [],[]
    for (m,p),ids in sorted(strata.items()):
        pool = pos[use & (month==m) & (phase==p)]
        if len(pool)>=len(ids):
            selected.extend(ids)
            pools.append((pool,len(ids)))
    if not selected:
        return dict(out,reason="no_match"),None
    out.update(controls=sum(len(ids) for ids,k in pools),min_controls=min(len(ids) for ids,k in pools))
    draws, exact, error = v1.assignments(pools,tenor,generator)
    if error:
        return dict(out,reason=error),None
    selected=np.array(sorted(selected),int)
    if len(draws)!=DRAWS or not (np.diff(draws,axis=1)>=tenor).all():
        raise AssertionError("Overlapping placebo intervals")
    for i in raw:
        assert (np.abs(draws-pos[i])>=tenor).all()
    out.update(n_unmatched=len(cases)-len(selected),draws=len(draws),
               unique_draws=len(np.unique(draws,axis=0)),exact_sets=np.nan if exact is None else len(exact),
               matched_dates="|".join(q.index[selected].strftime("%Y-%m-%d")),
               reason="singleton" if len(selected)==1 else "under_five" if len(selected)<5 else "ok")
    return out,(selected,np.searchsorted(pos,draws),None if exact is None else np.searchsorted(pos,exact))


def score(q, phase, usd, dates, other, tenor, generator):
    a,b = q.a.to_numpy(bool),q.b.to_numpy(bool)
    live = np.isfinite(usd)
    full = live & (phase!="")
    pop = count(a[full],b[full])
    row,pairing=matched(q,phase,live,dates,other,tenor,generator)
    stats = dict.fromkeys(("J_ref","I_ref","X_ref","J_cond","I_cond","X_cond","dJ","legs_pp","correl_pp",
                           "placebo_pctl","placebo_x_pctl","p","neff","joint_lo","joint_hi","correl_lo","correl_hi"),np.nan)
    stats.update(n_windows=0,n_full=pop[0],a_full=pop[1],b_full=pop[2],j_full=pop[3],
                 a_cond=0,b_cond=0,j_cond=0,neff_full=_eff(a[full],b[full],pop,tenor))
    stats["J_full"],stats["I_full"],stats["X_full"]=rates(pop)
    if pairing is None:
        return dict(**row,**stats)
    selected,draws,exact=pairing
    ca,cb=a[selected],b[selected]
    obs=count(ca,cb)
    joint,ind,x=rates(obs)
    ja=(a[draws] & b[draws]).mean(axis=1)
    ia=a[draws].mean(axis=1)*b[draws].mean(axis=1)
    xa=ja-ia
    stats.update(n_windows=obs[0],a_cond=obs[1],b_cond=obs[2],j_cond=obs[3],
                 J_cond=joint,I_cond=ind,X_cond=x,J_ref=ja.mean(),I_ref=ia.mean(),X_ref=xa.mean(),
                 dJ=joint-ja.mean(),legs_pp=100*(ind-ia.mean()),correl_pp=100*(x-xa.mean()),
                 neff=_eff(ca,cb,obs,tenor),placebo_pctl=midrank(ja,joint),placebo_x_pctl=midrank(xa,x))
    # No eligible index/quote group at this fixed cut has two blocks of cases.
    # Stop before exporting unsupported intervals if ever applied to a longer archive.
    if len(selected)>=2*tenor:
        raise ValueError("Revisit block support for a later cut")
    if len(selected)>=5:
        stats["p"] = two_sided((a[exact]&b[exact]).mean(axis=1) if exact is not None else ja,joint)
    assert abs(stats["dJ"]*100-stats["legs_pp"]-stats["correl_pp"])<1e-11
    return dict(**row,**stats)


def records():
    tape=regimes.stabs()
    cases=v1.frozen_joint(tape,pd.read_csv(ROOT/"events/crowded.csv",parse_dates=["date","known"]))
    rank=regimes.crowded("USD7","lev")["rank"]
    cov=pd.read_csv(ROOT/"markets_coverage.csv")
    equity=cov[cov.kind.eq("equity")].set_index("instrument").economy.to_dict()
    for pair,index,scope,comparisons in v1.grid(equity,set(cases.instrument)):
        if "USD" not in pair and pair!="DXY":
            continue
        side=usd_side(pair)
        eco=equity[index]
        broad=pd.DatetimeIndex(tape.loc[tape.instrument.eq(index)&tape.decline&tape["rank"].notna(),"date"])
        joint=pd.DatetimeIndex(cases.loc[cases.instrument.eq(index),"date"])
        for t in TENORS:
            q=recovery_contracts(index,pair,t)[1,side]
            phase=panel.phase(eco,q.index) if len(q) else np.array([],dtype=str)
            usd=regimes.asof(rank,q.index,3).to_numpy(float) if len(q) else np.array([])
            assert np.array_equal(q.index.isin(joint),q.index.isin(broad)&(usd>.80))
            for comparison in comparisons:
                dates=broad if comparison==v1.ALL else joint
                alt=(q.index.isin(broad)&(usd<=.8)) if comparison==v1.INCREMENT else np.ones(len(q),bool)
                generator=panel.rng("joint_recovery",pair,index,comparison,t)
                yield dict(status=STUDY,pair=pair,equity=index,comparison=comparison,economy=eco,
                           scope=scope,tenor=t,dir_a=1,dir_b=side,**q.attrs,
                           **score(q,phase,usd,dates,alt,t,generator))


def run():
    verify_v2()
    target=OUT/"recovery.csv"
    stage=OUT/"recovery_repeat.csv" if target.exists() else target
    data=pd.DataFrame(records()).sort_values(["pair","equity","comparison","tenor"])
    assert not data.duplicated(["pair","equity","comparison","tenor"]).any()
    assert (data.n_windows==data.n_raw-data.n_no_phase-data.n_overlap-data.n_unmatched).all()
    data.to_csv(stage,index=False)
    print(data.groupby("comparison").n_windows.agg(["size","max","sum"]))
    assert sha(stage)==sha(target)
    print(stage.name,sha(stage))


if __name__=="__main__":
    run()
