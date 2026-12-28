"""C10 verbal warnings. No prices, labels or intervention dates enter this script.

python verbal.py                       # offline replay from compact source extracts
python verbal.py --sources             # rebuild extracts from cached pages/direct HTTP
python verbal.py --gdelt               # query official timelinevolraw; needs internet
python verbal.py --sources --gdelt     # rebuild all, including official roster

Missing sources never become evidence for tier zero. GDELT DOC is the requested
measure. The secondary conference index is explicitly a different data source.
It tracks remarks, not news wires, and uses the spoken day, not the posting date.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
RAW = HERE / "work" / "verbal"
START = dt.date(2015, 1, 1)
STOP = dt.date(2026, 12, 16)  # final completed session at research cutoff
DOC_START = dt.date(2017, 1, 1)
DOC = "https://api.gdeltproject.org/api/v2/doc/doc"
V1 = "https://data.gdeltproject.org/events/index.html"
MOF = "https://www.mof.go.jp/"
FSA = "https://www.fsa.go.jp/common/conference/"
ARCHIVE = urljoin(MOF, "public_relations/conference/index.html")
SPEECHES = urljoin(MOF, "public_relations/statement/fiscal_policy_speech/index.html")
HISTORY = "https://blog.gdeltproject.org/doc-2-0-updates-1-5-year-searching-and-updated-mobile-interface/"
MIRROR = "https://huggingface.co/datasets/Toshi33/azsh-uk-data"
DAY = dt.timedelta(days=1)
# Romanisations of surnames in Japanese Finance Ministry speeches and staff announcements.
# A surname only qualifies if its official source is also found by roster() below.
ROMAN = {"麻生": "Aso", "鈴木": "Suzuki", "加藤": "Kato", "片山": "Katayama",
         "山崎": "Yamasaki", "浅川": "Asakawa", "武内": "Takeuchi", "岡村": "Okamura",
         "神田": "Kanda", "三村": "Mimura"}
TERMS = {
    1: ("watching", "monitoring", "vigilant", "watch closely", "closely watch"),
    2: ("excessive", "one-sided", "rapid moves", "speculative moves"),
    3: ("decisive", "all options", "will not rule out", "bold action", "rate check",
        "rate checks", "without ruling out", "decisive steps"),
}
# Conference alternative. Formula frozen without use of intervention labels.
FX = re.compile(r"為替|円(?:安|高|相場|ドル|の対ドル|売り|買い)|ドル(?:円|・円)|通貨安")
TIER = {
    3: re.compile(r"断固|果断|大胆な(?:行動|対応|措置)|(?:あらゆる|全ての|すべての)(?:手段|選択肢|オプション)"
                  r"|(?:選択肢|手段|オプション|介入).{0,15}?排除(?:しな|せず|することなく|いたしません|しません)"
                  r"|あらゆることを排除することな(?:し|く)|レートチェック"),
    2: re.compile(r"過度(?:な|の)(?:相場|変動|動き|乱高下|円安|円高|為替|投機)|行き過ぎ|一方的な(?:動き|変動|円安|円高)|投機(?:的|筋|による)"
                  r"|急(?:速|激)な(?:為替|変動|動き|円安|円高)"),
    1: re.compile(r"注視|注意深く|緊張感|警戒感|見守|よく見て|しっかり見て"),
}
SPEAKER = re.compile(r"(問|答|大臣|財務官|総裁|日銀総裁|植田総裁|黒田総裁|副大臣|記者)\)")
DATE = re.compile(r"(平成|令和)(元|\d+)年(\d+)[年月](\d+)日")
FSA_URL = re.compile(r"https://www\.fsa\.go\.jp/common/conference/minister/(\d{4}[ab])/(\d{8})[-\w]*\.html")


def normal(s):
    return re.sub(r"[\s\u3000]+", "", unicodedata.normalize("NFKC", s))


def jpdate(text):
    m = DATE.search(normal(text))
    if m is None:
        return None
    era, y, mth, day = m.groups()
    return dt.date((2018 if era == "令和" else 1988) + int(y.replace("元", "1")), int(mth), int(day))


def days():
    return [START + DAY*i for i in range((STOP - START).days + 1)]


def read(name):
    with (HERE / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(name, rows, fields=None):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def fetch(url, timeout=25):
    req = Request(url, headers={"User-Agent": "C10-PublicResearch/1.0"})
    with urlopen(req, timeout=timeout) as r:
        return r.read()


def page(url):
    """Date-independent local cache of official source HTML."""
    from lxml.html import fromstring
    target = RAW / url.split("://")[1].replace("/", "_")
    if not target.exists():
        for attempt in range(3):
            try:
                target.write_bytes(fetch(url))
                break
            except HTTPError as e:
                if e.code == 404 or attempt == 2:
                    raise
                time.sleep(3)
    return fromstring(target.read_bytes().decode("utf-8-sig"))


def gdelt_url(names, terms, year):
    both = "yen (" + " OR ".join(names) + ") (" + " OR ".join(
        '"' + t + '"' for t in terms) + ")"
    begin = max(dt.date(year, 1, 1), DOC_START)
    end = min(dt.date(year, 12, 31), STOP)
    return DOC + "?" + urlencode(dict(query=both, mode="timelinevolraw", format="json",
                                      startdatetime=f"{begin:%Y%m%d}000000",
                                      enddatetime=f"{end:%Y%m%d}235959"))


def doc_query(officials):
    """Daily totals via a union query and two nested subsets. No double counting."""
    names = sorted({x["roman"] for x in officials})
    data = defaultdict(dict)
    requests = []
    blocked = False
    for year in range(STOP.year, DOC_START.year-1, -1):
        for level in (1, 2, 3):
            terms = [w for t in TERMS if t >= level for w in TERMS[t]]
            url = gdelt_url(names, terms, year)
            path = RAW / f"doc-{year}-{level}.json"
            reason = ""
            n = 0
            try:
                if not path.exists():
                    if requests:
                        time.sleep(6)
                    raw = fetch(url, 45)
                    parsed = json.loads(raw)
                    if "timeline" not in parsed:
                        raise ValueError("No timeline in DOC response")
                    path.write_bytes(raw)
                vals = json.loads(path.read_text())["timeline"][0]["data"]
                dates = [dt.datetime.strptime(v["date"][:8], "%Y%m%d").date() for v in vals]
                if len(dates) != len(set(dates)):
                    raise ValueError("Received intraday observations, need daily counts")
                for date, v in zip(dates, vals):
                    if date.year == year and DOC_START <= date <= STOP and v.get("norm", 0) > 0:
                        data[date][level] = int(v["value"])
                        n += 1
                reason = "UTC day. Nonpositive or missing monitored-news denominator excluded."
            except Exception as e:
                reason = str(e)[:200]
                blocked = "403" in reason or "Forbidden" in reason
            requests.append(dict(source=f"GDELT DOC articles in tier >= {level}", url=url,
                                 start=max(DOC_START,dt.date(year,1,1)), end=min(STOP,dt.date(year,12,31)),
                                 rows=n, notes=reason))
            if blocked:
                break
        if blocked:
            break
    write("verbal_queries.csv", requests)
    valid = []
    for day, counts in sorted(data.items()):
        if set(counts) == {1,2,3} and counts[1] >= counts[2] >= counts[3] >= 0:
            valid.append(dict(date=day, articles=counts[1], tier_ge_2=counts[2], tier_ge_3=counts[3]))
    write("verbal_gdelt_counts.csv", valid, ["date", "articles", "tier_ge_2", "tier_ge_3"])


def gdelt_daily():
    counts = {r["date"]: r for r in read("verbal_gdelt_counts.csv")}
    out = []
    for d in days():
        x = counts.get(d.isoformat())
        tier, count = None, None
        coverage = "before DOC" if d < DOC_START else "unavailable"
        if x is not None:
            count, second, third = [int(x[k]) for k in ("articles", "tier_ge_2", "tier_ge_3")]
            assert count >= second >= third >= 0
            tier = 3 if third else 2 if second else int(count > 0)
            coverage = "observed"
        out.append(dict(date=d, tier=tier, articles=count, coverage=coverage, source="GDELT DOC"))
    write("verbal.csv", out)
    return out


def fsa_cache():
    """Read the Exa text of FSA's mirror of the Finance Minister's conferences.

    Public HTML cannot be downloaded directly in this environment. If only
    the compact CSV is present, --sources re-reads those URLs via HTTPS.
    """
    texts, archival_periods, discovered = {}, set(), set()
    for f in sorted(RAW.glob("fsa-index-*.json")):
        result = unicodedata.normalize("NFKC", json.loads(f.read_text())[0])
        for half, body in re.findall(
            r"URL: https://www.fsa.go.jp/common/conference/(\d+[ab]).html(.*?)(?=\nURL:|\Z)", result, re.S
        ):
            dates = [dt.date(int(half[:-1]), int(m), int(d)) for _,_,m,d in DATE.findall(body)]
            if dates:
                archival_periods.add(half)
            for d, n in Counter(dates).items():
                for k in range(1, n+1):
                    discovered.add(f"{FSA}minister/{half}/{d:%Y%m%d}-{k}.html")
    # Incomplete half-year indexes are supplemented by site-restricted search.
    for f in sorted(RAW.glob("fsa-missing-*.json")):
        discovered.update(x for x in json.loads(f.read_text()) if FSA_URL.fullmatch(x))
    for f in sorted(RAW.glob("fsa-*.json")):
        if not re.match(r"fsa-(test|more|doc|retry)-",f.name):
            continue
        for part in re.split(r"^URL: ", json.loads(f.read_text())[0], flags=re.M)[1:]:
            link, body = part.split("\n", 1)
            if not FSA_URL.fullmatch(link):
                continue
            body = re.split(r"\n# [^\n]+\n?$|\nError fetching", body)[0]
            seen = set()
            while (m := re.search(r"and offset=(\d+) to read more", body)):
                offset = m[1]
                tail = RAW / ("fsa-tail-" + Path(link).stem + "-" + offset + ".json")
                if not tail.exists() or offset in seen:
                    break
                seen.add(offset)
                raw = json.loads(tail.read_text())[0]
                if "\nURL: " + link + "\n" not in raw:
                    break
                body = body.split("[Showing characters")[0].rstrip() + raw.split("\nURL: "+link+"\n",1)[1]
            texts[link] = body
    return texts, archival_periods, discovered


def official_chapters():
    """MoF archive links determine the handoff between the two official archives."""
    idx = page(ARCHIVE)
    months = [urljoin(ARCHIVE, a.get("href")) for a in idx.xpath("//main//a[@href]")
              if re.search(r"/\d{5,6}\.html$", a.get("href"))]
    links = set()
    with ThreadPoolExecutor(3) as pool:
        for u, doc in zip(months, pool.map(page, months)):
            for a in doc.xpath("//main//a[@href]"):
                if "記者会見" in a.getparent().text_content() and re.search(r"my\d{8}",a.get("href")):
                    links.add(urljoin(u,a.get("href")))
    return sorted(links), months


def direct_read(url):
    try:
        doc = page(url)
        blocks = doc.xpath("//main") or doc.xpath("//body")
        return blocks[0].text_content()
    except Exception:
        return ""


def get_sources():
    fsa, valid, found = fsa_cache()
    if not found and (HERE / "verbal_evidence.csv").exists():
        # Conference archives roll off the live site. Retain the exact original URLs.
        links = [x["url"] for x in read("verbal_evidence.csv") if x["archive"]=="MoF index"]
        months = [x["url"] for x in read("verbal_archives.csv") if x["url"].startswith(MOF)]
    else:
        links, months = official_chapters()
    handoff = min(dt.datetime.strptime(re.search(r"my(\d{8})",u)[1], "%Y%m%d").date()
                  for u in links).replace(day=1)
    if not found:
        found = {x["url"] for x in read("verbal_evidence.csv") if x["url"].startswith(FSA)}
        valid = {FSA_URL.fullmatch(x["url"])[1] for x in read("verbal_evidence.csv")
                 if x["archive"]=="FSA index"}
    earlier = [u for u in sorted(found) if FSA_URL.fullmatch(u)[2] < handoff.strftime("%Y%m%d")]
    if not fsa:
        try:
            page(FSA + FSA_URL.fullmatch(earlier[0])[1] + ".html")
        except Exception as exc:
            raise RuntimeError("FSA unavailable. Run offline with verbal_evidence.csv.") from exc
        with ThreadPoolExecutor(3) as pool:
            fsa = dict(zip(earlier, pool.map(direct_read, earlier)))
        if not any(fsa.values()):
            raise RuntimeError("FSA access denied. Run offline with the saved verbal_evidence.csv.")
    with ThreadPoolExecutor(3) as pool:
        mof = dict(zip(links, pool.map(direct_read, links)))
    all_pages = {u:fsa.get(u,"") for u in earlier} | mof
    origins = {u:("MoF index" if u in mof else
                  "FSA index" if FSA_URL.fullmatch(u)[1] in valid else "FSA search") for u in all_pages}
    return all_pages, origins, months


def roster(pages):
    """Identify officers by portfolio from MOF fiscal speeches and promotion notices."""
    seen = {}
    doc = page(SPEECHES)
    for a in doc.xpath("//main//a[@href]"):
        s = normal(a.text_content())
        when = jpdate(s)
        if when and START<=when<=STOP and (m:=re.search(r"おける(\w{2})財務大臣",s)):
            seen.setdefault(m[1], ("Finance minister", SPEECHES, m[0]))
    for url, body in pages.items():
        text = normal(body)
        for m in re.finditer(r"([一-龥]{2})財務官.{0,25}?勇退.{0,18}?後任には?([一-龥]{2})国際局長",text):
            for person in m.groups():
                seen[person]=("Vice Minister for International Affairs",url,m[0])
    assert set(ROMAN)<=set(seen), f"Missing source for {set(ROMAN)-set(seen)}"
    rows = [dict(surname=p,roman=ROMAN[p],role=role,url=u,evidence=s) for p,(role,u,s) in seen.items() if p in ROMAN]
    write("verbal_officials.csv", rows)
    return rows


def conference_matches(text):
    """Return tagged FX answers. A question can establish topic, never intensity."""
    chunks = SPEAKER.split(normal(text))
    last_q = ""
    for role, answer in zip(chunks[1::2], chunks[2::2]):
        if role in {"問", "記者"}:
            last_q = answer
            continue
        if role not in {"答", "大臣", "財務官"}:
            continue
        for tier, pattern in TIER.items():
            for phrase in pattern.finditer(answer):
                near = answer[max(0,phrase.start()-140):phrase.end()+140]
                # No-comment answers do not confirm a rate check. Exclude warnings
                # explicitly referring to a correction of excessive *yen strength*.
                if re.search(r"^レートチェック.{0,25}(答え.{0,4}できま|差し控え)", answer[phrase.start():]):
                    continue
                if re.search(r"^行き過ぎた円高の是正", answer[phrase.start():]):
                    continue
                if "制裁" in answer[max(0,phrase.start()-24):phrase.end()+24]:
                    continue
                # Generic watching language needs nearby context. A specific
                # warning can follow a lengthy discussion of the FX question.
                spoken_fx = FX.search(near if tier==1 else answer)
                asked_fx = FX.search(last_q) if phrase.start()<140 or tier>1 else None
                if not spoken_fx and not asked_fx:
                    continue
                fx_word = (spoken_fx or asked_fx).group(0)
                evidence = answer[max(0,phrase.start()-20):phrase.end()+20]
                yield tier, phrase.group(0), fx_word, "answer" if spoken_fx else "question", evidence


def extracts(pages, origins, officials):
    """Save metadata and one short, strongest example per conference for replay."""
    names = [x["surname"] for x in officials]
    rows = []
    for u, body in pages.items():
        archive = origins[u]
        clean = normal(body)
        link_day = dt.datetime.strptime(re.search(r"(\d{8})",u)[1],"%Y%m%d").date()
        when = jpdate(clean[:220]) if clean else None
        head = re.split("【|Xポスト|〒",clean,1)[0][:200]
        person = next((n for n in names if re.search(n+r"(?:副総理兼)?(?:財務大臣|財務官|内閣府特命担当大臣)", head)), "")
        status = "ok"
        if not clean:
            status = "missing"
        elif "to read more." in body:
            status = "truncated"
        elif not when:
            status = "undated"
        elif not person:
            status = "out of scope"
        elif not SPEAKER.search(clean) and "冒頭発言" not in clean:
            status = "no body"
        best = max(conference_matches(clean), key=lambda t:t[0], default=(0,"","","","")) if person else (0,"","","","")
        if when and abs((when-link_day).days)>45:
            # Some FSA headers carry the preceding era year. Check the stated
            # weekday plus both the date in the URL and the half-year listing.
            weekday = re.search(r"日\(([月火水木金土日])", clean[:220])
            if (weekday and weekday[1]=="月火水木金土日"[link_day.weekday()] and
                when.strftime("%m%d")==link_day.strftime("%m%d") and archive=="FSA index"):
                when = link_day
            else:
                status = "date conflict"
        rows.append(dict(date=when or link_day, archive=archive, status=status, official=ROMAN.get(person,""),
                         term=best[1], fx_term=best[2], fx_context=best[3], quote=best[4],
                         url=u, link_date=link_day, sha256_normalized=hashlib.sha256(clean.encode()).hexdigest() if clean else ""))
    # Missing guessed URLs sometimes have verified transcripts filed under a
    # different URL date. Reconcile only if a same-day conference was recovered.
    redirected = Counter(x["date"] for x in rows if x["status"]=="ok" and x["date"]!=x["link_date"])
    for x in rows:
        if x["status"]=="missing" and redirected[x["date"]]:
            x["status"]="alternate URL"
            redirected[x["date"]]-=1
    rows.sort(key=lambda x:(x["date"],x["url"]))
    write("verbal_evidence.csv",rows)
    return rows


def proxy_daily():
    evidence=read("verbal_evidence.csv")
    missing, observed = set(),set()
    matches = defaultdict(list)
    archive_by_month = {}
    for r in evidence:
        day = dt.date.fromisoformat(r["date"])
        archive_by_month[day.strftime("%Y-%m")] = r["archive"]
        if r["status"] in {"missing","truncated","undated","no body","date conflict"}:
            missing.add(day)
            continue
        if r["status"] != "ok":
            continue
        observed.add(day)
        if r["term"]:
            assert r["term"] in r["quote"] and FX.fullmatch(r["fx_term"])
            score = max(t for t,p in TIER.items() if p.fullmatch(r["term"]))
            matches[day].append(score)
    out = []
    for day in days():
        source = archive_by_month.get(day.strftime("%Y-%m"),"unavailable")
        # A search-only half-year can establish a positive or negative on
        # a transcribed day. It cannot establish no press conference existed.
        invalid = day in missing or source=="unavailable" or (source=="FSA search" and day not in observed)
        n = None if invalid else len(matches[day])
        tier = None if invalid else max(matches[day],default=0)
        coverage = "unverified" if invalid else "transcribed" if day in observed else "unlisted in archive"
        out.append(dict(date=day,tier=tier,articles=n,coverage=coverage,source=source))
    write("verbal_proxy.csv",out)
    return out


def coverage(gdelt,proxy):
    obs = read("verbal_evidence.csv")
    cover = []
    def row(source,url,subset,note):
        ds = sorted(str(r["date"]) for r in subset)
        cover.append(dict(source=source,url=url,start=ds[0] if ds else None,end=ds[-1] if ds else None,
                          rows=len(ds),notes=note))
    queries = read("verbal_queries.csv")
    valid = [r for r in gdelt if r["tier"] is not None]
    text = "See verbal_queries.csv for every request. Blank days are unavailable."
    if not valid and any("403" in q["notes"] for q in queries):
        text += " Direct and escalated GDELT access denied at CONNECT. Exa DOC calls timed out."
    row("GDELT DOC", DOC, valid, text)
    cover.extend(queries)
    row("GDELT timeline history",HISTORY,[],"Published DOC timeline starts 2017-01-01.")
    row("GDELT 1.0",V1,[],"Endpoint denied by proxy. Static file index only via Exa. Coded events and URLs alone do not establish a full-text match.")
    row("GDELT Japan mirror",MIRROR,[],"Read description only. Parquet downloads unavailable. No mirror observations used.")
    officials = read("verbal_officials.csv")
    cover.append(dict(source="MoF minister and FX deputy roster",url=SPEECHES,start=START,end=STOP,
                      rows=len(officials),notes="Fiscal speeches and personnel announcements. All appointment URLs and matching excerpts in verbal_officials.csv."))
    row("MoF press conference proxy",ARCHIVE,[r for r in obs if r["archive"]=="MoF index" and r["status"]=="ok"],
        "Japanese spoken Q&A dates. Speech day may predate transcript posting. Individual URLs and short evidence in verbal_evidence.csv.")
    for r in read("verbal_archives.csv"):
        u=r["url"]
        if u.startswith(FSA):
            subset=[x for x in obs if "/"+Path(u).stem+"/" in x["url"] and x["status"]=="ok"]
            row("FSA minister archive",u,subset,r["notes"])
        else:
            subset=[x for x in obs if x["url"].startswith(MOF) and x["date"].startswith(r["month"]) and x["status"]=="ok"]
            row("MoF monthly archive",u,subset,r["notes"])
    row("MoF/FSA verbal proxy",ARCHIVE,[r for r in proxy if r["tier"] is not None],
        "Calendar days scored. Counts qualifying transcripts, never a GDELT observation. Blank if incomplete. A zero refers only to this indexed official corpus.")
    write("verbal_coverage.csv",cover)


def indexes(months,origins):
    rows = []
    for m in sorted(months):
        day=normal(page(m).findtext("head/title"))
        era,year,month=re.search(r"(令和|平成)(\d+)年(\d+)月",day).groups()
        date=dt.date((2018 if era=="令和" else 1988)+int(year),int(month),1)
        rows.append(dict(url=m,month=date.strftime("%Y-%m"),notes="Direct MoF index. Month taken from page heading."))
    for k in sorted(set(FSA_URL.fullmatch(u)[1] for u in origins if u.startswith(FSA))):
        source=next(v for u,v in origins.items() if "/"+k+"/" in u)
        rows.append(dict(url=FSA+k+".html",month=k,notes="Official FSA mirror via Exa. "+(
            "Half-year index supplemented by site-restricted URL search." if source=="FSA index"
            else "Index text unavailable. Search only. No imputed zeros on days without a verified transcript.")))
    write("verbal_archives.csv",rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources",action="store_true")
    parser.add_argument("--gdelt",action="store_true")
    args=parser.parse_args()
    if args.sources or args.gdelt:
        RAW.mkdir(parents=True,exist_ok=True)
    if args.sources:
        pages,origins,months = get_sources()
        speakers=roster(pages)
        indexes(months,origins)
        extracts(pages,origins,speakers)
    if args.gdelt:
        doc_query(read("verbal_officials.csv"))
    gdelt=gdelt_daily()
    proxy=proxy_daily()
    coverage(gdelt,proxy)
    for name,rs in (("GDELT",gdelt),("MoF/FSA only",proxy)):
        print(name,Counter(x["tier"] for x in rs))


if __name__=="__main__":
    main()
