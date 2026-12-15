"""Explicit counterexamples and a legacy FX clock sensitivity from hourly data only."""
import argparse
import datetime as dt
import json
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd

from collect_tl1 import load_publisher
from reconcile import TREND, direction
from tl1_check import read_bars
from tm1_check import ensemble, window


def clock(raw, doc, cutoff, a, frame):
    # Isolate the old parseYahooHourly clock. This auxiliary test never enters
    # NY-roll observations or the cross-definition comparison denominators.
    q = json.loads(raw.read_bytes())["chart"]["result"][0]
    assert q["meta"]["symbol"] == a["sym"] and q["meta"]["dataGranularity"] == "1h"
    t = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert("Europe/London")
    s = pd.Series(q["indicators"]["quote"][0]["close"], index=t)
    s = s[(t.weekday < 5) & (t.hour < 3) & (t + pd.Timedelta(hours=1) <= cutoff) & s.gt(0)]
    early = s.groupby(s.index.strftime("%Y-%m-%d")).first()
    both = pd.DataFrame({k: ensemble(v).state.astype(object).map(TREND)
                         for k, v in [("legacy",early), ("ny",frame.close)]}).dropna()
    start, end = window(doc)
    both = both[(both.index > start) & (both.index <= end)]
    changed = int(both.legacy.ne(both.ny).sum())
    return dict(asset=a["id"], as_of=doc["generated_utc"], first=both.index[0], last=both.index[-1],
                n=len(both), changed=changed, pct=100*changed/len(both),
                legacy=direction(both.legacy), ny=direction(both.ny),
                legacy_use="TM1 documented hourly" if a["id"] == "USDCNH" else
                "TM1 daily timing sensitivity" if a["id"] in {"USDINR","USDIDR"} else "counterfactual")


def run(repo, cache, release, out):
    tl = load_publisher(repo)
    doc = json.loads((release/"labels.json").read_text())
    cutoff = dt.datetime.fromisoformat(doc["generated_utc"])
    fx = [a for a in tl.ASSETS if a["src"] == "yahoo_fx" and a["id"] not in {"USDBRL","USDMXN","USDZAR"}]
    raw = {}
    for p in (cache/"raw").glob("*.json"):
        url = urllib.parse.urlsplit(json.loads(p.read_text())["url"])
        if "/chart/" in url.path:
            raw[urllib.parse.unquote(url.path.split("/")[-1])] = p.with_suffix("")
    results = [clock(raw[a["sym"]], doc, cutoff, a, read_bars(cache/(a["id"]+".csv"))) for a in fx]
    pd.DataFrame(results).to_csv(out/"clock.csv",index=False,float_format="%.8g")
    # Seeded synthetic stress, no market inputs. A close-only suffix must not
    # influence the part of the path prior to the suffix.
    seed = 20261215
    rng = np.random.default_rng(seed)
    d = pd.bdate_range(end=cutoff.date(),periods=230).date
    x = np.exp(rng.standard_normal(len(d)).cumsum()/100)
    w = rng.uniform(0,0.05,len(d))
    bars = list(zip(d,x,x*(1+w),x*(1-w)))
    old = tl.compute(fx[0], bars[:-30])[0]
    revised = tl.compute(fx[0], bars[:-30] + [(day,c,None,None) for day,c,_,_ in bars[-30:]])[0][:len(old)]
    p = dict(short=-1, primary=1, mom=0)
    r = dict(short=1, primary=0, mom=0)
    tests = dict(seed=seed, historical_rows=len(old), changed_momentum=sum(x["mom"] != y["mom"] for x,y in zip(old,revised)),
                 flat_primary_changes=tl.changes(p,r))
    (out/"stress.json").write_text(json.dumps(tests,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "cache", "release", "out"]:
        p.add_argument("--" + key, required=True, type=Path)
    run(**vars(p.parse_args()))
