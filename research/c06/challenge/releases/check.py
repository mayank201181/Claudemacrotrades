"""Additional original releases. Save differences and check results, not source series."""
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from assemble import write_rows
from snapshot import CACHE, get

URLS = json.loads((HERE/"fetch.mjs").read_text().split("export const urls = ")[1].split(";")[0])
COMPACT = {(r["c"],r["i"]):r for r in get("countries","countries.json")["rows"]}
SNAP = get("countries","snapshot.json")["series"]
SOURCES = []


def read(key):
    p = CACHE/"report-paper"/(key+".md")
    raw = p.read_text()
    assert "URL: "+URLS[key] in raw
    SOURCES.append(dict(id=key,url=URLS[key],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                        cached_utc=datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
                        partial_text="Showing characters" in raw))
    return unicodedata.normalize("NFKC",raw)


def end(y,m):
    y,m = int(y),int(m)
    return date(y,m,monthrange(y,m)[1]).isoformat()


def wages(key):
    text = read(key)
    published, period, basis, total = (
        re.search(r"(\d{4})\(令和\d+\)年(\d+)月(\d+)日",text),
        re.search(r"毎月勤労統計調査\s*(\d{4})\(令和\d+\)年(\d+)月分結果(速報|確報)",text),
        re.search(r"名目賃金\(一人平均\).*?\(1\) 就業形態計",text,re.S),
        re.search(r"・現金給与総額〔規模5人以上〕 [\d,]+円\(([\d.]+)%([増減])\)",text))
    assert published and period and basis and total and basis.end()<total.start()
    assert "前年同月比を示す" in text[:total.start()]
    return dict(released=date(*map(int,published.groups())).isoformat(),
                period=end(period[1],period[2]), preliminary=period[3]=="速報",
                value=D(total[1])*(1 if total[2]=="増" else -1))


def japan():
    prelim,final,next_month = map(wages,["jpp","jps","jp"])
    w = COMPACT["Japan","wages"]
    assert prelim["preliminary"] and not final["preliminary"] and next_month["preliminary"]
    assert prelim["released"] < final["released"] < next_month["released"]
    assert prelim["period"] == final["period"] == w["d"] < next_month["period"]
    assert final["value"] == D(str(w["v"])) and final["value"] != prelim["value"]
    assert next_month["released"] in w["lag"]
    return dict(key="Japan/wages",matched_final=w["d"],first_issue=prelim["released"],
                last_issue=final["released"],revised_pp=str(final["value"]-prelim["value"]),
                newer_period=next_month["period"],newer_issue=next_month["released"],
                newer_preliminary=True,scheduled_date_agrees=True)


def sarb(key):
    body = read(key).replace("*","")
    assert "The current account transactions are all seasonally adjusted and annualised" in body
    released = datetime.strptime(re.search(r"Release date: (\d+ \w+ \d{4})",body)[1],"%d %B %Y")
    table = body.split("R billions Seasonally adjusted and annualised")[1].split("Components may not add")[0]
    main = [l for l in table.splitlines() if l.startswith("|")]
    quarters = [v.strip() for v in main[1].strip("|").split("|")[1:]]
    assert quarters.count("Year")==1
    dates = [end(released.year-int(i<quarters.index("Year")),int(q[1])*3) if q!="Year" else None
             for i,q in enumerate(quarters)]
    levels = []
    for line in main:
        if not line.startswith("| Current account balance"):
            continue
        vals = [D(x.replace(" ","")) for x in line.strip("|").split("|")[1:]]
        assert len(vals)==len(quarters)
        levels.append({d:x for d,x in zip(dates,vals) if d})
    assert len(levels)==2
    return released.date().isoformat(), *levels, " ".join(body.split())


def africa():
    old, prior, _, prelude = sarb("zas")
    new, balance, percent, report = sarb("za")
    hist = get("countries","hist/south_africa.json")
    ca,rat = (dict((d,D(str(x))) for d,x in hist[k]["p"]) for k in ["current_account","current_account_gdp"])
    assert max(ca)==max(prior)<max(balance)==max(rat)
    previous = max(ca)
    assert all(abs(ca[d]-v) <= D(".5") for d,v in prior.items())
    signed = -D(re.search(r"to a deficit of R([\d.]+) billion in the second quarter",prelude)[1])
    assert abs(ca[previous]-signed)<=D(".05")
    amended = -D(re.search(r"from a revised R([\d.]+) billion in the second quarter",report)[1])
    assert abs(balance[previous]-amended)<=D(".5")
    note = D(re.search(r"current account as a percentage of GDP was (-?[\d.]+)%",report)[1])
    assert abs(rat[max(rat)]-note)<=D(".005")
    annualised=D(re.search(r"narrowed markedly to R([\d.]+) billion in the third quarter",report)[1])
    assert abs(balance[max(balance)]+annualised)<=D(".5")
    assert all(abs(balance[d]-ca[d])>D(".5") for d in ca.keys()&balance.keys())
    ratio = COMPACT["South Africa","current_account_gdp"]
    assert abs(rat[max(rat)]-rat[previous]-D(str(ratio["chg"])))<=D(".00005")
    printed_delta=note-percent[previous]
    discrepancy=printed_delta-D(str(ratio["chg"]))
    assert abs(discrepancy)>D(".05505") and "benchmarking" in report
    # Link labels are a clue, not an assertion about the path or workbook layout.
    captions = [re.search(r"(?im)^ *(historical[ -]current[ -]account[ -]tables[^\n]+)",read(key))[1].strip()
                for key in ("zasa","zal")]
    s=SNAP["South Africa/current_account"]
    attempted=unquote(s["source_url"]).split("/")[-1].removesuffix(".xlsx")
    assert s["state"]=="retained" and s["error"]=="HTTP 404"
    assert attempted.replace(" - "," ").replace(" ","-").lower()==captions[-1]!=attempted
    return dict(key="South Africa/current_account",old_release=old,release=new,prior_period=previous,
                current_period=max(balance),old_quarters_matched=len(prior),
                revised_shared_quarters=len(ca.keys()&balance.keys()),revision_at_print_precision_bn=str(amended-signed),
                history_http=s["http"],publisher_captions=captions,template_matches_caption=False,
                ratio_agrees_at_two_places=True,
                quarterly_ratios_outside_rounding=sum(abs(percent[t]-rat[t])>D(".05") for t in percent),
                quarterly_ratios_checked=len(percent),release_minus_api_3m_pp=str(discrepancy),
                joint_rounding_max_pp="0.05505")


def nz():
    text = read("nzn")
    assert "seasonally adjusted current account deficit" in text
    published=datetime.strptime(re.search(r"Published: ([\d-]+)",text)[1],"%Y-%m-%d").date()
    vals=re.findall(r"^\| (\w{3}-\d\d) \| (-?\d+) \| (-?\d+) \| (-?\d+) \| (-?\d+) \|",text,re.M)
    rows = {end(t.year,t.month):tuple(map(int,row)) for d,*row in vals if (t:=datetime.strptime(d,"%b-%y"))}
    assert all(abs(a-b-c-d)<=2000000 for a,b,c,d in rows.values())
    s=SNAP["New Zealand/current_account"]
    assert "No publisher attachment matches" in s["error"] and s["state"]=="retained"
    assert s["observation_date"]==sorted(rows)[-2]<max(rows) and s["unit"]=="USD billion"
    return dict(key="New Zealand/current_account",prior=s["observation_date"],release=published.isoformat(),
                newer_period=max(rows),sa_local_component_identities=len(rows),tolerance_local_millions=2,
                comparable=False,reason="Seasonally adjusted domestic currency versus unadjusted converted quarterly balance")


def main():
    output=[japan(),africa(),nz()]
    note=json.dumps(output,indent=2)
    print(note)
    write_rows(HERE/"sources.csv",SOURCES)
    (HERE/"checks.json").write_text(note+"\n")


if __name__=="__main__":
    main()
