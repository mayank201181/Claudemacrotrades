"""C22 frozen rule order, data requirements and joint inference."""
from collections import OrderedDict
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd

import lean_engine as eng

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tables"
CUTOFF = "2026-12-26T15:52:51Z"
NY = "America/New_York"
N = 10_000
SEED = 20261226
CORE = ("ism_m", "ism_s", "ny_paid", "ny_received", "phl_paid", "phl_received",
        "import_l1", "air_l1", "wholesale_l1", "nfib_plans", "rent_l12")
# A revised history is a second vintage of the pressure rule, never a new candidate.
REVISED = {"ny_paid":"ny_paid_rev", "ny_received":"ny_received_rev",
           "phl_paid":"phl_paid_rev", "phl_received":"phl_received_rev",
           "air_l1":"air_l1_rev", "rent_l12":"rent_l12_rev",
           "wholesale_l1":"wholesale_l1_rev", "nfib_plans":"nfib_plans_rev"}
R = eng.Rule
RULES = OrderedDict()
for freq in ("m", "y"):
    for stem in ("headline", "core", "pce"):
        k = stem + "_" + freq
        top = R("cleveland", "direct", ("cle_" + k,))
        if stem == "core":
            rest = [R("pressure", "value", CORE, 2), R("carry", "surprise", ("unrounded_l1",))]
        elif stem == "headline":
            rest = [R("gas", "value", ("gas_sa",)), R("food", "value", ("food_l1",))]
        else:
            rest = [R("joint", "surprise", ("cpi_news","ppi_news"), 2),
                    R("cpi", "surprise", ("cpi_news",))]
        RULES[k] = [top] + rest
RULES["gdp"] = [R("atlanta", "direct", ("atlanta",)), R("new_york", "direct", ("new_york",))]
NAMES = {"headline_m":"Headline CPI m/m", "headline_y":"Headline CPI y/y",
         "core_m":"Core CPI m/m", "core_y":"Core CPI y/y", "pce_m":"Core PCE m/m",
         "pce_y":"Core PCE y/y", "gdp":"Advance real GDP q/q SAAR"}


def audit(rule):
    alt = {"pressure": REVISED, "food":{"food_l1":"food_l1_rev"},
           "gas":{"gas_sa":"gas_raw"}, "carry":{"unrounded_l1":"unrounded_rev_l1"}}
    if rule.name in alt:
        m = alt[rule.name]
        name = rule.name + ("_unadjusted" if rule.name == "gas" else "_revised")
        return R(name,rule.kind,tuple(m.get(k,k) for k in rule.inputs),rule.minimum)


def run(events, features, *, cutoff=CUTOFF, full=True):
    panels, ledgers = [], []
    for release,rules in RULES.items():
        t = events[events.release.eq(release)].copy()
        is_gdp = release == "gdp"
        for benchmark in (["consensus","seasonal"] if full else ["consensus"]):
            for label, exclude in ([("all",()),("ex2020_21",(2020,2021))] if full else [("all",())]):
                args = dict(as_of=cutoff,zone=NY,exclude=exclude,quarterly=is_gdp,benchmark=benchmark)
                p,l = eng.walk(t,features,rules,**args)
                panels.append(p.assign(run=label))
                if not exclude and benchmark=="consensus":
                    ledgers.append(l)
                if not full or benchmark!="consensus":
                    continue
                # Evaluate the same model with its dated day-26 inputs. The final
                # historical forecast is a proxy for an unavailable early survey.
                a = rules[0]
                early = R(a.name+"_day26","direct",(a.inputs[0]+"_day26",))
                for r in [early]+[audit(x) for x in rules if audit(x)]:
                    v,log = eng.walk(t,features,[r],add_repeat=False,**args)
                    panels.append(v[v.model.eq(r.name)].assign(run=label))
                    if not exclude:
                        ledgers.append(log)
    result = pd.concat(panels,ignore_index=True)
    return result, pd.concat(ledgers,ignore_index=True)


def salt(release,benchmark):
    return SEED + int(hashlib.sha256(f"{release}|{benchmark}".encode()).hexdigest()[:8],16)


def supplementary(panel, features):
    """Calendar, unthresholded disagreement, CPI transfer, and unanimity diagnostics.

    A selection labels a descriptive subset, never an additional forecast.
    """
    rows, dates = [], []
    full = panel[(panel.run=="all") & (panel.benchmark=="consensus") &
                 (panel.year>=2010) & panel.surprise.notna()]
    for release,rules in RULES.items():
        x = full[full.release.eq(release)]
        pool = x[x.model.eq("unbiased")].sort_values("time_utc").set_index("period",drop=False)
        if pool.empty:
            continue
        choices = {}
        if release.startswith("core_"):
            for m in range(1,13):
                for side in [-1,1]:
                    choices[f"month{m:02d}_{side}"] = pool.season.eq(m).astype(int)*side
            for side in [-1,1]:
                choices[f"Q1_{side}"] = pool.season.le(3).astype(int)*side
        if release!="gdp":
            diff = x[x.model.eq("cleveland")].set_index("period").raw.reindex(pool.index)*4
            choices["gap_005"] = np.sign(diff).where(diff.abs() >= .05-1e-10,0)
            for side in [-1,1]:
                choices[f"gap_005_{side}"] = choices["gap_005"].where(choices["gap_005"]==side,0)
        if release.startswith("pce_"):
            news = features[features.series.eq("cpi_news")].set_index("period").reindex(pool.index)
            valid = pd.to_datetime(news.time_utc, utc=True) < pool.time_utc
            s = np.sign((news.actual-news.consensus).round(10)).where(valid,0).fillna(0)
            choices["cpi_transfer"] = s
            for side in [-1,1]:
                choices[f"cpi_transfer_{side}"] = s.where(s==side,0)
        leans = x[x.model.isin([a.name for a in rules])].pivot(index="period",columns="model",values="lean")
        for side in [-1,1]:
            choices[f"all_agree_{side}"] = leans.reindex(pool.index).eq(side).all(axis=1).astype(int)*side
        choices = {k:v for k,v in choices.items() if v.ne(0).sum()>=3}
        if not choices:
            continue
        pvals = eng._permutation(pool,choices,N,salt(release,"consensus"))
        for (case,v),pval in zip(choices.items(),pvals):
            label = dict(release=release,benchmark="consensus",model="diagnostic",case=case)
            h = pool[v.ne(0)]
            rows.append({**label,"n":len(h),"hits":int((pool.surprise*v>0).sum()),
                         "draws":N,"p_shuffle":pval})
            for k,r in h.iterrows():
                dates.append({**label,"time_utc":r.time_utc,"direction":int(v[k]),
                              "surprise":r.surprise,"right":int(r.surprise*v[k]>0)})
    return pd.DataFrame(rows),pd.DataFrame(dates)


def score(panel,features):
    """Replace the engine's interim q's and grades with one expanded family."""
    out = eng.evaluate(panel,draws=N,seed=SEED)
    extra,d = supplementary(panel,features)
    tests = pd.concat([out["placebo"],extra],ignore_index=True)
    tests["q"] = eng.benjamini_hochberg(tests.p_shuffle)
    tests["pass_10pct"] = tests.q.le(.10)
    out["placebo"] = tests
    key = eng.KEY+["case"]
    thin = pd.concat([out["thin_cases"][key+["time_utc","direction","surprise","right"]],d],
                     ignore_index=True)
    out["case_dates"] = thin.merge(tests,on=key,validate="many_to_one")
    out["thin_cases"] = out["case_dates"].query("3 <= n <= 10")
    grades = []
    for k,g in out["scores"].query('run == "all"').groupby(eng.KEY):
        s = g[g.part=="full"].iloc[0]
        h = g[g.part!="full"]
        t = tests[(tests[eng.KEY]==list(k)).all(axis=1) & (tests.case=="full")]
        q = t.q.iloc[0] if len(t) else np.nan
        both = bool((h.gain>0).all())
        if k[2]=="unbiased":
            grade,why = "C","zero correction"
        elif not s.n:
            grade,why = "C","no eligible calls"
        elif s.hits<s.wrong:
            grade,why = "D","more wrong signs than right"
        elif s.n<20 or h.n.min()<5:
            grade,why = "C","thin history"
        else:
            grade = ("C","B","A")[int(both)+int(q<=.10)]
            why = ", ".join([p+" MAE" for p in ("first","second")
                             if not h[h.part==p].gain.iloc[0]>0]+([] if q<=.1 else ["pooled FDR"]))
        grades.append(dict(zip(eng.KEY,k),grade=grade,why=why,q=q,both_halves=both))
    out["grades"] = pd.DataFrame(grades)
    return out
