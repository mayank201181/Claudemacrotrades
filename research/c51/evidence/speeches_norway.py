"""Scan Norges Bank words and references in BIS central-bank speeches from the public archives."""

import argparse
import csv
import io
import re
import zipfile
from pathlib import Path


def read_speeches(cache):
    csv.field_size_limit(5_000_000)
    for year in range(1999, 2027):
        p = cache / f"speeches-{year}.zip"
        if not p.exists() or not zipfile.is_zipfile(p):
            print(f"not found {year}")
            continue
        with zipfile.ZipFile(p) as f:
            for fp in f.namelist():
                if not fp.lower().endswith(".csv"):
                    continue
                with f.open(fp) as g, io.TextIOWrapper(g, encoding="utf-8-sig") as inp:
                    yield from csv.DictReader(inp)


def find_speeches(cache):
    pattern = re.compile(
        r"(?:purchas\w*|bought|sold|buy\w*|sell\w*|sale\w*|conversion\w*|exchange[sd]?|convert\w*|repatriat\w*).{0,60}?(?:foreign (?:exchange|currenc\w*)|\bFX\b|krone(?:r)?|\bNOK\b)"
        r"|(?:foreign (?:exchange|currenc\w*)|\bFX\b|\bNOK\b|krone(?:r)?).{0,65}?(?:transactions?|conversions?|purchases?|sales?|buying|selling|exchanges?|flows?)"
        r"|(?:per day|daily|each day|every day|day to day|weekdays?|per trading day|each month).{0,75}?(?:petroleum|government pension|wealth fund|million|billion|transaction|purchase|foreign (?:exchange|currency))"
        r"|(?:petroleum|Government Pension|wealth fund|million|billion|transaction|purchase|foreign (?:exchange|currency)).{0,75}?(?:per day|daily|each day|every day|day to day|weekdays?|per trading day|each month)"
        r"|(?:buffer portfolio|petroleum buffer|valutatransaksjon|valutakjøp|kronesal[g]|statens pensjonsfond|fiscal conversions?)",
        re.I,
    )
    stats = {"all": 0, "Norway": 0, "other mentioning": 0, "matched": 0}
    for r in read_speeches(cache):
        stats["all"] += 1
        author = re.search(
            r"(?i)norg(?:e|eg)s\s*bank|Bank of Norway|Central Bank of Norway|Oystein Olsen|Øystein Olsen|Ida Wolden Bache|Svein Gjedrem",
            r["description"] + " " + r["title"] + " " + r["author"],
        )
        if author:
            stats["Norway"] += 1
        elif not any(
            key in r["text"].lower()
            for key in (
                "norges bank",
                "norwegian kron",
                "norwegian government pension",
                "gpfg",
                "norwegian petroleum fund",
                "norway's central bank",
                "norway's petroleum fund",
            )
        ):
            continue
        else:
            stats["other mentioning"] += 1
        t = " ".join(r["text"].split())
        terms = []
        for m in pattern.finditer(t):
            a = max(0, m.start() - 145)
            b = m.end() + 150
            if not author and not re.search(
                r"(?i)Norwegian|norges|kron[ae]|\bGPFG\b|norway", t[max(0, a - 90) : b + 90]
            ):
                continue
            if terms and terms[-1][-1] >= a:
                terms[-1] = (terms[-1][0], b)
            else:
                terms.append((a, b))
        if terms:
            stats["matched"] += 1
            yield r["date"], r["author"], r["url"], r["title"], "\n".join(t[a:b] for a, b in terms)
    print(stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with a.out.open("w", encoding="utf8") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(["date", "author", "url", "title", "matches"])
        wr.writerows(find_speeches(a.cache))
