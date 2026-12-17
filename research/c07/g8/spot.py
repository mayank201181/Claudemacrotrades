"""Read public publisher captures, optionally fetch fresh ones into an external directory.
python -m research.c07.g8.spot PATH [--fetch] [--urls] [--render]
Set C07_CACHE to the public branch snapshots (see README). No source observations written to the repository.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

import pandas as pd

from altdata import core, corridor, edition, releases
from altdata.sources import fred, indeed, portwatch as pw, tsa
from altdata.sources.http import get
from asiaflows import build as b, sources as s

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("cache", type=Path)
for flag in ("fetch","urls","render"):
    parser.add_argument("--"+flag, action="store_true")
args = parser.parse_args()
root, store = Path(os.environ["C07_CACHE"]), args.cache.resolve()
if store.is_relative_to(Path.cwd()):
    raise ValueError("Keep publisher downloads outside the checkout")
store.mkdir(exist_ok=True, parents=True)
read = lambda path: json.loads(path.read_bytes())
alt, flows = read(root/"alt/alt.json"), read(root/"asiaflows/asiaflows.json")
panels = {p["id"]:p for p in alt["series"]}
raw = read(root/"asiaflows/asiaflows_state.json")["raw"]
day = max(raw["twse"])
cut = panels["pw_exp_wld"]["as_of"]
year = int(panels["tsa"]["as_of"][:4])
date8 = day.replace("-","")
urls = {"fmtqik":f"https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date={date8}&response=json",
        "indeed_index.json":"https://api.github.com/repos/hiring-lab/job_postings_tracker/commits?sha=f3af731060673a4f4f4647e371dda8da31c2abdf&path=US/aggregate_job_postings_US.csv&per_page=6",
        f"tsa_{year}.html":tsa.URL, f"tsa_{year-1}.html":f"{tsa.URL}/{year-1}"}
for d in sorted(raw["twse"])[-7:]:
    urls[f"tw_{d}.json"] = f"https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate={d.replace('-','')}&response=json"
for board in ("KOSPI","KOSDAQ"):
    prev = sum(d >= s.NXT_START for d in raw[board.lower()])//8+1
    for venue, page in (("NXT",0), ("KRX",0), ("previous",prev)):
        url = s.NAVER_TREND.format(venue="KRX" if page else venue,market=board,today=date8,page=page)
        urls[f"{board}_{venue}.json"] = url.replace("pageSize=200","pageSize=8")
for name, key in zip([*pw.PASSAGES.values(), "WLD"], ["suez","bab","cape","world"]):
    world = name == "WLD"
    u = pw.BASE.format(svc="Daily_Trade_Data_REG" if world else "Daily_Chokepoints_Data")
    fields = ["date", "export" if world else "n_total"] + [("export_" if world else "n_")+k
                           for k in ("tanker","container","dry_bulk","general_cargo","roro")]
    where = ("ISO3" if world else "portname")+f"='{name}' AND date <= DATE '{cut}'"
    urls[f"pw_{key}.json"] = u+"?"+urlencode(dict(where=where,outFields=",".join(fields),orderByFields="date DESC",
                                                resultRecordCount=56,returnGeometry="false",f="json"))
for key in sorted(fred.MONTHLY):
    urls[key+".csv"] = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={key}&cosd=2000-01-01"


def fetch(items):
    for file,url in items.items():
        if args.urls:
            print(file,url)
        if args.fetch and not (store/file).exists():
            if "twse.com.tw" in url:
                time.sleep(b.PAUSE["twse"])
            (store/file).write_bytes(get(url,tries=1).content)


fetch(urls)
if args.urls and not args.fetch:
    raise SystemExit
editions = read(store/"indeed_index.json")[:4]
fetch({"indeed_"+e["sha"]+".csv":indeed.RAW.format(c="US").replace("master",e["sha"]) for e in editions})
now = dt.datetime.now(dt.timezone.utc)

# G8-15. Independently compare disjoint blocks for each class and gate. No sum of passages.
frames = {}
for k,f in zip([*pw.PASSAGES,"World"],["suez","bab","cape","world"]):
    frame = pd.DataFrame([row["attributes"] for row in read(store/f"pw_{f}.json")["features"]])
    frame.index = [dt.date.fromisoformat(d) for d in frame.date]
    frames[k] = frame.sort_index()
route = corridor.matched(frames, {}, now)
assert route["matched"] == 56 and route["as_of"] == cut
for k,frame in frames.items():
    for col in frame.columns.drop("date"):
        label = col.split("_",1)[-1].replace("_"," ") if col not in ("n_total","export") else "all vessels"
        assert route["rows"][label][k]["change"] == frame[col].iloc[28:].sum()-frame[col].iloc[:28].sum()
print("G8-15", cut, len(frames), "series ×", len(route["rows"]), "groups · 56 joint days")

# G8-16. Foreign net matched to published carry, turnover independently summed across all investors.
for p in flows["series"]:
    if p["id"] not in ("kr_foreign_kospi","kr_foreign_kosdaq","tw_foreign"):
        continue
    src = next(x["src"] for x in b.SERIES if x["id"] == p["id"])
    if src == "twse":
        days = sorted(raw[src])[-7:]
        for d in days:
            doc = read(store/f"tw_{d}.json")
            row = s.parse_twse(doc)
            assert doc["date"] == d.replace("-","") and row["_scope"] and row["foreign"] == raw[src][d]["foreign"]
        with patch.object(s,"get",return_value=SimpleNamespace(json=lambda:read(store/"fmtqik"))):
            amounts = s.twse_cash(dt.date.fromisoformat(day))
        manual = {d.replace("/","-"):int(v.replace(",","")) for d,_,v,*_ in read(store/"fmtqik")["data"]}
    else:
        amounts, manual = {}, {}
        krx, nxt, prior = [read(store/f"{src.upper()}_{v}.json") for v in ("KRX","NXT","previous")]
        def page(url, **kw):
            rows = [] if "startIdx=0" not in url else (nxt["content"] if "NXT" in url else krx["content"]+prior["content"])
            return SimpleNamespace(json=lambda:dict(content=rows))
        with patch.object(s,"get",page),patch.object(s.time,"sleep"):
            rows = s.naver_bulk(src.upper(), min(raw[src]))
        days = sorted(d for d in rows if d <= day)
        for doc in (krx,nxt,prior):
            for a in doc["content"]:
                d = str(dt.date.fromisoformat(a["bizdate"]))
                manual[d] = manual.get(d,0) + sum(int(leg["buyPrice"]) for leg in a["netAmounts"])/1e8
        for d in days:
            assert rows[d]["foreign"] == raw[src][d]["foreign"]
            amounts[d] = rows[d]["_cash"]
    groups = b.cash_share(src, days, raw[src], amounts)
    for g in groups:
        ds = [d for d in days if g["first"] <= d <= g["end"]][-5:]
        ratio = sum(raw[src][d]["foreign"] for d in ds)/sum(manual[d] for d in ds)
        assert len(ds)==5 and g["windows"][1]["share"] == round(ratio,8)
        print("G8-16", src, g["venue"], g["end"], g["windows"][1])
    p["cash_share"] = groups
    p["cash_expires_at"] = b.next_cash_print(src, dt.date.fromisoformat(p["expected"]), set())

# G8-17 and G8-18. Accept official table text captures or direct CSV/HTML.
def target(key):
    if (store/(key+".csv")).exists():
        with patch.object(fred,"get",return_value=SimpleNamespace(text=(store/(key+".csv")).read_text())):
            return fred.fetch(key)
    body = (store/f"{key}.md").read_text()
    assert f"Series ID | {key}" in body
    return pd.Series({dt.date.fromisoformat(d):float(x) for d,x in re.findall(r"\| (\d{4}-\d{2}-\d{2}) \| ([\d.]+) \|",body)})


travel = {}
for y in (year,year-1):
    html = store/f"tsa_{y}.html"
    if html.exists():
        travel.update(tsa.parse(html.read_text()))
    else:
        rows = re.findall(r"\| (\d+/\d+/\d+) \| ([\d,]+) \|",(store/f"tsa_{y}.md").read_text())
        travel.update({dt.datetime.strptime(d,"%m/%d/%Y").date():float(x.replace(",","")) for d,x in rows})
latest = core.daily(pd.Series(travel))["latest"]
assert latest["date"] == panels["tsa"]["as_of"] and latest["yoy28_adj"] == panels["tsa"]["latest"]["yoy28_adj"]
for d,v in reversed(list(zip(panels["tsa"]["hist"]["d"], panels["tsa"]["hist"]["yoy28_adj"]))):
    w = core._alignment(travel, dt.date.fromisoformat(d), 28, None)
    if w["distinct"] < 28 and w["mapped"] is not None:
        assert w["mapped"] == v
        print("G8-18", d, w)
        break
else:
    raise AssertionError("No reused-date window")
panels["tsa"]["latest"]["alignment"] = latest["alignment"]
panels["tsa"]["calendar"] = "US travel holidays"
archive = {}
for release in reversed(editions):
    stamp = dt.datetime.fromisoformat(release["commit"]["committer"]["date"])
    text = (store/f"indeed_{release['sha']}.csv").read_text()
    with patch.object(indeed,"get",return_value=SimpleNamespace(text=text)):
        postings = indeed.fetch("US")
    changes = releases.monthly(postings,"indeed_us",stamp.date())
    archive = releases.record(archive,(changes, str(postings.index.max()), 16),stamp,True)
targets = {}
for file in (Path("countries/seed_snapshot.json"), root/"countries/snapshot.json"):
    row = read(file)["series"]["United States/vacancies"]
    d = row["observation_date"]
    assert "JTSJOL" in row["source_url"] and row["unit"].startswith("% y/y")
    targets = releases.record(targets,({d:float(row["value"])/100},d,65),dt.datetime.fromisoformat(row["last_success_utc"]),True)
pair = releases.match(releases.PAIRS[1], dict(indeed_month=archive,JTSJOL=targets))
assert pair["earlier"] and pair["latest"]["x"] != pair["latest"]["revised_x"]
print("G8-17 · public archive replay", pair["latest"])
with patch.object(fred,"fetch",target):
    samples = releases.collect(dict(tsa=pd.Series(travel),indeed_us=postings), alt["series"], now.date())
    assert fred.MONTHLY | {"dts_withheld"} <= samples.keys() and round(samples["JTSJOL"][0][d]*100,4) == row["value"]
print("G8-17 · through", {k:max(v[0]) for k,v in samples.items()})
observed = releases.update({}, samples, now)
assert all(not q["matched"] for q in observed["rows"])
if args.render:
    alt["comparisons"] = dict(version=1,checked_at=now.isoformat(),route=route,releases=observed)
    alt["comparison_sha256"] = edition.checksum(alt["comparisons"])
    edition.verify(alt,now)
    (store/"replay.json").write_text(json.dumps(dict(pair=pair, archive=dict(indeed_month=archive, JTSJOL=targets))))
    for data, name in [(alt,"alt"),(flows,"asiaflows")]:
        (store/f"{name}.json").write_text(json.dumps(data,allow_nan=False))
