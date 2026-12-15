"""A two-date comparison within the companion book, using its original dated lines.

Only a UI. The two histories are chosen by the reader, or initially by the
retrospective contrast already in the synthesis. No candidate is reranked.
"""
from __future__ import annotations
from itertools import combinations
from pathlib import Path
import base64
import gzip
import json
import re

import pandas as pd

HERE = Path(__file__).resolve().parent
H = ("1","3","5","10","20","final")
FEATURES = ("mom20", "mom5", "ma5", "ma200", "rvpct", "vix", "term", "curve",
            "usd21", "usdres", "GZ_SPREAD3", "AA_CP_BILL_3M", "credit20", "sox20",
            "banks20", "ew20", "breadthshort", "rhondx252", "tffSPX", "tffNDX",
            "JP_EQ_FLOW", "ROW_US_EQ")
SETS = {"both":"Both loss thresholds", "wider":"Wider selection", "core":"Core selection",
        "drop":"Raw losses", "all":"All dates"}


def data(file, name):
    text = file.read_text()
    raw = re.search(r'<script type="application/json" id="'+name+r'">(.*?)</script>', text, re.S)[1]
    if raw.startswith("gzip:"):
        raw = gzip.decompress(base64.b64decode(raw[5:]))
    return json.loads(raw)


def pair_default(entries):
    """Same pair as the two-path subsection, or the first two by distance."""
    first = entries.head(5)
    for a,b in combinations(first.itertuples(),2):
        if a.match[:4] == b.match[:4] and {a.scenario,b.scenario} == {"Worse","Rebound"}:
            return sorted([a.match,b.match]), True
    return list(first.match.head(2)), False


def observations(row):
    if pd.isna(row.value):
        return None
    return [float(row.value),row.reference,row.available]


def build(folder):
    folder = Path(folder)
    def read(name):
        return pd.read_csv(folder/name, float_precision="round_trip", low_memory=False)
    meta = json.loads((folder/"clock.json").read_text())
    book = folder/"companions.html"
    original = data(book, "book")
    pages = {p["key"]:p for p in original["pages"]}
    cases = read("case_dates.csv")
    dates = read("companions_dates.csv")
    paths = read("companions.csv")
    current = read("diagnostic_now.csv").set_index("metric")
    past = read("diagnostic_matches.csv.gz")
    choices = {}
    today = []
    for k in FEATURES:
        t = current.loc[k]
        choices[k] = [t.title,t.unit,t.method]
        today.append(observations(t))
    months = {}
    flat = {(r.match,r.metric): observations(r) for r in past.itertuples() if r.metric in choices}
    for r in dates.itertuples():
        months[r.match] = dict(groups=[k for k in SETS if k=="all" or getattr(r,k)],
            sources=r.sources.split(), outcome=r.scenario,
            indicators=[flat.get((r.match,k)) for k in choices],
            targets=[getattr(r,"spx_"+k) for k in H])
    eligible = cases[cases.match.isin(months)].copy()
    default, retrospective = pair_default(eligible)
    if len(default)<2:
        default = list(months)[:2]
    if len(default)<2:
        raise ValueError("Two dates are required for the cross-market view")
    names = {}
    table = {}
    for r in paths.dropna(subset=["figure"]).itertuples():
        names[r.asset] = r.unit
        key = r.figure.split("#")[1]
        slot = int(r.slot)
        line = pages[key]["lines"][slot]
        assert (line["end"],line["through"]) == (r.local_match,r.through)
        moves = []
        for k in H:
            value = getattr(r, "final" if k=="final" else "next_"+k)
            moves.append([float(value),getattr(r,"date_"+k)] if pd.notna(value) else None)
        table.setdefault(r.match,{})[r.asset] = [key,slot,moves]
    assert set(table)==set(months)
    assert all("SPX" in z for z in table.values())
    pair = dict(units=names, sets=SETS, active=default, contrast=retrospective, now=meta["spx_close"],
                end=meta["through"], sessions=meta["sessions"], fields=choices, present=today, dates=months, lines=table)
    # Keep all existing panel identifiers and coordinates. No second market feed.
    raw_book = re.search(r'<script type="application/json" id="book">(.*?)</script>', book.read_text(), re.S)[1]
    raw = json.dumps(pair, ensure_ascii=False, separators=(",",":"), allow_nan=False).replace("<",r"\u003c")
    ui = (HERE/"paired_ui.html").read_text()
    styles, body, actions = ui.split("\n<!--next-->\n")
    template = (HERE/"overlays.html").read_text()
    replacements = [
        ("<!--BOOK-->", raw_book), ("</style>", styles+"\n</style>"),
        ('<nav>',body+'\n<nav>'), ('<div id="stats"></div>', '<div id="stats"></div><div id="twodata" hidden></div>'),
        ('<script type="application/json" id="book">'+raw_book+'</script>',
         '<script type="application/json" id="book">'+raw_book+'</script>\n<script type="application/json" id="pair">'+raw+'</script>'),
        ("i?'  ·  through '+date(o.through):''", "i&&!o.pastOnly?'  ·  through '+date(o.through):''"),
        ('start().catch(fail);',actions+'\nconst incoming=location.hash;\nstart().then(()=>pairInit(incoming)).catch(fail);')]
    for needle, content in replacements:
        if template.count(needle)!=1:
            raise ValueError("Chart template changed near "+needle[:50])
        template=template.replace(needle,content)
    book.write_text(template)
    assert data(book,"book") == original and data(book,"pair") == pair
    paired_spx(pages,pair,folder)
    print("Two-date comparison",len(months),"dates",len(names),"markets",len(paths.dropna(subset=["figure"])),"existing lines")
    return pair


def paired_spx(pages, pair, folder):
    """An inline counterpart to the historical contrast, with actual US dates."""
    import chartbook
    a,b=pair["active"]
    hist=[]
    summary=[]
    for label,day in zip(("A","B"),(a,b)):
        ref,slot,moves=pair["lines"][day]["SPX"]
        lines=pages[ref]["lines"]
        line=dict(lines[slot],label=label)
        hist.append(line)
        summary.append((label, [v[0] if v else None for v in moves]))
    title="Two paths from "+a[:4] if pair["contrast"] else "Two SPX comparisons"
    note=("Same year, opposite endings. Chosen in hindsight from the first five by 20-session distance in this sample."
          if pair["contrast"] else "Two starting dates from the SPX comparison set.")
    first=lines[0]
    panel=chartbook.page("two-dates",title,note,"SPX change from match (%)",
        first,hist,clock="Months from the local match",category="Two dates · SPX",
        foot="60 prior local changes where available. The shaded interval extends to the US close "
             +str(pair["sessions"])+" sessions later. No prices have been filled.")
    panel["two_dates"]={"rows":summary, "sessions":pair["sessions"]}
    chartbook.png(panel,folder/"two_dates.png")
