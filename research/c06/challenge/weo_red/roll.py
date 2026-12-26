"""Offline WEO horizon challenge. Use the public pair of forecasts in one edition.

The first replay keeps the published pair only, so there is no following target
after New Year. The full-success control reuses the first observation under a
synthetic third-year label. Only test counts and dates leave this script.
"""
import csv
from datetime import date, datetime, timedelta, timezone
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT / "countries"))
import fetch_all as feed
import fd30

snapshot = json.loads((Path(os.environ["C06_CACHE"]) / "countries/snapshot.json").read_bytes())
year = datetime.fromisoformat(snapshot["fetch_utc"]).year
new_year = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
batch = [r for r in feed.read_map() if r["module"] == "fd30" and r["params"]["kind"] == "weforecast"]
out = io.StringIO()
w = csv.writer(out)
w.writerow(["COUNTRY", "INDICATOR", "TIME_PERIOD", "OBS_VALUE", "PUBLICATION_DATE"])
seen = {}
for row in batch:
    key = row["country"] + "/" + row["indicator"]
    item = snapshot["series"][key]
    p = row["params"]
    target = year + int(p["offset"])
    assert item["state"] == "ok"
    seen[row["country"], p["s"], target] = item["value"]
    w.writerow([p["c"], p["s"], target, item["value"], item["observation_date"]])
csv_source = out.getvalue().encode()
for row in batch:
    p = row["params"]
    if int(p["offset"]):
        continue
    item = snapshot["series"][row["country"]+"/"+row["indicator"]]
    seen[row["country"],p["s"],year+2] = item["value"]
    w.writerow([p["c"],p["s"],year+2,item["value"],item["observation_date"]])
full_source = out.getvalue().encode()
opening = {r["country"] + "/" + r["indicator"]: snapshot["series"][r["country"] + "/" + r["indicator"]] for r in batch}
results = []


def run(name, moment, prior, fail=False, full=False):
    ts = moment.isoformat()
    sgt = moment.astimezone(ZoneInfo("Asia/Singapore")).date().isoformat()
    clock = SimpleNamespace(datetime=type("Clock", (datetime,), {"now": staticmethod(lambda tz: moment.astimezone(tz))}),
                            timezone=timezone, date=date)

    def fake(keys, *_):
        status = {"fetch_utc":ts, "http":200} if not fail else {"fetch_utc":ts,"http":503,"error":"fixture"}
        return {k:(full_source if full else csv_source,status) for k in keys}

    with patch.object(feed, "get_batches", fake), patch.object(fd30, "dt", clock):
        snap = feed.refresh(batch, dict(series=prior), sgt, 1, None, ts)[0]
    with TemporaryDirectory() as td:
        src, dst = Path(td)/"input.json", Path(td)/"output.json"
        src.write_text(json.dumps(snap))
        subprocess.run([sys.executable, ROOT/"countries/slim.py",src,dst], check=True, capture_output=True)
        slim = json.loads(dst.read_text())
    rows = {(r["c"],r["i"]):r for r in slim["rows"] if r["i"].startswith("imf_") and r["i"].endswith("_year")}
    # Expose only the original rendering functions. No browser network access.
    js = """
const fs = require("fs"), vm = require("vm");
const {rows,now} = JSON.parse(fs.readFileSync(0,"utf8"));
const ctx = {window:{},now};
vm.createContext(ctx);
vm.runInContext("Date.now=()=>Date.parse(now)",ctx);
const app = fs.readFileSync("site/countries.js","utf8").replace("= { render };","= { render, rowHtml, moreHtml };");
vm.runInContext(app,ctx);
const api = ctx.window.MacroDeskCountries;
console.log(JSON.stringify(rows.map(r=>[api.rowHtml(r,String,false),api.rowHtml(r,String,true),api.moreHtml(r,String)])));
"""
    payload = json.dumps(dict(rows=list(rows.values()),now=ts))
    html = json.loads(subprocess.run(["node","-e",js],cwd=ROOT,input=payload,text=True,capture_output=True,check=True).stdout)
    tally = {}
    assert not any(c=="Taiwan" and i.startswith("imf_budget_balance") for c,i in rows)
    for ((country,indicator),r),(line,cross,detail) in zip(rows.items(), html, strict=True):
        params = next(b["params"] for b in batch if b["country"]==country and b["indicator"]==indicator)
        key = country+"/"+indicator
        item = snap["series"][key]
        prior_row = prior[key]
        if country == "India":
            assert "weo_year" not in item and "weo_year" not in r
            continue
        old = r["st"] == "retained"
        expected = datetime.fromisoformat(item["last_success_utc"]).year + int(params["offset"])
        tagged = item.get("weo_year")
        assert tagged in (None,expected)
        assert r.get("weo_year") == tagged
        if old:
            assert item["value"] == prior_row["value"]
            assert tagged == prior_row.get("weo_year")
        assert seen[country,params["s"],expected] == item["value"]
        assert item["observation_date"] == prior_row["observation_date"]
        g = tally.setdefault(indicator.rsplit("_",2)[1], dict(visible=0,retained=0,wrong_numeric_note=0,
                           relative_year_conflict_sgt=0,kept_marker=0,tagged=0,
                           country_year=0,indicator_year=0,unverified_both=0))
        g["visible"] += 1
        g["retained"] += old
        explicit = re.search(r"WEO(?: reference year| target| year)?\s+(\d{4})",detail,re.I)
        g["wrong_numeric_note"] += bool(explicit and int(explicit[1]) != expected)
        g["tagged"] += tagged is not None
        # Adjacent block elements have a visual boundary even without a text space.
        visible = [re.sub(r'<[^>]*>', ' ', s.split('<div class="v">')[0]) for s in (line,cross)]
        certain = [bool(re.search(r"\bWEO\D{0,23}\b"+str(expected)+r"\b",s,re.I)) for s in visible]
        unknown = [bool(re.search(r"unverified|unknown|unconfirmed|not verified",s,re.I)) for s in visible]
        g["relative_year_conflict_sgt"] += bool(re.search(r"(?:this|next) year",visible[0],re.I)
                                       and int(sgt[:4])+int(params["offset"]) != expected
                                       and not (certain[0] or unknown[0]))
        g["kept_marker"] += bool("kept" in line.lower())
        g["country_year"] += certain[0]
        g["indicator_year"] += certain[1]
        g["unverified_both"] += all(unknown)
    results.append(dict(test=name,clock=ts,desk_date=sgt,groups=tally))
    return snap["series"]


run("previous desk day", new_year-timedelta(hours=9), opening)
run("new desk year before UTC", new_year-timedelta(hours=1), opening)
run("outage with previous year's public pair", new_year, opening, True)
good = run("roll with current target available", new_year, opening)
run("outage after the roll",new_year+timedelta(days=1),good,True)
full = run("both targets roll, synthetic third horizon",new_year,opening,full=True)
run("outage after both targets rolled",new_year+timedelta(days=1),full,True)
print(json.dumps(dict(mapped=len(batch),scenarios=results),indent=2))
