"""Independent checks on the frozen decisions, dates, statistical family and CSV interface."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from xml.etree import ElementTree

import numpy as np
import pandas as pd

from cascade import read
from design import ASOF, I, LABEL, MONTH, ROOT, RULES, T
from lean_engine import Rule, walk
from run_lean import compute, explain, overlay, template

PINS={
    "code/lean_engine.py":"45bd515a266f318f4456e227e78cc348c89bc468b9904f45ccbfda0aafd9086b",
    "code/design.py":"5bfe5bd06840556bcc1d99578574fce273fd8ccacd46876f92156450567e2f0d",
    "code/score.py":"66c41c6ea6011d4c3f41d9ee14e738808782db235d2a6c72f984d93412cc6c6e",
    "code/features.py":"0fdcc65e870f9f38b2349e433bb3ccf7d2e1181adff1d34ff71ee9d5ba9ffcbb",
    "frozen.md":"83fcec57d360d614c84e24ac417ef1a5ed60727a78cc49875499e14878105794",
    "inputs/events.csv":"b7934efc56adc5d2555f8ec4fe88854291222e3ea1b2e45728b6d6e14dd1291f"
}
TASK="astra_tasks/C45_europe_asia_leans_2026-12-27.md"
TASK_HASH="9228d5745f43144f4b663f1e9f1c328c27978eafaf31d147db4d05116782d9ae"


def close(a,b):
    np.testing.assert_allclose(a,b,rtol=2e-9,atol=2e-9,equal_nan=True)


def source_checks():
    for item,digest in PINS.items():
        assert hashlib.sha256((ROOT/item).read_bytes()).hexdigest()==digest,item
    task=ROOT.parents[1]/TASK
    if task.exists():
        assert hashlib.sha256(task.read_bytes()).hexdigest()==TASK_HASH
    receipts=read("sources",I)
    assert receipts.file.is_unique and receipts.sha256.str.fullmatch("[0-9a-f]{64}").all()
    ev=read("events",I)
    assert not ev.duplicated(["release","period"]).any()
    current=ev[ev.time_utc>ASOF].set_index("release")
    assert len(current)==14 and current.actual.isna().all()
    assert current.period.to_dict()==MONTH
    schedule=read("calendar").set_index("release").loc[list(LABEL)]
    assert schedule.time_utc.equals(current.reindex(schedule.index).time_utc)
    assert schedule.snapshot_utc.le(ASOF).all()
    close(current.loc[list(LABEL)].consensus,schedule.consensus)
    assert set(schedule[schedule.clock_conflict].index)=={"id","th"}
    assert set(schedule[schedule.consensus.notna()].index)=={"ea","ec","es","fr","de","cn","th"}
    assert schedule.time_utc.is_monotonic_increasing
    assert read("schedule_audit").set_index("release").loc["nfp","selected_utc"]==schedule.at["ca","time_utc"]
    assert ev.loc[(ev.release=="ca")&(ev.period=="2014-07"),"actual"].item()==.2
    c=read("coverage").query("part=='all scored years'")
    assert c.actuals.sum()==2384 and c.surveys.sum()==2287
    assert c.surveys.eq(c.above+c.below+c.on_survey).all()
    polls=read("poll_windows")
    assert ((polls.before_utc<pd.to_datetime(polls.start,utc=True))&
            (polls.after_utc>pd.to_datetime(polls.end,utc=True))&
            (polls.after_utc<polls.time_utc)).all()
    a=read("survey_days").query("window=='last leader' and release=='ea'")
    assert (len(a),a.any_net.sum(),a.lean.ne(0).sum(),a.hit_all.sum())==(22,3,10,4)
    assert a[a.lean.ne(0)].exact_all.sum()==6
    print("Source pins, 14 clocks, 2,287 poll pairs and same-provider windows verified.")


def clocks_and_scores():
    f=read("panel")
    c=read("clocks")
    assert (c.time_utc<c.target_utc).all() and c.time_utc.le(ASOF).all()
    assert not c.duplicated(["release","period","series","model"]).any()
    assert not c.series.eq("nfp_earlier").any()
    assert not f.duplicated(["release","model","period","run"]).any()
    assert not ((f.run=="ex2020_21")&f.year.isin([2020,2021])).any()
    assert (f[f.time_utc>ASOF].actual.isna()).all()
    assert (f.last_input_utc.isna()|((f.last_input_utc<f.time_utc)&(f.last_input_utc<=ASOF))).all()
    assert not f.loc[~f.ready,"lean"].ne(0).any()
    assert f[f.model=="unbiased"].correction.eq(0).all()
    close(f.surprise,f.actual-f.consensus)
    active=f.ready&f.raw.abs().gt(.5*f.rule_sd)
    close(f.lean,np.sign(f.raw.where(active,0)))
    close(f.correction,f.raw.where(active,0))
    p=f[(f.run=="all")&f.reference].set_index(["release","period"])
    assert p.index.is_unique and len(p)==len(read("events",I))
    for k,r in RULES.items():
        assert 1<=len(r)<=3 and p.loc[k].model.eq(r[0].name).all()
    # Prior raw SD and directional calibration, recomputed independently
    # from the published audit ledger in strict chronological order.
    groups=["release","model","run"]
    for keys,g in f.groupby(groups):
        assert g.time_utc.is_monotonic_increasing
        x=g.raw.dropna()
        sd=x.rolling(60,min_periods=6).std().reindex(g.index).ffill().shift()
        close(sd,g.rule_sd)
        for side in (-1,1):
            s=g[g.lean.eq(side)]
            if not len(s):continue
            n=s.surprise.notna().astype(int).cumsum().shift(fill_value=0)
            win=(side*s.surprise>0).astype(int).cumsum().shift(fill_value=0)
            close(s.p,(win+1)/(n+2))
            assert s.prior_calls.eq(n).all()
    scores=read("scores").set_index(groups+["part","side"])
    assert scores.index.is_unique and len(scores)==9*f.groupby(groups).ngroups
    for keys,g in f.groupby(groups):
        valid=g[g.ready&g.surprise.notna()&g.year.between(2010,2026)]
        for part,x in [("full",valid),("2010-18",valid[valid.year<=2018]),("2019-26",valid[valid.year>=2019])]:
            for label,a in [("both",x),("above",x[x.lean==1]),("below",x[x.lean==-1])]:
                v=scores.loc[keys+(part,label)]
                y=a[a.lean.ne(0)]
                aligned=y.lean*y.surprise
                big=y.surprise.abs().ge(y.sd)
                expected=[len(a),len(y),(aligned>0).sum(),(aligned<0).sum(),(aligned==0).sum(),
                          (y.surprise>0).sum(),(y.surprise<0).sum(),((aligned>0)&big).sum(),
                          ((aligned<0)&big).sum(),a.surprise.abs().mean(),
                          (a.surprise-a.correction).abs().mean(),((y.p-aligned.gt(0).astype(int))**2).mean()]
                observed=[v.eligible,v.n,v.hits,v.wrong,v.ties,v.always_above,v.always_below,
                          v.big_right,v.big_wrong,v.mae_base,v.mae_adjusted,v.brier]
                close(observed,expected)
    print(f"{len(c):,} input clocks and {len(scores):,} scores verified from {len(f):,} walk rows.")


def post_country_checks():
    # Recreate the final timestamp from the source observations, independently
    # of the paired-poll selection and the output of poll_snapshots.
    dates=read("post_country_dates")
    assert (dates.last_input_utc<dates.latest_observed_utc).all()
    assert (dates.latest_observed_utc<dates.time_utc).all()
    polls=pd.concat([read("poll_vintages",I),read("euro_poll_vintages",I)])
    obs=polls[polls.actual.isna()&polls.consensus.notna()&(polls.observed_utc<polls.time_utc)]
    panel=read("panel").query("run=='all' and model=='three' and ready and year>=2010")
    keys=["release","time_utc"]
    linked=obs.merge(panel[keys+["last_input_utc","correction"]],on=keys,validate="m:1")
    last=linked[linked.observed_utc>linked.last_input_utc].sort_values("observed_utc").drop_duplicates(keys,keep="last")
    d=dates.merge(last[keys+["observed_utc","consensus","correction"]],on=keys,validate="1:1",suffixes=("","_walk"))
    assert len(d)==len(dates)==len(last)==48
    assert d.latest_observed_utc.eq(d.observed_utc).all()
    close(d.observed_poll,d.consensus)
    close(d.correction,d.correction_walk)
    close(d.observed_error,d.actual-d.consensus)
    close(d.saving,d.observed_error.abs()-(d.observed_error-d.correction).abs())
    summary=read("post_country_summary")
    assert len(summary)==48
    for r in summary.itertuples():
        x=d[d.release==r.release]
        if r.sample=="paired last leader":x=x[x.paired_last]
        if r.sample=="paired full sequence":x=x[x.paired_sequence]
        if r.subset=="called":x=x[x.lean!=0]
        elif r.subset in ("above","below"):x=x[x.lean=={"above":1,"below":-1}[r.subset]]
        e=(x.actual-x[r.benchmark+"_poll"]).round(9)
        correct=e*x.lean
        gain=e.abs()-(e-x.correction).abs()
        loo=[gain.drop(i).mean() for i in gain.index] if len(gain)>1 else [np.nan]
        close([r.n,r.calls,r.hits,r.wrong,r.exact,r.mae_poll,r.mae_adjusted,r.saving,
               r.min_saving_leave_one_out,r.max_saving_leave_one_out],
              [len(x),x.lean.ne(0).sum(),correct.gt(0).sum(),correct.lt(0).sum(),
               (x.lean.ne(0)&e.eq(0)).sum(),e.abs().mean(),(e-x.correction).abs().mean(),
               gain.mean(),min(loo),max(loo)])
    print("All post-country quotes, 24 headline and core dates, paired subsets and MAE sensitivities verified.")


def family():
    fam=read("placebo")
    assert fam.draws.eq(10000).all() and fam.p_shuffle.between(1/10001-1e-12,1).all()
    assert fam.n.eq(fam.hits+fam.wrong+fam.ties).all()
    ordered=fam.sort_values("p_shuffle")
    m=len(fam)
    raw=m*ordered.p_shuffle.to_numpy()/np.arange(1,m+1)
    q=np.minimum(1,np.minimum.accumulate(raw[::-1])[::-1])
    close(q,ordered.q)
    assert (ordered.pass_10pct==(q<=.10)).all()
    grades=read("grades")
    tests=fam.query("case=='full'").set_index(["release","model"])
    a=[]
    for v in grades.itertuples():
        if v.n:
            test=tests.loc[v.release,v.model]
            assert (test.n,test.hits)==(v.n,v.hits)
            close(v.q,test.q)
        if not v.n: expected="C"
        elif v.wrong>v.hits:expected="D"
        elif v.n<20 or min(v.early_n,v.late_n)<5:expected="C"
        else:expected="CBA"[int(v.early_gain>0 and v.late_gain>0)+int(v.q<=.10)]
        assert expected==v.grade,(v.release,v.model)
        if expected=="A" and RULES[v.release][0].name==v.model:a.append(v.release)
    assert set(a)=={"ea","ec","th","ph"}
    small=read("thin_cases")
    for v in fam[fam.thin|(fam.model=="unbiased")].itertuples():
        rows=small[(small.release==v.release)&(small.model==v.model)&(small.case==v.case)]
        assert len(rows)==v.n and rows.outcome.eq("right").sum()==v.hits
    b=read("breaks").query("broke")
    dates=read("break_dates").groupby(["release","model","side"]).size()
    for r in b.itertuples():
        assert dates.loc[r.release,r.model,r.side]==r.early_n+r.late_n
    print(f"One BH family of {m}, {int((q<=.1).sum())} passing tests, all grades, thin dates and breaks verified.")


def fixture():
    # 17 direct raw observations with mean 0 and exactly unit sample SD.
    # A raw gap of 0.5 must abstain. Equality of clocks is never early.
    dt=pd.date_range("2011-01-01",periods=18,freq="MS",tz="UTC")
    periods=dt.strftime("%Y-%m")
    t=pd.DataFrame(dict(release="fixture",period=periods,time_utc=dt,actual=[1,-1]*9,consensus=0.))
    x=pd.DataFrame(dict(series="x",period=periods,time_utc=dt-pd.Timedelta(hours=2),
                        actual=[4.,-4.]*8+[0.,2.],consensus=0.))
    def last():
        out,_=walk(t,x,[Rule("gap","direct",("x",))],as_of=dt[-1]-pd.Timedelta(seconds=1))
        return out[out.model=="gap"].iloc[-1]
    r=last()
    assert r.ready and r.rule_sd==1 and r.raw==.5 and r.lean==0 and pd.isna(r.actual)
    x.loc[17,"actual"]=2.0001
    assert last().lean==1
    x.loc[17,"time_utc"]=dt[-1]
    assert not last().ready
    print("Strict half-SD and same-minute exclusions verified.")


def invalid(d,pattern,**kwargs):
    try:overlay(d,**kwargs)
    except ValueError as exc:
        assert pattern in str(exc),exc
        return
    raise AssertionError("Accepted invalid input "+pattern)


def updater_checks():
    u=pd.read_csv(I/"update.csv")
    assert (I/"update.csv").read_text()==template().to_csv(index=False,float_format="%.13g",lineterminator="\n")
    now=compute(u)
    published=json.loads((ROOT/"leans.json").read_text())
    assert now==published
    assert [x["release"] for x in now]==list(LABEL)
    assert all(x["p"] is None and x["lean"] in ("none","not tested") and x["status"]=="pending" for x in now)
    def change(**patch):
        h=u.copy()
        for s,fields in patch.items():
            for name,x in fields.items():h.loc[h.series==s,name]=x
        return h
    invalid(change(es=dict(actual=3.9)),"has not printed")
    invalid(change(es=dict(units="k")),"Unit mismatch")
    invalid(change(es=dict(period="2025-12")),"Unexpected series")
    invalid(change(es=dict(consensus=3.9)),"survey observation time")
    invalid(change(es=dict(poll_utc="2026-12-30T08:00:00Z")),"survey must")
    invalid(change(es=dict(poll_utc="2026-12-25T00:00:00")),"timezone")
    invalid(change(es=dict(actual=np.inf)),"Nonfinite")
    invalid(change(es=dict(time_utc=np.nan,consensus=np.nan)),"release time")
    invalid(u.drop(columns=["high"]),"Missing update columns")
    invalid(change(ph_mid=dict(low=8,high=7,time_utc="2026-12-31T00:00:00Z")),"low < high",scenario=True)
    invalid(change(ph_mid=dict(actual=7.7,time_utc="2026-12-31T00:00:00Z")),"low < high",scenario=True)
    invalid(change(ph_mid=dict(low=7.2,time_utc="2026-12-31T00:00:00Z")),"low < high",scenario=True)
    invalid(change(ph_mid=dict(low=7.2,high=8.2,time_utc="2026-12-31T00:00:00Z")),"Supply a source")
    assert overlay(template())[1]==ASOF
    invalid(pd.concat([u,u.head(1)]),"Duplicate")
    def euro(**prints):
        v=change(**{k:dict(actual=x) for k,x in prints.items()})
        return compute(v,scenario=True,keys=["ea","ec"])
    for x in euro(es=3.9,fr=3.1):
        assert x["lean"]=="none" and x["update_detail"]["pending"]==["de"]
        assert x["update_detail"]["de_for_above_min"]=={"ea":2.9,"ec":3.0}[x["release"]]
    for x in euro(es=3.8,fr=3.,de=3.):assert x["lean"]=="none" and x["p"] is None
    h,c=euro(es=3.9,fr=3.1,de=3.1)
    assert h["lean"]==c["lean"]=="above"
    close([h["p"],c["p"]],[25/36,18/34])
    h,c=euro(es=3.7,fr=2.9,de=2.5)
    assert h["lean"]=="below" and c["lean"]=="none"
    close(h["p"],20/38)
    h,c=euro(es=3.7,fr=2.9,de=2.4)
    assert c["lean"]=="below"
    close(c["p"],17/33)
    # An updated national poll must change the national innovation. A release
    # simultaneous with the target must never enter, even in a stress test.
    v=change(es=dict(actual=3.9,consensus=3.9,poll_utc="2026-12-29T07:00:00Z"),
             fr=dict(actual=2.9),de=dict(actual=3.2),it=dict(actual=6.,consensus=2.,
             poll_utc="2027-01-04T08:00:00Z",time_utc="2027-01-06T10:00:00Z"))
    x=compute(v,scenario=True,keys=["ea"])[0]
    assert x["lean"]=="above" and x["scenario"]
    assert all(i["series"]!="it_news" for r in x["rules"] for i in r["inputs"])
    assert [i["value"] for i in x["inputs"] if i["series"]=="es_news"]==[0]
    # A timely band and poll are both necessary. Ranges below and above
    # the direct gate, plus missing poll and contemporaneous band.
    for low,high,poll,when,answer in [
        (7.2,8.2,7.6,"2026-12-30T04:00:00Z","above"),
        (7.2,8.2,7.8,"2026-12-30T04:00:00Z","below"),
        (7.2,8.2,7.65,"2026-12-30T04:00:00Z","none"),
        (7.2,8.2,np.nan,"2026-12-30T04:00:00Z","not tested"),
        (7.2,8.2,7.8,"2027-01-05T01:00:00Z","none")]:
        v=change(ph_mid=dict(low=low,high=high,time_utc=when),
                 ph=dict(consensus=poll,poll_utc="2027-01-04T04:00:00Z",source="fixture"))
        r=compute(v,scenario=True,keys=["ph"])[0]
        assert r["lean"]==answer,(poll,when,r)
    states=read("states",I)
    deltas={r.series:dict(actual=r.actual+.5) for r in states[states.period=="2026-11"].itertuples()}
    de=compute(change(**deltas),scenario=True,keys=["de"])[0]
    assert de["lean"]=="none" and de["rules"][0]["mechanical"]=="above"
    assert de["update_detail"]["supplied_triplets"]["above"]==35
    print("14-row JSON replay, malformed and late inputs, conditional euro, BSP and Länder updates verified.")


def all_grid():
    t=read("triggers")
    ev=read("events",I)
    st=read("states",I)
    grid=read("euro_grid")
    assert len(grid)==242 and not grid.duplicated(["release","es","fr"]).any()
    for v in grid.itertuples():
        rule={"inputs":[{"series":"es_news","value":v.es_news},{"series":"fr_news","value":v.fr_news}]}
        row=ev[(ev.release==v.release)&(ev.period==MONTH[v.release])].iloc[0]
        detail=explain(v.release,row,rule,ev,st,t,ASOF)
        for col in ["de_for_below_max","de_for_above_min"]:
            value=detail[col]
            assert (value is None and pd.isna(getattr(v,col))) or value==getattr(v,col)
    print("All 242 euro threshold combinations agree with the interactive calculation.")


def documents():
    for fname in ["README","completeness","verdict","frozen","markets","asia","europe","scorecard","exceptions","brief","pricing"]:
        p=ROOT/(fname+".md")
        s=p.read_text()
        for link in re.findall(r'\]\(([^)]+)\)',s):
            if link.startswith(("http://","https://","#")):continue
            target=(p.parent/link.split("#",1)[0]).resolve()
            if not (ROOT.parents[1]/TASK).exists() and link.startswith("../../"):continue
            assert target.is_file(),(p,link)
    for file in (ROOT/"figures").glob("*.svg"):
        ElementTree.parse(file)
    records=json.loads((ROOT/"codex_research.json").read_text())
    assert len(records)==14
    for d in records:
        assert set("topic headline n base_rate caveat assets as_of grade why_rejected".split())<=set(d)
    for d in json.loads((ROOT/"leans.json").read_text()):
        assert set("release time_utc consensus lean p n hits grade market inputs as_of".split())<=set(d)
        assert pd.Timestamp(d["as_of"])==ASOF
    print("Local Markdown links, charts and required fields verified.")


def main():
    if not __debug__:raise SystemExit("Checks require assertions enabled")
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-only",action="store_true",help="skip local document links")
    args=ap.parse_args()
    source_checks()
    clocks_and_scores()
    post_country_checks()
    family()
    fixture()
    all_grid()
    updater_checks()
    if not args.data_only:documents()


if __name__=="__main__":
    main()
