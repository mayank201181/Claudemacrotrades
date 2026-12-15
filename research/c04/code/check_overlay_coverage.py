"""Read only the exported C04 books and ledgers to audit their visual coverage.

Usage: python code/check_overlay_coverage.py [root] [--report PATH]
The report is optional. The checker never downloads or updates any market data.
Runs independently of the data builders and HTML generators.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import numpy as np
import pandas as pd
from PIL import Image

METHODS = ("vol", "shape", "dtw")
HORIZONS = (5, 10, 20, 60)
MONTH = 365.2425 / 12
HERE = Path(__file__).resolve().parents[1]


def model(path):
    script = re.search(r'<script [^>]*type="application/json"[^>]*>(.*?)</script>', path.read_text(), re.S)
    raw = script[1]
    if raw.startswith("gzip:"):
        raw = gzip.decompress(base64.b64decode(raw[5:])).decode()
    return json.loads(raw)


def rows(file):
    with (gzip.open(file, "rt", encoding="utf-8") if file.suffix == ".gz" else file.open(encoding="utf-8")) as f:
        yield from csv.DictReader(f)


def date(s):
    return dt.date.fromisoformat(str(s) + ("-12-31" if len(str(s)) == 4 else ""))


def iso(s, delta):
    return (date(s)+dt.timedelta(days=int(delta))).isoformat()


def same(a, b, tolerance=1e-5):
    return bool(np.allclose(a, b, rtol=1e-7, atol=tolerance))


class Audit:
    def __init__(self, root, pending_metadata=False):
        self.root = root.resolve()
        self.pending_metadata = pending_metadata
        self.count, self.bad, self.examples = Counter(), Counter(), defaultdict(list)
        self.refs, self.books, self.ledger = {}, {}, {}
        self.outputs = Counter()

    def check(self, title, ok, detail, n=1):
        self.count[title] += n
        if not ok:
            self.bad[title] += 1
            if len(self.examples[title]) < 4:
                self.examples[title].append(str(detail)[:210])

    def fixed(self, file, db):
        entry = {p["key"]: p for p in db["pages"]}
        self.books[file.name] = entry
        self.refs[file.resolve()] = set(entry)
        self.check("Unique page identifiers", len(entry) == len(db["pages"]), file)
        for p in entry.values():
            desc = file.name+"#"+p["key"]
            lines = p["lines"]
            self.check("Reference and history on each page", 2 <= len(lines) <= 6, desc)
            for i, line in enumerate(lines):
                self.ledger[desc, i] = line
                self.outputs[file.name + " historical lines"] += int(i > 0)
                x, y, z = line["x"], line["y"], line["zero"]
                a, b, c = (date(line[s]) for s in ("start", "end", "through"))
                if p.get("snapshot"):
                    self.check("Explicit paired snapshot", a < b == c and x == [0] and z == 0, desc)
                    continue
                aligned = (a < b and (b < c if i else b == c) and len(x) == len(y) and
                           0 < z < len(x) and x[z] == 0 and (z < len(x)-1 if i else z == len(x)-1)
                           and all(u < v for u, v in zip(x, x[1:]))
                           and all(y[t] is not None for t in (0,z,-1)))
                if file.name != "capex_facts.html" and not (file.name=="brief.html" and p["origin"].startswith("../phase4/capex_facts.html#")):
                    aligned &= (y[z] == 0)
                self.check("Event alignment and complete date ranges", aligned, f"{desc} / {i}")
                if not aligned:
                    continue
                if "month" in p["clock"].lower():
                    fits = True
                    for d, end in [(a,x[0]), (c,x[-1])]:
                        calendar = (d.year-b.year)*12+d.month-b.month
                        elapsed = (d-b).days/MONTH
                        fits &= min(abs(end-calendar), abs(end-elapsed)) < .0001
                    self.check("Month axis matches both labelled endpoints", fits, (desc,i,a,b,c,x[0],x[-1]))
                else:
                    self.check("Session axes use integer lags", x == list(range(-z, len(x)-z)), (desc,i))

    def core(self, folder):
        file = folder/"atlas.html"
        b = model(file)
        index = {(v["asset"],str(v["window"]),v["method"]):v for v in b["views"]}
        self.refs[file.resolve()] = index
        expected = set()
        for key, v in index.items():
            w = v["w"]
            now = b["paths"][v["path"]]
            self.check("Daily current reference", len(now) == w+1 and now[-1] == 0, key)
            for j in range(1, len(v["matches"])+1):
                expected.add((*key, j))
        found = set()
        for basket, name in [(False, "analogs_now.csv"), (True, "basket_now.csv")]:
            for r in rows(folder/name):
                key = (("BASKET · " if basket else "") + r["asset"],r["window"],r["method"])
                rank = int(r["rank"])
                found.add((*key, rank))
                v = index[key]
                h = v["matches"][rank-1]
                path, w = b["paths"][h["path"]], v["w"]
                aligned = (v["current_start"] == r["current_start"] and v["as_of"] == r["as_of"]
                           and h["start"] == r["start"] and h["end"] == r["end"]
                           and len(path) == w+61 and path[w] == 0)
                self.check("Daily matches and basket leg dates", aligned, (*key,rank))
                for k, t in enumerate(HORIZONS):
                    move = float(r[f"next_{t}"])
                    self.check("Daily historical ordinates", same(move,h["moves"][k]) and
                               same(path[w+t],move/float(r["daily_vol"]),.00006), (*key,rank,t))
        self.check("Daily map covers every selected row", expected == found, (len(expected),len(found)))
        if (folder/"swings.csv.gz").is_file():
            mapped=set()
            for r in rows(folder/"swings.csv.gz"):
                key=r["asset"],r["window"],r["method"]
                rank=int(r["rank"])
                ref=index[key]
                v=ref["matches"][rank-1] if rank else ref
                tag=(*key,rank)
                assert tag not in mapped
                mapped.add(tag)
                for j,name in enumerate(("high","low")):
                    actual=v["swings"][j]
                    desired=[float(r[k+name+s]) for s in ("","_chart") for k in ("to_","from_")]
                    ok=actual[0]==r[name+"_date"] and actual[1]==int(r["since_"+name])
                    ok &= np.allclose(actual[2:],desired,rtol=1.e-6,atol=1.e-8)
                    k=ref['w']-actual[1]
                    y=b['paths'][v['path']]
                    ok &= same([y[k]-y[0],-y[k]],desired[-2:],.00011)
                    self.check("Swing panels reproduce each labelled leg",ok,(tag,name))
            self.check("All daily and common paths have two swings",mapped==expected|{(*k,0) for k in index},len(mapped))
        self.outputs["Core dated histories"] = len(found)
        file = folder/"divergence_paths.html"
        b = model(file)
        mapping = {r["chart_id"]: r for r in rows(folder/"divergence_chart_map.csv")}
        self.refs[file.resolve()] = set(mapping) | {v["id"] for v in b["views"]}
        events = {(r["clock"],r["date"]) for r in rows(folder/"divergence_episodes.csv") if r["latest"]=="False"}
        seen = set()
        for view in b["views"]:
            self.check("Three legs in divergence", len(view["traces"]) == 3,view["id"])
            for leg in view["traces"]:
                k = view["id"]+"-"+leg["asset"]
                seen.add(k)
                r = mapping[k]
                latest = next(t for t in b["latest"][view["clock"]]["traces"] if t["asset"] == leg["asset"])
                pair = [(leg,"start_date","match_date","through_60"),(latest,"current_start","current_end","current_end")]
                for trace, left, match, right in pair:
                    pts, z = [p for p in trace["points"] if p[3] is not None], trace["back"]
                    dates_ok = all(trace[f] == pts[j][2] == r[g] for f,j,g in [
                        ("start",0,left),("match",z,match),("end",-1,right)])
                    self.check("Divergence dates, rolls and truncated legs", dates_ok and
                               len(pts)-z-1 == trace["forward"] and pts[z][:2] == [0,0], k)
        scheduled = {(r["clock"],r["date"]) for r in mapping.values() if r["in_episode_ledger"]=="True"}
        self.check("All divergence episodes covered", seen == set(mapping) and scheduled == events,
                   (len(events),len(scheduled),len(seen)))
        self.outputs["Historical divergence legs"] = len(seen)

    def wide(self, folder):
        """Decode every menu item and curve coordinate without using the path builder."""
        tenor = pd.read_csv(self.root/"phase5/tenor_context.csv.gz")
        tenor_model = model(self.root/"phase5/tenor_context.html")
        tenors = tenor_model["markets"]
        self.refs[(self.root/"phase5/tenor_context.html").resolve()] = set(tenors)
        catalogue = pd.read_csv(folder/"coverage.csv").set_index("asset")
        eligible = set(catalogue[catalogue.matches > 0].index)
        index = {r["asset"]:r for r in rows(folder/"chart_index.csv")}
        seen = set()
        for path in sorted(folder.glob("paths_*.html")):
            b = model(path)["markets"]
            self.refs[path.resolve()] = {k:(v["max"],len(v["legs"])) for k,v in b.items()}
            part = path.stem.removeprefix("paths_")
            def tables(name):
                df = pd.read_parquet(folder/"windows"/(name+"_"+part+".parquet"))
                return df.groupby("asset", observed=True, sort=False)
            matches, support, outcomes = map(tables, ("matches","support","outcomes"))
            self.check("Symbols in each menu", set(b) == set(matches.groups), path)
            for a, market in b.items():
                self.check("Dated broad-universe index", a not in seen and index[a]["offline_file"] == path.name, a)
                seen.add(a)
                f = matches.get_group(a)
                s = support.get_group(a).sort_values("window")
                o = outcomes.get_group(a)
                menu = np.array(market["menu"])
                lim = market["limited"]
                self.outputs["Wide match references"] += len(f)
                self.outputs["Wide restricted references"] += len(f)*int(lim)
                self.check("Credit restrictions identified", bool(lim) == bool(catalogue.at[a,"restricted"])
                           and (not lim or index[a]["displayed"]=="SPX" and set(o.leg)=={"SPX"}
                                and not index[a]["default_png"] and f.distance.isna().all()
                                and "SPX" in market["legs"][0]["title"]), a)
                destinations = np.sort(f.end.unique())
                mask = s.window.between(5,market["max"])
                s = s.loc[mask]
                m = pd.Index(METHODS).get_indexer(f.method)
                w = f.window.to_numpy(dtype=int)
                rank = f["rank"].to_numpy(dtype=int)
                numbers = pd.Index(destinations).get_indexer(f.end)
                actual = menu[m,w-5,rank-1]
                self.check("Every wide selection has its exact plotted rank", np.array_equal(actual,numbers)
                           and (menu>=0).sum() == len(f) == catalogue.at[a,"matches"], a,len(f))
                self.check("All supported menu lengths", np.array_equal(s.window,np.arange(5,market["max"]+1))
                           and np.array_equal((menu>=0).sum(axis=2).T,s[["n_"+k for k in METHODS]].to_numpy()),a)
                span = f.groupby("end", observed=True).window.max().reindex(destinations).to_numpy(dtype=int)
                span = np.append(span, market["max"])
                for k, leg in enumerate(market["legs"]):
                    j = np.asarray(leg["j"],int)
                    days = np.asarray(leg["d"],str)
                    points = np.cumsum(leg["z"], dtype=float)
                    scale = np.asarray(leg["f"],float)
                    require = np.cumsum(np.r_[0,(days == "").astype(int)])
                    past, end = j[:-1], j[-1]
                    last = np.minimum(j+60,end)
                    valid = ((j>=span).all() and (past+60<=end).all() and (scale>0).all()
                             and np.isfinite(points).all() and np.all(require[last+1]-require[j-span] == 0))
                    self.check("No gap in any plotted wide segment",valid,(a,k))
                    # Infer basket legs by the published order in the snapshot.
                    labels = o.leg.unique()
                    candidates = [o.loc[o.leg == x].set_index("end").reindex(destinations) for x in labels]
                    moves = np.asarray(leg["moves"],float)
                    cols = [f"next_{h}" for h in HORIZONS]
                    aligned = [sub for sub in candidates if same(sub[cols].to_numpy(),moves,.00002)]
                    self.check("One outcome leg per plotted wide curve", len(aligned)==1,(a,k))
                    if len(aligned) != 1:
                        continue
                    outcome = aligned[0]
                    key = outcome.leg.iloc[0]
                    plotted_dates = days[past]
                    if lim:
                        correct = np.array_equal(plotted_dates, outcome.equity_origin) and days[end] <= market["last"]
                        self.outputs["Restricted SPX endpoints before spread date"] += np.sum(plotted_dates < destinations)
                    else:
                        correct = (np.array_equal(plotted_dates,destinations) and days[end] == market["last"]
                                   and np.array_equal(days[past[actual]-w],f.start.to_numpy())
                                   and np.array_equal(days[end-s.window.to_numpy(int)],s.current_start.to_numpy()))
                    self.check("Wide dates and restricted SPX clocks",correct,(a,key))
                    right = past[:,None]+np.asarray(HORIZONS)
                    dates = outcome[[f"expiry_{h}" for h in HORIZONS]].to_numpy()
                    self.check("Wide follow-through dates",np.array_equal(days[right],dates),(a,key))
                    plotted = (points[right]-points[past,None])*scale[:-1,None]
                    raw = outcome[cols].to_numpy()/outcome.daily_vol.to_numpy()[:,None]
                    self.check("Wide daily volatility ordinates", same(plotted,raw,.0011),
                               (a,key,np.nanmax(abs(plotted-raw))),len(raw)*len(HORIZONS))
                    if a in tenors and key in set(tenor.loc[tenor.asset==a,"leg"]):
                        context = tenors[a]
                        self.check("Tenor context current span", np.array_equal(context["starts"],
                                   days[end-np.arange(5,market["max"]+1)]) and context["date"]==days[end],a)
                        for method, stats in context["methods"].items():
                            sub = tenor.loc[(tenor.asset==a)&(tenor.method==method)].sort_values("window")
                            ids = menu[METHODS.index(method)]
                            expected = days[past[ids]]
                            target = sub[["end_"+str(n) for n in range(1,6)]].to_numpy()
                            got = np.array(stats["dates"])[np.array(stats["ranks"])]
                            middle = np.median(moves[ids],axis=1)
                            self.check("Every tenor opens the same five dates", np.array_equal(expected,target)
                                       and np.array_equal(got,target) and same(middle,stats["moves"],.00002),
                                       (a,method),len(sub))
        self.check("Wide index covers all searchable symbols",seen==eligible==set(index),len(seen))

    def events(self, file):
        db = model(file)
        self.refs[file.resolve()] = {v["id"] for v in db["views"]}
        maps = {(r["chart_id"],int(r["slot"])): r for r in rows(file.parent/"event_chart_map.csv")}
        episodes = {(r["chart_id"],int(r["slot"])): r for r in rows(file.parent/"event_time.csv")}
        seen = set()
        self.event_ends = defaultdict(set)
        for v in db["views"]:
            key = v["id"]
            self.check("Event page legend size", 1 <= len(v["past"]) <= 5, key)
            now = v["current"]
            for i, past in enumerate(v["past"],1):
                token = (key,i)
                seen.add(token)
                r, e = maps[token], episodes[token]
                self.event_ends[key].add(past["match"])
                actual = (now["anchor"],now["start"],now["match"],now["last"],
                          past["anchor"],past["start"],past["match"],past["last"])
                columns = ["current_anchor","current_start","current_match","current_through",
                           "anchor_date","start_date","end_date","through_60"]
                valid = actual == tuple(r[k] for k in columns)
                valid &= all(e[c] == r[c] for c in ["clock","event","cohort","basis","asset",*columns[4:]])
                self.check("Event window dates, incl. immediate paths",valid,token)
                for path in (now,past):
                    x,y = db["traces"][path["key"]]
                    j,k = path["i"], path["j"]
                    dates = [iso(path["anchor"],x[n]) for n in (0,j,k)]
                    ok = dates == [path["start"],path["match"],path["last"]]
                    ok &= (len(x) == len(y) and len(x) > k >= j >= 0 and y[0] == 0)
                    ok &= (j == 0 if v["immediate"] else j > 0)
                    self.check("Event clocks reflect observed close offsets",ok,token)
                self.check("Every historical event has 60 later closes", k == j+60, token)
                for n,h in enumerate((5,10,20,30,60)):
                    valid = (iso(past["anchor"],x[j+h]) == e["through_"+str(h)]
                             and abs(past["moves"][n]-float(e["next_"+str(h)])) <= .000051)
                    self.check("Event dates and move table",valid, (token,h))
        self.check("All event outcomes covered",seen == set(maps) == set(episodes), len(seen))
        self.outputs["Event histories"] = len(seen)

    def align(self, figure, slot, actual):
        path = self.ledger[(figure,int(slot))]
        return tuple(str(path[k]) for k in ("start","end","through")) == tuple(actual)

    def maps(self):
        pairs = {
            "phase2/history_charts.csv.gz": "history_paths",
            "phase3/chart_map.csv": "macro_paths",
            "phase3/signature_map.csv": "macro_signatures",
            "phase4/boom_chart_map.csv": "boom_paths",
            "phase4/boom_daily_map.csv": "boom_sessions",
            "phase4/boom_stage_map.csv": "boom_stage",
            "phase5/seasonal_charts.csv": "seasonal",
            "phase5/scenario_charts.csv": "scenarios",
            "phase5/case_charts.csv": "case_paths",
            "phase5/companions_charts.csv": "companions",
            "phase5/diagnostic_charts.csv": "diagnostic_paths",
        }
        if (self.root/"phase5/brief_index.csv").is_file():
            pairs["phase5/brief_index.csv"]="brief"
        for name, book in pairs.items():
            seen = set()
            for row in rows(self.root/name):
                key = row.get("figure") or row["chart"]
                slot = int(row["rank"])
                line = self.ledger[key,slot]
                ok = self.align(key,slot,(row["start"],row.get("match", row.get("end")),row["through"]))
                ok &= line["label"] == row["label"] and (key,slot) not in seen
                self.check("CSV dates and legend slots for "+book, ok, (key,slot))
                seen.add((key,slot))
            expected = {k for k in self.ledger if k[0].split(".html#")[0] == book}
            self.check("Every legend exported for "+book, expected == seen,(len(expected),len(seen)))
        self.long_history()
        self.macro_and_boom()
        self.desk()

    def long_history(self):
        folder = self.root/"phase2"
        seen = set()
        for r in rows(folder/"history_matches.csv.gz"):
            ref, slot = r["chart"], int(r["rank"])
            seen.add((ref,slot))
            current = self.ledger[ref,0]
            p = self.ledger[ref,slot]
            clocks = {"annual":("1y","2y","3y"), "monthly":("1m","3m","6m"),
                      "daily":("5d","10d","20d","60d")}
            periods = clocks[r["frequency"]]
            dates_ok = current["start"] == r["query_start"] and current["end"] == r["as_of"]
            dates_ok &= self.align(ref,slot,(r["start"],r["end"],r["through_"+periods[-1]]))
            self.check("Long history dates by frequency",dates_ok,(ref,slot))
            for freq in periods:
                move = float(r["next_"+freq])/float(r["local_sd"])
                value = p["y"][p["zero"]+int(freq[:-1])]
                self.check("Long history ordinates",abs(value-move) < 1e-5,(ref,slot,freq,value,move))
        self.coverage("history_paths",seen)
        seen = set()
        for r in rows(folder/"jst_world.csv"):
            ref, slot = r["figure"], int(r["rank"])
            seen.add((ref,slot))
            same_dates = self.align(ref,slot,(r["start"],r["match"],r["through"])) and self.align(
                ref,0,(r["current_start"],r["current_match"],r["current_match"]))
            self.check("Annual country comparison dates",same_dates,(ref,slot))
            p = self.ledger[ref,slot]
            for j in (1,2,3):
                m = float(r[f"plus_{j*12}m"])
                self.check("Annual country comparison moves",abs(p["y"][p["zero"]+j]-m)<1e-5,(ref,j))
        self.coverage("jst_world",seen)

    def coverage(self,book,seen):
        expected = {(k,i) for k,i in self.ledger if i and k.startswith(book+".html#")}
        self.check("Every historical path tied to ledger in "+book, expected == seen,
                   (len(expected),len(seen),next(iter(expected-seen),None)))

    def macro_and_boom(self):
        for file, kind in [("phase3/outcomes.csv","macro_paths"),("phase4/boom_outcomes.csv","boom_paths"),
                           ("phase4/boom_daily.csv","boom_sessions"),("phase4/boom_stage.csv","boom_stage"),
                           ("phase4/boom_stage_outcomes.csv","boom_stage")]:
            seen = set()
            for r in rows(self.root/file):
                key,slot = r["figure"],int(r.get("slot",1))
                seen.add((key,slot))
                p = self.ledger[key,slot]
                self.check("Source observations match "+kind, self.align(key,slot,(r["start"],r["match"],r["through"])),
                           (key,slot))
                for field,txt in r.items():
                    match = re.fullmatch(r"next_(\d+)[dm]",field)
                    if match and txt:
                        value = p["y"][p["zero"]+int(match[1])]
                        target = float(txt)
                        if file.endswith("/boom_stage.csv"):
                            target /= float(r["monthly_sd"])
                        self.check("Native outcomes and chart heights for "+kind,
                                   abs(value-target)<1e-5,(key,slot,field,value,target))
            if kind in ("macro_paths","boom_sessions"):
                self.coverage(kind,seen)
        folder = self.root/"phase4"
        seen = set()
        for r in rows(folder/"capex_facts.csv"):
            key = r["figure"]
            p = self.books["capex_facts.html"][r["chart"]]
            if p.get("snapshot"):
                idx = int(r["role"]=="historical")
            else:
                idx = next(i for i,line in enumerate(p["lines"]) if line["label"] == r["entity"])
            line = p["lines"][idx]
            pos = line["dates"].index(r["date"])
            seen.add((key,idx,pos))
            ok = abs(line["y"][pos]-float(r["value"])) < 1e-6
            ok &= line["x"][pos] == float(r["months_from_match"])
            ok &= self.align(key,idx,(r["series_first"],r["match_date"],r["series_through"]))
            self.check("Capex observations and native values",ok,(key,idx,pos))
        points = sum(len(l["y"]) for (name,_),l in self.ledger.items() if name.startswith("capex_facts.html"))
        self.check("All issuer and equipment points cited",len(seen)==points,points)

    def desk(self):
        folder = self.root/"phase5"
        seen, qualified = set(), {}
        for r in rows(folder/"seasonal_years.csv"):
            for group in ("all","recent","down5","down20","both"):
                ref = r[group+"_chart"]
                if not ref:
                    continue
                slot = int(float(r[group+"_line"]))
                seen.add((ref,slot))
                line = self.ledger[ref,slot]
                ok = self.align(ref,slot,(r["start"],r["match"],r["next_month_end"]))
                ok &= abs(line["y"][-1]-float(r["to_next_month_end_pct"])) < 1e-5
                self.check("Seasonal observations and continuations",ok,(ref,slot))
        self.coverage("seasonal",seen)
        for r in rows(folder/"scenarios.csv"):
            ref, slot = r["figure"], int(r["slot"])
            line = self.ledger[ref,slot]
            matched = line["end"] == r["match"] and line["through"] == r["through"]
            matched &= abs(line["y"][-1]-float(r["final"])) < 1e-5
            for h in (1,3,5,10,20):
                matched &= abs(line["y"][line["zero"]+h]-float(r[f"next_{h}"])) < 1e-5
            self.check("SPX scenarios with dated post-match paths",matched,(ref,slot))
            if r["case_plot"]:
                p = self.books["scenarios.html"][r["case_plot"].split("#")[1]]
                self.check("Individual case date in scenario panel",any(l["end"] == r["match"] for l in p["lines"][1:]),ref)
            qualified[r["match"],r["through"]] = float(r["final"])
        for (name,i),line in self.ledger.items():
            if name.startswith("scenarios.html#") and i:
                key = (line["end"],line["through"])
                self.check("Combined cases tied to a scenario occurrence",key in qualified and abs(qualified[key]-line["y"][-1])<1e-5,(name,i,key))

    def companions(self):
        """Every SPX date may have a different local close, gap, or start of coverage."""
        f = self.root/"phase5"
        file = f/"companions_index.html"
        db = model(file)
        allowed = set(db["sums"])
        self.refs[file.resolve()] = allowed | {k+"/"+h for k in allowed for h in db["keys"]}
        by_date = {p["date"]: j for j,p in enumerate(db["dates"])}
        for item in db["dates"]:
            for group in item["groups"]:
                ref = item["origins"][group]
                good = self.link_ok(file,ref,item["date"])
                self.check("Companion date links to source SPX path",good,(item["date"],group))
        seen = set()
        for r in rows(f/"companions.csv"):
            asset, origin = r["asset"], r["match"]
            packet = db["packets"][asset][by_date[origin]]
            ref = r["figure"]
            plotted = bool(ref)
            known = r["base_status"]=="ok"
            self.check("Each available companion has a chart",plotted == known and packet["f"] == ref,
                       (asset,origin,r["base_status"]))
            for i,code in enumerate(db["keys"]):
                value = r[code if code == "final" else "next_"+code]
                ok = packet["status"][i] == r["status_"+code]
                ok &= packet["last"][i] == r["date_"+code]
                ok &= (abs(packet["v"][i] - float(value)) < .000001 if value else packet["v"][i] is None)
                self.check("Companion index snapshots and dates",ok,(asset,origin,code))
            if not plotted:
                continue
            slot = int(r["slot"])
            seen.add((ref,slot))
            line = self.ledger[ref,slot]
            ok = packet["i"] == slot and packet["d"] == r["local_match"]
            ok &= self.align(ref,slot,(r["start"],r["local_match"],r["through"]))
            ok &= self.ledger[ref,0]["end"] == r["current"]
            if r["final"]:
                ok &= abs(line["y"][-1]-float(r["final"])) < 1e-5
            self.check("Local-market dates and companion lines",ok,(ref,slot))
        self.coverage("companions",seen)
        for r in rows(f/"companions_summary.csv"):
            for link in r["figures"].split():
                self.check("Companion summaries point to valid overlays",self.link_ok(file,link),link)
        cases = {r["match"]: r["scenario"] for r in rows(f/"diagnostic_matches.csv.gz")}
        seen = set()
        for (name,i),line in self.ledger.items():
            if name.startswith("diagnostic_paths.html#") and i:
                d = line["end"]
                ok = d in cases and "-"+cases[d]+"-" in name
                self.check("Diagnostic paths have dated SPX counterparts",ok,(name,i,d))
                if "#spx-" in name:
                    seen.add(d)
        self.check("Every diagnostic date has an SPX path",seen == set(cases),(len(seen),len(cases)))

    def link_ok(self, path, ref, source_date=None, monthly=False):
        """Check that the exact HTML fragment selects a real series or page."""
        uri = urlsplit(ref)
        if uri.scheme or uri.netloc or not uri.path or uri.path.startswith("/"):
            return True
        dest = (path.parent / unquote(uri.path)).resolve()
        frag = unquote(uri.fragment)
        # Two final metadata files depend on the output of this audit.
        if self.pending_metadata and not frag and dest in (self.root/"checks.csv", self.root/"manifest.json"):
            return True
        if not dest.exists():
            return False
        if not frag or dest.suffix not in (".md",".html"):
            return True
        if dest.suffix == ".md":
            doc = dest.read_text()
            if f'id="{frag}"' in doc or f'name="{frag}"' in doc:
                return True
            heads = re.findall(r"^#+ (.*)$",doc,re.M)
            return frag in {re.sub(r"[^\w -]", "",h.lower()).replace(" ","-") for h in heads}
        targets = self.refs.get(dest)
        if not targets:
            return False
        if dest.name == "atlas.html":
            params = {k:v[0] for k,v in parse_qs(uri.fragment).items()}
            key = tuple(params.get(k,d) for k,d in (("asset","SPX"),("window","120"),("method","vol")))
            rank = int(params.get("rank",1))-1
            if key in targets and not targets[key]["matches"] and "rank" not in params and not source_date:
                return True
            return (key in targets and 0 <= rank < len(targets[key]["matches"]) and
                    (not source_date or targets[key]["matches"][rank]["end"]==source_date))
        if dest.name.startswith("paths_"):
            a,w,m,k = frag.split("/")
            if a not in targets or m not in METHODS:
                return False
            max_w,legs = targets[a]
            if not (5<=int(w)<=max_w and 0<=int(k)<legs):
                return False
            if source_date:
                if dest not in self.scenario_tables:
                    part = dest.stem.removeprefix("paths_")
                    self.scenario_tables[dest] = pd.read_parquet(dest.parent/"windows"/("matches_"+part+".parquet"),
                        columns=["asset","window","method","end"],filters=[("window","in",self.selected_lengths)])
                table = self.scenario_tables[dest]
                sub = table[(table.asset==a)&(table.window==int(w))&(table.method==m)]
                return source_date in sub.end.values
            return True
        if dest.name=="tenor_context.html":
            return frag.split("/")[0] in targets
        if frag not in targets:
            return False
        if source_date:
            if dest.name == "divergence_paths.html":
                return source_date in frag
            if dest.name == "event_paths.html":
                return source_date in self.event_ends[frag]
            if dest.name in self.books:
                candidates = {str(l["end"]) for l in self.books[dest.name][frag]["lines"][1:]}
                if source_date in candidates:
                    return True
                # A monthly matched state can use the final local session in
                # the source market and calendar month-end for the SPX lookup.
                if monthly and (date(source_date)+dt.timedelta(days=1)).day == 1:
                    same_month = any(source_date[:7] == d[:7] for d in candidates)
                    self.outputs["Calendar month-end vs local close"] += int(same_month)
                    return same_month
                return False
        return True

    def links(self):
        self.scenario_tables = {}
        path = self.root / "phase5/scenarios.csv"
        self.selected_lengths = sorted({int(m[1]) for r in rows(path)
            if (m:=re.search(r"paths_\w+\.html#[^/]+/(\d+)/",r["source_plot"]))})
        for f in self.root.rglob("*.md"):
            if "code" in f.relative_to(self.root).parts:
                continue  # Templates are resolved at their rendered destinations.
            for ref in re.findall(r'\]\(([^)\s]+)\)',f.read_text()):
                if not ref.startswith(("http:","https:","mailto:")):
                    self.check("Rendered Markdown files and fragments", self.link_ok(f,ref),(f.name,ref))
        pattern = re.compile(r"^(?!http)[^ #]+[.](?:png|html|md)(?:#[^ ]+)?$")
        for file in self.root.glob("phase*/**/*.csv*"):
            if file.suffix not in (".csv",".gz") or "sources" in file.name:
                continue
            for row in rows(file):
                for k,ref in row.items():
                    if not ref or not pattern.match(ref):
                        continue
                    d = row.get("source_date") if k=="source_plot" and file.name=="scenarios.csv" else None
                    self.check("Scenario resolves to original source date" if d else "CSV chart links and fragments",
                               self.link_ok(file,ref,d,row.get("original_clock")=="monthly"), (file.name,ref,d))

    def pictures(self):
        for path in self.root.glob("phase*/**/*.png"):
            with Image.open(path) as im:
                im.verify()
            with Image.open(path) as im:
                w,h = im.size
                im.thumbnail((160,220))
                arr = np.asarray(im.convert("L"))
                good = w >= 720 and h >= 800 and np.count_nonzero(arr < 195) > 80
            self.check("Readable, nonempty PNG",good,path.name)

    def phone(self):
        """Check every translated line and forward table against its source book."""
        pages=self.books.get("brief.html")
        if pages is None:
            return
        core=model(self.root/"phase1/atlas.html")
        original={(v['asset'],str(v['window']),v['method']):v for v in core['views']}
        end={}
        for f,pre in [('analogs_now',''),('basket_now','BASKET · ')]:
            for r in rows(self.root/("phase1/"+f+".csv")):
                end[(pre+r['asset'],r['window'],r['method']),int(r['rank'])]=r['expiry_60']
        d=model(self.root/"phase1/divergence_paths.html")
        over={(t['asset'],t['match']):t for v in [*d["views"],d["latest"].get("futures",{"traces":[]})]
              if v.get("clock","futures")=="futures" for t in v["traces"]}
        events=model(self.root/"phase4/event_paths.html")
        ev={v['id']:v for v in events["views"]}
        cases={r["match"]:r for r in rows(self.root/"phase5/case_dates.csv")}
        seen=Counter()
        h=json.loads((self.root/"phase5/clock.json").read_text())["sessions"]
        macro={(r["chart"],int(r["slot"])):r for r in rows(self.root/"phase3/outcomes.csv")}
        for key,p in pages.items():
            path,frag=p["origin"].split("#")
            name=Path(path).name
            for j,line in enumerate(p["lines"]):
                dates=tuple(line[t] for t in ('start','end','through'))
                x,y=line["x"],line["y"]
                if name=="atlas.html":
                    opts=parse_qs(frag)
                    idx=tuple(opts[k][0] for k in ("asset","window","method"))
                    v=original[idx]
                    base=v["matches"][j-1] if j else v
                    bounds=((base["start"],base["end"],end[idx,j]) if j else
                            (base["current_start"],base["as_of"],base["as_of"]))
                    ok=(dates==bounds and y==core['paths'][base["path"]] and
                        (not j or line["moves"]==base["moves"]))
                    if "swings" in base:
                        ok &= p["swings"][j]==base["swings"]
                elif name=="divergence_paths.html":
                    b=over[key.split("-")[-1],line["end"]]
                    pts=[t for t in b["points"] if t[3] is not None]
                    ok=(dates==(b['start'],b['match'],b['end']) and y==[t[3] for t in pts] and
                        same(x,[t[1]/MONTH for t in pts]))
                elif name=="event_paths.html":
                    v=ev[frag]
                    b=v["past"][j-1] if j else v["current"]
                    offsets,levels=events["traces"][b["key"]]
                    z=b["i"]
                    dr=np.array(levels[:b['j']+1])
                    forward=(100*((100+dr)/(100+dr[z])-1) if v["unit"]=='%' else dr-dr[z])
                    ok=(dates==(b['start'],b['match'],b['last']) and same(y,forward)
                        and same(x,[(t-offsets[z])/MONTH for t in offsets[:b['j']+1]]) and
                        (not j or same([y[z+k] for k in (5,10,20,30,60)],b['moves'],.001)))
                else:
                    source=self.books[name][frag]
                    expected=source['lines'][j]
                    ok=all(line[t]==expected[t] for t in ("label","start","end","through","x","y","zero"))
                    ok &= len(p["lines"])==len(source["lines"]) and p["clock"]==source["clock"] and p["unit"]==source["unit"]
                    if j and name in ("case_paths.html","macro_paths.html"):
                        if name=="case_paths.html":
                            r=cases[line["end"]]
                            if key.startswith("All-"):
                                seen[line["end"]]+=1
                            keys=['next_1','next_5']+(['next_20'] if h>20 else [])+['final','min_pct']
                        else:
                            r=macro[frag,j]
                            keys=['next_1m','next_3m','next_6m','min_6m']
                        ok &= same(line["data"],[float(r[k]) for k in keys])
                self.check("Phone edition reproduces dates, clocks, values and outcomes",ok,(key,j))
        self.check("Phone date picker covers the complete main sample once",
                   seen==Counter(cases.keys()),(len(cases),len(seen)))

    def run(self):
        folder = self.root/"phase1"
        self.core(folder)
        book=folder/'spx_years.html'
        if book.exists():
            table=pd.read_parquet(folder/'year_windows.parquet',columns=['window','method','year','end'])
            mapping=model(book)
            ids=set()
            plotted=0
            for i,window in enumerate(mapping['windows'],5):
                for name,(n,values) in zip(mapping['methods'],window):
                    ids.add(f'examples/{i}/{name}')
                    for slot,rank,count,metric in values:
                        end=mapping['leg']['d'][mapping['leg']['j'][slot]]
                        ids.add(f'{end[:4]}/{i}/{name}')
                        plotted+=1
            self.refs[book.resolve()]=ids
            self.check("Every year selection can be opened in the SPX viewer",
                       plotted==len(table) and all(f'{k.year}/{k.window}/{k.method}' in ids for k in table.itertuples()),
                       book.name,plotted)
            self.outputs["SPX end-year menu entries"]=plotted
        self.wide(folder/"wide")
        self.events(self.root/"phase4/event_paths.html")
        for path in sorted(self.root.glob("phase*/**/*.html")):
            if path.resolve() in self.refs or path.name == "companions_index.html":
                continue
            data = model(path)
            if "pages" not in data:
                raise ValueError(f"No checker for {path.name}")
            self.fixed(path,data)
        self.maps()
        self.phone()
        self.companions()
        self.links()
        self.pictures()
        self.outputs["Offline books audited"] = len(self.refs)
        self.outputs["Fixed pages incl. paired facts"] = sum(len(book) for book in self.books.values())
        return [dict(check=k, result="FAIL" if self.bad[k] else "PASS", tested=int(self.count[k]),
                     failed_groups=self.bad[k],example=" | ".join(self.examples[k])) for k in sorted(self.count)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path,nargs="?",default=HERE)
    parser.add_argument("--report",type=Path,help="Optional CSV report outside the published tree")
    args = parser.parse_args()
    audit = Audit(args.root)
    checks = audit.run()
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        pd.DataFrame(checks).to_csv(args.report,index=False)
    print(json.dumps({k:int(v) for k,v in audit.outputs.items()},indent=2))
    for test in checks:
        if test["result"]=="FAIL":
            print(test["check"],test["failed_groups"],test["example"])
    print(sum(r["result"]=="PASS" for r in checks),"of",len(checks),"checks passed")
    raise SystemExit(int(bool(sum(audit.bad.values()))))
