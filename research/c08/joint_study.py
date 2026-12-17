"""Generate the DESCRIPTIVE joint section and its small drill-down tables."""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from joint_examples import linked, disagreement
from joint_freeze import OUT, V2, OPEN, ORIGINAL, verify_v2
from joint_screen import scored
import joint_paths
from snapshots import ROOT, STUDY, DRAWS

TITLE = "Joint hit rate vs rho: where they disagree"
OLD = "https://github.com/mayank201181/Claudemacrotrades/blob/"+ORIGINAL+"/research/c08/"
EPS=1e-12


def one(df, **keys):
    for k,v in keys.items():
        df=df[df[k]==v]
    if len(df)!=1:
        raise ValueError((keys,len(df)))
    return df.iloc[0]


def fmt(v, digits=2, sign=True):
    if pd.isna(v):
        return "—"
    if abs(v)<.5*10**(-digits):
        v=0.
    return (f"{v:+.{digits}f}" if sign and v else f"{v:.{digits}f}").replace("-","−")


def pct(v, digits=2):
    return fmt(v*100,digits,False)+"%"


def interval(row):
    return f"[{fmt(row.correl_lo*100)}, {fmt(row.correl_hi*100)}]"


def table(keys, rows):
    return "\n".join(["| "+" | ".join(keys)+" |",
                      "|---|"+"---:|"*(len(keys)-1),
                      *["| "+" | ".join(map(str,r))+" |" for r in rows]])


def export(name, z):
    z.to_csv(ROOT/(name+".csv"),index=False,float_format="%.8g")
    return z


def overview(f, counts):
    original=counts.statistic=="v1"
    n=int(counts.cells.sum())
    new=int(counts.loc[~original,"bh10"].sum())
    old=int(counts.loc[original,"bh10"].sum())
    test=int(counts.tested.sum())
    obs=f[f.bh10==1]
    zero=obs.j_cond.eq(0).sum()
    depth=obs[obs.usable]
    outside=(depth.correl_lo*depth.correl_hi>0).sum()
    fixed=f.n_windows.eq(f.n_full)&f.n_full.gt(0)
    conflict=f[f.usable&f.fr_diff.notna()&f.oriented_fr_diff.abs().gt(EPS)&f.correl_pp.abs().gt(EPS)]
    opp=conflict.opposite.sum()
    return f"""## {TITLE}

**DESCRIPTIVE · same observation cut, events, quotes and seed.** The Fed split survives for AUDUSD up with USDJPY down, but the actual payout frequency and the excess over independence tell different stories after cuts. A large currency move gives little broad evidence of stronger subsequent dependence after matching volatility. There is still no general case for requiring more confirmation before a desk turn.

[All eight tables](C08_tables.zip) · [Field guide and export](README.md#joint-tables) · [Methods fixed before measurement](definitions_v2.md) · [Screen counts](joint_screen.csv) · [Event paths](charts/joint/paths.html)

**Start with joint incidence.** J is the proportion hitting both signed strikes at expiry. I multiplies the two separate hit rates on those very same windows. X = J − I. Every change in J is the sum of a change in I (legs) and a change in X (correl). Tables here show changes in percentage points. X can rise because an initially negative association disappears. Neither a higher X nor a higher correlation guarantees more joint hits.

The rho columns concern contemporaneous returns or reference months. The FX contracts start on an observable state date and expire after {min(joint_paths.TENORS)} or {max(joint_paths.TENORS)} shared sessions. Weekly means Friday entry, with the same daily expiry clock. The state can end before expiry. A is the quoted FX rate with a 5% move. Hybrid fits B to A's native hit frequency, with one magnitude for both B signs at a given A direction. The strike can change when A changes direction. Market contracts are fitted once using history through the cut. The walk-forward desk comparison instead uses fixed market thresholds.

**How often do the signs conflict?** Of {len(conflict):,} FX cells with nonzero changes, both effective counts at least eight, estimable block intervals and a defined comparison, {opp:,} ({pct(opp/len(conflict),1)}) have opposing signs for ΔX and the corrected rho change after orienting by both contract directions. These are dependent cells. This subset selects for nonconstant joint hits. The broader stress comparison below includes zero-hit cells. Changes in horizon, selection, variance and the marginal distributions all matter.

**Read the screen cautiously.** The [larger BH family](joint_screen.csv) has {n:,} slots, including {test:,} numeric p values and {n-test:,} missing values entered at one. It gives {new+old:,} flags at 10%, comprising {new:,} new results and {old:,} [old comparisons reranked](joint_v1_screen.csv.xz). The original screen stays at zero. The cluster of new small p values moves the BH cutoff for the entire family. It adds no observations to the old estimates. Both J and X count for FX and activity. Each path, recovery and desk arm contributes one slot. The {fixed.sum():,} all-selected FX rows have both p values set to one.

Of {len(obs):,} FX flags on excess dependence, **{zero:,} have zero selected hits**. Then X is just minus the product of the individual hit rates and the joint effective count is undefined. Among the {len(depth):,} X flags with both effective counts at least eight and both intervals, {outside:,} have a 95% ΔX interval excluding zero. The {DRAWS:,} controls match the cross of both realised-volatility quintiles, using future path volatility solely to construct the reference. They do not keep runs of adjacent starts together. The separate Hybrid block intervals address that overlap approximately. Neither procedure creates more independent episodes. No lockbox or confirmatory test was run."""


def fx_story(f):
    s=pd.read_csv(ROOT/"joint_fx_summary.csv")
    ex=pd.read_csv(ROOT/"joint_fx_examples.csv")
    labels={"big_move":"Focal move >2σ","vix_hi":"High VIX","rv_hi":"High realised vol",
            "sp_dd":"SPX drawdown","month_last3":"Month-end","lev_long_exit":"Leveraged long unwind"}
    rows=[]
    for regime,label in labels.items():
        for t in joint_paths.TENORS:
            r=one(s,regime=regime,freq="D",tenor=t)
            rows.append([f"{label} · {t}",f"{r.pairs:,}",f"{r.no_joint:,}/{r.rows:,}",
                         fmt(r.mean_dJ_pp),fmt(r.mean_legs_pp),fmt(r.mean_correl_pp),
                         fmt(r.mean_matched_J_gap_pp),fmt(r.mean_matched_X_gap_pp)])
    broad=table(["Daily entries · T","Pairs","Zero hits","ΔJ","Legs","Correl","J vs matched","X vs matched"],rows)
    shock=one(s,regime="big_move",freq="D",tenor=63)
    sub=disagreement(f)
    out=sub.nlargest(1,"correl_pp").iloc[0]
    def get(pair,driver,regime,da,db,freq="D"):
        return one(ex,pair=pair,driver=driver,regime=regime,dir_a=da,dir_b=db,freq=freq,tenor=63)
    hike,cut=[get("AUDUSD","USDJPY",reg,1,-1) for reg in ("fed_hiking","fed_cutting")]
    wh,wc=[get("AUDUSD","USDJPY",reg,1,-1,"W") for reg in ("fed_hiking","fed_cutting")]
    both=get("AUDUSD","USDJPY","fed_cutting",1,1)
    ch=get(out.pair,out.driver,out.regime,out.dir_a,out.dir_b)
    dec=get("USDSGD","local_equity","dec_last14",1,-1)
    sp=get("USDJPY","SPX","fed_hiking",1,-1)
    rows=[]
    for name,r in [
        ("AUDUSD ↑ / USDJPY ↓ · hike",hike),("AUDUSD ↑ / USDJPY ↓ · cut",cut),
        ("AUDUSD ↑ / USDJPY ↑ · cut",both),("USDJPY ↑ / SPX ↓ · hike",sp),
        ("USDSGD ↑ / STI ↓ · late Dec",dec),("USDCHF ↑ / USDCAD ↑ · short unwind",ch)]:
        rows.append([f"{name} · {r.strike_b:g}%",f"{fmt(r.r_full)} → {fmt(r.fr)}",
                     f"{r.j_cond:,}/{r.n_windows:,} · {r.neff:.1f}",
                     f"{pct(r.J_full)} → {pct(r.J_cond)}",
                     fmt(100*r.dJ),fmt(r.legs_pp),fmt(r.correl_pp),interval(r),
                     f"{r.placebo_pctl:.1f} / {r.placebo_x_pctl:.1f}",r.nonoverlap_hits])
    pairs=table(["63 sessions · B strike","ρ full → FR","Hits / n · effective","J full → state","ΔJ","Legs",
                 "Correl","95% ΔX","J / X rank","Disjoint hits"],rows)
    assert ch.pair=="USDCHF" and ch.driver=="USDCAD" and ch.regime=="nc_short_exit"
    return f"""### A shock in the return series need not persist to expiry

The [FX-only comparison](joint_fx_summary.csv) takes the same minimum v1 return counts and uses every ordered pair with a nonempty selected and unselected cohort. Each pair contributes four direction combinations with equal weight. These are means of cell differences, with no pooling of observations. The last two columns subtract the average of the volatility-matched draws from the selected level. The summary also gives medians, Friday starts and every supported regime.

{broad}

After a large move, the mean {shock.tenor}-session gain is {fmt(shock.mean_dJ_pp,3)} points. The legs account for {fmt(shock.mean_legs_pp,3)}, leaving {fmt(shock.mean_correl_pp,3)} from X. Relative to volatility-matched controls, the average J gap is {fmt(shock.mean_matched_J_gap_pp)} and X is {fmt(shock.mean_matched_X_gap_pp)}. The median raw ΔJ is only {fmt(shock.median_dJ_pp)}. This supports the earlier caution about extrapolating a same-day correlation spike.

### The direction and strike matter

Each row below is for daily starts, A at 5% and the displayed absolute B strike. The rho column preserves market quote signs. Ranks are percentiles against the matched samples. Disjoint hits count the largest set of successful windows with no shared return interval. Effective n measures variation in the entire binary series. The two counts answer different questions. [Both frequencies and all directions](joint_fx_examples.csv) include hit vintages by entry year.

{pairs}

- **Latest Fed move.** For AUDUSD up and USDJPY down, ΔX is {fmt(hike.correl_pp)} after a hike versus {fmt(cut.correl_pp)} after a cut. Friday starts give {fmt(wh.correl_pp)} and {fmt(wc.correl_pp)}. The hike and cut conditional J rates both exceed their daily baseline. Under cuts, higher individual hit rates more than offset weaker excess dependence. The two daily block intervals include zero. Only {hike.nonoverlap_hits} and {cut.nonoverlap_hits} disjoint successful windows underpin the apparent separation. For both quotes up after cuts, the J increase also comes entirely from the legs.
- **Selection can dominate the largest disagreement.** Among {len(sub):,} daily conflicts with at least 100 selected starts, both effective counts ≥8 and both FR-change and ΔX intervals excluding zero, the largest positive ΔX occurs in the USDCHF short unwind. This was chosen after inspection. Direct non-commercial positioning is oriented to USDCHF. In the first six weeks after retreat from a short extreme, adjusted daily rho with USDCAD weakens, yet the two upside strikes hit much more often. Of {ch.j_cond} successes, {ch.max_year_hits} began in {int(ch.max_year)}. Both quotes contain USD. A small number of dollar shocks can explain the discrepancy.
- **Calendar risk.** All {dec.j_cond} late-December USDSGD up and STI down successes started in {int(dec.max_year)}. The expiry window extends into the following year. Likewise, {sp.max_year_hits} of {sp.j_cond} USDJPY up and SPX down hits in the hike state started in {int(sp.max_year)}. Do not read adjacent starts as repeated confirmation."""

def tails():
    d=linked("tail")
    market=d[(d.kind!="official")&d.p.notna()&d.neff.ge(8)&d.neff_ref.ge(8)]
    rises=market[market.positive]
    ix=[
        ("Japan · CLI and IP both below p10 · macro",840,"macro_3",21,-1,-1),
        ("Japan · same tails · equity 15%",840,"equity15_3",21,-1,-1),
        ("US · 2s10s turns up / SPX down · equity 15%",4668,"equity15_3",63,1,-1),
        ("Korea · 20-day exports turn up / KOSPI up · equity 15%",6236,"equity15_3",63,1,1),
        ("Germany · PMI turns up / DE2Y up · FX",3048,"fx_3",63,1,1)]
    examples=[]
    rows=[]
    for label,i,band,t,da,db in ix:
        r=one(d,rho_id=i,event_window=band,tenor=t,dir_a=da,dir_b=db)
        examples.append(r)
        rows.append([f"{label} · {t}",f"{fmt(r.r_full)} → {fmt(r.fr)}",f"{r.n_windows:,} / {r.n_ref:,}",
                     f"{r.neff:.1f} / {r.neff_ref:.1f}",f"{pct(r.J_ref)} → {pct(r.J_cond)}",
                     fmt(100*r.dJ),fmt(r.legs_pp),fmt(r.correl_pp),interval(r),f"{r.p:.3f}"])
    export("joint_tail_examples",pd.DataFrame(examples))
    grid=table(["Inside ±3 months · T","ρ full → FR","Starts in / out","Effective in / out",
                "J out → in","ΔJ","Legs","Correl","95% ΔX","p on ΔX"],rows)
    a,b,c,k,g=examples
    meta=pd.read_csv(ROOT/"lead_coverage.csv")
    de=one(meta,series=g.series)
    korea=one(meta,series=k.series)
    led=(rises.legs_pp>rises.correl_pp).sum()
    return f"""### A released activity turn and a market hit

Across {len(market):,} lead–market rows with a defined shift comparison and both effective counts ≥8, J rose inside the event band in {len(rises):,}. The legs contributed more in {led:,} of those increases. In {rises.legs_only.sum():,}, the change in X was zero or negative. Both bands and many dates overlap. Counts describe rows, never independent events.

[Selected rows with both placebo ranks](joint_tail_examples.csv) use the original rho series. J measures a released turn or extreme during the contract and a terminal move of at least 5% or 25 bp. The official comparisons use released extremes instead of a market leg. The change here is inside minus **outside**. The old adjusted rho still compares with the full sample. A shifted event mask gives the two-sided p. The block interval measures a different source of uncertainty.

{grid}

- **Japan.** The striking bottom-decile rho does not imply higher joint incidence around domestic macro turns. Changing only the event band to domestic equity turns matters more. Only {a.n_eligible_cond+a.n_eligible_ref:,} of {a.n_full:,} starts have eligible clocks throughout. Revised histories remain a limitation.
- **US.** A steepening turn can coincide with equity downside despite a near-zero linear relationship. More than half of the higher J comes from the legs. The X rank is {c.placebo_x_pctl:.1f}%, yet the two-sided outside comparison gives p = {c.p:.3f}. The result does not date a recovery.
- **Korea.** The product of individual hit rates falls by more than the rise in X. The actual chance of both upside hits therefore declines. The archive underlying {k.n_full:,} rolling windows contains just {korea.n_usable} usable monthly assessments and {korea.n_turns} turns. {k.n_eligible_cond+k.n_eligible_ref:,} windows pass both recorded clock tests.
- **Germany.** Daily expiry windows amplify a short history. The PMI comparison uses {de.n_usable} monthly assessments and {de.n_turns} turns since {de.first_use}. Despite the more positive corrected rho, ΔX is strongly negative. The effective outside count is only {g.neff_ref:.1f}. This is a selected conflict, with thin support."""


def recoveries():
    data=scored("recovery")
    focus=data[data.comparison=="joint"]
    match=data[data.comparison=="joint_vs_unstretched"]
    rest=data[data.comparison=="all_stabilisations"]
    assert focus.n_windows.max()<=2 and match.n_windows.max()==0 and focus.p.isna().all()
    counts=focus.n_windows.value_counts()
    rows=[]
    for (scope,t),g in focus.groupby(["scope","tenor"]):
        rows.append([f"{scope.upper() if scope=='spx' else scope} · {t}",len(g),g.n_windows.eq(0).sum(),
                     g.n_windows.eq(1).sum(),g.n_windows.eq(2).sum(),g.n_windows.max()])
    grid=table(["Index group · T","Cells","No match or data","Single case","Two cases","Maximum n"],rows)
    export("joint_recoveries",focus.loc[focus.n_windows.ge(2),[
        "status","pair","equity","economy","scope","tenor","dir_a","dir_b","strike_a","strike_b",
        "n_calendar","n_windows","neff","matched_dates","J_full","J_cond","J_ref","dJ","legs_pp",
        "correl_pp","placebo_pctl","placebo_x_pctl","controls","unique_draws","reason","p","bh10"]])
    return f"""### Stretched USD at equity stabilisation

**The extra basis cannot resolve the sample problem.** Measure equity up 5% and USD down at the calibrated strike from the actual stabilisation close. Among {len(focus):,} direct-dollar comparisons, {counts[0]:,} have no matched start, {counts[1]:,} have one and [only {counts[2]:,} have two](joint_recoveries.csv). With one start X is identically zero. SPX has no qualifying episode. DXY covers every index. Crosses with no USD leg are excluded from this comparison.

{grid}

None of the {len(match)} comparisons against unstretched recoveries has a valid match. The {rest.p.count()} numeric p values in the recovery screen come from {len(rest)} broader comparisons covering all positioning levels. They do not answer the stretched-USD question. No country, index or tenor is combined into an estimated hit rate."""


def desk():
    data=scored("desk")
    d=data[data.p.notna() & data.n_events.gt(0) & data.n_free.gt(0)].copy()
    d["edge"]=100*(d.precision_plus-d.placebo_precision)
    d["lift"]=100*(d.precision_plus-d.precision)
    d["cost"]=100*(d.hit_rate_plus-d.hit_rate)
    d["false_delta"]=100*(d.false_alarm_plus-d.false_alarm)
    scope=["period","tenor","arm"]
    cols=["edge","lift","cost","false_delta","n","n_plus","n_events"]
    def summary(group):
        grouped=d.groupby(group)
        a=grouped[cols].median()
        return a.assign(cells=grouped.size(),flags=grouped.bh10.sum()).reset_index()
    allcells=summary(scope)
    x=allcells.assign(economy="all cells")
    export("joint_desk_summary",pd.concat([x,summary(["economy",*scope])],ignore_index=True).assign(status=STUDY))
    rows=[]
    for r in allcells.itertuples():
        rows.append([f"{r.period} · {r.tenor} · {r.arm}",f"{r.cells:,}",f"{r.n:g} → {r.n_plus:g}",
                     fmt(r.lift),fmt(r.edge),fmt(r.false_delta),fmt(r.cost,1),r.flags])
    grid=table(["Period · T · prior rise","Cells","Median fires","Precision vs desk",
                "Precision vs matched","False alarms vs desk","Coverage vs desk","BH flags"],rows)
    keys=["economy","family","instrument","event","proxy","direction","desk","series","tenor","arm"]
    same=d[d.period=="2000-17"].merge(d[d.period=="2018+"],on=keys,validate="1:1",suffixes=("0","1"))
    both=same[same.arm=="excess"]
    up=both[(both.edge0>0)&(both.edge1>0)&(both.lift0>0)&(both.lift1>0)]
    covered=up[(up.cost0==0)&(up.cost1==0)]
    matched=d[d.arm=="excess"].merge(d[d.arm=="legs"],on=["rho_id","tenor"],suffixes=("X","L"),validate="1:1")
    diff=(matched.edgeX-matched.edgeL).groupby([matched.periodX,matched.tenor]).median()
    assert diff.abs().max()<1e-10 and len(diff)==4
    example=d[(d.series=="curve2")&(d.instrument=="SPX")&(d.family=="equity10")&
              (d.event=="stabilisation")&(d.desk=="M1_HL")&(d.tenor==63)&(d.arm=="excess")]
    bits=[]
    for r in example.sort_values("period").itertuples():
        bits.append(f"{r.n_plus_hit}/{r.n_plus} ({pct(r.precision_plus,1)} versus {pct(r.placebo_precision,1)} matched) "
                    f"covering {round(r.hit_rate_plus*r.n_events)}/{r.n_events} events in {r.period}")
    return f"""### Does an earlier rise in excess dependence improve confirmation?

**No broad improvement.** A desk turn remains necessary. At each fire only already matured contracts released strictly earlier enter the trailing-year versus expanding comparison. An excess rise requires ΔX > |ΔI|. A legs rise requires ΔI > |ΔX|. The outcome is subsequent recognition from day +1 to +63. No fitted FX strike enters this test. The J and X columns here are a diagnostic at the last retained fire, or last eligible fire if none was retained.

[Median within-cell changes in percentage points](joint_desk_summary.csv) use rows with an eligible event, a numeric comparison and at least one free match. Each arm is compared with retaining the same number of actual desk fires in the same calendar months and phases. Median counts are shown separately. The two periods are a stability comparison.

{grid}

- Comparing like for like on {len(matched):,} common rows, the median difference between excess and legs gains over their respective controls rounds to zero in each tenor and period.
- Of {len(both):,} excess comparisons active in both periods, {len(up):,} improved precision versus both the desk and the matched subset twice. Only {len(covered)} did so without losing any event coverage. Multiple fires can earn credit for one recognition.
- The original US 2s10s / SPX 10% stabilisation illustration is informative. At 63 sessions the prior excess rise with M1_HL retained {" and ".join(bits)}. This is a narrow subset of the original recoveries. The short TL1 archive still has no complete scoring window."""

def paths():
    z=scored("paths")
    t,h=joint_paths.load()
    test=z[z.p.notna()].copy()
    test["up"]=test.dJ.gt(EPS)
    test["x_up"]=test.correl_pp.gt(100*EPS)
    test["excess"]=test.up & test.correl_pp.gt(test.legs_pp+100*EPS)
    test["legs_only"]=test.up & ~test.x_up
    test["legs_both"]=test.up & test.x_up & ~test.excess
    test["opposite"]=test.x_up & test.dJ.lt(-EPS)
    assert test.up.sum()==test.excess.sum()+test.legs_only.sum()+test.legs_both.sum()
    cols=["up","excess","legs_both","legs_only","x_up","opposite","bh10"]
    def agg(groups):
        g=test.groupby(groups)
        return g[cols].sum().assign(cells=g.size()).reset_index()
    sub=agg(["family","event","tenor"])
    export("joint_path_summary",sub.assign(status=STUDY))
    tab=table(["Family","Testable","J up","Correl led","Legs led, X up","Legs only","X up, J down"],
              [[r.family,r.cells,r.up,r.excess,r.legs_both,r.legs_only,r.opposite] for r in agg(["family"]).itertuples()])
    ids=[i for label,i in joint_paths.example_ids(z)]
    sample=pd.concat([joint_paths.lookup(i,t,h) for i in ids],ignore_index=True)
    export("joint_path_events",sample)
    panel=pd.read_csv(ROOT/"joint_turns.csv",usecols=["path_id","driver_instrument","strike_b","unit_b"],low_memory=False)
    items=[]
    for i in ids:
        r=one(z,path_id=i)
        meta=one(panel,path_id=i)
        name=meta.driver_instrument
        direction=lambda s:"up" if s==1 else "down"
        label=f"{r.pair} {direction(r.dir_a)} 5% and {name} {direction(r.dir_b)} {meta.strike_b:g}{meta.unit_b}"
        v=sample[sample.path_id==i].set_index(["date","offset_month"])[["J","X"]].unstack()
        change=100*(v.xs(0,level=1,axis=1)-v.xs(-6,level=1,axis=1))
        assert np.isclose(change.X.mean(),r.correl_pp) and np.isclose(change.J.mean(),100*r.dJ)
        if len(items)==0:
            assert r.pair=="USDJPY" and r.instrument=="SPX" and r.event=="stabilisation"
            early=change.loc[change.index.year<=2009]
            later=change.loc[change.index.year>2009]
            note=(f"{len(early)} of the {r.n_events} dates were in {early.index.year.min()}–{early.index.year.max()}. "
                  f"The average ΔX in the remaining {len(later)} was {fmt(later.X.mean())} points. "
                  "This clustering dominates the extreme.")
            title="Excess rose into SPX stabilisations after 15% declines"
            png="correl"
        else:
            assert r.pair=="AUDJPY" and r.instrument=="RBA" and r.event=="second_hike"
            largest=change.J.idxmax()
            note=(f"The {largest.date()} case alone had ΔJ of {fmt(change.loc[largest,'J'])} points and "
                  f"ΔX of {fmt(change.loc[largest,'X'])}. The group result hides substantial variation.")
            title="Individual hit rates explain the rise into second RBA hikes"
            png="legs"
        items.append(f"""**{title}.** {label} over {r.tenor} sessions, path {i}. J moved from {pct(r.J_full)} to {pct(r.J_cond)}. The {fmt(100*r.dJ)} point change decomposes into {fmt(r.legs_pp)} legs and {fmt(r.correl_pp)} correl. Matched ΔX was {fmt(100*r.placebo_dX)} points. The block interval for ΔX is {interval(r)}, with unadjusted rank p = {r.p:.3f}. The comparison uses {r.n_events} complete events. At the turn there are {r.n_windows:,} window appearances, {r.n_unique:,} unique and effective n of {r.neff:.1f}. {note}

![{title}](charts/joint/{png}.png)

[Individual events and median](charts/joint/events_{i}.png)""")
    desc="\n\n".join(items)
    return f"""### Joint hit paths into the dated turn

[Offline viewer](charts/joint/paths.html) · [Counts by event and tenor](joint_path_summary.csv) · [Illustrated events and recognition dates](joint_path_events.csv)

Across {len(z):,} calendar and contract combinations, {z.J_cond.count():,} have all thirteen monthly points, {len(test):,} meet the comparison minimum and {test.up.sum():,} show rising J into the event. Of these rises, {test.excess.sum():,} are led by X, {test.legs_both.sum():,} are led by the legs with a smaller positive X contribution and {test.legs_only.sum():,} have no positive X contribution. Each row is a separate quote, driver, sign, tenor and dated event group. A label, episode or window can recur.

{tab}

The offline viewer shows each individual event, its recognition date and the monthly counts used to compute J and X. It can export every dated path for the chosen contract without an input cache. The default view averages trailing-year rates across the same events. Every contributing window has expired by the plotted date. The horizontal axis runs from six months before the dated turn to six months after. Month zero can precede recognition. Matching uses calendar month and prior-day economic phase. The two examples are the extremes specified in the frozen selection method. They are especially vulnerable to selection.

{desc}"""


def audit():
    m=verify_v2()
    start=json.loads(OPEN.read_text())
    first=json.loads((ROOT/"first_run_v2.json").read_text())
    verify=pd.read_csv(ROOT/"joint_replays.csv")
    replica=pd.read_csv(ROOT/"joint_replication.csv")
    challenge=pd.read_csv(ROOT/"joint_redteam.csv")
    assert len(replica)==25 and challenge.result.eq("PASS").all()
    assert verify.check.eq("PASS").all() and (verify.original_sha256==verify.replay_sha256).all()
    assert m["sealed_utc"]<start["opened_utc"]<first["first_file_mtime_utc"]
    clocks=first["desk_release_audit"]
    return f"""### Addendum checks

- **Freeze · PASS.** [Methods sealed](manifest_v2.json) at {m['sealed_utc'][:19]} UTC. [Opened](analysis_start_v2.json) at {start['opened_utc'][11:19]} UTC against commit `{start['freeze_commit'][:12]}`. The earliest completed [joint outcome](first_run_v2.json) was written at {first['first_file_mtime_utc'][11:19]} UTC. The original input and event hashes still match.
- **Replication and clocks · PASS.** [Independent reproduction](joint_replication.md) matched {len(replica)} of {len(replica)} sampled joint rows. The [separate publication test](test_joint_confirmation.py) checked {clocks['cells']} sampled desk cells, {clocks['decisions']:,} eligible fire dates and {clocks['filtered']:,} retained dates, using strictly earlier published observations. Full recognition and timing checks are in the challenge log.
- **Controls and attribution · PASS.** [Byte comparisons](joint_replays.csv) matched all {len(verify)} raw results including the chart data. The [red team](joint_redteam.md) passed all {len(challenge)} checks, including denominators, zero hits, reused windows, hindsight, matched volatility and the full BH adjustment. [Clean-checkout checks](check_joint.py) also test every table against its [export receipt](joint_tables.json)."""


def section():
    verify_v2()
    f=linked("regime")
    count=pd.read_csv(ROOT/"joint_screen.csv")
    text=[overview(f,count),fx_story(f)]
    del f
    text.extend([tails(),recoveries(),desk(),paths(),audit()])
    return "\n\n".join(text)


def include(base):
    part=section()
    # Preserve the separately computed v1 section and direct access to its five grids.
    from export_joint import PACKED
    for name in PACKED:
        base=base.replace("]("+name+".csv)","]("+OLD+name+".csv)")
    base=base.replace("## What stands out\n\n","## What stands out\n\n"
                      "**[Joint hit rates](#joint-hit-rate-vs-rho-where-they-disagree)** · "
                      "After a large move, higher individual hit rates explain most of the three-month increase. "
                      "The Fed split in AUDUSD and USDJPY depends on direction. "
                      "The opening figures below retain the original screen. The [combined family](joint_screen.csv) includes the new tests.\n\n",1)
    assert base.count("## Scope of follow-up")==1
    return base.replace("## Scope of follow-up",part+"\n\n## Scope of follow-up")
