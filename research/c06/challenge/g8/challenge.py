"""G8 adversarial replay. Read local fixtures only. Print counts, never raw series."""
import csv
import datetime as dt
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from altdata import core, holidays as anchors, registry
from altdata.sources import dts, hkimmd
from asiaflows import build as F, sources as S

CACHE = Path(os.environ["C06_CACHE"])
HERE = Path(__file__).resolve().parents[2] / "g8"
DAY = dt.datetime.strptime(str(20261216), "%Y%m%d").date()
D, W = dt.timedelta(days=1), dt.timedelta(weeks=1)
STATE = json.loads((CACHE / "asiaflows/asiaflows_state.json").read_text())
PANEL = json.loads((CACHE / "asiaflows/asiaflows.json").read_text())
ALT = json.loads((CACHE / "alt/alt.json").read_text())
assert STATE["built_at"] == PANEL["built_at"] and str(DAY) == PANEL["today_sgt"]
ASIA = {s["id"]: s for s in F.SERIES}


def inventory():
    with (HERE / "coverage.csv").open() as f:
        index = {r["id"]: r for r in csv.DictReader(f)}
    panels = ALT["series"] + PANEL["series"]
    assert len(index) == len(panels) and all(index[p["id"]]["as_of"] == p["as_of"] for p in panels)
    expected = dt.datetime.fromisoformat(PANEL["built_at"]).astimezone(F.SGT)
    aligned = 0
    for p in PANEL["series"]:
        src = ASIA[p["id"]]["src"]
        closed = set(STATE["closed_days"].get(src, []))
        aligned += str(F.expected_asof(src, expected, closed)) == p["as_of"] == p["expected"]
    t = STATE["raw"]["nsdl"]
    start, end = map(dt.date.fromisoformat, [min(t), max(t)])
    sessions = {str(d) for d in F.weekdays(start, end) if F.is_session("nsdl", d, set())}
    raw = STATE["raw"]["mof"]
    a, b = map(dt.date.fromisoformat, [min(raw), max(raw)])
    omitted = [a+i*W for i in range((b-a).days//7+1) if str(a+i*W) not in raw]
    assert [str(d) for d in omitted] == json.loads((HERE / "flows.json").read_text())["mof"]["omitted"]
    # Use actual missing dates but artificial signed acquisitions/disposals for the four net columns.
    values = [k*(-1)**k for k in range(1,23)]
    text = "\n".join(f"{d-6*D:%Y.%m.%d}～{d:%Y.%m.%d},"+",".join(map(str,values)) for d in omitted)
    parsed = S.parse_mof(text)
    signed = dict(res_equity=-3,res_bonds=6,nonres_equity=14,nonres_bonds=-17)
    r = STATE["raw"]
    return dict(covered=len(index), asia_due_and_dated=aligned,
                alt_within_own_age_limit=sum(0 <= (dt.date.fromisoformat(ALT["today_sgt"]) -
                     dt.date.fromisoformat(p["as_of"])).days <= p["max_lag"] for p in ALT["series"]),
                alt_without_tags=sum(not p.get("touches") for p in ALT["series"]),
                export_countries=sum(p["id"].startswith("pw_exp_") and p["country"] != "World" for p in ALT["series"]),
                nsdl_xnse_differences_not_proven_missing=len(sessions-set(t)),
                observed_zero_nsdl_subtotals=sum(not v[k] for v in t.values() for k in ["equity","debt"]),
                usd_native_nsdl_sign_conflicts=sum(v[k]*v[k+"_inr"]<0 for v in t.values() for k in ["equity","debt"]),
                ph_absolute_net_exceeds_total=sum(abs(v["foreign"])>v["total"] for v in r["ph"].values()),
                vn_buy_minus_sell_conflicts=sum(abs(v["foreign"]-v["buy"]+v["sell"])>=1 for v in r["vn"].values()),
                hk_leg_sum_conflicts=sum(abs(v["south"]-v["sse"]-v["szse"])>=.011 for v in r["hk"].values()),
                explicit_year_signed_controls_matched=sum(parsed.get(str(d))==signed for d in omitted),
                omitted_mof_weeks=len(omitted), all_span_new_year=all(d.year!=(d-6*D).year for d in omitted))


def compare():
    # Independent calendar lookup and conversion. Use the actual holidays package, with no panel exceptions.
    raw, fx = STATE["raw"], STATE["fx"]
    matched = ranks = lagged = 0
    for p in PANEL["series"]:
        s = ASIA[p["id"]]
        src = s["src"]
        cov = set(STATE["closed_days"].get(src, []))
        rows, missing = F.align(s, F.to_usd(s,raw,fx),cov)
        got = F.stats(s,rows,fx,DAY)
        scale = dict(mof=100,kospi=100,kosdaq=100,ph=.001,nsdl=1,hk=1,vn=.000001,twse=.000001)[src]
        q = fx[s["ccy"]]
        independent = []
        for day, item in sorted(raw[src].items()):
            d = dt.date.fromisoformat(day)
            stamped = next((str(d-k*D) for k in range(6) if str(d-k*D) in q), None)
            local = item.get(s["key"])
            rate = 1 if src == "nsdl" else q.get(stamped)
            independent.append((day, None if local is None or not rate else round(local*scale/rate, 2)))
        if p["freq"]=="daily" and p["fx_sign"] and stamped<p["as_of"]:
            lagged += 1
        if src != "mof":
            assert independent == rows
        assert all(got[k] == p[k] for k in ["last","as_of","sum_short","sum_mid","sum_long","fx_chg_mid"])
        matched += 1
        n = 1 if p["freq"]=="weekly" else 5
        amounts = [v for _,v in independent]
        sums = [round(sum(a),2) for i in range(n,len(amounts)+1) if None not in (a:=amounts[i-n:i])]
        qtile = round(100*(sum(v<sums[-1] for v in sums)+.5*sums.count(sums[-1]))/len(sums),1)
        ranks += got.get("pct_short") == qtile
    return dict(unchanged_latest_and_short_medium_long_sums=matched,
                independent_short_ranks=ranks, earlier_daily_fx_ends=lagged)


def early_history():
    # Omit only the first print at the start of history. Internal gaps alone cannot detect this.
    jan = DAY.replace(year=DAY.year-1,month=1,day=1)
    wrong = complete = blank = 0
    for venue in ("twse","kospi","ph","mof"):
        s = next(s for s in ASIA.values() if s["src"]==venue)
        dates = [jan+i*D for i in range(385)]
        rows = [(str(d),1.) for d in dates if (d.weekday()==5 if venue=="mof" else F.is_session(venue,d,set()))]
        for offset, key in [(0,"ytd"),(1,"ytd_prev")]:
            frame = rows if offset else rows[:12]
            full = F.stats(s, frame, {}, DAY)[key]
            incomplete = F.stats(s, frame[1:], {}, DAY)[key]
            complete += full is not None
            wrong += incomplete is not None
        birth = dt.date.fromisoformat(rows[0][0]).replace(year=DAY.year)
        # A valid latest period compared with NO prior-calendar observations is undefined.
        if venue == "mof":
            current = [(d,x) for d,x in rows if d<=str(birth+2*D)]
            if current[-1][0][:4] == str(DAY.year):
                blank += F.stats(s,current,{},DAY)["ytd_prev"] is None
    return dict(complete_ytd_available=complete, first_print_missing_but_ytd_published=wrong,
                empty_prior_saturday_correctly_withheld=blank)


def nsdl():
    # Two valid reports bracketing a missing row and two malformed sector controls.
    d = DAY.strftime("%d-%b-%Y")
    def read(eq,debt):
        seq=[d,"Equity","Sub-total",1,2,"(1)",eq,"Debt-FAR","Sub-total",1,2,"(1)",debt,
             "Total",2,4,"(2)","(2)"]
        return S.parse_nsdl("".join(f"<td>{x}</td>" for x in seq))[str(DAY)]
    valid=read("(1)","(1)")
    malformed=[read("--","(1)")["equity"],read("(1)","--")["debt"]]
    gap = F.align(ASIA["in_fpi_debt"], [(str(DAY-2*D),1.),(str(DAY),1.)],set())[1]
    return dict(negative_controls=sum(valid[k]==-1. for k in ["equity","debt"]),
                malformed_subtotals_as_zero=malformed.count(0.), artificial_report_gap_count=gap)


def endpoints():
    # Include holiday-adjacent dates, both DST offsets and a bar that would cross the roll.
    tests = right = 0
    for k in range(0,365,5):
        d=DAY-k*D
        if d.weekday()>4:
            continue
        t=dt.datetime.combine(d,dt.time(17),S.NY)
        hourly={"timestamp":[int((t-dt.timedelta(minutes=i)).timestamp()) for i in [120,60,30,0]],
                "indicators":{"quote":[{"close":[1.,2.,3.,4.]}]}}
        daily={"timestamp":[],"indicators":{"quote":[{"open":[]}]}}
        for n in [-1,0,30,60]:
            tests+=1
            now=(t+dt.timedelta(minutes=n)).astimezone(dt.timezone.utc)
            value=S.completed_fx(daily,hourly,now).get(str(d))
            right+=value==(None if n<0 else 2.)
    legal=blocked=0
    for sym in F.FX_SYM.values():
        def response(symbol,granule):
            return {"meta":{"symbol":symbol,"dataGranularity":granule},"timestamp":[int((t-dt.timedelta(hours=1)).timestamp())],
                    "indicators":{"quote":[{"open":[1.],"close":[1.]}]}}
        for symbol,granule in [(sym,"60m"),("USD"+sym,"1h"),("XXX=X","60m"),(sym,"1d")]:
            def chart(_, query):
                return response(sym,"1d") if "1d" in query else response(symbol,granule)
            with patch.object(S,"_chart",side_effect=chart):
                try:
                    S.yahoo_fx(sym,now=t)
                    legal += symbol!="XXX=X" and granule!="1d"
                except ValueError:
                    blocked += symbol=="XXX=X" or granule=="1d"
    return dict(clocks=tests, matched=right, valid_aliases=legal, rejected_instrument_or_interval=blocked)


def recovery():
    # New print during two consecutive failures, changed input, changed closure and eventual recovery.
    s=ASIA["kr_foreign_kospi"]
    days=[str(d) for i in reversed(range(60)) if F.is_session("kospi",(d:=DAY-i*D),set())]
    raw={"kospi":{d:{"foreign":1.} for d in days[:-1]}}
    def run(prev, offline=False, closures=None):
        fx={"KRW":{} if offline else {d:1.234567891+i/10 for i,d in enumerate(days)}}
        with patch.object(F,"SERIES",[s]),patch.object(F,"fetch_all",return_value=(
                {"kospi":dict(raw["kospi"])},closures or {},[],fx,{"fx_KRW":"offline"} if offline else {},{})):
            doc, state, text=F.build(prev,DAY)
        return doc["series"][0],state,text
    row,seed,_=run({})
    raw["kospi"][days[-1]]={"foreign":1.}
    hold,stage,a=run(seed,True)
    repeat,again,b=run(stage,True)
    online,state,_=run(again)
    changed,_,_=run(stage,True,{"kospi":[str(dt.date.fromisoformat(days[0])-D)]})
    raw["kospi"][days[0]]={"foreign":2.}
    revised,_,_=run(again,True)
    return dict(raw_quote_maps_written=sum(bool(s["fx"]) for s in [seed,stage,again,state]),
                offline_carries_dated_and_flagged=sum(x.get("as_of")==row["as_of"] and "carried" in t
                                                      for x,t in [(hold,a),(repeat,b)]),
                changed_source_or_closure_rejected=sum(bool(x.get("error")) for x in (changed,revised)),
                recovered_to_new_print=online["as_of"]==days[-1])


def alt():
    # Synthetic holiday dates picked by the calendar, rather than fixing a movable holiday by memory.
    n=2200
    end=anchors.easter(DAY.year)+2*D
    daily=pd.Series({end-i*D:float(i%13+1) for i in reversed(range(n))})
    got=core.daily(daily)["latest"]
    sample=0
    for d in daily.index:
        if d<dt.date.fromisoformat(got["pct_start"]):
            continue
        this=[d-i*D for i in range(28)]
        prior=[anchors.comparator(x)[0] for x in this]
        sample += all(t in daily and not core.COVID[0]<=t<=core.COVID[1] for t in this+prior)
    jobs=[s for s in registry.SERIES if s["id"].startswith("indeed_")]
    latest=next(p for p in ALT["series"] if p["id"].startswith("indeed_"))["latest"]
    start,end=map(dt.date.fromisoformat,[latest["pct_start"],latest["date"]])
    history=pd.Series({end-i*D:1. for i in range((end-start).days+1)})
    expected=sum(x<core.COVID[0] or x-6*D>core.COVID[1] for x in history.index)
    counts=[core.level(history,**s["params"])["latest"]["pct_n"] for s in jobs]
    w=pd.Series({DAY-i*W:float(i%31+1) for i in range(125)})
    complete=core.weekly(w)["latest"]
    cases=correct=0
    for h in [1,4,13]:
        for k in [0,52]:
            for idx in range(k,k+h):
                if not idx:
                    continue
                latest=core.weekly(w.drop(DAY-idx*W))["latest"]
                cases+=1
                correct+=latest[{1:"wk_yoy",4:"yoy4",13:"yoy13"}[h]] is None
    return dict(holiday_28d_eligible_count_matches=got.get("pct_n_28")==sample,
                indeed_series_with_7d_exclusions=counts.count(expected), extra_indeed_endpoints_per_series=max(counts)-expected,
                weekly_intact_fields=sum(complete[k] is not None for k in ["wk_yoy","yoy4","yoy13"]),
                weekly_gap_cases=cases, weekly_gaps_withheld=correct)


def timing():
    # Independently align weekly observations and verify all three target offsets using pandas.
    saved=json.loads((HERE / "timing.json").read_text())
    panels={p["id"]:p for p in ALT["series"]}
    def data(k, field):
        h=panels[k]["hist"]
        return pd.Series(h[field], index=pd.to_datetime(h["d"])).dropna()
    tsa=data("tsa","yoy28_adj")
    jobs=data("indeed_us","v")
    pairs={"tsa_to_jet":(tsa,data("jet","yoy4"),0),
           "us_postings_to_claims":(jobs/jobs.shift(freq=52*W)-1,data("claims","yoy4"),1)}
    total=matched=0
    for key,(x,y,delay) in pairs.items():
        ref=saved["paired_histories"][key]
        frame=pd.concat([x]+[y.shift(freq=-k*W-delay*D) for k in (-4,0,4)],axis=1).dropna()
        frame=frame[frame.index>pd.Timestamp(core.COVID[1]+60*W)]
        assert len(frame)==ref["matched_weeks"]
        for j,k in enumerate([-4,0,4],1):
            for phase in range(4):
                f=frame.iloc[phase::4]
                matched+=round(float(f.iloc[:,0].corr(f.iloc[:,j])),3)==ref["pearson_by_target_week_offset"][str(k)][phase]
                total+=1
    def repeats(key, table):
        end=dt.date.fromisoformat(panels[key]["as_of"])
        days=pd.date_range(end.replace(month=1,day=1)-27*D,end).date
        dates=[anchors.comparator(d,1,table)[0] for d in days]
        return sum(len(set(dates[i:i+28]))<28 for i in range(len(days)-27))
    return dict(phase_checks=total,phase_correlations_matched=matched,
                repeated_28d_prior_dates_us=repeats("tsa",None),
                repeated_28d_prior_dates_asia_shipping=repeats("pw_exp_chn",anchors.ASIA))


def source_controls():
    # Test the aggregation layer separately. Neither blocked source is observed live.
    def arrivals(last):
        header="Date,Arrival / Departure,Mainland Visitors\n"
        rows="\n".join(f"{DAY-i*D:%d-%m-%Y},Arrival,{last if i==0 else 10}" for i in range(835))
        with patch.object(hkimmd,"get",return_value=SimpleNamespace(content=(header+rows).encode())):
            p=core.daily(hkimmd.fetch())["latest"]
        return p["date"]==str(DAY) and p["value"]==0 and bool(p["mtd"])
    fri=DAY-(DAY.weekday()-4)%7*D
    class Frozen(dt.date):
        @classmethod
        def today(cls):
            return DAY
    def taxes(gap):
        rows=[dict(record_date=str(fri-i*D),transaction_today_amt=None if i==gap else "1")
              for i in range(6500) if (fri-i*D).weekday()<5]
        replies=[SimpleNamespace(json=lambda:{"data":[],"meta":{}}),
                 SimpleNamespace(json=lambda:{"data":rows,"meta":{}})]
        with patch.object(dts,"dt",SimpleNamespace(date=Frozen,timedelta=dt.timedelta)), \
             patch.object(dts,"get",side_effect=replies):
            return core.weekly(dts.withheld_weekly())["latest"]
    good,bad,inside=taxes(None),taxes(2),taxes(9)
    assert good["date"]==inside["date"]==str(fri)
    return dict(real_zero_arrivals_preserved=arrivals("0"), blank_arrivals_counted_as_zero=arrivals(""),
                null_dts_ordinary_weekday_still_ranked=bad["date"]==good["date"] and bad["pct_yoy4"] is not None,
                incomplete_latest_week_removed=bad["date"]==str(fri-W),
                interior_week_dts_horizons_withheld=sum(inside[k] is None for k in ["yoy4","yoy13"]),
                unchanged_current_week_yoy=good["wk_yoy"]==inside["wk_yoy"])


if __name__=="__main__":
    result={f.__name__:f() for f in [inventory,compare,early_history,nsdl,endpoints,recovery,alt,timing,source_controls]}
    print(json.dumps(result,indent=2,sort_keys=True))
