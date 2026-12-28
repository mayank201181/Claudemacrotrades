"""Source discovery and QA for verbal.py. No event files or market data needed.

    python verbal_discovery.py                 # validate saved extracts, no network
    python verbal_discovery.py --plan          # build URL list for source refresh
    python verbal_discovery.py --probe         # verify public hosts and mirrors
    python verbal_discovery.py --continue-exa  # list any truncated Exa documents

FSA read protocol used in this run
----------------------------------
1. Use the public web_fetch_exa connector to read each half-year FSA index in
   the generated plan in batches of up to five. Save the text blocks as a
   JSON list of strings under work/verbal/fsa-index-<batch>.json.
2. In web_search_exa, issue the site-restricted queries in the plan for
   each half-year and retain matching public FSA links as a JSON list in
   fsa-missing-<half>.json. Search supplements an index. Search misses
   alone do not warrant assigning tier zero to an unobserved day.
3. Run --plan again to derive the archived links plus newly discovered links.
   Fetch these via web_fetch_exa in small groups, storing text blocks in
   fsa-doc-<batch>.json (also accepts fsa-test-* and fsa-more-*).
   Run --continue-exa for URLs, exact offsets and destination filenames,
   repeating until all readable pages are complete.
4. Run python verbal.py --sources to consume that cache plus the live MoF
   archive. Full texts are not redistributed. Conference URL, transcript
   date, short excerpt, official, match fields and text hash are saved to
   verbal_evidence.csv. Without an Exa cache, --sources uses the saved
   links via public HTTP. The offline calculation uses only supplied extracts.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import time
from collections import Counter
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from verbal import (ARCHIVE, DOC, FSA, FSA_URL, MIRROR, RAW, ROMAN, SPEECHES,
                    START, STOP, V1, conference_matches, days, fetch, fsa_cache, read)


def save(name, obj):
    RAW.mkdir(exist_ok=True, parents=True)
    (RAW / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False))


def plan():
    old = read("verbal_archives.csv")
    starts = [dt.date.fromisoformat(row["month"]+"-01") for row in old if not row["url"].startswith(FSA)]
    handoff = min(starts)
    semesters = [f"{y}{h}" for y in range(START.year, handoff.year+1)
                 for h,month in [("a",1),("b",7)] if dt.date(y,month,1)<handoff]
    _, _, found = fsa_cache()
    indexed = [x["url"] for x in read("verbal_evidence.csv") if x["url"].startswith(FSA)]
    urls = sorted(u for u in set(indexed) | found if FSA_URL.fullmatch(u)
                  and FSA_URL.fullmatch(u)[2] < handoff.strftime("%Y%m%d"))
    save("verbal_plan.json", {
        "FSA_indexes":[f"{FSA}{k}.html" for k in semesters],
        "FSA_queries":[f'site:www.fsa.go.jp/common/conference/minister/{k}/ "財務大臣" 記者会見'
                       for k in semesters],
        "FSA_urls":urls,
        "MoF_months":[x["url"] for x in old if not x["url"].startswith(FSA)],
        "MoF_archive":ARCHIVE, "MoF_fiscal_speeches":SPEECHES,
        "GDELT_attempts":[q["url"] for q in read("verbal_queries.csv")],
    })
    print("FSA access plan",len(urls),"URLs",len(semesters),"semesters")


def continuations():
    jobs = []
    for f in sorted(RAW.glob("fsa-*.json")):
        if not re.match("fsa-(test|more|doc|tail|retry)-",f.name):
            continue
        content=json.loads(f.read_text())[0]
        for part in re.split("^URL: ",content,flags=re.M)[1:]:
            url=part.split("\n")[0]
            m=re.search(r"and offset=(\d+) to read more",part)
            if m and FSA_URL.fullmatch(url):
                key=f"fsa-tail-{url.split('/')[-1].split('.')[0]}-{m[1]}.json"
                if not (RAW/key).exists():
                    jobs.append({"url":url,"offset":int(m[1]),"file":key})
    save("verbal_continuations.json",jobs)
    print("Outstanding continuation reads",len(jobs))


def probe():
    """Optional public source and GitHub mirror availability checks."""
    status = []
    urls = [x["url"] for x in read("verbal_queries.csv")][:1]
    urls += [V1, "https://www.gdeltproject.org/data.html", MIRROR,
             "https://azsh.uk/data/index.json",
             "https://warp.ndl.go.jp/web/20230403090503/www.mof.go.jp/public_relations/conference/index.html",
             FSA+"2022b.html", ARCHIVE, SPEECHES]
    for url in urls:
        try:
            with urlopen(Request(url,headers={"User-Agent":"C10-PublicResearch/1.0"}),timeout=25) as r:
                result = f"HTTP {r.status}. Sample bytes {len(r.read(1024))}"
        except Exception as exc:
            result=str(exc)[:160]
        status.append({"url":url,"result":result})
    for query in ["gdelt japan","gdelt yen","azsh-uk-data","gdelt foreign exchange","gdelt forex",
                  "gdelt financial news dataset","gdelt exchange rates","yen news dataset",
                  "japan fx intervention","usd/jpy news dataset","gdelt data archive",
                  "japan gdelt articles","gdelt historical news"]:
        url="https://api.github.com/search/repositories?"+urlencode({"q":query})
        try:
            data = json.loads(fetch(url))
            result=[x["full_name"] for x in data["items"]]
        except Exception as exc:
            result=str(exc)[:160]
        status.append({"url":url,"result":result})
        time.sleep(2)
    save("verbal_probe.json",status)


def qa():
    expected = [x.isoformat() for x in days()]
    gp, mp = read("verbal.csv"), read("verbal_proxy.csv")
    evidence = read("verbal_evidence.csv")
    assert {x["surname"] for x in read("verbal_officials.csv")}==set(ROMAN)
    for rows in (gp,mp):
        assert [r["date"] for r in rows]==expected
        for r in rows:
            assert bool(r["tier"])==bool(r["articles"])
            if r["tier"]:
                assert int(r["tier"]) in range(4)
                assert (int(r["tier"])>0)==(int(r["articles"])>0)
    assert all(r["tier"]=="" for r in gp if r["coverage"]!="observed")
    assert all(r["tier"]=="" for r in mp if r["coverage"]=="unverified")
    assert all(start["date"]<=STOP.isoformat() for start in evidence)
    assert len(set(x["url"] for x in evidence))==len(evidence)
    verified=[x for x in evidence if x["status"]=="ok"]
    assert all(urlsplit(r["url"]).hostname in {"www.mof.go.jp","www.fsa.go.jp"} for r in verified)
    assert all(len(r["sha256_normalized"])==64 for r in verified)
    assert len(set(r["sha256_normalized"] for r in verified))==len(verified)
    assert all(r["official"] in ROMAN.values() for r in verified)
    counts=Counter(x["date"] for x in verified if x["term"])
    for x in mp:
        if x["tier"]:
            assert int(x["articles"])==counts[x["date"]]
    # Synthetic negative controls. A question is not a warning, an answer on
    # another topic is not an FX warning, and the BoJ governor is not the MoF.
    cases = [
        ("問）為替には断固たる対処ですか。答）コメントを控えます。",0),
        ("問）財政について。答）断固たる措置を取ります。",0),
        ("問）為替について。総裁）断固たる措置を取ります。",0),
        ("問）為替について。答）レートチェックについてはお答えできません。",0),
        ("問）為替について。答）緊張感を持って注視しています。",1),
        ("問）為替について。答）過度な変動は望ましくない。",2),
        ("問）為替について。答）過度な変動にあらゆる選択肢を排除せず。",3),
        ("問）為替について。答）必要があればいつでも躊躇なく果断な措置をとる。",3),
        ("問）為替について。答）制裁については断固とした措置を取る。",0),
    ]
    for text,label in cases:
        assert max((v[0] for v in conference_matches(text)),default=0)==label
    print("Verified transcript count",len(verified))
    print("Conference calendar tiers",Counter(x["tier"] or "unknown" for x in mp))
    print("GDELT calendar tiers",Counter(x["tier"] or "unknown" for x in gp))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--plan",action="store_true")
    cli.add_argument("--probe",action="store_true")
    cli.add_argument("--continue-exa",action="store_true")
    args=cli.parse_args()
    if args.plan:
        plan()
    if args.probe:
        probe()
    if args.continue_exa:
        continuations()
    qa()
