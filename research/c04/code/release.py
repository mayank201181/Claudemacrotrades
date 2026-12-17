"""Assemble the five phase reports, native coverage and reproducibility records."""
from __future__ import annotations

from pathlib import Path
import hashlib
import json
import argparse
import re
import shutil

import pandas as pd

import prior
import run_current

HERE=Path(__file__).resolve().parents[1]
BASE="54d4739b5406689566a13c9ce4058c8af0eb1d0b"
PHASES=tuple(f'phase{i}' for i in range(1,6))


def read(path):
    return pd.read_csv(path,low_memory=False,float_precision="round_trip")


def symbol(v,d=2):
    return "—" if pd.isna(v) else f"{v:+.{d}f}%".replace("-","−")


def when(s):
    return pd.Timestamp(s).strftime("%d %b %Y")


def coverage(root):
    """Catalogue each library separately. A reference history can differ from a query."""
    rows=[]
    def add(path,tag,series="asset",kind="name",frequency=None,columns=None):
        d=pd.read_csv(root/path,dtype=str,keep_default_na=False)
        cols=dict(asset=series,name=kind,frequency="frequency",unit="unit",first="first",last="last",
                  n="n",status="status",source="source",detail="detail")
        cols.update(columns or {})
        for v in d.to_dict("records"):
            t={k:v.get(field,"") for k,field in cols.items()}
            if frequency:
                t["frequency"]=frequency
            rows.append(dict(phase=path.split("/")[0],role=tag,**t,ledger=path))
    add("phase1/wide/coverage.csv","Price and spread inventory",frequency="daily",
        columns={"matched_lengths":"widths","fully_populated_lengths":"full_widths",
                 "latest_run":"current_run","gap_count":"gap_count","exclusions":"issue"})
    add("phase1/coverage_divergence.csv","Divergence",frequency="daily windows")
    add("phase1/coverage_backdrop.csv","Policy and recession annotations",frequency="calendar map")
    add("phase2/history_coverage.csv","Long-history search library",series="series",kind="description",
        columns={"name":"lens","source":"description","detail":"rule","current_first":"query_first","current_last":"query_last"})
    add("phase2/catalogue.csv","Historical input")
    add("phase3/macro_inputs.csv","Additional economic input")
    add("phase3/release_coverage.csv","Dated releases",frequency="release",
        columns={"current_first":"first_reference","current_last":"last_reference"})
    add("phase3/panels.csv","Monthly vector",series="panel",kind="label",frequency="monthly",
        columns={"first":"first_complete","last":"last_eligible","n":"comparable",
                 "detail":"features","exclusions":"missing_today"})
    add("phase4/boom_inputs.csv","Investment-cycle source")
    add("phase5/companions_coverage.csv","Companion market",frequency="local close on US horizon",
        columns={"n":"plotted","current_first":"current_start","current_last":"last"})
    add("phase5/flow_sources.csv","Financial accounts and positioning",series="code",kind="description",
        columns={"detail":"release_method","source":"url"})
    add("phase5/diagnostic_now.csv","Diagnostic",series="metric",kind="title",frequency="US session map",
        columns={"first":"first_usable_spx","last":"available","detail":"method","current_last":"reference"})
    df=pd.DataFrame(rows)
    df.to_csv(root/"coverage.csv",index=False)
    return df


def totals(root):
    def n(path):
        return len(read(root/path))
    w=json.loads((root/"phase1/wide/manifest.json").read_text())
    clock=json.loads((root/"phase5/clock.json").read_text())
    wide=read(root/"phase1/wide/coverage.csv")
    dates=read(root/"phase3/months.csv")
    s=read(root/"phase5/scenarios.csv")
    p1=dict(inventory=len(wide),searchable=int((wide.matches>0).sum()),full_widths=int(wide.full_widths.sum()),
            searched_widths=int(wide.widths.sum()),retained_paths=int(wide.matches.sum()),width_date_pairs=int(wide.evaluated.sum()),
            main_matches=n("phase1/analogs_now.csv"),basket_legs=n("phase1/basket_now.csv"),
            charted_markets=n("phase1/wide/chart_index.csv"),
            spx_year_lookup=len(pd.read_parquet(root/"phase1/year_windows.parquet",columns=["year"])))
    assert (p1["inventory"],p1["searchable"],p1["searched_widths"],p1["retained_paths"],p1["width_date_pairs"])==tuple(
        w[c] for c in ("inventory","searchable","searches","retained","width_date_pairs"))
    return {
        "phase1":p1,
        "phase2":dict(lenses=read(root/"phase2/history_coverage.csv").lens.nunique(),
                      selections=n("phase2/history_matches.csv.gz"),
                      pages=int(read(root/"phase2/history_windows.csv").selected.gt(0).sum()),
                      annual_jst=n("phase2/jst_world.csv")),
        "phase3":dict(panels=n("phase3/panels.csv"),months=len(dates),unique=dates.month.nunique(),
                      outcomes=n("phase3/outcomes.csv"),market_pages=read(root/"phase3/chart_map.csv").chart.nunique(),
                      state_pages=read(root/"phase3/signature_map.csv").chart.nunique()),
        "phase4":dict(stories=n("phase4/capex_comparison.csv"),anchors=n("phase4/boom_anchors.csv"),
                      equity_clocks=n("phase4/boom_stage.csv"),monthly=n("phase4/boom_outcomes.csv"),
                      daily=n("phase4/boom_daily.csv"),accounting_pages=read(root/"phase4/capex_facts.csv").chart.nunique(),
                      policy_political=n("phase4/event_time.csv"),event_pages=read(root/"phase4/event_time.csv").chart_id.nunique()),
        "phase5":dict(daily=len(s),distinct=s.match.nunique(),scenario_pages=clock["pages"],months=n("phase5/monthly_dates.csv"),
                      desk_items=n("phase5/desk_state.csv"),measures=n("phase5/diagnostic_now.csv"),
                      companion_requests=n("phase5/companions.csv"),
                      companion_paths=int(read(root/"phase5/companions.csv").figure.notna().sum()),
                      main_cases=n("phase5/case_dates.csv"),
                      phone_pages=read(root/"phase5/brief_index.csv").chart.nunique()),
    }


def study(root,stamp,tot):
    def get(p):
        return read(root/p)
    info=json.loads((root/"phase5/clock.json").read_text())
    daily=get("phase5/daily_cases.csv").set_index(["sample","scenario"])
    main=get("phase5/case_dates.csv")["sample"].iat[0]
    k=daily.loc[main,"All"]
    lead=(root/"phase5/synthesis.md").read_text().split("\n\n")[1].split("**")
    view=lead[1] if len(lead)>1 else lead[0]
    lines=["# C04 · What the historical paths say","",
      f"- **{view}** [The scenario note](phase5/synthesis.md) runs from {when(info['spx_close'])} through {when(info['through'])}.",
      f"- **Three endings.** Of {k.n} "+("dates matching both losses in raw and volatility units" if main=="BOTH" else "reference dates")+
      f", {k.rebound} ended flat or higher, {k.keep_falling} ended with smaller losses and {k.much_worse} lost at least one local horizon SD. "
      f"The overall median was {symbol(k.final)}. The median low was {symbol(k.min_pct)}. [Dated paths](phase5/case_paths.html#All-1)."]
    t=get("phase5/tenor_context.csv.gz")
    t=t[t.window.eq(120)].set_index(["asset","method"])
    def move(asset,method):
        return symbol(t.at[(asset,method),"median_20_pct"]) if (asset,method) in t.index else "—"
    lines+=[f"- **The choice of resemblance matters.** For the 120-session SPX path, 20-session medians were "
           f"{move('SPX','vol')} on volatility-adjusted changes, {move('SPX','shape')} on shape and "
           f"{move('BASKET','vol')} on the six-market basket’s SPX leg. [Check nearby lengths](phase5/tenor_context.md)."]
    a=get("phase3/outcomes.csv")
    us=a[a.panel.eq("FULL")&a.asset.eq("SPX")].sort_values("rank")
    if len(us)>=2:
        examples=" and ".join(f"[{v.month}](phase3/{v.figure}) ({symbol(v.next_3m)})" for v in us.iloc[:2].itertuples())
        lines+=["- **Economy and investment.** The first two complete US equity paths in the full macro comparison were "
                +examples+" after three months. [Economic differences](phase3/macro_contrast.md) and "
                "[cash-flow comparisons](phase4/capex_charts.md) explain where the match breaks down."]
    else:
        lines+=["- **Economic evidence is incomplete.** Read the [available states](phase3/macro_state.md) and "
                "[financing comparisons](phase4/capex_charts.md) on their own clocks."]
    e=get("phase5/early_conditions.csv")
    r=e[e["sample"].eq(main)&e.day.eq(5)&e.initial_spx.eq("All")&e.flag.eq("reclaim")].iloc[0]
    lines+=[f"- **First checkpoint.** SPX stood above its five-day mean at the fifth close in {r.yes_r}/{r.n_r} recoveries and "
           f"{r.yes_fall}/{r.n_fall} negative endings. [First-week observations](phase5/early.md) separate those five sessions "
           "from the remaining move. [Public desk cross-check](phase5/desk_balance.md).","",prior.section().strip(),"",
           "## Method and coverage","",
           f"Information cutoff **{stamp:%d %B %Y, %H:%M:%S UTC}**. Use the date printed on each row. "
           "The question is which observed histories resemble this one and what came next. There is no historical forecast "
           "simulation, hypothesis test, success grade, price target or position recommendation. Selection and outcome groups "
           "are deliberately visible. A hand-picked milestone can be known only in hindsight.","",
           "[Definitions](definitions.md) · [Source spans](coverage.csv) · [Verification](checks.csv) · [Release hashes](manifest.json) · "
           "[Other methods](methods_catalogue.md)",""]
    x,y,z,b,c=tot.values()
    lines+=["|Evidence|What was compared|What to open|","|---|---|---|",
       f"|Market paths|{x['searchable']:,} of {x['inventory']:,} inventory rows have matches. {x['searched_widths']:,} asset and length pairs, "
       f"{x['full_widths']:,} with five volatility matches.|[Base markets](phase1/analogs_now.md) · [All lengths](phase1/wide/analogs_now.md) · "
       "[Overnight clocks](phase1/divergence_now.md)|",
       f"|Long history|{y['lenses']} series comparisons, {y['selections']:,} retained histories across {y['pages']:,} panels. "
       f"{y['annual_jst']} separate annual comparisons.|[Native periods](phase2/history.md) · [Annual JST](phase2/jst_world.md)|",
       f"|Economic states|{z['panels']} definitions, {z['months']} selections on {z['unique']} dates, "
       f"{z['outcomes']:,} complete market paths.|[Monthly states](phase3/macro_state.md) · [Dated inputs](phase3/state_now.csv)|",
       f"|Investment and events|{b['stories']} booms, {b['equity_clocks']} distinct equity windows and {b['anchors']} documented milestones. "
       f"{b['policy_political']:,} policy or political paths.|[Issuer comparisons](phase4/capex_comparison.md) · "
       "[Price matches](phase4/boom_paths.md) · [Event clocks](phase4/event_time.md) · [Timing cautions](phase4/event_cautions.md)|",
       f"|Synthesis|{c['daily']} references on {c['distinct']} US equity dates. {c['months']} additional monthly paths. "
       f"{c['desk_items']} public desk entries and {c['measures']} reconstructed measures. "
       f"{c['companion_paths']:,} of {c['companion_requests']:,} requests have an observed companion continuation. "
       f"[Phone edition](phase5/brief.html) with {c['phone_pages']} panels.|"
       "[Daily evidence](phase5/daily_evidence.md) · [Monthly evidence](phase5/monthly_evidence.md) · [Other markets](phase5/companions.md)|","",
       f"The large daily search evaluated {x['width_date_pairs']:,} eligible endpoint and length pairs. The three distance views "
       f"retained {x['retained_paths']:,} references. Neighbouring lengths often select the same dates. Correlation and "
       "standardised Euclidean distance are two expressions of one ranking. A broad set of comparisons can give a misleading "
       "impression of independent agreement.","","## Interpreting the scenarios","",
       f"The common SPX horizon is {info['sessions']} NYSE sessions. A loss of one trailing horizon SD equals "
       f"{info['one_horizon_sd_pct']:.2f}% at the current volatility. A fixed 5% alternative classifies {k.severe_5pct} "
       f"of these {k.n} as severe. In the main comparison {k.trough_severe} crossed their own severe threshold at a close "
       f"and {k.dipped_then_recovered} of these finished flat or up. A path low and a terminal loss answer different questions.","",
       "|Realised group|n|After 5 closes|After 20|At horizon|Lowest close|","|---|---:|---:|---:|---:|---:|"]
    for name,text in [("Rebound","Flat or higher"),("Continue","Smaller loss"),("Worse","Much worse")]:
        q=daily.loc[main,name]
        group=f"[{text}](phase5/case_paths.html#{name}-1)" if q.n else text
        lines+=["|"+group+f"|{q.n}|"+'|'.join(symbol(v) for v in (q.next_5,q.next_20,q.final,q.min_pct))+"|"]
    lines+=["","Columns are separate medians. The calendar study ends at the actual historical month-end. The daily study "
            "applies the same number of US closes to every comparison. The monthly and annual cases retain their own local assets and "
            "cannot be counted as independent short-horizon votes. [Calendar comparison](phase5/seasonal.md).","",
            "## UNFINISHED and limits",""]
    w=get("phase1/wide/coverage.csv")
    gap=w[w.matches.eq(0)]
    for group in ("FX","Rates","Equities"):
        g=gap[gap.asset_class.eq(group)]
        if not len(g):
            continue
        detail={"FX":"Missing hours break the required New York day. The separate [Friday KRW illustration](phase1/fx_continuity.md) "
                      "cannot establish a clean 60-session comparison.",
                "Rates":"Missing maturities also remove slopes and butterflies. The UK par yield and the zero-coupon nodes use different conventions.",
                "Equities":"A tracking fund has its own ticker and can differ from the index through tracking, currency, fees and dividends."}[group]
        lines+=[f"- **{group} with no qualifying daily history ({len(g)}).** "+", ".join(sorted(g.asset))+". "+detail]
    lines+=["- **Distribution limits.** ICE and Moody’s spread paths remain local. The public credit-selected charts show SPX on those dates. "
           "The [JST material](phase2/jst_sources.md) has noncommercial terms. See [credit notes](credit_notes.md).",
           "- **Historical holes.** Some early rail years predate usable share quotes. Several historical companies have isolated "
           "valuation or concentration observations. The paired concentration snapshot has no observed continuation. "
           "The [data gaps](phase4/boom_gaps.csv) and [evidence ledger](phase4/boom_evidence.csv) distinguish absent facts from zeros.",
           "- **Timing.** Revised production, credit, earnings and fiscal histories can differ from the tape at the time. Some early "
           "closes are predecessor indices or retrospectively constructed references. The desk files use observable commit clocks. "
           "See [branch gaps and stale observations](phase5/desk_state.md) and [diagnostic lags](phase5/diagnostic_now.csv).",
           "- **Updating.** Corporate statement windows, historical events and identified tariff dates are fixed source records. "
           "They require a new verified document to advance. The weekly program updates market clocks and public feeds as available. "
           "Fresh network access to all publisher exports could not be confirmed in this environment. "
           "[Source register and exact requests](sources_wanted.md).",""]
    (root/"study.md").write_text("\n".join(lines),encoding="utf-8")


def overview(work,root,stamp):
    coverage(root)
    study(root,stamp,totals(root))
    if root.resolve()!=HERE:
        shutil.copyfile(HERE/"README.md",root/"README.md")


def hashes(root,folders=None):
    # Exclude interpreter state and private scratch output irrespective of local configuration.
    found={}
    for folder in folders or (".",):
        for f in sorted((root/folder).rglob("*")):
            name=f.relative_to(root)
            if not f.is_file() or any(c.startswith(".") or c=="__pycache__" for c in name.parts):
                continue
            if name.as_posix() in ("manifest.json",) or f.suffix in (".pyc",".pyo"):
                continue
            if f.is_symlink():
                raise ValueError("Archive links are not release files")
            found[name.as_posix()]=run_current.sha(f)
    return found


def aggregate(root,verified):
    combined=[]
    extras=[]
    def append(label,check,detail,status="PASS"):
        combined.append(dict(check=check,status=status,detail=detail,source=label))
    if verified:
        for phase in PHASES:
            paths=sorted((root/phase).glob("*checks.csv"))
            if not paths:
                raise ValueError("Missing checks for "+phase)
            for f in paths:
                d=read(f)
                if not len(d):
                    raise ValueError("Empty checks for "+str(f))
                for r in d.itertuples():
                    append(f.relative_to(root).as_posix(),r.check,r.detail,r.status)
        from check_overlay_coverage import Audit
        a=Audit(root,pending_metadata=True)
        for r in a.run():
            detail=f"{r['tested']:,} comparisons."
            if r['failed_groups']:
                detail+=f" {r['failed_groups']:,} groups failed. {r['example']}"
            append("code/check_overlay_coverage.py",r["check"],detail,r["result"])
        extras={k:int(v) for k,v in a.outputs.items()}
        from check_pairs import audit as inspect_pairs
        combined.extend(inspect_pairs(root))
    else:
        append("code/run_current.py","Full refresh verification","Use --all --verify to repeat independent checks.","NOT RUN")
    for folder in ("phase1","phase1/wide"):
        m=json.loads((root/folder/"manifest.json").read_text())
        wrong=[name for name,digest in m["outputs"].items() if run_current.sha(root/folder/name)!=digest]
        if wrong:
            raise ValueError("Daily manifest mismatch "+str(wrong))
        append(folder+"/manifest.json","Rendered file hashes",f"{len(m['outputs']):,} public artifacts.")
    return combined,dict(extras)


def compare(first,other):
    """Refuse to certify differing files, even when the displayed numbers agree."""
    if first.resolve()==other.resolve():
        raise ValueError("Supply two separate builds")
    a=hashes(first,PHASES)
    b=hashes(other,PHASES)
    bad=[f for f in sorted(a.keys()|b.keys()) if a.get(f)!=b.get(f)]
    if bad:
        raise ValueError("Different phase outputs. "+", ".join(bad[:15]))
    return len(a),hashlib.sha256(json.dumps(a,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def finish(work,root,stamp,verified,twin=None,capture_checks=False):
    """Index the release after all tables, chart books and checks have finished."""
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    combined,vis=aggregate(root,verified)
    if capture_checks:
        if not verified:
            raise ValueError("Run full verification before the capture checks")
        import check_capture
        combined.extend(check_capture.run(work,root))
    if twin:
        count,token=compare(root,twin)
        combined.append(dict(source="code/release.py",check="Two complete builds",status="PASS",
                      detail=f"{count:,} identical files across five phase folders. SHA-256 of the sorted digest map {token}."))
    checks=pd.DataFrame(combined)
    checks.to_csv(root/"checks.csv",index=False)
    fail=checks[checks.status.eq("FAIL")]
    if len(fail):
        raise ValueError("Release checks failed. "+fail[["check","detail"]].to_string(index=False)[:950])
    book=json.loads((root/"phase5/clock.json").read_text())
    docs=hashes(root)
    critical=("definitions.md","methods_catalogue.md","code/run_current.py","study.md","README.md")
    for key in critical:
        if key not in docs:
            raise ValueError("Incomplete release. Missing "+key)
    staged=json.loads((work/"staged/receipt.json").read_text())
    data=dict(as_of_utc=stamp.isoformat(),last_spx=book["spx_close"],through=book["through"],
              sessions=book["sessions"],seed=run_current.SEED,repository_base=BASE,
              c01=run_current.C01,public_history_commit=staged["commit"],
              purpose="Descriptive comparison of the current snapshot. No forecasting or testing grid.",
              method_fingerprints={k:docs[k] for k in critical[:3]},
              counts=totals(root),verification=checks.status.value_counts().to_dict(),visual_audit=vis,
              artifact_count_excluding_manifest=len(docs),outputs=docs)
    (root/"manifest.json").write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print("Release",len(docs),"files hashed.",data["verification"],flush=True)


def verify_public(root):
    data=json.loads((root/"manifest.json").read_text())
    got=hashes(root)
    bad=[key for key in sorted(data["outputs"].keys()|got.keys()) if data["outputs"].get(key)!=got.get(key)]
    if bad:
        raise ValueError("Different or missing artifacts. "+", ".join(bad[:20]))
    if data["counts"]!=totals(root):
        raise ValueError("Recomputed counts differ")
    print("Verified",len(got),"public files and all five count registers.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,help="Completed verified capture. Without --work only hashes are checked.")
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--twin",type=Path,help="Another complete build from the same raw responses.")
    p.add_argument("--capture-checks",action="store_true",
                   help="Original capture only. Exercise offline source and calendar rollover fixtures.")
    a=p.parse_args()
    if not a.work and (a.twin or a.capture_checks):
        p.error("Recomparing builds or initial inputs requires --work")
    if a.work:
        w=a.work.resolve()
        r=a.root.resolve()
        t=pd.Timestamp((w/"core/as_of.txt").read_text().strip())
        if pd.Timestamp(json.loads((r/"phase5/clock.json").read_text())["as_of_utc"])!=t:
            raise ValueError("Different release date")
        import source_limits,refresh_phases
        refresh_phases.supporting_files(r)
        source_limits.build(w,r,t)
        overview(w,r,t)
        finish(w,r,t,True,a.twin,a.capture_checks)
    verify_public(a.root)
