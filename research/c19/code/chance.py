"""Conditional randomisation of OOS errors, common draws across all rules."""
import numpy as np
import pandas as pd
from engine import BASELINES, slices
from inputs import NOW, write

SEED = 20261226
N = 10_000
ID = ["target","vintage","stage","model"]


def shuffle(year, y):
    # Same calendar permutation for both panels preserves co-month dependence.
    rng = np.random.default_rng(SEED)
    yy = np.empty((N,len(y)))
    for yr in sorted(set(year)):
        ii = np.flatnonzero(year == yr)
        yy[:,ii] = rng.permuted(np.broadcast_to(y[ii],(N,len(ii))),axis=1)
    return yy


def bh(p):
    p = np.asarray(p,dtype=float)
    order = np.argsort(p)
    ranked = p[order] * len(p)/np.arange(1,len(p)+1)
    result = np.empty(len(p))
    result[order] = np.minimum(1,np.minimum.accumulate(ranked[::-1])[::-1])
    return result


def tail(draws, observed):
    return (1+np.count_nonzero(draws >= observed - 1e-9))/(N+1)


def placebo(p, tapes):
    rows = []
    for keys,g in p.groupby(ID):
        g = g.sort_values("month")
        yy = tapes[keys[0]]
        y = g.surprise.to_numpy()
        np.testing.assert_array_equal(y, tapes[keys[0]+"_actual"])
        for prefix in ([""] if keys[-1] in BASELINES else ["","own_"]):
            s, a = (g[prefix+k].to_numpy() for k in ("side","adjustment"))
            hit = (yy*s>0).astype(np.int8)
            gain = np.abs(yy) - np.abs(yy-a)
            for period,mask in slices(g.year).items():
                ii = mask.to_numpy()
                n = int(np.count_nonzero(s[ii]))
                for test in ("hit","gain"):
                    if test == "hit":
                        obs = (y[ii]*s[ii]>0).sum()
                        draws = hit[:,ii].sum(axis=1)
                        denom = n
                    else:
                        obs = (np.abs(y[ii])-np.abs(y[ii]-a[ii])).sum()
                        draws = gain[:,ii].sum(axis=1)
                        denom = ii.sum()
                    rows.append(dict(**dict(zip(ID,keys)), gate="forecast" if prefix else "surprise",
                                test=test,period=period,calls=n,draws=N,
                                observed=obs/denom if denom else np.nan,
                                null_mean=draws.mean()/denom if denom else np.nan,
                                p=tail(draws,obs) if n else 1.))
    tab = pd.DataFrame(rows)
    tab["q_all"] = bh(tab.p)
    tab["q_period"] = tab.groupby("period").p.transform(bh)
    primary = (tab.period=="all") & (tab.stage=="final") & (tab.gate=="surprise")
    tab.loc[primary,"q_primary"] = bh(tab.loc[primary,"p"])
    tab["pass_primary"] = tab.q_primary <= .10
    return tab


def combinations(p, states, tapes, stage="final"):
    """Complete list for both signs, including the empty cells."""
    counts, dates = [], []
    for t in ("M","S"):
        h = p[(p.target==t)&(p.vintage=="first")&(p.stage==stage)&(p.model=="ridge")]
        h = h.sort_values("month").set_index("month")
        x = states[(states.target==t)&(states.stage==stage)&(states.vintage=="first")]
        labels = list(h.index)+([NOW] if stage=="snapshot" else [])
        x = x.set_index("month").reindex(labels)
        yy = tapes[t]
        for side in (-1,1):
            c = "up" if side==1 else "down"
            all_polled = (x.poll_n>=2) & (x["poll_"+c]==x.poll_n)
            moves = (x.move_n>=2) & (x["move_"+c]==x.move_n)
            pos = (x.chicago*side>0)
            flash = x.flash*side>0
            rules = {"all_polled_min2":all_polled, "all_polled_min3":all_polled&(x.poll_n>=3),
                     "all_changes_min2":moves, "changes_and_flash":moves&flash,
                     "all_equiv_min2":(x.equiv_n>=2)&(x["equiv_"+c]==x.equiv_n),
                     "flash_chicago":pos&flash}
            if t=="M":
                core = (x[["NY_news","PHL_news","RIC_news"]]*side>0).all(axis=1)
                rules.update(three_core=core, core_and_flash=core&flash, core_and_chicago=core&pos,
                             core_flash_chicago=core&flash&pos,
                             all_five=(x.poll_n==5)&all_polled)
            else:
                mf = x.mfg_now*side>0
                rules.update(flash_and_mfg=flash&mf,flash_chicago_mfg=flash&pos&mf,
                             all_changes_mfg=moves&mf,changes_flash_mfg=moves&flash&mf)
            for rule, mask in rules.items():
                live = bool(mask.at[NOW]) if stage=="snapshot" else None
                mask = mask.reindex(h.index)
                g = h[mask]
                n = len(g)
                hits = int((g.surprise*side>0).sum())
                draws = (yy[:,mask.to_numpy()]*side>0).sum(axis=1)
                spec = dict(target=t,rule=rule,side=side,vintage="first")
                if stage=="snapshot":
                    spec["current"] = live
                counts.append(dict(**spec,n=n,hits=hits,draws=N,
                                   ties=int((g.surprise==0).sum()),rate=hits/n if n else np.nan,
                                   null_rate=draws.mean()/n if n else np.nan,
                                   p=tail(draws,hits) if n else 1.))
                for month,z in g.iterrows():
                    dates.append(dict(**spec,month=month,release_utc=z.release_utc,actual=z.actual,
                                      consensus=z.consensus,surprise=z.surprise,hit=z.surprise*side>0,
                                      n_polled=int(z.poll_n),n_out=int(z.n_out)))
    summ = pd.DataFrame(counts)
    summ["q_exploratory"] = bh(summ.p)
    prefix = "snapshot_" if stage=="snapshot" else ""
    write(summ,prefix+"combinations")
    write(pd.DataFrame(dates).merge(summ,on=list(spec),validate="m:1"),prefix+"combination_dates")


def inference(p, states):
    tapes = {}
    for t in ("M","S"):
        g = p[(p.target==t)&(p.model=="consensus")].sort_values("month")
        tapes[t+"_actual"] = g.surprise.to_numpy()
        tapes[t] = shuffle(g.year.to_numpy(), tapes[t+"_actual"])
    tab = placebo(p,tapes)
    write(tab,"placebo")
    combinations(p,states,tapes)
    # A reporting extension using the same frozen definitions and draws.
    # Never count an as-yet unobserved December outcome.
    combinations(p,states,tapes,stage="snapshot")
    # The test of an improvement over consensus is the MAE-gain statistic.
    q = tab[tab.q_primary.notna() & (tab.test=="gain")].set_index(ID)
    gain = tab[(tab.gate=="surprise") & (tab.test=="gain") & (tab.stage=="final")]
    wide = gain.pivot(index=ID,columns="period",values="observed").join(q[["q_primary","calls"]])
    wide["both_halves"] = (wide.early>0) & (wide.late>0)
    wide["placebo_pass"] = wide.q_primary <= .1
    wide["grade"] = np.select([wide.calls==0, wide["all"]<0, wide.both_halves & wide.placebo_pass,
                               wide.both_halves | wide.placebo_pass],
                              ["C","D","A","B"],default="C")
    write(wide.reset_index(),"grades")
