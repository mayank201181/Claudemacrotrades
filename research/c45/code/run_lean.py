"""Replay the frozen C45 decision with a CSV of poll updates and first prints.

Run from research/c45. Rows not edited retain the published calendar. Use
--scenario to stress hypothetical prints. A scenario never changes the files.
"""
from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from calendars import STATES
from design import ASOF, I, LABEL, MONTH, RULES, T, UNITS, save
from features import available, source_data
from score import walk_one

OTHERS = ("nbs", "nfp", "it", "selling")
AUX = ("cn_orders_first", "cn_epmi", "ph_mid")
DIRECTIONS = {1: "above", -1: "below", 0: "none"}
PROVIDERS = {"tv.csv":"TradingView","tvall.json":"TradingView","mfb.json":"Myfxbook",
             "next.json":"Project calendar","fxs.json":"FXStreet","fflive.json":"ForexFactory"}


def utc(s):
    t = pd.Timestamp(s)
    if pd.isna(t) or t.tzinfo is None:
        raise ValueError(f"Use a timezone on {s}")
    return t.tz_convert("UTC")


def iso(t):
    return utc(t).isoformat().replace("+00:00", "Z")


def template():
    cal = pd.read_csv(T/"calendar.csv")
    rows = []
    for v in cal.itertuples():
        rows.append((v.release, v.period, iso(v.time_utc), v.consensus,
                     v.snapshot_utc if pd.notna(v.consensus) else "", v.units, v.poll_source))
    for state in STATES:
        rows.append(("state_"+state, "2026-12", "2027-01-05T09:00:00Z", None, "", "% y/y", "tv.csv"))
    rows += [
        ("nfp","2026-12","2027-01-08T13:30:00Z",70,"2026-12-26T20:53:46Z","k","tvall.json"),
        ("selling","2026-12","2027-01-07T10:00:00Z",None,"","balance","tv.csv"),
        ("it","2026-12","",None,"","% y/y","supply verified time"),
        ("cn_orders_first","2026-12","",None,"","index","supply actual time"),
        ("cn_epmi","2026-12","",None,"","index","supply actual time"),
        ("ph_mid","2026-12","",None,"","% y/y","BSP range, fill low and high")
    ]
    d = pd.DataFrame(rows,columns=["series","period","time_utc","consensus","poll_utc","units","source"])
    for f in ["actual","low","high"]:
        d[f] = np.nan
    return d[["series","period","time_utc","actual","consensus","poll_utc","low","high","units","source"]]


def overlay(updates, *, as_of=ASOF, scenario=False):
    cut = utc(as_of)
    if cut < ASOF:
        raise ValueError("This release packet supports only updates from the published cutoff onward")
    if not scenario and cut > pd.Timestamp.now(tz="UTC") + pd.Timedelta(minutes=1):
        raise ValueError("For a future as-of use --scenario")
    form = template()
    absent = set(form.columns)-set(updates.columns)
    if absent:
        raise ValueError("Missing update columns: "+", ".join(sorted(absent)))
    defaults = form.set_index("series")
    if updates.series.duplicated().any():
        raise ValueError("Duplicate update key")
    data = list(source_data())
    for v in updates.itertuples():
        s = v.series
        if s not in defaults.index or v.period != defaults.at[s,"period"]:
            raise ValueError(f"Unexpected series or reference period {s} {v.period}")
        if v.units != defaults.at[s,"units"]:
            raise ValueError(f"Unit mismatch for {s}")
        vals = [v.actual, v.consensus, v.low, v.high]
        if any(not math.isfinite(float(x)) for x in vals if pd.notna(x)):
            raise ValueError(f"Nonfinite input for {s}")
        if pd.isna(v.time_utc) or not str(v.time_utc).strip():
            if s in AUX+OTHERS and s!="nbs" and all(pd.isna(x) for x in vals):
                continue
            raise ValueError(f"Supply a release time for {s}")
        when = utc(v.time_utc)
        if when <= ASOF:
            raise ValueError(f"{s} release cannot predate this packet")
        actual = v.actual
        named_source = pd.notna(v.source) and str(v.source).strip().lower() not in ("none","")
        if s in ("it", *AUX) and v.source==defaults.at[s,"source"]:
            named_source = False  # The instructions on a blank form are not a citation.
        if pd.notna(v.consensus) and not scenario and v.consensus!=defaults.at[s,"consensus"]:
            if not named_source:
                raise ValueError(f"Supply a dated source for {s}")
        if s=="ph_mid" and any(pd.notna(x) for x in [actual,v.low,v.high]):
            if pd.notna(actual) or pd.isna(v.low) or pd.isna(v.high) or not v.low < v.high:
                raise ValueError("BSP requires low < high, with actual left blank")
            actual = (v.low+v.high)/2
        elif pd.notna(v.low) or pd.notna(v.high):
            raise ValueError("Range reserved for BSP")
        if pd.notna(v.consensus):
            if s not in LABEL and s not in OTHERS:
                raise ValueError(f"{s} is an input, not a surveyed target")
            polled = utc(v.poll_utc)
            if polled >= when or (not scenario and polled > cut):
                raise ValueError(f"{s} survey must be observed before the release and by the as-of")
            if scenario:
                cut = max(cut, polled)
            if v.consensus != defaults.at[s,"consensus"] and not scenario and polled <= ASOF:
                raise ValueError(f"Supply the new {s} survey observation time")
        if pd.notna(actual) and not scenario and not named_source:
            raise ValueError(f"Supply a source for the {s} observation")
        if pd.notna(actual) and when>cut:
            if not scenario:
                raise ValueError(f"{s} has not printed as of {cut}")
            cut = when
        if pd.isna(actual) and s not in LABEL and s!="nbs":
            continue
        i = 0 if s in LABEL else 1 if s in OTHERS else 3 if s in AUX else 2
        key = "release" if i==0 else "series"
        frame = data[i]
        same = (frame[key]==s)&(frame.period==v.period)
        row = {key:s, "period":v.period,"time_utc":when,"actual":actual,"consensus":v.consensus,
               "source":str(v.source) if pd.notna(v.source) else "CSV update"}
        if i==2:
            row["state"]=s[6:]
        if i==3:
            row["vintage"]="first"
        else:
            row.update(origin="update.csv",market_ok=1,label=s)
        data[i]=pd.concat([frame[~same],pd.DataFrame([row])],ignore_index=True)
    return data,cut


def number(x):
    return None if pd.isna(x) else round(float(x),9)


def stats():
    grades=pd.read_csv(T/"grades.csv").set_index(["release","model"])
    s=pd.read_csv(T/"scores.csv")
    scores=s[(s.run=="all")&(s.part=="full")].set_index(["release","model","side"])
    m=pd.read_csv(T/"market_brief.csv").set_index(["release","model"])
    return grades,scores,m


def explain(k,row,rule,events,states,thresholds,cut):
    """Translate, without changing, the frozen gate into observable inputs."""
    tr=thresholds[(thresholds.release==k)&thresholds.reference]
    if tr.empty:
        return None
    t=tr.iloc[0]
    if k in ("ea","ec"):
        # Always recompute the national errors against the user's own updates.
        # Until DE prints, stress its reported tenth, holding unprinted ES/FR
        # at their surveys. No missing print is fed into the decision itself.
        observed={r["series"]:r["value"] for r in rule["inputs"]}
        pending=[s[:2] for s in tr.series if s not in observed]
        gate=3*t.required_mean_z
        v=dict(pending=pending,gate_sum_z=number(gate))
        if not pending:
            strength=sum(r["component"] for r in rule["inputs"])
            v.update(sum_z=number(strength),text=f"All three known. Sum {strength:+.4f}, strict gate ±{gate:.4f}.")
            return v
        leaders=events[(events.release.isin(["es","fr","de"]))&(events.period==MONTH[k])].set_index("release")
        if leaders.consensus.isna().any() or (leaders.time_utc>=row.time_utc).any():
            v.update(text="A national poll is missing or the release sequence is invalid. No conditional threshold.")
            return v
        if "de" not in pending:
            v.update(text="Waiting for "+", ".join(pending)+". Enter each dated print against its own poll.")
            return v
        p=leaders.at["de","consensus"]
        # Clipping makes more distant German prints equivalent to the endpoints.
        de=np.arange(math.floor(10*p)-60,math.ceil(10*p)+61)/10
        z=np.zeros_like(de)
        for w in tr.itertuples():
            error=de-p if w.series=="de_news" else observed.get(w.series,0.)
            z+=np.clip((error-w.prior_mean)/w.prior_sd,-3,3)
        low=de[z < -gate]
        high=de[z > gate]
        a=number(low.max()) if low.size else None
        b=number(high.min()) if high.size else None
        assumed=[s for s in pending if s!="de"]
        label="Assume "+", ".join(assumed)+" on poll. " if assumed else ""
        below=f"≤{a:.1f}" if a is not None else "unreachable"
        above=f"≥{b:.1f}" if b is not None else "unreachable"
        v.update(assumed_on_poll=assumed,de_poll=number(p),de_for_below_max=a,de_for_above_min=b,
                 text=label+f"German print for downside {below}, upside {above}. Thresholds only.")
        return v
    if k=="de" and pd.notna(row.consensus):
        h=states[(states.period==MONTH[k])&states.actual.notna()&states.time_utc.le(cut)
                 &states.time_utc.lt(row.time_utc)].sort_values(["time_utc","state"])
        previous=states[states.period=="2026-11"].set_index("state").actual
        prev_national=events.loc[(events.release=="de")&(events.period=="2026-11"),"actual"].item()
        a=row.consensus-prev_national-t.direct_gap
        b=row.consensus-prev_national+t.direct_gap
        text=f"Diagnostic only. State mean change <{a:+.4f} or >{b:+.4f} pp. Received {len(h)}."
        detail=dict(change_low=number(a),change_high=number(b),received_states=len(h),text=text)
        if len(h)>=3:
            when=h.time_utc.iloc[2]
            earlier=h.loc[h.time_utc<when,"state"].tolist()
            tied=h.loc[h.time_utc==when,"state"].tolist()
            obs=h.set_index("state").actual
            sides=[]
            for names in combinations(tied,3-len(earlier)):
                subset=earlier+list(names)
                if not set(subset)<=set(previous.index):continue
                gap=(obs[subset]-previous[subset]).mean()+prev_national-row.consensus
                sides.append(int(np.sign(gap)) if abs(gap)>t.direct_gap else 0)
            counts={DIRECTIONS[d]:sides.count(d) for d in (-1,0,1)}
            detail.update(supplied_triplets=counts,boundary_utc=iso(when),
                          text=text+f" Among supplied triplets {counts['below']} below, {counts['none']} inside, {counts['above']} above.")
        return detail
    if k=="ph":
        return dict(gap=number(t.direct_gap),text=f"Require a dated BSP midpoint and survey more than {t.direct_gap:.5f} pp apart.")
    if k=="th":
        return dict(low=number(t.single_input_low),high=number(t.single_input_high),
                    text=f"Closed oil window {t.available:+.3f}%, gate <{t.single_input_low:+.3f}% or >{t.single_input_high:+.3f}%.")
    return None


def compute(updates, *, as_of=ASOF, scenario=False, keys=tuple(LABEL)):
    (events,ind,states,extras),cut=overlay(updates,as_of=as_of,scenario=scenario)
    features,_=available(events,ind,states,extras,cut=cut)
    grades,scores,markets=stats()
    out=[]
    thresholds=pd.read_csv(T/"triggers.csv")
    live=pd.read_csv(T/"calendar.csv").set_index("release")
    checks=pd.read_csv(T/"calendar_checks.csv")
    for k in keys:
        panel,ledger=walk_one(k,events,features,cut=cut)
        ref=RULES[k][0].name
        current=panel[panel.period==MONTH[k]].set_index("model")
        row=current.loc[ref]
        rules=[]
        for r in [x.name for x in RULES[k]]+["repeat"]:
            v=current.loc[r]
            c=ledger[(ledger.period==MONTH[k])&(ledger.model==r)]
            inputs=[dict(series=i.series,time_utc=iso(i.time_utc),value=number(i.actual),
                         actual=number(i.actual),consensus=number(i.consensus),component=number(i.component),source=i.source,vintage=i.vintage)
                    for i in c.sort_values(["series"]).itertuples()]
            rules.append(dict(model=r,grade=grades.at[(k,r),"grade"],ready=bool(v.ready),
                              raw=number(v.raw),gate=number(.5*v.rule_sd),mechanical=DIRECTIONS[v.lean],
                              inputs=inputs))
        released=pd.notna(row.actual)
        missing=pd.isna(row.consensus)
        passed=rules[0]["grade"]=="A" and row.lean!=0 and not missing
        lean="not tested" if missing else DIRECTIONS[row.lean] if passed else "none"
        side=lean if passed else "both"
        h=scores.loc[(k,ref,side)]
        m=markets.loc[(k,ref)]
        market={col:(str(m[col]) if col in ["asset","unit","horizon"] else number(m[col]))
                for col in ["asset","unit","horizon","right_n","right_med","wrong_n","wrong_med",
                            "tie_n","tie_med","ordinary_n","ordinary_abs","pre_n","pre_aligned","hour_n",
                            "prior_hour_aligned","priced_med","unpriced_med"]}
        reason=("no survey" if missing else "reference below A" if rules[0]["grade"]!="A"
                else "waiting for input or history" if not row.ready else "below gate" if not passed
                else "A and beyond gate")
        v=updates[updates.series==k]
        poll=v.iloc[0] if len(v) else template().set_index("series").loc[k]
        market["polarity"]=1
        market["basis"]="Oriented FX log bp, positive in call direction. Ordinary figure is absolute."
        market["sample"]="both directions, fixed historical mechanical calls"
        snapshots=[dict(file=x.file,source=PROVIDERS.get(x.file,x.file),
                        time_utc=iso(x.time_utc),value=number(x.consensus),
                        previous=number(x.previous),snapshot_utc=iso(x.snapshot_utc))
                   for x in checks[checks.release==k].itertuples()]
        printed=live.loc[k]
        detail=explain(k,row,rules[0],events,states,thresholds,cut)
        source=None if missing else ("scenario" if pd.isna(poll.source) or poll.source=="none" else str(poll.source))
        out.append(dict(release=k,name=LABEL[k],period=MONTH[k],time_utc=iso(row.time_utc),
                        time_sgt=row.time_utc.tz_convert("Asia/Singapore").isoformat(),
                        last_first=number(printed.previous),last_calendar=number(printed.previous_calendar),
                        last_period=printed.previous_period,checks=snapshots,
                        clock_conflict_at_cutoff=bool(printed.clock_conflict),
                        consensus_type="unavailable" if missing else "calendar forecast proxy or subsequent CSV update",
                        unit=UNITS[k],consensus=number(row.consensus),poll_source=source,
                        source=PROVIDERS.get(source,source),snapshot_utc=None if missing else iso(poll.poll_utc),
                        checked_through_at_cutoff=iso(printed.checked_through),
                        poll_utc=None if missing else iso(poll.poll_utc),actual=number(row.actual),
                        status="printed" if released else "pending" if row.time_utc>cut else "print missing",
                        lean=lean,p=number(row.p) if passed else None,n=int(h.n),hits=int(h.hits),wrong=int(h.wrong),
                        ties=int(h.ties),history_side=side,grade=rules[0]["grade"],reference=ref,reason=reason,
                        correction=number(row.correction) if passed else None,
                        market=market,inputs=rules[0]["inputs"],rules=rules,update_detail=detail,
                        as_of=iso(cut),scenario=bool(scenario)))
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv",nargs="?",type=Path,default=I/"update.csv")
    ap.add_argument("--as-of", default=iso(ASOF), help="ISO timestamp with timezone")
    ap.add_argument("--release",nargs="+",choices=LABEL,default=list(LABEL))
    ap.add_argument("--scenario",action="store_true",help="allow explicitly hypothetical future observations")
    ap.add_argument("--template",action="store_true",help="write an empty update form to stdout")
    ap.add_argument("--actual",nargs="+",default=[],help="optional series=number overrides")
    ap.add_argument("--json",action="store_true")
    ap.add_argument("--explain",action="store_true",help="show conditional gates and input availability")
    args=ap.parse_args()
    if args.template:
        print(template().to_csv(index=False,float_format="%.13g",lineterminator="\n"),end="")
        return
    u=pd.read_csv(args.csv)
    for entry in args.actual:
        s,amount=entry.split("=",1)
        if not u.series.eq(s).any():
            ap.error(f"Unknown series {s}")
        u.loc[u.series.eq(s),"actual"]=float(amount)
    try:
        rows=compute(u,as_of=args.as_of,scenario=args.scenario,keys=args.release)
    except (ValueError,KeyError) as exc:
        ap.error(str(exc))
    if args.json:
        print(json.dumps(rows,indent=2,allow_nan=False,ensure_ascii=False))
        return
    print(("HYPOTHETICAL " if args.scenario else "")+"As of "+rows[0]["as_of"]+" UTC")
    print("ID   poll    lean        p       grade  right/n  explanation")
    for row in rows:
        p="—" if row["p"] is None else f"{row['p']:.1%}"
        poll="—" if row["consensus"] is None else f"{row['consensus']:g}"
        n=f"{row['hits']}/{row['n']}"
        print(f"{row['release']:<4} {poll:<7} {row['lean']:<11} {p:<7} {row['grade']:<6} {n:<8} "
              f"{row['reason']} ({row['status']})")
        if args.explain and row["update_detail"]:
            print("   "+row["update_detail"]["text"])


if __name__=="__main__":
    main()
