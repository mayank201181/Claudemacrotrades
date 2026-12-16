"""Cross-check the same observation across surfaces. Emit differences and dates, never a vendor price.
Run from the research checkout. No authenticated APIs or SQL. Positions are code mappings only.
"""
from collections import Counter
import csv
import json
import os
from datetime import date
from math import isclose, log1p
from pathlib import Path
from statistics import stdev, mean
from snapshot import get, CACHE

HERE = Path(__file__).parent
OUT = []
def read(b,file=None):
    return get(b,(file or b)+".json")

def rows(d,field,key):
    result = {r[key]:r for r in d[field]}
    assert len(result) == len(d[field])
    return result

def note(quantity, label, left, right, a, b, verdict, context, delta="", unit=""):
    OUT.append((quantity,label,left,right,a,b,verdict,delta,unit,context))

def equal(a,b):
    return "match" if a == b else "unresolved"

def dates(a,b):
    if not a or not b:
        return "missing_date"
    return "same_cut" if a==b else "different_cut"

def dates_delta(x,y):
    return (date.fromisoformat(x[:10])-date.fromisoformat(y[:10])).days

def trend():
    os.environ.setdefault('C06_CACHE',str(CACHE))
    from challenge.g1g6.fx_window import compare
    bases = compare()["assets"]
    tl = read('trend','labels')
    ta = read('trend','ta_summary')
    tx = read('trend','ta_context')
    tc = read('technicals','indicators')
    comp = read('technicals','ta_comparisons')
    idx = read('technicals','index')
    q4 = read('technicals-h4','h4')
    drivers = read('drivers')
    lag = read('drivers','laggards')
    summary = rows(ta,'rows','asset')
    context = rows(tx,'rows','asset')
    tech = rows(tc,'assets','id')
    marks = rows(tl,'rows','asset')
    paired = rows(drivers,'targets','key')
    fx = rows(lag,'fx','key')
    assert idx['snapshot_utc']==tc['snapshot_utc'] and tc['build_id']==comp['build_id']==ta['technical_build']
    note("Edition","daily studies","Technicals","Trend summary",tc["snapshot_utc"],ta["as_of"],
         "match","Indicator build matches summary input. The separate chart index shares the snapshot timestamp, not its build ID.")
    for name in sorted(marks):
        r = marks[name]
        s = summary[name]
        keys = ('primary','short','momentum','read','last_bar_date')
        mismatches = [k for k in keys if r[k]!=s[k]]
        note("Daily state",name,"Trend TL1","Technicals summary",r["last_bar_date"],s["last_bar_date"],
             "unresolved" if mismatches else "match","Compared primary, short, momentum, read and last observation.",len(mismatches),"fields different")
    for name, s in sorted(summary.items()):
        c = context[name]
        same = {1:"Trend up", -1:"Trend down", None:None}[c.get("short")] == s.get("short")
        ok = c['last_bar_date']==s['last_bar_date'] and same
        no_panel = (not c['n_bars'] and not s['bars'] and not c['last_bar_date'] and same
                    and (s.get('confluence') or {}).get("matched") is False)
        note("State and sample",name,"Technicals summary","Trend context",s['last_bar_date'],c['last_bar_date'],
             "withheld" if no_panel else equal(ok,True),
             "No panel bars. Summary dates the unmatched external study, context has no dated sample."
             if no_panel else "Short label compared to signed encoding on the same date. Nulls mean no usable observation.")
        k = s["technical_id"]
        if not k or not s.get('confluence') or k not in tech:
            continue
        con = s["confluence"]
        base = tc["confluence"]["D"].get(k)
        a,b = tech[k]['last_bar_date'],s['last_bar_date']
        if con['matched'] and base:
            one = comp["rows"][k]["D"]
            ok = (a == b and base['net'] == con['net'] and set(con['new']) <= set(base['fresh_studies'])
                  and base['fresh_s1']==len(set(con['new']))
                  and all(one[f]==con[f] for f in ("net","new","prior_date","change_1","change_5")))
            note("Daily confluence",name,"Technicals "+k,"Trend summary",a,b,equal(ok,True),
                 "Family net, 1/5 changes, prior date and new study IDs. One-bar count checked separately from two-bar freshness.",con['net']-base['net'],"votes")
        else:
            note("Daily confluence",name,"Technicals "+k,"Trend summary",a,b,"withheld",
                 "Reader explicitly marks the confluence join unmatched. No numeric equality asserted.")
    for name, t in sorted(paired.items()):
        if name in summary:
            s = summary[name]
            note("Target clock",name,"Trend summary","Drivers",s["last_bar_date"],t['last_date'],
                 dates(s['last_bar_date'],t['last_date']),"Drivers reports simple changes, attribution and beta. No daily TL1 label to equate.")
    for name, x in sorted(fx.items()):
        s = summary.get(name) or {}
        l = s.get("laggard")
        if l:
            h = x["h"][l["horizon"]]
            d = h.get("date") or x["obs_date"]
            val = h['z']*(-1 if name.endswith("USD") else 1)
            ok = val==l['quote_z'] and d==l['last_bar_date'] and (x.get("flag") or None)==l['flag']
            note("Residual z "+l['horizon'],name,"Laggards","Trend summary",d,l['last_bar_date'],equal(ok,True),
                 "USD-positive z converted to quote. "+("Aligned." if l["matched"] else "Join explicitly withheld for dates."),
                 round(l['quote_z']-val,6),"z")
        if name not in paired:
            continue
        for h, v in x["h"].items():
            t = paired[name]
            if t["last_date"]!=v["date"] or v['carried_sessions']:
                note("FX move "+h,name,"Drivers","Laggards",t["last_date"],v["date"],"different_cut","Not compared across carried or different endpoints.")
                continue
            expected = 100*log1p(t["moves"][h]/100)*(-1 if name.endswith('USD') else 1)
            error = round(v["move"]-expected,6)
            ok = abs(error)<=.0056
            spec = bases.get(name,{}).get("moves",{}).get(h)
            desc = "Simple return converted to USD-positive log change. Within 0.0056 pp rounding tolerance. Start not independently known."
            if spec:
                start = spec.get("driver_base") or spec["driver_base_no_later_than"]
                desc = (f"Drivers starts by {start}, Laggards no earlier than {spec['scan_base_no_earlier_than']}. "
                        "Observed sessions vs carried weekday grid. See challenge/g1g6/fx_window.json.")
            note("FX move "+h,name,"Drivers","Laggards",t["last_date"],v["date"],"different_basis" if spec else equal(ok,True),
                 desc if spec or ok else "Unexplained after simple to log conversion.",
                 error,"percentage points")
    spot = "USDJPY"
    s = summary[spot]
    note("Horizon",spot,"Technicals 4H","Trend TL1",q4["assets"][spot]["last_bar_end_utc"],s["last_bar_date"],
         "different_basis","Four-hour label and daily 17:00 NY state use different closes and horizons. Drivers measures changes and has no trend vote.")
    return summary


def cot(summary):
    # Check contract, observation, category and both signs independently of the TA reader.
    doc = read("cftc")
    markets = rows(doc,"rows","key")
    history = read("cftc","hist")
    metals = {"XAUUSD":"GOLD","XAGUSD":"SILVER"}
    rates = {"UST2Y":"UST2","UST5Y":"UST5","UST10Y":"UST10","UST30Y":"ULTRA"}
    for key,m in markets.items():
        hist = history[key]
        for cat,g in m["g"].items():
            ok = g["long"] - g["short"] == hist[cat][-1] == g["net"] and m["d"]==hist["d"][-1]
            note("Net contracts",key+"/"+cat,"CFTC gross legs","CFTC dated history",
                 m["d"],hist["d"][-1],equal(ok,True),"Long minus short vs current net and last historical value.")
    for name,row in sorted(summary.items()):
        c = row.get("cftc")
        if not c:
            continue
        sym = metals.get(name) or rates.get(name) or name.removeprefix("USD").removesuffix("USD")
        cat = "mm" if sym in {"WTI","BRENT","NATGAS","GOLD","SILVER","COPPER"} else "lev"
        flip = name in rates or name.startswith('USD')
        x = markets[sym]
        h = history[sym]
        weekly = {date.fromisoformat(d).isocalendar()[:2]:v for d,v in zip(h["d"],h[cat],strict=True)}
        a = [v for v in weekly.values() if v is not None][-156:]
        z = round((a[-1]-mean(a))/stdev(a),2)
        sign = -1 if flip else 1
        ok = (c["contract"]==sym and c["group"]==cat and c["report_date"]==x["d"]==c["last_bar_date"]
              and c["net_z3y"]==x["g"][cat]["z3y"]==z and c["quote_z3y"]==sign*z)
        note("Quote z", name, "CFTC "+sym+"/"+cat, "Trend summary",x["d"],c["report_date"],equal(ok,True),
             f"{len(a)} weekly observations ending in the latest available report. Sample SD. "
             +("Quote direction reversed." if flip else "Contract direction unchanged."),round(c["quote_z3y"]-sign*z,5),"z")
    # Use only the checked-in label dictionary. No access to Positioning values.
    meta = (HERE.parents[1]/"supabase/migrations/009_positioning.sql").read_text()
    spec = [next(csv.reader([line.strip()[1:]],quotechar="'",skipinitialspace=True))[0]
            for line in meta.splitlines() if line.startswith("  ('") and "'CFTC:" in line]
    assert len(spec)==15
    for code in spec:
        alias = code.split(".")[0].split("_")[1]
        key = dict(USD="DXY",EURUSD="EUR",AUDUSD="AUD",USDJPY="JPY",UST30="BOND",HH="NATGAS").get(alias,alias)
        cat = "nc" if "PCT_OI" in code else "mm" if "MM_NET" in code else "am" if "ASSETMGR" in code else "lev"
        assert cat in markets[key]["g"]
        desc = {"nc":"Legacy noncommercial net / OI","mm":"Disaggregated managed money, contracts",
                "am":"TFF asset managers, contracts","lev":"TFF leveraged funds, contracts"}[cat]
        exception = {"JPY":" Positive denotes long yen here. Technicals quote z reverses it.",
                     "BOND":" Classic bond here, Ultra in the TA yield proxy.",
                     "NDX":" Label says E-mini. Public CFTC tab uses Consolidated.",
                     "SPX":" Label says E-mini. Public CFTC tab uses Consolidated."}
        note("Positioning definition",code,"CFTC "+key+"/"+cat,"Positioning metadata",
             markets[key]["d"],"","private_unverified",desc+" by label. Private code, date and value unverified."+exception.get(key,""))
    assert "CM_BRENT.POS_ICE_COT_MM_NET" in meta
    note("Positioning definition","Brent","CFTC BRENT/mm","Positioning metadata",
         markets["BRENT"]["d"],"","different_basis","CFTC NYMEX financial Brent vs ICE Brent lots. Private observations unavailable.")
    for cat,v in sorted(read("drivers")["dollar"]["cftc"].items()):
        note("USD basket",cat,"CFTC DXY","Drivers",markets["DXY"]["d"],v["as_of"],
             "different_basis","Single ICE index contract vs seven translated currency futures. Different universe and percentile rule.")


def policy_and_rates():
    cc={(r["c"],r["i"]):r for r in read("countries")["rows"]}
    assert len(cc)==len(read("countries")["rows"])
    states = {r["country"]:r for r in csv.DictReader((HERE/"policy/decisions.csv").open())}
    for (country,item),a in sorted(cc.items()):
        if item not in ("policy_rate","yield_2y","yield_10y"):
            continue
        b=cc.get((country,"rates_curve_"+item))
        if not b:
            continue
        gap=round((a["v"]-b["v"])*100,5)
        verdict=equal((a["d"],gap),(b["d"],0))
        desc="Same annual percentage basis. Difference in bp. Agreement does not establish timeliness."
        if item=="yield_10y" and country in ("Australia","South Korea"):
            verdict="different_basis"
            desc="OECD monthly mean vs "+("RBA zero-coupon" if country=="Australia" else "ADB daily closing")+" yield. A common date can mask different measures."
        note(item,country,"Countries main","Countries rates curve",a["d"],b["d"],verdict,desc,gap,"bp")
        if item=="policy_rate":
            dec=states[country]
            x=float(dec["official_minus_published_bp"])
            note("Policy decision",country,"Official announcement","Countries",dec["decision"],a["d"],
                 "newer_decision" if x else "value_match","Decision date may precede effectiveness. See policy/decisions.csv and g4/rollforward.csv for later data.",x,"bp")
    dollar=read("drivers")["dollar"]
    assert not any("policy" in k for k in dollar)
    note("Policy rate","all","Countries","Drivers","","","no_counterpart",
         "Drivers has only two-year yield differentials, no policy-rate series. Compare those yield legs separately.")
    for d in dollar["rates"]:
        currency=d["ccy"]
        gap=round((d["us_2y"]-d["other_2y"])*100-d["diff_bp"],5)
        note("Yield differential",currency,"Drivers component yields","Drivers spread",d["as_of"],d["as_of"],
             equal(gap,0),"US minus other, both two-year yields at the last common date.",gap,"bp")
        for key,name in (("us_2y","United States"),("other_2y",{"EUR":"Euro area","JPY":"Japan"}[currency])):
            a=cc[name,"yield_2y"]
            gap=round((d[key]-a["v"])*100,5)
            clock=d["as_of"]==a["d"]
            note("Two-year input",currency+"/"+name,"Drivers","Countries",d["as_of"],a["d"],
                 equal(gap,0) if clock else "different_cut",
                 "Common-date leg compared to the latest single-country release. "+("Same cut." if clock else "Delta spans different sessions."),gap,"bp")
    return cc


def flows(cc):
    tic=json.loads((HERE/"g4/tic.json").read_bytes())
    term=tic["study_last_month"]
    eq=next(r for r in tic["comparisons"] if r["indicator"]=="tic_net_us_equities" and r["period"][:7]==term)
    assert tic["countries_code"]!=tic["broader_code"] and eq["period"]<=cc["United States","tic_net_us_equities"]["d"]
    note("US TIC population","US equities","Countries","Flows study definition",eq["period"],eq["period"],
         "different_basis","TIC All Countries 69995 excludes international and regional organisations. "
         "The study defines Grand Total 99996. The difference uses the rounded Treasury release, "
         "not a stored study estimate or the live fund panel.",eq["countries_minus_broader_usd_m"],"USD millions")
    claims=rows(read("alt"),"series","id")["claims"]["latest"]
    for k in ("jobless_claims","weekly_claims"):
        co=cc["United States",k]
        note("Initial claims",k,"US Countries","Alt data",co["d"],claims["date"],
             equal((co["v"],co["d"]),(claims["value"],claims["date"])),"Initial claims, persons. Same week ending date.")
    series=rows(read("asiaflows"),"series","id")
    # Compare original local units only. Never export recovery-state inputs.
    table=read("asiaflows","asiaflows_state")["raw"]["mof"]
    end=max(table)
    for k,side in (("bond","bonds"),("equity","equity")):
        r=cc["Japan","foreign_"+k+"_flow"]
        s=series["jp_nonres_"+side]
        ok=r["d"]==s["as_of"]==end and r["v"]==table[end]["nonres_"+side]
        note("MOF inward",k,"Japan Countries","Asia flows",r["d"],end,equal(ok,True),
             "Nonresident net buying in JPY 100m, before USD conversion. Resident purchases abroad are the other direction.")
    for c,k,description in (
        ("Taiwan","tw_foreign","TWSE foreign plus foreign dealers in Asia flows. Countries excludes the dealer line."),
        ("South Korea","kr_foreign_kospi","Asia flows KOSPI via Naver includes Nextrade. Countries KRX-only coverage and earlier date."),
        ("India","in_fpi_equity","Exchange provisional cash versus NSDL FPI with primary activity. Different source and population.")):
        r=cc[c,"foreign_equity_flow"]
        note("Foreign equity flows",c,"Countries","Asia flows",r["d"],series[k]["as_of"],"different_basis",description)
    note("Country flow label","Japan","Asia flows","Drivers / Flows",end,read("flows")["as_of"],
         "different_basis","National cross-border securities transactions vs a selected set of US equity funds domiciled in Japan.")


def clocks(summary,cc):
    h=rows(read("hybrid"),"universe","symbol")
    v=rows(read("vol"),"universe","symbol")
    season=rows(read("seasonality","meta"),"series","id")
    analogs=rows(read("analogs","index"),"universe","symbol")
    for k in sorted(h.keys() & v.keys()):
        x,y=h[k],v[k]
        a,b=x["last_date"],y["last_date"]
        fx=x["asset_class"]=="fx" and len(k)==6
        if fx:
            ok=all(x[f]==y[f] for f in ("first_date","last_date","stale"))
            note("FX coverage",k,"Hybrid","Vol",a,b,equal(ok,True),
                 "First and last observations and stale bit. NY close with documented H.10 fill exceptions. No level assertion.")
        else:
            desc="Dates only. Same provider." if x["provider"]==y["provider"] else "Different source or instrument. No price comparison."
            if a!=b and x["asset_class"]=="equities":
                desc="Vol accepts verified local closes after Hybrid's global cut."
            note("Other coverage",k,"Hybrid","Vol",a,b,
                 "different_basis" if x["provider"]!=y["provider"] else dates(a,b),desc)
    fx_names={"Australia":"AUDUSD","Brazil":"USDBRL","Canada":"USDCAD","China":"USDCNY",
              "Euro area":"EURUSD","India":"USDINR","Indonesia":"USDIDR","Japan":"USDJPY",
              "Malaysia":"USDMYR","Mexico":"USDMXN","New Zealand":"NZDUSD","Philippines":"USDPHP",
              "Singapore":"USDSGD","South Africa":"USDZAR","South Korea":"USDKRW","Switzerland":"USDCHF",
              "Taiwan":"USDTWD","Thailand":"USDTHB","United Kingdom":"GBPUSD"}
    for (country,key),r in sorted(cc.items()):
        if key!="fx_usd":
            continue
        k=fx_names[country]
        basis="BIS" if "bis.org" in r["src"] else "ECB cross via Banca d'Italia"
        note("FX reference",country+"/"+k,"Countries","Trend",r["d"],summary[k]["last_bar_date"],
             "different_basis",basis+" reference vs New York roll. Direction can differ. Not interchangeable.")
    for k in sorted(h.keys() & summary.keys()):
        if h[k]["asset_class"]!="fx" or len(k)!=6:
            continue
        day=summary[k]["last_bar_date"]
        for title,universe,field in (("Hybrid",h,"last_date"),("Vol",v,"last_date"),
                                    ("Seasonality",season,"last"),("Analogs",analogs,"last")):
            if k not in universe:
                continue
            x=universe[k]
            cut=x.get(field)
            how=dates(day,cut)
            desc="NY close dates. Provider and fallback coverage can differ. No spot values required."
            if title=="Analogs":
                if x.get("issue") or not x.get("rev"):
                    how="withheld"
                    desc="No usable comparison book in the weekly edition."
                else:
                    desc="Weekly Analogs vs daily Trend. "+("Already behind the weekly build's expected date." if cut<x["expected"] else "Through the expected weekly cut.")
            note("FX sessions",k,"Trend",title,day,cut,how,desc)


def receipts():
    h = read("health")
    names={r["branch"]:r for r in h["tabs"]}
    for name,r in sorted(names.items()):
        a=r.get("as_of")
        b=""
        if name in ("technicals","drivers","hybrid","vol"):
            b=max(x["last"] for x in read(name,"freshness")["series"] if x["calendar"]=="FX"
                  and "/" not in x["id"] and x["last"])
            desc="Newest FX spot in the freshness ledger, not the build time."
        elif name=="trend":
            b=min(x["last_date"] for x in read(name,"labels")["rows"] if x["cls"]=="fx" and x["last_date"])
            desc="Oldest FX label by design."
        elif name=="countries":
            b=read(name)["as_of"]
            desc="Countries publication day. Age of a single release must be checked separately."
        elif name=="cftc":
            b=read(name)["meta"]["report_date"]
            desc="Position date, not release day."
        elif name in ("alt","asiaflows"):
            b=read(name)["today_sgt"]
            desc="Build day in Singapore, not the latest individual observation."
        elif name=="flows":
            b=read(name)["as_of"]
            desc="Collection cadence is separate. Receipt had an older generation than the captured data branch."
        else:
            assert name=="history"
            desc="Private History unavailable. Receipt dates and counts only."
        note("Watchdog",r["tab"],"Health",r["tab"],a,b,
             dates(a,b) if b else "private_unverified",f"{h['checked_utc']} {r['status']}. {desc}")
    for k,b,d in (("seasonality","Seasonality",read("seasonality","meta")["asof"]),
                  ("technicals-h4","Technicals 4H",read("technicals-h4","h4")["generated_utc"]),
                  ("analogs","Analogs",read("analogs","index")["cutoff"])):
        assert k not in names
        note("Watchdog",b,"Health",b,"",d,"no_counterpart","Absent in the pinned receipt. See G9 publication-clock tests.")


def main():
    OUT.clear()
    summary=trend()
    cot(summary)
    cc=policy_and_rates()
    flows(cc)
    clocks(summary,cc)
    receipts()
    assert len({r[:4] for r in OUT})==len(OUT)
    assert not [r for r in OUT if r[6]=="unresolved"],"Investigate the conflicting observation"
    with (HERE/"consistency.csv").open("w") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["quantity","series","left","right","left_date","right_date","result","difference","units","explanation"])
        w.writerows(OUT)
    by={k:dict(Counter(r[6] for r in OUT if r[0]==k)) for k in sorted(set(r[0] for r in OUT))}
    checks={"rows":len(OUT),"verdicts":dict(Counter(r[6] for r in OUT)),"checks":by}
    (HERE/"consistency.json").write_text(json.dumps(checks,sort_keys=True,indent=2)+"\n")
    print(json.dumps(checks["verdicts"],sort_keys=True))


if __name__=="__main__":
    main()
