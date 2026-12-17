"""Separate BoJ meeting pricing context, never an intervention model input.

Run python boj_pricing.py offline. Supply --extract with a combined URL-tagged
Exa Markdown export in work/boj/marketproof.txt to refresh the source excerpts.
"""
import argparse
import csv
import datetime as dt
import re
from zoneinfo import ZoneInfo

from boj import ROOT, write


def extract():
    docs = {}
    for item in (ROOT / "work/boj/marketproof.txt").read_text().split("URL: ")[1:]:
        url, text = item.split("\n", 1)
        docs[url] = " ".join(text.split())
    sources = []
    for url, text in docs.items():
        if "investing.com" in url:
            source = "Reuters survey"
            stamp = re.search(r"Published: (\d{4}-\d{2}-\d{2})", text)[1]
            excerpt = re.search(r"All \d+ economists in a .*? by \d+ basis points to [\d.]+%", text)[0]
        elif "newsquawk.com" in url:
            source = "Newsquawk"
            stamp = re.search(r"\d+ [A-Z][a-z]{2} \d{4}, [\d:]+ UTC", text)[0]
            excerpt = re.search(r"money markets are pricing a .*? for no change", text)[0]
        else:
            continue
        sources.append(dict(source=source, url=url, published=stamp, excerpt=excerpt))
    write("boj_pricing_cells.csv", sources)


def generate():
    with (ROOT / "boj_pricing_cells.csv").open(encoding="utf-8") as f:
        records = list(csv.DictReader(f))
    out = []
    for r in records:
        text = r["excerpt"]
        if r["source"] == "Reuters survey":
            published = dt.date.fromisoformat(r["published"])
            n, window, bp, rate = re.search(
                r"All (\d+) economists in a (.*?) survey .*? by (\d+) basis points to ([\d.]+)%", text
            ).groups()
            note = f"{n}/{n} expected +{bp} bp to {rate}% ({window}). Publication date per syndicator."
        else:
            stamp = dt.datetime.strptime(r["published"], "%d %b %Y, %H:%M UTC").replace(tzinfo=dt.UTC)
            stamp = stamp.astimezone(ZoneInfo("Asia/Singapore"))
            published = stamp.date()
            hike, hold = map(int, re.findall(r"(\d+)%", text))
            assert hike + hold == 100
            note = (f"At {stamp:%H:%M} SGT, reported money-market pricing was {hike}% hike, "
                    f"{hold}% hold. Secondary report, underlying quote time unspecified.")
        out.append(dict(source=r["source"], url=r["url"], start=published, end=published, rows=1,
                        notes=note + " BoJ context only, via Exa. Excluded from MoF models."))
        print(note)
    write("boj_pricing_coverage.csv", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true")
    if parser.parse_args().extract:
        extract()
    generate()

