"""Coverage behind each rung and attribution on the already defined independent episodes."""
import pandas as pd

from acquire import TABLES, NY_FX
from analysis import attach, gap_stats
from design import RULES, FLAGS, LINKS
from feeds import table
from panel import drivers


def counts():
    rows = []
    d = drivers()
    for w in RULES:
        g = attach(w)
        g = g[(g.entry.dt.year>=2005)&g.em.notna()]
        for p,z in g.groupby("asset"):
            # The full model keeps these dates even where a change or a flag is neutral.
            gap = d.gap_D
            if p not in ["D"]+NY_FX:
                gap = gap.shift()
            linked = z[LINKS].notna().all(axis=1)&z.gap.notna()&z.entry.map(gap).notna()
            regime = z[FLAGS].notna().all(axis=1)
            for label in ["all","M","Q","Y"]:
                use = z if label=="all" else z[z[label]==1]
                ix = use.index
                rows.append(dict(window=w,asset=p,family=label,returns=len(use),
                                 years=use.entry.dt.year.nunique(),range_paths=int(use["range"].sum()),
                                 complete_paths=int((use.h==use.observed).sum()),
                                 with_links=int(linked.loc[ix].sum()),with_flags=int(regime.loc[ix].sum()),
                                 with_both=int((linked.loc[ix]&regime.loc[ix]).sum()),
                                 with_own_z=int(use.gap.notna().sum()),
                                 own_gaps=int((use.gap.abs()>=1.5).sum())))
    table("support",rows)


def episodes():
    # Preserve spacing from the full series, then split. A switch of flag cannot start a new episode.
    a = pd.read_csv(TABLES/"gap_events.csv.gz",parse_dates=["entry","end21"])
    original = pd.read_csv(TABLES/"gap_closure.csv")
    ref = original[original.family=="episodes"].set_index(["asset","sign"])
    entries = a[a.entry.dt.year.between(2005,2025)&a.end21.notna()].sort_values("entry")
    views = []
    for p,cases in entries.groupby("asset"):
        select = []
        end = pd.Timestamp.min
        for i,r in cases.iterrows():
            if r.entry>=end:
                select.append(i)
                end = r.end21
        selected = cases.loc[select]
        for sign in ["all","rich","cheap"]:
            s = selected if sign=="all" else selected[selected.sign==sign]
            assert len(s)==ref.at[(p,sign),"n"]
            for flag in FLAGS:
                for on in [0,1]:
                    v = s[s[flag].notna()&((s[flag]>0)==on)]
                    views.append(dict(asset=p,sign=sign,flag=flag,positive=on,
                                      first_entry=v.entry.min(),last_entry=v.entry.max())|gap_stats(v))
    table("gap_regime",views)


if __name__=="__main__":
    counts()
    episodes()
