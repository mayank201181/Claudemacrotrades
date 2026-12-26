"""Independent Alt panel census, daily alert arithmetic and publisher spot checks. Dates and differences only."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import csv
import io
import json
import re

import xlrd

from access import ALT, EIA, POSTINGS, HERE, download


PANELS = {p["id"]:p for p in ALT["series"]}
COVID = date(2020,3,1),date(2022,3,31)


def rank(sample,value):
    return round(50*sum(int(x<value)+int(x<=value) for x in sample)/len(sample),1)


def expected_alert(panel):
    m=panel["latest"]
    if panel["state"]!="current":
        return False
    if panel["kind"]=="daily":
        p,q=m["pct_yoy28_adj"],m["pct_yoy91"]
        turn=bool(m["flip28"]) and abs(m["yoy28_adj"])>=.02
        return turn or (p>=95 and q>=80) or (p<=5 and q<=20)
    if panel["kind"]=="weekly":
        p=m["pct_yoy4"]
        return p<=10 or p>=90
    return panel["alert"] and (m["pct"]<=10 or m["pct"]>=90)


def census():
    counts=Counter()
    alerts={a[2:].split(" | ")[0] for a in ALT["alerts"]}
    for key,p in PANELS.items():
        end=date.fromisoformat(p["as_of"])
        age=(date.fromisoformat(ALT["today_sgt"])-end).days
        assert age==p["age_days"] and (age<=p["max_lag"])==(p["state"]=="current")
        assert expected_alert(p)==(key in alerts)
        h,m=p["hist"],p["latest"]
        assert h["d"][-1]==m["date"]==p["as_of"]
        fields={"daily":["yoy7_adj","yoy28_adj","yoy91"],"weekly":["yoy4","yoy13"],"level":["v"]}[p["kind"]]
        for field in fields:
            assert h[field][-1]==m["value" if field=="v" else field]
        counts[p["kind"]]+=1
        if not p.get("touches"):
            counts["no_touches"]+=1
        if p["kind"]=="daily":
            table=p["overlay"]["series"]
            counts["overlays_with_2022"]+=int("2022" in table)
            counts["seasonal_ranks_with_2022"]+=int(2022 in m["seasonal_years"])
            counts["with_2019"]+=int("2019" in table)
            if m["vs2019_7"] is not None:
                n=p["overlay"]["len"]-p["overlay"]["end_offset"]-1
                now=table[str(end.year)][n]
                base=table["2019"][n]
                # Whole-unit rounded overlay bounds must contain the displayed comparison.
                assert (now-.5)/(base+.5)-1-.000051 <= m["vs2019_7"] <= (now+.5)/(base-.5)-1+.000051
            assert (end-date.fromisoformat(m["day_comp"])).days==364
            counts["daily_with_364_day_reference"]+=1
        if key.startswith("pw_exp_"):
            counts["ports_world" if key.endswith("_wld") else "ports_economies"]+=1
        elif key.startswith("pw_imp_"):
            counts["ports_imports"]+=1
        elif key.startswith("pw_cp_"):
            counts["passages"]+=1
    return dict(counts=counts,alerts_checked=len(alerts),stale_alerts=0,
                missing_touches=[k for k,p in PANELS.items() if not p.get("touches")])


def fuel_data(code):
    w=xlrd.open_workbook(file_contents=download(EIA.format(code)))
    sheet=w.sheet_by_name("Data 1")
    assert sheet.cell_value(1,1)==code and "Thousand Barrels per Day" in sheet.cell_value(2,1)
    return {xlrd.xldate_as_datetime(sheet.cell_value(i,0),w.datemode).date():sheet.cell_value(i,1) for i in range(3,sheet.nrows)}


def fuel(key,code):
    series=fuel_data(code)
    p=PANELS[key]["latest"]
    cutoff=date.fromisoformat(p["date"])
    start=date.fromisoformat(p["pct_start"])
    def ratio(end,n):
        days=[end-timedelta(weeks=k) for k in range(n)]
        prev=[d-timedelta(weeks=52) for d in days]
        if not all(d in series for d in days+prev):
            return None
        return sum(series[d] for d in days)/sum(series[d] for d in prev)-1
    assert round(ratio(cutoff,1),4)==p["wk_yoy"]
    rows={}
    for n in (4,13):
        exact=[]
        old=[]
        contaminated=0
        for d in sorted(series):
            if d<start or d>cutoff:
                continue
            y=ratio(d,n)
            if y is None:
                continue
            overlap=any(end>=COVID[0] and end-timedelta(days=7*n-1)<=COVID[1] for end in (d,d-timedelta(weeks=52)))
            if not overlap:
                exact.append(y)
            # Legacy exclusion tests two single dates, regardless of window length.
            if not any(COVID[0]<=e<=COVID[1] for e in [d,d-timedelta(days=371)]):
                old.append(y)
                contaminated+=overlap
        assert round(exact[-1],4)==p[f"yoy{n}"]
        assert rank(old,old[-1])==p[f"pct_yoy{n}"]
        rows[n]=dict(yoy_matches=True,old_count=len(old),new_count=len(exact),affected_comparisons=contaminated,
                     old_pct=rank(old,old[-1]),clean_pct=rank(exact,exact[-1]))
    html=download(PANELS[key]["url"]).decode("utf8",errors="replace")
    dates=[str(datetime.strptime(s,"%m/%d/%Y").date()) for s in re.findall(r"Release Date:\s*(\d+/\d+/\d+)",html)]
    return dict(through=p["date"],latest_publisher=str(max(series)),periods=rows,history_release_and_next=dates)


def posting_index(cc):
    items=csv.DictReader(io.StringIO(download(POSTINGS.format(cc)).decode("utf-8-sig")))
    return {date.fromisoformat(r["date"]):float(r["indeed_job_postings_index_SA"])
            for r in items if r["variable"]=="total postings" and r["jobcountry"]==cc}


def postings(key):
    panel=PANELS[key]
    m=panel["latest"]
    v=posting_index(panel["country"])
    d=date.fromisoformat(panel["as_of"])
    base=date.fromisoformat(m["pct_start"])
    sample=[x for e,x in v.items() if base<=e<=d and not COVID[0]<=e<=COVID[1]]
    clean=[x for e,x in v.items() if base<=e<=d and (e<COVID[0] or e-timedelta(days=6)>COVID[1])]
    fields=dict(yoy=round(v[d]/v[d-timedelta(weeks=52)]-1,4),chg=round(v[d]-v[d-timedelta(weeks=13)],4),
                pct=rank(sample,v[d]),pct_n=len(sample),vs_base=round(v[d]/100-1,4))
    return key,dict(through=str(d),latest_publisher=str(max(v)),matches=[k for k,x in fields.items() if x==m[k]],
                    rank_changed=fields["pct"]!=rank(clean,v[d]),old_n=len(sample),clean_n=len(clean),
                    overlapping_dates=len(sample)-len(clean),
                    discrepancies=[k for k,x in fields.items() if x!=m[k]])


def main():
    out=dict(built=ALT["built_at"],snapshot=census(),jet=fuel("jet","WKJUPUS2"),gasoline=fuel("gasoline","WGFUPUS2"))
    method="https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/README.md"
    assert b"seven-day trailing average" in download(method)
    out["indeed_method"]=method
    with ThreadPoolExecutor(2) as pool:
        out["indeed"]=dict(pool.map(postings,[k for k in PANELS if k.startswith("indeed_")]))
    out["indeed_ranks_changed"]=sum(r["rank_changed"] for r in out["indeed"].values())
    out["checked_at"]=datetime.now(timezone.utc).isoformat()
    saved=json.dumps(out,indent=2,sort_keys=True)+"\n"
    (HERE/"alt.json").write_text(saved)
    print(saved)


if __name__=="__main__":
    main()
