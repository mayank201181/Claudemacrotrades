"""Usage: python replay.py CHECKOUT. Confront pre/post parsers with the same public releases and synthetic shocks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pandas as pd

from access import DAY, FLOWS, MOF, TWSE, download, get
from alt import PANELS, fuel_data, posting_index
from flows import book, mof

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from asiaflows import build as flows
from asiaflows import sources
from altdata import build as alt, core, holidays


def mofs():
    rows=sources.parse_mof(download(MOF).decode("cp932"))
    official,_=mof()
    days={k:v for k,v in rows.items() if k<=max(official)}
    assert all(v==official[k] for k,v in days.items())
    return days,dict(read=len(days),missing_from_parser=len(official.keys()-days.keys()))


def asia():
    state=get("asiaflows","asiaflows_state.json")
    jp,scope=mofs()
    raw=state["raw"] | {"mof":jp}
    fx=state["fx"]
    tw=json.loads(download(TWSE))
    tw_ok=sources.parse_twse(tw)==raw["twse"][str(DAY)]
    # Use published due dates to isolate conversion and carry from calendar package versions.
    expected={s["src"]:date.fromisoformat(p["expected"]) for s in flows.SERIES
              for p in FLOWS["series"] if s["id"]==p["id"]}
    real_align=flows.align
    def align(s,rows,closed):
        if s["src"] in ("vn","ph"):
            # In the pinned state gaps from missing conversions can occur between listed sessions.
            v=dict(rows)
            full=[(day,v.get(day)) for day in sorted(raw[s["src"]]) if rows[0][0]<=day<=rows[-1][0]]
            return full,sum(x is None for _,x in full)
        return real_align(s,rows,closed)
    with patch.object(flows,"fetch_all",return_value=(raw,state["closed_days"],state["nsdl_months"],fx,{},FLOWS["backlog"])), \
         patch.object(flows,"expected_asof",lambda src,*a:expected[src]), patch.object(flows,"align",align):
        doc,carry,_=flows.build({},DAY)
    checks={}
    short_matches=[]
    for p in doc["series"]:
        original=next(row for row in FLOWS["series"] if row["id"]==p["id"])
        fields=["last","as_of","sum_short","sum_mid","sum_long","pct_last","pct_mid","pct_long","ytd","ytd_prev"]
        changed=[k for k in fields if p[k]!=original[k]]
        if changed:
            checks[p["id"]]=changed
        if p["ccy"]!="JPY":
            assert p["hist"]==original["hist"]
        if "pct_short" in p:
            # Independent same-length ranks for the current one- or five-session sum.
            full=list(book(p,raw,fx).values())
            n=p["n_short"]
            sums=[round(sum(full[i-n:i]),2) for i in range(n,len(full)+1) if None not in full[i-n:i]]
            pct=round(50*sum(int(v<sums[-1])+int(v<=sums[-1]) for v in sums)/len(sums),1)
            assert pct==p["pct_short"]
            short_matches.append(p["id"])
    return dict(mof=scope,twse_full_record_match=tw_ok,changed_metrics=checks,panels=len(doc["series"]),
                dated_fx_pairs=sum(bool(p.get("fx_window_start") and p.get("fx_window_end")) for p in doc["series"]),
                exported_fx_observations=sum(sum(not k.startswith("_") for k in row) for row in carry["fx"].values()),
                carried_derived_panels=len(carry.get("panels",{})),short_rank_matches=len(short_matches),
                prior_ytd_unavailable=[p["id"] for p in doc["series"] if p["ytd"] is not None and p["ytd_prev"] is None])


def fuel():
    out={}
    for key,code in [("jet","WKJUPUS2"),("gasoline","WGFUPUS2")]:
        end=date.fromisoformat(PANELS[key]["as_of"])
        obs=pd.Series({k:v for k,v in fuel_data(code).items() if k<=end})
        m=core.weekly(obs)["latest"]
        out[key]={k:m.get(k) for k in ("date","pct_n","pct_n_13","pct_yoy4","pct_yoy13")}
    return out


def postings():
    def one(spec):
        panel=PANELS[spec["id"]]
        cutoff=date.fromisoformat(panel["as_of"])
        obs=pd.Series({k:v for k,v in posting_index(spec["country"]).items() if k<=cutoff})
        m=core.level(obs,**spec["params"])["latest"]
        assert all(m[k]==panel["latest"][k] for k in ["yoy","chg","vs_base"])
        return m["pct_n"],m["pct"]!=panel["latest"]["pct"]
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(one,[s for s in alt.SERIES if s["id"].startswith("indeed_")]))
    return dict(indexes=len(results),sample_sizes=sorted({n for n,_ in results}),changed_ranks=sum(flag for _,flag in results))


def daily():
    last=DAY.replace(month=12,day=31)
    days=pd.date_range(last-timedelta(days=3100),last).date
    obs=pd.Series({d:float(i%11+1) for i,d in enumerate(days)})
    obs.iloc[-7:]=123.
    report=core.daily(obs,holidays=holidays.PLAIN)
    curves=report["overlay"]["series"]
    ref=curves[str(last.year)][-31]==123.
    m=report["latest"]
    pop=[m.get(x) for x in ("pct_n","pct_n_28","pct_n_91")]
    # At the start of the comparison year, zeros can invalidate single windows.
    obs.iloc[-371:-364]=0.
    try:
        core.daily(obs,holidays=holidays.PLAIN)
        dropped=False
    except ZeroDivisionError:
        dropped=True
    return dict(overlay_seasons=list(curves),current_week_retained=ref,duplicate_year_labels=len(m["seasonal_years"])-
                len(set(m["seasonal_years"])),zero_base_drops_entire_panel=dropped,samples=pop)


def nsdl():
    # A malformed equity subtotal with an otherwise valid total. India audit only.
    def parse(value):
        row=[DAY.strftime("%d-%b-%Y"),"Equity","Sub-total",3,2,1,value,"Debt-FAR","Sub-total",3,2,1,1,
             "Total",6,4,2,2]
        html="".join(f"<td>{x}</td>" for x in row)
        return sources.parse_nsdl(html)[str(DAY)]
    spec=next(s for s in flows.SERIES if s["id"]=="in_fpi_equity")
    gap=[(str(DAY-timedelta(days=k)),1.) for k in [2,0]]
    return dict(malformed_equity_reads_zero=parse("--")["equity"]==0,
                valid_equity_parses=parse(1)["equity"]==1,
                omitted_date_counts_as_gap=bool(flows.align(spec,gap,set())[1]))


def edges():
    """Confirm conditional failure paths separately from the complete publisher rows."""
    packet=json.loads(download(TWSE))
    class Fixture:
        text="{}"
        def json(self):
            return packet
    def accepted(fn):
        try:
            return fn() is not None
        except (ValueError,TypeError):
            return False
    partial=dict(packet,data=[r for r in packet["data"] if r[0]!="Foreign Dealers"])
    with patch.object(sources,"get",return_value=Fixture()):
        wrong=accepted(lambda:sources.twse_day(DAY-timedelta(days=1)))
    now=datetime.combine(DAY,datetime.max.time(),flows.SGT)
    with patch.object(flows,"now_sgt",return_value=now),patch.object(flows,"START",DAY),patch.object(flows.time,"sleep"):
        closed=set()
        flows.per_day("twse",{},closed,DAY,lambda d:None)
        hidden=flows.expected_asof("twse",now,closed)<DAY
    clock=now.astimezone(sources.NY).replace(hour=23)
    stamps=[int(clock.replace(hour=16,minute=m,second=0,microsecond=0).timestamp()) for m in (0,30)]
    rates=sources.completed_fx({"timestamp":[],"indicators":{"quote":[{"open":[]}]}},
            {"timestamp":stamps,"indicators":{"quote":[{"close":[1.,2.]}]}},clock)
    daily=next(s for s in flows.SERIES if s["id"]=="kr_foreign_kospi")
    rows=[(str(DAY-timedelta(days=k)),None if k==7 else 1.) for k in reversed(range(30))]
    missing=flows.stats(daily,rows,{"KRW":{rows[-21][0]:1.,rows[-1][0]:.9}},DAY)
    read=flows.read(daily,missing)
    weekly=next(s for s in flows.SERIES if s["id"]=="jp_res_equity")
    jan=DAY.replace(month=1,day=1)
    sat=jan+timedelta(days=(5-jan.weekday())%7)
    start=flows.stats(weekly,[(str(sat-timedelta(weeks=k)),1.) for k in reversed(range(60))],{},sat)
    obs=pd.Series({DAY-timedelta(days=k):1. for k in reversed(range(1000))})
    obs.iloc[-1]=2.
    freeze=core.daily(obs,holidays=holidays.PLAIN)["latest"]
    gap=core.daily(obs.drop(DAY-timedelta(days=12)),holidays=holidays.PLAIN)["latest"]
    w=obs[::7].copy()
    w.iloc[-53]=2.
    shifted=core.weekly(w.drop(w.index[-10]))["latest"]
    prior=accepted(lambda:alt.one(dict(kind="level",fetch=lambda:obs.iloc[-40:],max_lag=4),DAY))
    prefix=[(str(sat+timedelta(weeks=k)),1.) for k in (1,2)]
    partial_ytd=flows.stats(weekly,prefix,{},DAY)["ytd"]
    return dict(twse_ex_dealer_only_accepted=accepted(lambda:sources.parse_twse(partial)),
                first_saturday_missing_ytd_reported=partial_ytd is not None,
                twse_wrong_date_accepted=wrong,empty_terminal_session_hidden=hidden,
                hourly_1630_to_1730_accepted=rates[str(DAY)]==2,
                missing_mid_alignment_claim=any(x in read for x in ("against the flow","agree","strengthened")),
                empty_prior_ytd_treated_as_zero=start["ytd_prev"]==0,
                sign_flip_from_zero=bool(freeze["flip28"]),incomplete_mtd=gap["mtd"] is not None,
                weekly_gap_shifted_prior_base=bool(shifted["yoy4"]!=round(w.iloc[-4:].mean()/w.iloc[-56:-52].mean()-1,4)),
                weekly_gap_treated_as_complete=shifted["yoy13"] is not None,missing_prior_drops_level_panel=not prior)


if __name__=="__main__":
    print(json.dumps(dict(flows=asia(),fuel=fuel(),daily=daily(),postings=postings(),nsdl=nsdl(),synthetic=edges()),
                     indent=2,sort_keys=True))
