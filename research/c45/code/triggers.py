"""Algebra for the current gates, using the same observations as C20. No refits."""
from itertools import product
import numpy as np
import pandas as pd
from design import LABEL, MONTH, RULES, T, save


def pulses(panel, ledger):
    rows=[]
    for k in LABEL:
        p=MONTH[k]
        for r in RULES[k]:
            a=panel[(panel.release==k)&(panel.model==r.name)].sort_values("time_utc")
            current=a[a.period==p].iloc[0]
            history=a[a.period!=p]
            for s in r.inputs or ["past_December"]:
                g=ledger[(ledger.release==k)&(ledger.model==r.name)&(ledger.series==s)]
                seq=g.set_index("period").actual.reindex(history.period)
                past=seq.dropna().tail(60)
                mu=past.mean() if len(past)>=6 else np.nan
                sigma=past.std() if len(past)>=6 and past.std()>1e-10 else np.nan
                today=g[g.period==p]
                v=today.actual.iloc[0] if len(today) else np.nan
                threshold=.5*current.rule_sd
                center,width,zc,shift=np.nan,np.nan,np.nan,np.nan
                if r.kind=="value":
                    center=mu
                    width=4*threshold*sigma/current.sd
                    if pd.notna(v) and pd.notna(sigma):
                        zc=np.clip((v-mu)/sigma,-3,3)
                        assert abs(zc-today.component.iloc[0])<1e-6
                elif r.kind in ("direct","bridge"):
                    shift=0.
                    if r.kind=="bridge":
                        paired=(history.set_index("period").actual-seq).dropna().tail(60)
                        shift=paired.mean() if len(paired)>=3 else np.nan
                    center=current.consensus-shift
                    width=4*threshold
                elif r.kind=="season":
                    subset=history[history.season==current.season].surprise.dropna()
                    v=subset.mean()
                    mu=np.nan
                    center=0.
                    width=threshold
                rows.append(dict(release=k,model=r.name,reference=r==RULES[k][0],series=s,period=p,
                                 kind=r.kind,cutoff_time=current.time_utc,consensus=current.consensus,
                                 when=today.time_utc.iloc[0] if len(today) else None,
                                 source=today.source.iloc[0] if len(today) else "",
                                 available=v,history_n=len(subset) if r.kind=="season" else len(past),
                                 prior_mean=mu,prior_sd=sigma,z=zc,bridge_shift=shift,
                                 raw=current.raw,gate=threshold,correction_sd=current.rule_sd,
                                 target_sd=current.sd,required_mean_z=(4*threshold/current.sd if r.kind=="value" else None),
                                 mechanical=current.lean,necessary=r.minimum,
                                 single_input_low=center-width if len(r.inputs)<=1 else None,
                                 single_input_high=center+width if len(r.inputs)<=1 else None,
                                 poll_for_above=v+shift-width if r.kind in ("direct","bridge") else None,
                                 poll_for_below=v+shift+width if r.kind in ("direct","bridge") else None,
                                 direct_gap=width if r.kind in ("direct","bridge") else None))
    return pd.DataFrame(rows)


def grid(triggers,calendar):
    rows=[]
    for k in ("ea","ec"):
        m=triggers[(triggers.release==k)&(triggers.model=="three")].set_index("series")
        gate=m.required_mean_z.iloc[0]*3
        def z(country,miss):
            r=m.loc[country+"_news"]
            return np.clip((miss-r.prior_mean)/r.prior_sd,-3,3)
        base=calendar.at["de","consensus"]
        germany=np.arange(-40,41)/10
        z_de=z("de",germany)
        for es,fr in product(np.arange(-5,6)/10,np.arange(-5,6)/10):
            partial=z("es",es)+z("fr",fr)
            total=z_de+partial
            low=germany[total < -gate]
            high=germany[total > gate]
            rows.append(dict(release=k,es=es+calendar.at["es","consensus"],
                             fr=fr+calendar.at["fr","consensus"],es_news=es,fr_news=fr,
                             de_poll=base,partial_z=partial,gate_z=gate,
                             de_news_for_below_max=low.max() if len(low) else np.nan,
                             de_news_for_above_min=high.min() if len(high) else np.nan,
                             de_for_below_max=base+low.max() if len(low) else np.nan,
                             de_for_above_min=base+high.min() if len(high) else np.nan,
                             direction_if_de_matches=int(np.sign(total[40])*(abs(total[40])>gate))))
    return pd.DataFrame(rows)


def main():
    panel=pd.read_csv(T/"panel.csv").query("run=='all'")
    ledger=pd.read_csv(T/"clocks.csv")
    calendar=pd.read_csv(T/"calendar.csv").set_index("release")
    t=pulses(panel,ledger)
    save(t,T/"triggers.csv")
    save(grid(t,calendar),T/"euro_grid.csv")


if __name__=="__main__":
    main()
