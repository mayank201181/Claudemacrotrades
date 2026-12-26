"""Independent flow reconstruction using the public carry and publisher releases. Store counts and dates only."""
from bisect import bisect_right
from collections import Counter
import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from access import DAY, FLOWS, HERE, MOF, TWSE, download, get


def stamp(d):
    return date.fromisoformat(d)


def mof():
    rows=list(csv.reader(io.StringIO(download(MOF).decode("cp932"))))
    assert any("100 million Yen" in s for r in rows for s in r)
    assert any("net acquisition with a plus sign" in s for r in rows for s in r)
    assert any("January 2014" in s for r in rows for s in r)
    columns=["res_equity","res_bonds","nonres_equity","nonres_bonds"]
    assert [i for i,s in enumerate(rows[13]) if s=="Net"][:2]==[3,6]
    assert [rows[13][i] for i in [14,17]]==["Net","Net"]
    through=max(stamp(p["as_of"]) for p in FLOWS["series"] if p["ccy"]=="JPY")
    out={}
    explicit=[]
    for row in rows:
        if len(row)!=23:
            continue
        parts=list(map(int,re.findall(r"\d+",row[0])))
        if len(parts) not in (5,6):
            continue
        start=date(*parts[:3])
        end=start+timedelta(days=6)
        if end>through:
            continue
        assert end.weekday()==5 and parts[-2:]==[end.month,end.day]
        if len(parts)==6:
            assert end.year==parts[-3]
            explicit.append(str(end))
        def amount(k):
            return int(row[k].strip().replace(",",""))
        for j in [3,6,14,17]:
            assert abs(amount(j)-amount(j-2)+amount(j-1))<=1
        out[str(end)]={name:amount(j) for name,j in zip(columns,[3,6,14,17])}
    days=sorted(out)
    assert all((stamp(b)-stamp(a)).days==7 for a,b in zip(days,days[1:]))
    return out,explicit


def fx_date(fx, day):
    i=bisect_right(fx,day)-1
    return fx[i] if i>=0 and (stamp(day)-stamp(fx[i])).days<=5 else None


def book(panel,raw,fx):
    key=panel["id"]
    if key.startswith("kr_"):
        source=key.split("_")[-1]
        line={"retail":"personal","inst":"institutional"}.get(key.split("_")[1],"foreign")
        units=1e8
    elif key.startswith("jp_"):
        source,line,units="mof",key[3:],1e8
    elif key.startswith("in_"):
        source,line,units="nsdl",key.split("_")[-1],1e6
    else:
        source,line,units={"tw_foreign":("twse","foreign",1),"hk_southbound":("hk","south",1e6),
                           "ph_foreign":("ph","foreign",1e3),"vn_foreign":("vn","foreign",1)}[key]
    rates=fx[panel["ccy"]]
    labels=sorted(rates)
    result={}
    for d,record in sorted(raw[source].items()):
        amount=record[line]
        rd=fx_date(labels,d)
        rate=1 if source=="nsdl" else (rates[rd] if rd else None)
        result[d]=round(amount*(units/1e6)/rate,2) if rate and amount is not None else None
    return result


def metrics(panel,rows,fx):
    dates=sorted(rows)
    values=[rows[d] for d in dates]
    def rolling(n):
        return [round(sum(x),2) if len(x)==n and None not in x else None for j in range(1,len(values)+1)
                for x in [values[max(0,j-n):j]]]
    def pct(path):
        sample=[x for x in path if x is not None]
        return round(50*sum(int(x<path[-1])+int(x<=path[-1]) for x in sample)/len(sample),1) if path[-1] is not None else None
    periods=(1,4,13) if panel["freq"]=="weekly" else (5,20,60)
    short,mid,long=[rolling(k) for k in periods]
    fields=dict(last=values[-1],sum_mid=mid[-1],sum_short=short[-1],sum_long=long[-1],pct_mid=pct(mid),
                pct_long=pct(long),pct_last=pct(values),as_of=dates[-1],n_obs=sum(x is not None for x in values))
    year=dates[-1][:4]
    for k,y in (("ytd",year),("ytd_prev",str(int(year)-1))):
        selected=[v for d,v in rows.items() if d[:4]==y and d[4:]<=dates[-1][4:]]
        if not selected or dates[0]>y+"-01-10" or None in selected:
            fields[k]=None
        else:
            fields[k]=round(sum(selected),1)
    rates=fx[panel["ccy"]]
    day0,day1=[fx_date(sorted(rates),dates[i]) for i in (-1-periods[1],-1)]
    fields["fx_chg_mid"]=round((rates[day1]/rates[day0]-1)*100,2)
    misses=[k for k,x in fields.items() if panel[k]!=x]
    hist=panel["hist"]
    n=len(hist["d"])
    aligned=hist["d"]==dates[-n:] and hist["v"]==values[-n:] and hist["mid"]==mid[-n:]
    return dict(through=fields["as_of"],missing=sum(x is None for x in values),as_published_differences=misses,
                history_match=aligned,fx_start=day0,fx_end=day1)


def vendor_fx(ccy,table):
    # Only completed hourly observations through the publication clock.
    cut=datetime.fromisoformat(FLOWS["built_at"])
    end=datetime.combine(DAY+timedelta(days=1),datetime.min.time(),tzinfo=timezone.utc)
    start=end-timedelta(days=31)
    url=(f"https://query1.finance.yahoo.com/v8/finance/chart/{ccy}=X?interval=60m"
         f"&period1={int(start.timestamp())}&period2={int(end.timestamp())}")
    data=json.loads(download(url))["chart"]["result"][0]
    assert data["meta"]["symbol"] in (ccy+"=X","USD"+ccy+"=X")
    ny=ZoneInfo("America/New_York")
    daily={}
    for ts,val in zip(data["timestamp"],data["indicators"]["quote"][0]["close"],strict=True):
        t=datetime.fromtimestamp(ts,ny)
        if not val or t.weekday()>=5 or t.minute or t.hour>16 or t.replace(hour=17)>cut:
            continue
        daily[str(t.date())]=val
    match=sum(table.get(k)==v for k,v in daily.items())
    return dict(n=len(daily),matched=match,last=max(daily),last_match=table.get(max(daily))==daily[max(daily)])


def chart_checks():
    """Legacy flow bars and rolling sums each use min/max axes. One zero guide uses the bars."""
    out={}
    for p in FLOWS["series"]:
        bars=[x for x in p["hist"]["v"] if x is not None]
        rolling=[x for x in p["hist"]["mid"] if x is not None]
        def y(values,x):
            lo,hi=min(0,*values),max(0,*values)
            return 10+178*(1-(x-lo)/(hi-lo))
        zero=y(bars,0)
        wrong=[bool((x>0)!=(round(y(rolling,x),1)<zero)) for x in rolling if x]
        out[p["id"]]=dict(plotted=len(wrong),opposite_side_of_guide=sum(wrong),latest_opposite=wrong[-1],
                          older_missing_sessions=p["missing"] if not p["warning"] else None)
    return dict(panels=out,points=sum(row["plotted"] for row in out.values()),
                opposite=sum(row["opposite_side_of_guide"] for row in out.values()),
                latest=[k for k,row in out.items() if row["latest_opposite"]])


def main():
    state=get("asiaflows","asiaflows_state.json")
    assert state["built_at"]==FLOWS["built_at"]
    raw,fx=state["raw"],state["fx"]
    cases={}
    current_fx=[]
    for panel in FLOWS["series"]:
        vals=book(panel,raw,fx)
        st=metrics(panel,vals,fx)
        cases[panel["id"]]=st
        if panel["freq"]=="daily" and panel["fx_sign"] and st["fx_end"]<st["through"]:
            current_fx.append(panel["id"])
    official,explicit=mof()
    stale=sorted(official.keys()-raw["mof"].keys())
    assert all(official[k]==v for k,v in raw["mof"].items())
    impact=Counter()
    for p in FLOWS["series"]:
        if p["ccy"]!="JPY":
            continue
        fixed=metrics(p,book(p,raw|{"mof":official},fx),fx)
        impact.update(fixed["as_published_differences"])
    tw=json.loads(download(TWSE))
    assert tw["date"]==DAY.strftime("%Y%m%d")
    dealers=[r for r in tw["data"] if r[0].startswith("Foreign")]
    assert len(dealers)==2
    total=sum(int(r[1].replace(",",""))-int(r[2].replace(",","")) for r in dealers)
    assert total==raw["twse"][str(DAY)]["foreign"]
    vn=raw["vn"]
    hk=raw["hk"]
    stats=dict(checked_at=datetime.now(timezone.utc).isoformat(),built=FLOWS["built_at"],source_rows={s:len(r) for s,r in raw.items()},
               checks=cases,raw_fx_counts={s:len(r) for s,r in fx.items()},raw_fx_total=sum(map(len,fx.values())),
               mof=dict(first=min(official),last=max(official),weeks=len(official),omitted=stale,all_second_year=stale==explicit,
                        corrected_field_differences=impact),
               daily_with_earlier_fx_end=current_fx,twse_direct_dealer_inclusive_match=True,chart=chart_checks(),
               hk_both_legs_reconcile=sum(abs(r["south"]-r["sse"]-r["szse"])<.011 for r in hk.values() if r["south"] is not None),
               vn_net_equals_buy_minus_sell=sum(abs(r["foreign"]-r["buy"]+r["sell"])<1 for r in vn.values() if r["foreign"] is not None))
    quotes={}
    for c,b in fx.items():
        try:
            quotes[c]=vendor_fx(c,b)
        except Exception as exc:
            quotes[c]=dict(status="source_blocked",reason=type(exc).__name__)
            break
    stats["hourly_ny_end"]=quotes
    saved=json.dumps(stats,sort_keys=True,indent=2)+"\n"
    (HERE/"flows.json").write_text(saved)
    print(saved)


if __name__=="__main__":
    main()
