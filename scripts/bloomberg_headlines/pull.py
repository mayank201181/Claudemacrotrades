#!/usr/bin/env python3
"""Bloomberg headline pull (public RSS + news sitemap, no login).

Usage: python3 -I pull.py OUT_PATH [HOURS]
Writes a plain-text file of Bloomberg headlines published in the last HOURS
(default 26) hours, grouped by desk bucket. Headlines and RSS summaries only:
no article text (that needs a signed-in browser and is out of scope).
Exit code 0 when at least one source answered, 2 when none did.
"""
import html, re, subprocess, sys, time
from datetime import datetime, timezone, timedelta

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
RSS = ["markets", "economics", "politics", "technology", "industries", "businessweek"]
SITEMAP = "https://www.bloomberg.com/sitemaps/news/latest.xml"
SGT = timezone(timedelta(hours=8))

BUCKETS = [  # first match wins; order matters; each pattern is wrapped in \b(...)\b
    ("CENTRAL BANKS & RATES", r"fed|fomc|federal reserve|powell|ecb|lagarde|boj|bank of japan|ueda|boe|bank of england|bailey|rba|rbnz|snb|riksbank|norges|pboc|rbi|bok|monetary authority|bank indonesia|bsp|bnm|central bank\w*|rate (cut|cuts|hike|hikes|decision)|interest[- ]rates?|treasur(y|ies)|bunds?|gilts?|jgbs?|yields?|bonds?|curve|swaps?|inflation|cpi|pce|policymakers?|policy makers?|hawkish|dovish"),
    ("FX", r"dollar|yen|euro|yuan|renminbi|won|rupee|rupiah|ringgit|peso|baht|franc|sterling|pound|aussie|kiwi|loonie|currenc\w*|forex|fx|intervention|carry trade|rand"),
    ("ENERGY & COMMODITIES", r"oil|crude|brent|wti|opec\+?|natural gas|gas prices?|power prices?|electricity|lng|refiner\w*|gasoline|diesel|coal|copper|gold|silver|iron ore|aluminum|nickel|commodit\w*|wheat|soybeans?|corn|coffee|cocoa"),
    ("ASIA", r"china|chinese|beijing|hong kong|hang seng|japan\w*|tokyo|nikkei|topix|korea\w*|kospi|taiwan\w*|taiex|india\w*|nifty|sensex|indonesia\w*|singapore\w*|malaysia\w*|thai\w*|philippine\w*|vietnam\w*|australia\w*|asx|new zealand|asia\w*"),
    ("MACRO & POLICY", r"econom\w*|gdp|jobs|payrolls?|unemployment|jobless|recession|tariffs?|trade (war|deal|talks)|sanctions?|budget|deficits?|fiscal|shutdown|elections?|white house|trump|congress|senate|imf|g7|g20|geopolitic\w*|war|ukraine|russia\w*|israel\w*|iran\w*|middle east|pmi|retail sales|housing|brazil\w*|mexic\w*|south africa\w*|argentin\w*"),
    ("EQUITIES & CREDIT", r"stocks?|equit\w*|s&p|nasdaq|dow|stoxx|ftse|dax|cac|rally|selloff|sell-off|shares|ipos?|credit|spreads?|junk|high-yield|private credit|defaults?|hedge funds?|etfs?|volatility|vix|options|bitcoin|crypto\w*"),
]
BUCKETS = [(b, re.compile(r"\b(" + rx + r")\b")) for b, rx in BUCKETS]
SKIP_PATH = r"/(features|graphics|sessions|en/news)/|/news/videos/|/audio/"


def fetch(url):
    p = subprocess.run(["curl", "-sL", "--compressed", "-m", "25", "-A", UA, "-w", "\n%{http_code}", url],
                       capture_output=True, text=True)
    body, _, code = p.stdout.rpartition("\n")
    return (body if code.strip() == "200" else ""), code.strip() or "ERR"


def clean(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s or "", flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def iso(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def main():
    out = sys.argv[1]
    hours = float(sys.argv[2]) if len(sys.argv) > 2 else 26
    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=hours)
    items, status = {}, []

    sm, code = fetch(SITEMAP)
    n_sm = 0
    for u in re.findall(r"<url>(.*?)</url>", sm, re.S):
        loc = clean((re.search(r"<loc>(.*?)</loc>", u, re.S) or [None, ""])[1])
        t = clean((re.search(r"<news:title>(.*?)</news:title>", u, re.S) or [None, ""])[1])
        d = iso(clean((re.search(r"<news:publication_date>(.*?)</news:publication_date>", u, re.S) or [None, ""])[1]))
        if loc and t and d:
            n_sm += 1
            items[loc.split("?")[0]] = {"t": t, "d": d, "u": loc.split("?")[0], "desc": "", "src": "sitemap"}
    status.append(f"sitemap {code} ({n_sm} entries)")

    for f in RSS:
        x, code = fetch(f"https://feeds.bloomberg.com/{f}/news.rss")
        its = re.findall(r"<item>(.*?)</item>", x, re.S)
        status.append(f"rss/{f} {code} ({len(its)})")
        for it in its:
            link = clean((re.search(r"<link>(.*?)</link>", it, re.S) or [None, ""])[1]).split("?")[0]
            t = clean((re.search(r"<title>(.*?)</title>", it, re.S) or [None, ""])[1])
            desc = clean((re.search(r"<description>(.*?)</description>", it, re.S) or [None, ""])[1])
            pd = clean((re.search(r"<pubDate>(.*?)</pubDate>", it, re.S) or [None, ""])[1])
            try:
                d = datetime.strptime(pd, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
            except Exception:
                d = None
            if not link or not t:
                continue
            e = items.get(link) or {"t": t, "d": d, "u": link, "desc": "", "src": f"rss/{f}"}
            e["desc"] = e["desc"] or desc
            e["d"] = e["d"] or d
            items[link] = e

    if not items:
        status_line = "; ".join(status)
        open(out, "w").write(f"BLOOMBERG HEADLINES | FAILED | no source answered | {status_line}\n")
        print("FAILED", status_line)
        sys.exit(2)

    rows = [e for e in items.values() if e["d"] and e["d"] >= start and not re.search(SKIP_PATH, e["u"])]
    groups = {b: [] for b, _ in BUCKETS}
    other = []
    for e in rows:
        text = (e["t"] + " " + e["desc"]).lower()
        for b, rx in BUCKETS:
            if rx.search(text):
                groups[b].append(e)
                break
        else:
            other.append(e)

    def line(e):
        tag = "OPINION " if "/opinion/" in e["u"] else ("NEWSLETTER " if "/newsletters/" in e["u"] else "")
        s = f"- {e['d'].astimezone(SGT):%d %b %H:%M} | {tag}{e['t']}\n  {e['u']}"
        if e["desc"]:
            s += f"\n  summary: {e['desc'][:300]}"
        return s

    key = f"BBGHEAD-{now.astimezone(SGT):%Y%m%d}"
    L = [f"BLOOMBERG HEADLINES | run key {key} | window_end_epoch={int(now.timestamp())}",
         f"built: {now.astimezone(SGT):%Y-%m-%d %H:%M} SGT | window: last {hours:g} h from {start.astimezone(SGT):%Y-%m-%d %H:%M} SGT",
         f"source: bloomberg.com public RSS (markets, economics, politics, technology, industries, businessweek) + news sitemap; headlines and RSS summaries only, no article text; times SGT, newest first",
         f"counts: {len(rows)} in window; " + ", ".join(f"{b.lower()} {len(v)}" for b, v in groups.items()) + f", other {len(other)}",
         ""]
    for b, v in groups.items():
        L.append(f"== {b} ({len(v)})")
        L += [line(e) for e in sorted(v, key=lambda e: e["d"], reverse=True)]
        L.append("")
    L.append(f"== OTHER, titles only ({len(other)})")
    L += [f"- {e['d'].astimezone(SGT):%d %b %H:%M} | {e['t']}" for e in sorted(other, key=lambda e: e["d"], reverse=True)]
    L += ["", "FOOTER", "fetch: " + "; ".join(status), f"end {key}", ""]
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print(f"ok {key}: {len(rows)} headlines in window; " + "; ".join(status))


if __name__ == "__main__":
    main()
