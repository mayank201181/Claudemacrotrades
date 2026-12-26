"""Exercise missing observations at the semiweekly changeover, in memory only."""
import contextlib
import io
import json
import os
from datetime import date, timedelta
from pathlib import Path
import random
import statistics
import subprocess
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import pandas as pd

seed = 20261216
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from cftc_live.schedule import SEMIWEEKLY_FROM

hist = json.loads((Path(os.environ["C06_CACHE"])/"cftc/hist.json").read_text())
table = json.loads((Path(os.environ["C06_CACHE"])/"cftc/cftc.json").read_text())
days = list(map(date.fromisoformat, hist["EUR"]["d"]))
days.extend(SEMIWEEKLY_FROM + timedelta(weeks=w, days=d) for w in range(3) for d in (0, 2))
random.seed(seed)
signal = {d: random.randint(-400, 400) for d in days}
signal[days[-1]] = signal[days[-3]] + 1500

def monday(d):
    return d-timedelta(days=d.weekday())

def weekly(ds):
    return list({monday(d):d for d in ds}.values())

def simulate(lib, markets, fetch):
    files = []
    dump = SimpleNamespace(dump=lambda obj, *_args, **_kwargs:files.append(obj))
    # Capture both dictionaries before serialization. No write to a data branch or to disk.
    with patch.object(lib,"MARKETS",markets), patch.object(lib,"fetch",fetch), \
            patch.object(lib,"open",lambda *_:io.StringIO(),create=True), patch.object(lib,"json",dump), \
            contextlib.redirect_stdout(io.StringIO()):
        lib.build(str(Path(__file__).parent))
    doc, charts = files
    return {r["key"]:r for r in doc["rows"]}, charts

def public_replay(lib):
    # Feed the archived NET series back through the builder. Only the terminal
    # gross split is published. Earlier splits below just preserve each net.
    def fetch(rep, codes):
        records = []
        for source in table["rows"]:
            if source["code"] not in codes:
                continue
            h = hist[source["key"]]
            for i, (d, oi) in enumerate(zip(h["d"], h["oi"])):
                row = {lib.DATE:d, lib.CODE:source["code"], "open_interest_all":oi}
                for key, (family, lon, short, _) in lib.GROUPS.items():
                    if family != rep:
                        continue
                    n = h[key][i]
                    row[lon], row[short] = max(n,0), max(-n,0)
                    if i == len(h["d"])-1:
                        row[lon], row[short] = source["g"][key]["long"], source["g"][key]["short"]
                records.append(row)
        return pd.DataFrame(records)
    rows, rebuilt = simulate(lib,lib.MARKETS,fetch)
    assert rebuilt == hist
    checked = 0
    for original in table["rows"]:
        result = rows[original["key"]]
        result.pop("spans",None)
        for g in result["g"].values():
            g.pop("spans",None)
            checked += 1
        assert result == original
    return checked

def replay(lib, dates, gap=None):
    def fetch(rep, codes):
        records = []
        for code in codes:
            for d in dates:
                if gap == (rep, d):
                    continue
                row = {lib.CODE:code, lib.DATE:d.isoformat(),
                       "open_interest_all":None if gap == ("oi", d) else 10000}
                for _, (family, lon, short, _) in lib.GROUPS.items():
                    if family == rep:
                        row[lon], row[short] = 1000+signal[d], 1000
                records.append(row)
        return pd.DataFrame(records)
    markets = [m for m in lib.MARKETS if m[0] in ("EUR","GOLD")]
    return simulate(lib,markets,fetch)

def probe(ref):
    lib = ModuleType("test_cftc")
    source = "cftc_live/build.py"
    body = (subprocess.check_output(["git","show",ref+":"+source],cwd=root) if ref
            else (root/source).read_bytes())
    exec(compile(body, source,"exec"),lib.__dict__)
    out = {"ref":ref or "fix", "seed":seed, "public_groups_unchanged":public_replay(lib)}
    out["weekly_checks"] = 0
    for n in range(len(days)-6,len(days)+1):
        chosen = days[:n]
        reports, charts = replay(lib,chosen)
        for key,r in reports.items():
            assert [d.isoformat() for d in weekly(chosen)[-260:]] == charts[key]["d"]
            assert r["prev"] == chosen[-2].isoformat()
            assert r["wk_ago"] == min(chosen[:-1],key=lambda d:abs((chosen[-1]-d).days-7)).isoformat()
            for g in r["g"].values():
                assert g["chg_last"] == signal[chosen[-1]]-signal[chosen[-2]]
                assert g["chg"] == signal[chosen[-1]]-signal[date.fromisoformat(r["wk_ago"])]
                tail = [signal[d] for d in weekly(chosen)[-156:]]
                assert g["z3y"] == round((tail[-1]-statistics.mean(tail))/statistics.stdev(tail),2)
                out["weekly_checks"] += 1
    reports,_ = replay(lib,days,("legacy",days[-1]))
    fields = ["p1y","p3y","p5y","z1y","z3y","z5y","poi_p3y","fz"]
    out["stale_legacy_statistics"] = sum(r["g"][k][f] is not None
        for r in reports.values() for k in ("nc","cm") for f in fields)
    reports,_ = replay(lib,days,("tff",days[-1]))
    out["slower_primary_keeps_own_date"] = reports["EUR"]["d"] < reports["GOLD"]["d"]
    out["slower_primary_legacy_aligned"] = reports["EUR"]["g"]["nc"]["net"] == signal[days[-2]]
    w = weekly(days)
    # A single missing observation before the earliest level used in a 156-report
    # rank still lies inside the 157 levels needed to compute 156 changes.
    reports,charts = replay(lib,days,("tff",w[-157]))
    r = reports["EUR"]
    tape = list(map(date.fromisoformat,charts["EUR"]["d"][-157:]))
    out["flow_base_levels"] = len(tape)
    out["flow_base_weeks"] = (monday(tape[-1])-monday(tape[0])).days//7+1
    out["flow_crosses_missing_week"] = any((monday(j)-monday(i)).days>7 for i,j in zip(tape,tape[1:]))
    out["net_3y_span_marked"] = bool(r["g"]["lev"].get("spans",{}).get("3y"))
    out["flow_span"] = r["g"]["lev"].get("flow_span")
    out["flow_above_threshold"] = abs(r["g"]["lev"]["fz"])>=2
    reports,charts = replay(lib,days,("oi",w[-11]))
    r = reports["EUR"]
    dates = [date.fromisoformat(d) for d,v in zip(charts["EUR"]["d"],charts["EUR"]["oi"]) if v][-156:]
    out["oi_valid_reports"] = len(dates)
    out["oi_valid_weeks"] = (monday(dates[-1])-monday(dates[0])).days//7+1
    out["oi_rank_available"] = r["oi_p3y"] is not None
    out["oi_span"] = r.get("oi_spans",{}).get("3y")
    out["ratio_span"] = r["g"]["lev"].get("poi_span")
    out["public_internal_oi_holes"] = sum(v is None for h in hist.values() for v in h["oi"])
    return out

for revision in ["6ca027b","b521496",None]:
    print(json.dumps(probe(revision)))
