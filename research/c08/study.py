"""Generate the narrative, screened summaries, interpretation and audit register."""
from __future__ import annotations

import json
import math
import numpy as np
import pandas as pd

from freeze import GRIDS,START,MANIFEST,verify
from panel import LOCAL,KEY
from positioning import FX
from screen import grids,ranked,best,shortlist,public_csv
from snapshots import ROOT,END,STUDY,DRAWS,sha
from pm import matched_history,pct

COLUMNS=[*KEY,"proxy","direction","desk","series"]
FAMILIES={"equity15":"Equities · 15%","equity10":"Equities · 10%","policy":"Policy","fx":"FX","macro":"Activity"}
LABELS={"turning_point_table":"Lead turns","fx_regime_corr":"FX regimes","stabilisation":"After stabilisation",
        "tail_corr":"Tails and windows","confirmation":"Desk comparisons"}


def read(name):
    return pd.read_csv(ROOT/(name+".csv"),low_memory=False)


def one(q,**fields):
    for k,v in fields.items():
        q=q[q[k]==v]
    if len(q)!=1:
        raise KeyError((fields,len(q)))
    return q.iloc[0]


def signed(v):
    if not np.isfinite(v):
        return "—"
    return ("0.00" if abs(v)<.005 else f"{v:+.2f}").replace("-","−")


def ci(a,b):
    return f"[{signed(a)}, {signed(b)}]"


def pp(v):
    return f"{v*100:+.1f}".replace("-","−") if abs(v)>=.0005 else "0.0"


def hits(r):
    return f"{r.n_hit:.0f}/{r.n_events:.0f} ({pct(r.hit_rate)})"


def controls(r):
    return f"{r.n_turns:.0f} / {pct(r.false_alarm)} / {pct(r.null_false)}"


def summarise_fx(f):
    """Unit is an ordered currency pair, including each eligible cross orientation."""
    keep=f[f.driver.isin(FX)&f.fr.notna()&f.n.ge(np.where(f.freq.eq("D"),100,20))].copy()
    rows=[]
    for (reg,freq),a in keep.groupby(["regime","freq"]):
        rows.append(dict(status=STUDY,regime=reg,freq=freq,pairs=len(a),
                         median_n=a.n.median(),base_abs=a.r_full.abs().median(),raw_abs=a.r.abs().median(),
                         adjusted_abs=a.fr.abs().median(),null_abs=a.null_fr.abs().median(),
                         raw_shift=(a.r.abs()-a.r_full.abs()).median(),
                         adjusted_shift=(a.fr.abs()-a.r_full.abs()).median(),
                         adjusted_higher=int((a.fr.abs()>a.r_full.abs()).sum()),
                         bh10=int(a.bh10.sum())))
    result=pd.DataFrame(rows)
    public_csv(result,ROOT/"fx_summary.csv",5)
    return result


def summarise_desk(g):
    valid=g[g.n_events.gt(0)&g.n_free.gt(0)&g.p.notna()].copy()
    valid["lift"]=valid.precision_plus-valid.precision
    valid["over_match"]=valid.precision_plus-valid.placebo_precision
    valid["cost"]=valid.hit_rate_plus-valid.hit_rate
    rows=[]
    for iso in ["all cells",*sorted(LOCAL)]:
        x=valid if iso=="all cells" else valid[valid.economy==iso]
        for era in ("2000-17","2018+"):
            z=x[x.period==era]
            rows.append(dict(status=STUDY,economy=iso,period=era,cells=len(z),
                             median_n=z.n.median(),median_n_plus=z.n_plus.median(),
                             median_precision=z.precision.median(),median_precision_plus=z.precision_plus.median(),
                             median_placebo_precision=z.placebo_precision.median(),median_precision_change=z.lift.median(),
                             median_change_vs_matched=z.over_match.median(),median_event_coverage_change=z.cost.median(),
                             better_than_both=int(((z.lift>0)&(z.over_match>0)).sum()),bh10=int(z.bh10.sum())))
    result=pd.DataFrame(rows)
    public_csv(result,ROOT/"confirmation_by_economy.csv",5)
    a=valid[valid.period=="2000-17"]
    b=valid[valid.period=="2018+"]
    s=a.merge(b,on=COLUMNS,validate="1:1",suffixes=("0","1"))
    up=(s.lift0>0)&(s.lift1>0)
    robust=up&(s.over_match0>0)&(s.over_match1>0)
    equal=robust&(s.cost0==0)&(s.cost1==0)
    return result,(len(s),up.sum(),robust.sum(),equal.sum())


def audit_lines():
    frozen=verify()
    run=json.loads((ROOT/"first_run.json").read_text())
    opened=json.loads(START.read_text())
    replica=read("replication")
    replay=read("replay_checks")
    red=read("redteam_checks")
    confirm=read("audit_confirmation")
    n=sum(frozen["event_counts"].values())
    before=(frozen["sealed_utc"]<opened["opened_utc"]<run["first_file_mtime_utc"]
            and run["manifest_sha256"]==opened["manifest_sha256"]==sha(MANIFEST))
    ok=red.set_index("check").result.eq("PASS")
    release=one(red,check="25 release replays")
    phases=one(red,check="timing")
    out=[
        ("a",before,f"[Seal]({ 'manifest.json' }) {frozen['sealed_utc']} in `{opened['freeze_commit'][:12]}`. "
         f"[Opening receipt](analysis_start.json) {opened['opened_utc']}. "
         f"[First output](first_run.json) {run['first_file_mtime_utc']}. All {len(frozen['event_counts'])} calendars and definitions still match."),
        ("b",len(replica)==25 and replica.status.eq("PASS").all() and replica.id.nunique()==25,
         f"[Independent replication](replication.md) matched {int(replica.status.eq('PASS').sum())}/{len(replica)} random cells "
         f"from frozen inputs, {int(replica.fields.sum()):,} field comparisons. The separate likelihood fit differed by at most "
         f"{replica.max_fit_error.max():.3g}. See the [sample ledger](replication.csv)."),
        ("c",release.n==25 and release.result=="PASS",
         f"[Release-time audit](redteam_checks.csv) · {release.evidence} "
         "This checks against the recorded publication clocks. It cannot certify an unobserved historical version."),
        ("d",phases.n==n and phases.result=="PASS" and ok['desk clocks'] and confirm.result.eq("PASS").all(),
         f"All {n:,} calendar rows have a recognition date and source. [Desk replay](audit_confirmation.csv) verifies "
         f"{int(confirm.iloc[0].n):,} timing records. Part 3 uses eligible recognition dates. Historical alignment in Part 1 uses the dated extreme."),
        ("e",len(replay[replay.comparison.isin(GRIDS)])==len(GRIDS) and replay.check.eq("PASS").all(),
         f"All {len(GRIDS)} unrounded grids, including their seeded placebos, reproduced byte for byte. [Replay hashes](replay_checks.csv)."),
        ("f",ok.all(),f"[Red-team log](redteam.md) · {int(ok.sum())}/{len(ok)} checks passed, including overlap, "
         "survivorship, seasonality, coverage gaps, release batches and mechanical truncation. Remaining limitations are documented there."),
        ("g",all(((replay.comparison==s)&(replay.check=="PASS")&(replay.original_sha256==sha(ROOT/s))).any()
                 for s in ["current_state.md","current_state.csv"]),
         "Two offline [current-state runs](run_current.py) produced identical Markdown and CSV. [Hashes](replay_checks.csv).")]
    return [f"- **{k} · {'PASS' if passed else 'FAIL'}** — {line}" for k,passed,line in out]


def summary(t,fxs,cs):
    x,f,w,c,j=[t[name] for name in ("turning_point_table","fx_regime_corr","tail_corr","confirmation","stabilisation")]
    m=sum(map(len,t.values()))
    tested=sum(z.p.count() for z in t.values())
    passed=sum(z.bh10.sum() for z in t.values())
    q=min(z.q.min() for z in t.values())
    picks=shortlist(x)
    alt=set(read("alt_map").series)
    assert not picks.series.isin(alt).any()
    early=one(cs,economy="all cells",period="2000-17")
    late=one(cs,economy="all cells",period="2018+")
    move=one(fxs,freq="D",regime="big_move")
    wk=one(fxs,freq="W",regime="big_move")
    h=one(f,pair="AUDUSD",driver="USDJPY",freq="D",regime="fed_hiking")
    l=one(f,pair="AUDUSD",driver="USDJPY",freq="D",regime="fed_cutting")
    deep=one(x,series="curve2",family="equity15",instrument="SPX",event="stabilisation",period="all")
    slope=one(picks,series="curve2")
    pmi=one(picks,series="PMI_USA")
    orders=one(picks,series="ORDERS_CHN")
    factory=one(picks,series="hours")
    currency=one(picks,series="IP_USA")
    japan=one(w,series="CLI_JPN",economy="JPN",target="IP_JPN",window="lo10")
    jt=one(x,series="CLI_JPN",family="macro",instrument="IP_JPN",event="trough",period="all")
    sp=one(j,pair="DXY",equity="SPX",comparison="joint",sessions=40)
    return f"""## What stands out

**DESCRIPTIVE · {END.date()} · {m:,} comparisons, {tested:,} testable, {passed} BH flags at 10%.** The smallest adjusted q was {q:.3f}. US 2s10s merits a closer look. The evidence for a broad lead requirement is weak. The [research list](leads_for_pm.md) contains {len(picks)} hypotheses. None of the {len(alt)} alternative series made the list. The shortlist uses both periods and has no independent validation.

- **The cleanest timing result is US 2s10s before equity recovery.** A confirmed steepening came before {hits(slope)} S&P 500 stabilisations after 10% declines, against {pct(slope.null_hit)} for matched dates. The median lead was {slope.lead_median:g} days. It also preceded {hits(deep)} after 15% declines, versus {pct(deep.null_hit)}. But {int(slope.n_false)}/{int(slope.n_turns)} mature turns were false alarms, and {int(slope.n_hit)} hits used only {matched_history(slope)} distinct latest releases.
- **Other country leaders are less convincing.** US factory hours recovered before {hits(factory)} final Fed cuts versus {pct(factory.null_hit)} matched. US output weakened before {hits(currency)} DXY peaks versus {pct(currency.null_hit)}. US manufacturing PMI led {hits(pmi)} production troughs against {pct(pmi.null_hit)}, with only {int(pmi.n_events_strict)} strict cases. Chinese orders led {hits(orders)} CSI 300 lows after 10% declines versus {pct(orders.null_hit)}, but barely beat the early benchmark. [All countries and families](#first-ranked-lead-by-economy-and-event-family).
- **Downside co-movement did not ensure advance warning.** Japan's CLI and production correlated {japan.r:.2f} in {japan.n:.0f} joint bottom-decile months, {japan.fr:.2f} after variance correction, versus {japan.r_full:.2f} overall. Yet the published CLI preceded only {hits(jt)} production troughs against {pct(jt.null_hit)} matched. The timing and exceedance questions give different answers.
- **The typical big-move jump disappeared after variance correction.** Across {int(move.pairs)} directed daily FX comparisons with ≥100 selected returns, median absolute correlation went from {move.base_abs:.2f} overall to {move.raw_abs:.2f} on big days and {move.adjusted_abs:.2f} adjusted. Weekly figures were {wk.base_abs:.2f}, {wk.raw_abs:.2f} and {wk.adjusted_abs:.2f} across {int(wk.pairs)} comparisons. The adjustment is directional and can overcorrect when selection is on X itself.
- **Policy and stress can pull the same two currencies in opposite directions.** AUDUSD against USDJPY was {signed(h.fr)} adjusted when the latest Fed action was a hike and {signed(l.fr)} when it was a cut ({int(h.n):,} and {int(l.n):,} days). Weekly signs agreed. Shared USD strength pushes the quotes opposite ways, while simultaneous AUD weakness and JPY strength push both lower. Several shocks can produce this pattern. [Regime maps](charts/README.md).
- **Crowded USD after a short equity decline is unidentified.** SPX provided {int(sp.n_calendar)} qualifying cases. No individual matched currency–index comparison had more than {int(j.loc[j.comparison=='joint','n'].max())} observations. A result using all stabilisations would answer a different question.
- **Requiring an earlier lead turn cost coverage.** Across {int(early.cells):,} comparisons in 2000–17 and {int(late.cells):,} from 2018, the median precision gain against matched desk turns was {pp(early.median_change_vs_matched)} and {pp(late.median_change_vs_matched)} percentage points. Median event coverage changed by {pp(early.median_event_coverage_change)} and {pp(late.median_event_coverage_change)} points. Several desk turns around one episode can flatter precision.

[As-of state](current_state.md) · [Event profiles](charts/README.md#event-time-profiles) · [Definitions](definitions.md) · [Source gaps](data_notes.md) · [Self-checks](#self-checks)
"""



def scope(t):
    counts = read("grid_counts")
    leads = read("lead_coverage")
    events=[]
    for name in ("policy","equity","fx","macro","crowded","tax"):
        z=read("events/"+name)
        events.append(f"| [{name}](events/{name}.csv) | {len(z):,} | {z.date.min()} | {z.date.max()} | "
                      f"{z.known.max()} | {int(z.eligible.eq(0).sum()) if 'eligible' in z else 0:,} |")
    comp=[f"| [{LABELS[r.grid]}]({r.grid}.csv) | {r.cells:,} | {r.tested:,} | {r.p_below_05:,} | {r.bh10:,} |"
          for r in counts.itertuples()]
    total=f"| **Total** | **{counts.cells.sum():,}** | **{counts.tested.sum():,}** | **{counts.p_below_05.sum():,}** | **{counts.bh10.sum():,}** |"
    p=np.concatenate([z.p.to_numpy() for z in t.values()])
    at_floor=np.isclose(p,1/(1+DRAWS),rtol=1e-12,atol=1e-14)
    lower=(p<1/(1+DRAWS))&~at_floor
    rank=math.ceil(len(p)/(.10*(DRAWS+1)))
    alt=leads[leads.origin=="alt"]
    counts=leads.origin.value_counts()
    return f"""## Scope and screen

**DESCRIPTIVE** · [A69](../../docs/altdata.md) supplied the official-target map and the motivation for conditioning. The same public tab series can have multiple official links. The [source register](data_notes.md) separates published links from replacement comparisons. The [revision ledger](revisions.json) pins the original C01 regime code and FX reader, C04 histories, CFTC files, volatility marks and trend labels.

| Comparison | Rows | Testable | Raw p < 5% | BH 10% |
|---|---:|---:|---:|---:|
{chr(10).join(comp)}
{total}

All five grids enter **one** Benjamini–Hochberg calculation. An unavailable p contributes one to the adjustment. The {int(np.isnan(p).sum()):,} blanks include explicit gaps and estimates with weak support. Period variants count, chart summaries and duplicate metrics do not. The tests are dependent. There was no locked period, Romano–Wolf stepdown or SPA in this scan.

With {DRAWS:,} draws, {at_floor.sum():,} rows attained 1/{DRAWS+1:,} and {lower.sum():,} lay below it. At that Monte Carlo limit a rank of at least {rank:,} would be needed for the 10% line. That resolution and the broad denominator both restrict power. A blank screen cannot establish independence.

### Event dates, recognition and coverage

| Calendar | Labels | Earliest event | Latest event | Latest recognition | Retrospective only |
|---|---:|---|---|---|---:|
{chr(10).join(events)}

The first four calendars supply event targets. Crowded recoveries and filing dates condition the FX comparisons. A decision can carry more than one label. The euro-area calendar is shared by member economies. Count neither the shared dates nor the two equity drawdown thresholds as independent repeats.

- **Policy.** A reversal or a gap of at least six calendar months starts a new spell. To qualify as last, a move also needs six months of observation without another move in the same direction before the anniversary. First and second, penultimate and last are scored separately. The [bank ledger](policy_coverage.csv) distinguishes published decisions from effective-date proxies. China uses lending rates then the one-year LPR. Singapore uses documented band changes.
- **Markets.** A drawdown peak is recognised at the threshold breach. A low is confirmed at the first close above the previous 20-session high, also the stabilisation date. FX extremes require a scaled two-standard-deviation move over 21, 42 or 63 weekdays and a one-standard-deviation, 21-day-scaled retracement within 21 weekdays. The [FX ledger](fx_coverage.csv) separates complete 17:00 New York rolls from limited closing-hour supplements. DXY is an exchange index.
- **Activity.** Sequential Bry–Boschan dates require observations on both sides of a candidate. NBER and euro-area committee calls use announcement dates. The [macro ledger](macro_map.csv) distinguishes growth cycles from formal recessions.

The [lead ledger](lead_coverage.csv) has {len(leads)} series, comprising {counts.alt} alternative, {counts.classic} classic and {counts.macro} macro histories. There are {leads.n_usable.sum():,} post-launch monthly assessments and {leads.n_eligible.sum():,} strict ones. Only {int(alt.n_eligible.gt(0).sum())} alternative series have any strict observations. This is a selected universe of surviving or archived series. It cannot recover discontinued vintages.

**Two clocks answer different questions.** Part 1 compares already released turns with the eventual dated extreme. Its broad sample includes revised histories with the stated lags. The strict variant requires eligible releases and targets. Part 3 scores only subsequent recognition, with the prior turn already public when the desk condition occurs. Tail and FX correlations measure contemporaneous risk. They do not use an entry clock.
"""


def relative(row):
    if not row.n_events:
        return "—"
    return f"{int(row.n_hit)}/{int(row.n_events)} · {pct(row.null_hit)}"


def turns(x):
    groups=dict([
        ("Classic and macro histories",[
            ("US 2s10s","curve2","SPX","equity10","stabilisation"),
            ("US 2s10s","curve2","SPX","equity15","stabilisation"),
            ("US manufacturing PMI","PMI_USA","IP_USA","macro","trough"),
            ("US payrolls","payrolls","Fed","policy","last_hike"),
            ("US industrial production","IP_USA","DXY","fx","peak"),
            ("Chinese manufacturing orders","ORDERS_CHN","CSI300","equity10","trough"),
            ("Brazil CLI","CLI_BRA","IP_BRA","macro","trough"),
            ("Euro-area CLI","CLI_EMU","SX5E","equity10","peak"),
            ("Japan CLI","CLI_JPN","IP_JPN","macro","trough")]),
        ("Alternative histories",[
            ("EIA gasoline","gasoline","SPX","equity15","peak"),
            ("Initial claims","claims","NBER","macro","peak"),
            ("EIA jet fuel","jet","Fed","policy","penultimate_cut"),
            ("Korea 20-day exports","kr_exp20","KOSPI","equity15","trough"),
            ("Korea 20-day imports","kr_imp20","KOSPI","equity15","stabilisation"),
            ("Taiwan export orders","tw_orders","PMI_TWN","macro","peak"),
            ("NSW power demand","au_nsw_demand","ASX200","equity10","trough"),
            ("German truck toll","de_truck","DAX","equity10","peak"),
            ("US WEI","wei","NDX","equity10","stabilisation")])])
    name={"equity10":" 10%","equity15":" 15%"}
    alt=set(read("alt_map").series)
    z=x[(x.period=="all")&x.series.isin(alt)]
    choices=z.loc[z.n_events>=5].series.nunique()
    can_rank=ranked(x).query("series in @alt").series.nunique()
    tables=[]
    info={}
    for title,group in groups.items():
        table=[f"### {title}","","| Lead → event | All · control | Median [range] days | Alarms / false / control | 2000–17 · control | 2018+ · control | Strict · control |",
               "|---|---:|---:|---:|---:|---:|---:|"]
        for label,series,inst,fam,event in group:
            key=dict(series=series,instrument=inst,family=fam,event=event)
            r,d,l,s=[one(x,period=p,**key) for p in ("all","2000-17","2018+","strict")]
            info[series]=(r,d,l,s)
            target=inst+name.get(fam,"")+" "+event.replace("_"," ")
            table.append(f"| {label} → {target} | {relative(r)} | {r.lead_median:g} [{int(r.lead_min)}–{int(r.lead_max)}] | "
                         f"{controls(r)} | {relative(d)} | {relative(l)} | {relative(s)} |")
        tables.append("\n".join(table))
    co,dev,_,_=info["ORDERS_CHN"]
    ga,gd,gl,gs=info["gasoline"]
    _,_,pl,_=info["payrolls"]
    tr=one(x,period="all",series="curve2",instrument="SPX",family="equity10",event="stabilisation")
    strict=one(x,period="strict",series="curve2",instrument="SPX",family="equity10",event="stabilisation")
    return f"""## Part 1 · What turned first

**DESCRIPTIVE** · [Full comparison](turning_point_table.csv) · [Published assessments](lead_calendar.csv.gz) · [Matched phase](phase_changes.csv.gz)

A lead turns when its trailing three-month mean makes a strict local extreme with two months on either side. The latest input release determines when that assessment counts. The sign is oriented toward activity. For each event, look back **30–270 calendar days** for a release in the expected direction, requiring at least seven assessment dates and a known prior-day phase. The most recent qualifying turn determines the reported lead.

The four rate columns show **hits/evaluable events · placebo hit rate**. Random dates preserve calendar month and local phase within the sample, including fixed matches. False alarms instead start with all fully followed lead turns. The denominator is printed before the observed and matched false-alarm fractions. Several eligible events can credit the same release. A dash marks no matched event. The full file adds control ranges, percentiles, support and raw p.

{tables[0]}

- **Curve shape matters.** Both thresholds give a similar improvement. On the shallower declines the strict count stays at {hits(strict)} against {pct(strict.null_hit)}. The typical gap of {tr.lead_median:g} days leaves considerable scope for another shock. Front-end easing and a higher term premium have different interpretations. The data here do not separate them.
- **China orders merit an episode-level check.** There were {matched_history(co)} distinct latest releases behind {int(co.n_hit)} hits. The earlier period's advantage was only {pp(dev.hit_rate-dev.null_hit)} percentage points on {int(dev.n_events)} troughs. Calendar shifts around the lunar new year can matter more than this margin.
- **Last hikes are a difficult target.** Even an all-history payroll comparison with a sizable advantage had {hits(pl)} in the later period against {pct(pl.null_hit)}. The last hike itself is classified only after the wait. It cannot be identified at that meeting.

{tables[1]}

- **The most impressive raw fractions often have easy benchmarks.** Electricity demand and truck tolls turn often enough to cover most random dates. Gasoline's early apparent advantage vanished after 2017. Strict coverage gave {hits(gs)} against {pct(gs.null_hit)}, with {int(gs.n_false)}/{int(gs.n_turns)} false alarms. Korea's early trade prints and Taiwan orders have too few independent cycles to separate a lead from a volatile nowcast.
- **Breadth is the limiting factor.** Of {len(alt)} tab series, {choices} supported even one comparison with five events and only {can_rank} met the ranking minimum anywhere. The largest matched counts for China MoT container throughput and PortWatch China exports were {int(z[z.series=='cn_mot_teu'].n_events.max())} and {int(z[z.series=='pw_exp_chn'].n_events.max())}. Backfilled history cannot create earlier releases. See [tab sources](alt_notes.md).

![US curve around equity turns, with monthly controls](charts/events/USA/curve2_equity10.png)

The [event gallery](charts/README.md) standardises paths from 12 months before through 12 months after each event. Thin paths are individual episodes, bold paths the median and dashed paths the matched reference where available. The plots combine same-direction family labels in the same month and require complete paths. Their counts differ from the single-label publication tests.
"""



def leaders(x):
    b=best(x)
    rows=[]
    for iso in sorted(LOCAL):
        parts=[]
        for fam in FAMILIES:
            r=one(b,economy=iso,family=fam)
            if pd.isna(r.series_1):
                parts.append("—")
                continue
            n=round(r.n_events_1)
            k=round(r.hit_rate_1*n)
            mark="†" if r.score_1<=0 else ""
            action={"peak":"H","trough":"L","stabilisation":"S"}.get(r.event_1,r.event_1.replace("_"," "))
            parts.append(f"{r.series_1}{mark}<br>{r.instrument_1} {action}<br>{k}/{n} · {100*r.null_hit_1:.0f}%")
        rows.append("| "+iso+" | "+" | ".join(parts)+" |")
    return f"""### First-ranked lead by economy and event family

**DESCRIPTIVE** · Each cell identifies the top series and target, then hits/events and the matched fraction. H is a high, L a low and S stabilisation. † marks a tie or worse than matched dates even for the best eligible series. A dash means no rankable comparison.

Rank eligible rows by excess hit rate times n/(n+10) with at least five cases, five with alternatives and five in strata spanning multiple years. The [top-three table](best_by_economy.csv) gives {len(b)} economy–family combinations, {int(b.series_1.notna().sum())} with a rankable comparison. Ranking rewards coverage but selecting among several labels inflates apparent success. The [research shortlist](leads_for_pm.md) also requires split-period support, a minimum advantage and a false-alarm check. The two lists deliberately answer different questions.

| Economy | {" | ".join(FAMILIES.values())} |
|---|---|---|---|---|---|
{chr(10).join(rows)}

Economies are kept separate throughout. In particular, several countries' CLI comparisons with EURUSD and the ECB reuse exactly the same target calendar. The global series and euro-area aggregate have their own rows in the [country map](market_map.csv).
"""


def ptext(v):
    if not np.isfinite(v):
        return "—"
    return "<0.001" if v<.001 else f"{v:.3f}"


def tails(w,x):
    joint=w[w.window.isin(["lo10","lo20","hi80","hi90"])]
    alt=joint[joint.series.isin(read("alt_map").series)]
    rows=[]
    for series,target,window in [
        ("CLI_JPN","IP_JPN","lo10"),("CLI_JPN","IP_JPN","hi90"),
        ("IP_USA","SPX","lo20"),("claims","USA_UNRATE","hi90"),
        ("dts_withheld","SPX","lo20"),("curve2","SPX","equity15_3"),
        ("curve2","SPX","equity10_3"),("curve2","SPX","equity10_6")]:
        r=one(w,series=series,target=target,window=window)
        rows.append(f"| {series} → {target} | {window} | {r.n:.0f}/{r.n_full:.0f} | {signed(r.r_full)} | "
                    f"{signed(r.r)} | {signed(r.fr)} | {signed(r.null_fr)} | {signed(r.gauss_fr)} | {ptext(r.ls_p)} | {ptext(r.p)} |")
    high=one(x,period="all",series="CLI_JPN",instrument="IP_JPN",event="peak")
    low=one(x,period="all",series="CLI_JPN",instrument="IP_JPN",event="trough")
    g=one(w,series="CLI_JPN",target="IP_JPN",window="lo10")
    tw=one(w,series="curve2",target="SPX",window="equity10_6")
    return f"""### Tail dependence and event windows

**DESCRIPTIVE** · [All coefficients, 90% intervals, likelihood fits and controls](tail_corr.csv). Each numerator counts paired months or quarters, each denominator the entire paired sample. Use the unsmoothed, activity-oriented transform for the reference month. The unemployment comparison reverses its sign. Rates are changes in basis points and markets use log returns.

Forbes–Rigobon (FR) rescales the conditional coefficient to the lead's base variance. The same correction applies to every FX comparison below, using the focal quote. The adjustment can increase the magnitude when the selected variance is smaller. Simultaneous selection on both variables can still distort it.

Of {len(joint):,} same-side tail comparisons, {joint.p.count():,} allowed a test and {joint.ls_p.count():,} also supported the finite-threshold Longin–Solnik likelihood ratio. Among {len(alt):,} alternative-data tail comparisons the median joint count was {alt.n.median():g} and just {alt.p.count():,} supported a test. The remaining {len(w)-len(joint):,} rows in the full grid are event windows.

| Series → target | Selection | n/base | Base | Raw | FR | Shift FR | Gaussian FR | LR p | Screen p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

- **Two benchmarks.** The shift column rotates the time mask across paired observations. The Gaussian column asks how much dependence a constant full-sample correlation would yield after the same joint truncation. The Longin–Solnik test fits censored extreme dependence. Its parameter differs from Pearson correlation. Where available, take the larger p from that likelihood comparison and the paired block test against Gaussian truncation. Use the block comparison alone elsewhere. Dashes mark unavailable or inapplicable quantities.
- **Japan shows uneven tail estimates.** With both series in the bottom tenth, raw r was {signed(g.r)} against Gaussian {signed(g.gauss_r)}. Correcting both leaves {signed(g.fr)} against {signed(g.gauss_fr)}. The upper tenth has far fewer observations. Timing remains weak on both sides. The released CLI led {hits(high)} peaks versus {pct(high.null_hit)} and {hits(low)} troughs versus {pct(low.null_hit)}. The downturn comparison does not isolate the value of individual pre-release inputs or revisions.
- **Broad windows can lose contrast.** The suffix in equity10_6 means a union of ±6-month windows around the 10% family, including every eligible index and label once per month. This captures {pct(tw.n/tw.n_full)} of the 2s10s–SPX observations. Unlike joint tails, window tests compare FR with the paired base. Shared market definitions and overlapping windows limit how much can be inferred. The small US withholding sample also shows how unstable a large corrected coefficient can be.
"""



def fx_section(f,s):
    regimes=[
        ("big_move","Focal move >2σ"),("vix_hi","High VIX"),("rv_hi","High realised vol"),
        ("sp_dd","SPX drawdown ≥10%"),("sp_stab1","SPX recovery, month one"),
        ("sp_stab2","SPX recovery, month two"),("fed_hiking","Fed hike"),
        ("fed_cutting","Fed cut"),("fed_hold","Fed hold"),("month_last3","Month-end"),
        ("quarter_last3","Quarter-end"),("dec_last14","Late December"),
        ("march_last3","End March"),("lev_long_exit","Leveraged long unwind")]
    med=[]
    for reg,label in regimes:
        row=[f"[{label}](charts/regimes/{reg}.png)"]
        for freq in ("D","W"):
            if not ((s.regime==reg)&(s.freq==freq)).any():
                row+=["0 / —","—","—","—"]
                continue
            r=one(s,regime=reg,freq=freq)
            row+=[f"{r.pairs:,.0f} / {r.median_n:g}",f"{r.base_abs:.2f} → {r.raw_abs:.2f} → **{r.adjusted_abs:.2f}**",
                  f"{r.null_abs:.2f}",signed(r.adjusted_shift)]
        med.append("| "+" | ".join(row)+" |")
    examples=[
        ("AUDUSD","USDJPY","fed_hiking","Hike"),
        ("AUDUSD","USDJPY","fed_cutting","Cut"),
        ("AUDUSD","USDJPY","fed_hold","Hold"),
        ("AUDUSD","USDJPY","vix_hi","VIX high"),
        ("AUDUSD","USDJPY","vix_lo","VIX remainder"),
        ("AUDUSD","USDJPY","month_last3","Month-end"),
        ("NZDUSD","EURGBP","fed_cutting","Cut"),
        ("EURJPY","EURGBP","lev_short10","Leveraged short"),
        ("USDJPY","SPX","fed_hiking","Hike"),
        ("AUDUSD","GOLD","local_stab2","ASX recovery 2"),
        ("AUDUSD","DXY","vix_hi","VIX high"),
        ("AUDUSD","spread","vix_below","VIX below median"),
        ("USDJPY","VIX","vix_below","VIX below median"),
        ("USDSGD","BRENT","lev_short10","Leveraged short"),
        ("USDSGD","local_equity","dec_last14","Late December"),
        ("USDCNH","local_equity","lev_long_exit","Leveraged long unwind"),
        ("DXY","USDJPY","nc_long_exit","Legacy long unwind"),
        ("USDTWD","US2Y","vix_lo","VIX remainder"),
        ("EURUSD","USDKRW","vix_hi","VIX high")]
    rows=[]
    data={}
    for pair,drv,reg,label in examples:
        d,w=[one(f,pair=pair,driver=drv,regime=reg,freq=z) for z in ["D","W"]]
        data[(pair,drv,reg)]=(d,w)
        rows.append(f"| {pair} × {d.instrument} | {label} | {d.n:,.0f} | {signed(d.r_full)} → {signed(d.r)} → **{signed(d.fr)}** | "
                    f"{signed(d.null_fr)} | {signed(d.fr_diff)} {ci(d.fr_diff_lo,d.fr_diff_hi)} | {ptext(d.p)} | {w.n:,.0f} | "
                    f"{signed(w.fr)} / {signed(w.null_fr)} | {signed(w.fr_diff)} {ci(w.fr_diff_lo,w.fr_diff_hi)} | {ptext(w.p)} |")
    a,b=data[("AUDUSD","USDJPY","fed_hiking")]
    h,k=data[("EURUSD","USDKRW","vix_hi")]
    c0,_=data[("USDCNH","local_equity","lev_long_exit")]
    y=f[f.freq.eq("D")&f.n.gt(300)].copy()
    assert y.fr_diff.abs().idxmax()==a.name
    assert c0.basis=="G10_USD"
    mx=f.query('regime=="iv_hi" and freq=="D"').n.max()
    return f"""## Part 2 · FX correlations by regime

**DESCRIPTIVE** · [All {len(f):,} cells](fx_regime_corr.csv) · [FX-only medians](fx_summary.csv) · [Heat maps](charts/README.md) · [Return clocks](definitions.md#returns-and-state-dates)

Use the same observed weekday endpoints for both legs and Friday to Friday for weekly returns. The base includes every paired observation with that regime observable. The separate whole-history columns retain earlier dates before state coverage. The unconditional coefficient can consequently vary across state families for the same pair. Weekly calendar windows count a week containing a qualifying day. Other weekly states use Friday status.

### How much of the stress effect remains?

These are unweighted medians over **ordered FX comparisons only**, including DXY and observed crosses, with at least 100 daily or 20 weekly selected observations. Underlying quotes are observed. Both X–Y and Y–X appear because the variance correction and event may depend on X. The composition differs across states. Each row links to the full currency and driver map.

Counts are pairs / median selected n. The arrows show median absolute correlation at base, selected and after FR. Control is the median absolute value of each cell's mean shifted FR. Δ is the median within-pair change in absolute correlation after correction. It need not equal the difference between the column medians.

| Regime | Daily counts | Base → raw → FR | Control | Δ | Weekly counts | Base → raw → FR | Control | Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(med)}

Higher raw correlations during large moves, high volatility and equity declines are particularly sensitive to the variance adjustment. Conditioning on the size of the focal return mechanically restricts the sample. FR also assumes a stable transmission relationship. Neither the raw rise nor the adjusted decline alone proves a structural change. The second recovery month looks different at weekly frequency, though successive weeks share episodes. Month-end has little common daily effect across pairs. The [DTCC marks](iv_coverage.csv) are monthly. The high implied-volatility state contributes at most {int(mx)} daily observations, below the summary minimum.

### Where the sign or magnitude changed

The table deliberately highlights large moves and potential false positives. Arrows are **signed** daily correlations. The FR difference and its 90% paired block interval are relative to the same-coverage base. Shift is the mean adjusted placebo. The two p columns compare absolute adjusted differences with circular time shifts. They are unadjusted for search. The full file reports the weekly base, raw coefficients and both types of intervals at each frequency.

| X × Y | State | Days | Base → raw → FR | Shift | Daily Δ [90%] | p | Weeks | FR / shift | Weekly Δ [90%] | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

- **Dollar versus risk shocks.** The latest C01 Fed action uses a published hike, cut or explicit hold. A hold can fall inside the broader six-month local hiking phase. AUDUSD × USDJPY after hikes had the largest absolute daily FR change among {len(y):,} comparisons with over 300 selected days. Its block interval excludes zero, yet the daily time-shift p is {ptext(a.p)}. The two questions differ. Resampling paired blocks measures estimation uncertainty. Shifting preserves the duration of the Fed runs and asks how exceptional their dates were. The sign also switches with the VIX state, so the Fed label may capture changing shock composition.
- **Changes visible at both frequencies.** NZDUSD × EURGBP in easing periods, USDJPY × SPX after hikes and AUDUSD × gold in the second month after local stabilisation all show lower FR coefficients with both change intervals below zero. EURJPY × EURGBP shares a euro leg. Other crosses can contain algebraically related quotes. DXY also embeds currencies in this grid. Repeated rows are weak corroboration. No example clears global BH.
- **Calendar and positioning.** The late-December USDSGD × STI sign does not carry to weekly closes. Market hours and holidays alone can move a close-to-close comparison. The CNH × CSI 300 result uses {c0.basis}, an aggregate dollar crowding proxy. Its change intervals include zero. DXY legacy unwinds also have wide uncertainty. Interpret the [contract map](cot_coverage.csv) before using a local label.
- **Thin closing evidence.** Only {int(h.n_strict)}/{int(h.n)} daily and {int(k.n_strict)}/{int(k.n)} weekly high-VIX EURUSD × USDKRW observations meet the complete-roll test. The adjusted changes have opposite signs. Taiwan also has thin closes. Local spreads require an actual two-year series and use market dates, including indices and rates published at different local times.

![Fed hike state, daily and weekly](charts/regimes/fed_hiking.png)
"""



def crowded(j):
    joint=j[j.comparison=="joint"]
    other=j[j.comparison=="joint_vs_unstretched"]
    text=one(read("redteam_checks"),check="crowding overlap").evidence
    sections=[]
    for pair,index,comparison in [("DXY","SPX","joint"),("USDJPY","NKY","joint"),("USDCNH","CSI300","joint"),
                                  ("DXY","SPX","all_stabilisations")]:
        label="Stretched" if comparison=="joint" else "Any rank"
        row=[f"{pair} · {index}",label]
        for h in (5,10,20,40):
            r=one(j,pair=pair,equity=index,comparison=comparison,sessions=h)
            row.append(f"{r.n:.0f} · {signed(r.obs)} / {signed(r.placebo)}" if r.n else "0 · —")
        sections.append("| "+" | ".join(row)+" |")
    case=one(j,pair="DXY",equity="SPX",comparison="all_stabilisations",sessions=40)
    return f"""### Does the dollar fall after a crowded recovery?

**DESCRIPTIVE · Insufficient overlap.** [Every currency, index and horizon](stabilisation.csv). Take a 10% decline lasting 21–42 equity sessions to the low and the first 20-session breakout afterwards. The joint case requires the latest publicly usable leveraged USD basket above its trailing 80th percentile. {text}

Match the equity index's calendar month and previous-day phase, require valid CFTC coverage and remove overlapping case windows. The table gives **n · mean / placebo** in quoted log percent from the recovery close, using actual subsequent FX sessions. Different horizons can retain different cases after matching.

| Quote · index | USD rank | 5 sessions | 10 sessions | 20 sessions | 40 sessions |
|---|---|---:|---:|---:|---:|
{chr(10).join(sections)}

Of {len(joint):,} joint cells, {int(joint.n.gt(0).sum()):,} have any match, including {int(joint.n.eq(1).sum()):,} singletons. Removing non-recovery dates from the controls and requiring an unstretched recovery leaves {int(other.n.gt(0).sum())}/{len(other)} estimable comparisons. Repeated horizons do not increase episode count.

The broad SPX comparison produced a conspicuous {signed(case.obs)} log % for DXY against {signed(case.placebo)} over 40 sessions. This averages just {case.n:.0f} recoveries ({case.matched_dates.replace('|',', ')}). None satisfies the stretched-USD condition. The small raw p of {ptext(case.p)} on that row says little about a future squeeze.
"""


def desk_section(c,cs,counts):
    broad=[]
    for r in cs.query('economy=="all cells"').itertuples():
        broad.append(f"| {r.period} | {r.cells:,} | {r.median_n:g} → {r.median_n_plus:g} | {pct(r.median_precision)} → "
                     f"{pct(r.median_precision_plus)} | {pct(r.median_placebo_precision)} | {pp(r.median_precision_change)} | "
                     f"{pp(r.median_change_vs_matched)} | {pp(r.median_event_coverage_change)} |")
    examples=[]
    for series,instrument,event,desk,label in [("IP_EMU","SX5E","peak","MA5","Euro-area IP · SX5E peak"),
                                              ("curve2","SPX","stabilisation","M1_HL","2s10s · SPX stabilisation")]:
        for period in ("2000-17","2018+"):
            r=one(c,series=series,instrument=instrument,event=event,family="equity10",desk=desk,period=period)
            examples.append(f"| {label} | {desk} | {period} | {r.n_hit:.0f}/{r.n:.0f} → {r.n_plus_hit:.0f}/{r.n_plus:.0f} | "
                            f"{pct(r.precision)} → {pct(r.precision_plus)} | {pct(r.placebo_precision)} | "
                            f"{pct(r.false_alarm)} → {pct(r.false_alarm_plus)} | "
                            f"{round(r.hit_rate*r.n_events)}/{r.n_events:.0f} → {round(r.hit_rate_plus*r.n_events)}/{r.n_events:.0f} | "
                            f"{pct(r.placebo_hit)} | {ptext(r.p)} |")
    n,up,robust,equal=counts
    count=int(read("audit_confirmation").iloc[0].n)
    return f"""## Part 3 · What a prior release adds to a desk turn

**DESCRIPTIVE** · [Paired results](confirmation.csv) · [Every offset to the event and to recognition](confirmation_timing.csv.gz) · [Economy breakdown](confirmation_by_economy.csv)

Take the first fresh transition at the five-day average or the specified A58 M1 or M2 change. High/low and closing-only versions are kept separate. An eligible lead must already have turned in the same economic direction 30–270 days earlier. Both arms have the same phase, price, target and release support. A success requires a recognised event **one to 63 calendar days after the desk turn**. There is no same-day credit. This measures proximity to recognition and does not measure subsequent returns.

The event ledger contains {count:,} event–desk records, including missing histories. The TL1 archive has only 30 bars per asset. No full 63-day follow-up matures for it. The two periods are stability checks. Both were visible during selection.

### Does selectivity beat keeping the same number of desk turns at random?

Medians below pool comparisons across economies without size weights, using supported rows with observable events, a defined p and at least one freely resampled selection. The matched reference selects exactly as many desk turns within each month and phase. Changes are **median within-row differences** in percentage points. Precision counts successful desk turns. Coverage counts distinct target events reached.

| Period | Rows | Median turns | Precision, desk → plus lead | Matched | Δ vs desk | Δ vs matched | Δ coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(broad)}

Of {n:,} comparable cells in both periods, {up:,} improved precision relative to the desk alone twice. Only {robust:,} also beat the matched subset twice. Of these, {equal:,} retained event coverage in both periods. These are overlapping comparisons across leads, labels and markets. They do not count independent successes. Requiring an earlier release can only preserve or reduce coverage on the same set of opportunities.

### Two exceptions worth distinguishing

Both examples use the 10% equity chronology. Hits count successful desk turns divided by turns. Coverage has a different denominator, the eligible events. A lower false-alarm fraction is equivalent to better precision here.

| Lead · event | Desk | Period | Hits, desk → plus | Precision | Matched | False alarms | Coverage | Matched coverage | p |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(examples)}

- **Euro-area IP** removed misses while preserving the count of equity peaks reached in both periods. The target is the later threshold breach that confirms a peak. Repeated five-day crossings during one decline can support the entire comparison. A fresh test would count the first crossing per decline and use dated releases.
- **2s10s** increased precision on both samples but missed recoveries that the unfiltered desk turn had reached. Trough and stabilisation share the same recognition date. Treat those labels as one episode for any follow-up. A broad improvement over matched thinning is absent.

## Scope of follow-up

The [PM list](leads_for_pm.md) states the risk interpretation, challenge and confirmation needed for each candidate. [Current state](current_state.md) reports only dated releases and policy coverage. [Open items](UNFINISHED.md) identify thin histories and missing release evidence. Any further test should reserve genuinely new observations, fix the event and comparison first, and cluster shared releases and recognition dates.
"""


def generate():
    verify()
    t=grids()
    x,f,w,c,j=[t[k] for k in ("turning_point_table","fx_regime_corr","tail_corr","confirmation","stabilisation")]
    s=summarise_fx(f)
    cs,counts=summarise_desk(c)
    checks=audit_lines()
    parts=[(ROOT/"prior.md").read_text(),summary(t,s,cs),scope(t),turns(x),leaders(x),tails(w,x),
           fx_section(f,s),crowded(j),desk_section(c,cs,counts),"## Self-checks","\n".join(checks),
           "The [clean-checkout verifier](check_public.py) checks public hashes, counts, calendar order, control support, the common adjustment and the chart index. [Replay instructions](README.md) distinguish the public checks from the calculations requiring the original ignored cache."]
    out="\n\n".join(u.strip() for u in parts)+"\n"
    from joint_study import include
    out=include(out)
    (ROOT/"study.md").write_text(out)
    assert all(" · PASS" in line for line in checks)
    print("Study bytes",len(out.encode()),"sections",out.count("## "),"checks",len(checks))


if __name__=="__main__":
    generate()
