"""Reconcile the published public books independently of the UI. No private input or series written."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
import pandas as pd

from analogs import macro, packed, publish


def books(folder):
    index = json.loads((folder/"index.json").read_bytes())
    assets = {}
    series = {}
    for row in index["universe"]:
        key = row["symbol"]
        if key not in ("SPX", "DXY", "US10Y", "WTI", "US2Y10Y", "BASKET"):
            continue
        body = (folder/"assets"/f"{key}.json").read_bytes()
        assert hashlib.sha256(body).hexdigest() == row["rev"]
        doc = json.loads(body)
        assert doc["cutoff"] == index["cutoff"] and doc["id"] == "assets/"+key
        b = assets[key] = doc["data"]
        if key != "BASKET":
            dates = pd.DatetimeIndex(publish.dates(b["dates"]))
            values = packed.decode(b["history"], key, b["units"][0], len(dates))
            series[key] = pd.Series(values, index=dates)
    return index, assets, series


def verify_intervals(result, refs):
    dates = sorted(set(i for i,_ in refs))
    assert result["n"] == len(refs) and len(result["counts"]) == len(dates)
    through = {i:max(t for j,t in refs if i==j) for i in dates}
    assert result["adjacent"] == sum(through[i]>j for i,j in zip(dates,dates[1:]))
    assert result["overlaps"] == sum(i<j<through[i] for i in dates for j in dates)


def joint(series,basket):
    keys = ("SPX", "US10Y", "DXY")
    prices = pd.DataFrame({s: series[s] for s in keys}).dropna()
    changes = prices.pct_change()*100
    changes["US10Y"] = prices.US10Y.diff()
    legs, edits = [], []
    for s in keys:
        unit = "bp" if s == "US10Y" else "%"
        ts = series[s]
        legs.append(dict(symbol=s, unit=unit, values=ts.to_list(),
                         dates=ts.index.to_numpy(dtype="datetime64[ms]").astype(int).tolist()))
    for mode, duration in (("eqvol",8.5), ("custom",4.25)):
        weights = (60,-40,15)
        sizes = [dict(symbol=l["symbol"], unit=l["unit"], type="bond" if l["unit"] == "bp" else "price",
                      direction=1 if mode == "eqvol" or w > 0 else -1, duration=duration, weight=w)
                 for l,w in zip(legs,weights)]
        edits.append(dict(mode=mode,sizes=sizes))
    reply = json.loads(subprocess.check_output(["node",str(Path(__file__).with_name("joint.cjs"))],
        input=json.dumps(dict(legs=legs,edits=edits,basket=basket)).encode()))
    sessions = publish.dates(basket["dates"]).astype("datetime64[ms]").astype(int)
    for r in reply["daily"]:
        refs = [(sessions[i],sessions[i+min(tail,r["h"])],method) for w in basket["groups"].values()
                for method,opts in w.items() for i,_,tail in opts[str(r["m"])]["refs"]]
        verify_intervals(r,[(i,t) for i,t,k in refs])
        for end,n,nmethods in r["counts"]:
            methods = [m for i,_,m in refs if i==end]
            assert n == len(methods) and nmethods == len(set(methods))
        print("Basket",r["h"],r["m"],"appearances/dates/adjacent",r["n"],len(r["counts"]),r["adjacent"])
    local = reply["multi"]
    verify_intervals(local,local["refs"])
    for start,end in local["refs"]:
        i,j = prices.index.get_indexer(pd.to_datetime([start,end],unit="ms"))
        assert i>=0 and j-i==60
    print("Multi appearances/dates/adjacent",local["n"],len(local["counts"]),local["adjacent"])
    dates = pd.to_datetime(reply["dates"],unit="ms")
    assert dates[0] == prices.index[-1] and len(dates) == 6
    for config,run in zip(edits,reply["risk"]):
        def cov(stamp):
            tape = changes.loc[:stamp].tail(60).copy()
            tape["US10Y"] *= -config["sizes"][1]["duration"]/100
            assert tape.shape == (60,3) and tape.notna().all().all()
            return np.cov(tape.T)*252
        ref = cov(dates[0])
        vol = np.sqrt(np.diag(ref))
        weights = 1/vol
        weights *= 10/np.sqrt(weights@ref@weights)
        if config["mode"] == "custom":
            weights = np.array([l["weight"] for l in config["sizes"]])/100
        np.testing.assert_allclose(weights,np.array(run["weights"])/100)
        gaps = []
        for stamp, row in zip(dates[1:],run["comparisons"],strict=True):
            raw = cov(stamp)
            scale = vol/np.sqrt(np.diag(raw))
            adj = np.diag(scale)@raw@np.diag(scale)
            expected = [np.sqrt(weights@m@weights) for m in (raw,adj,ref)]
            np.testing.assert_allclose(expected,[row[k] for k in ("historical","rescaled","reference")],atol=1e-10)
            gaps.append(expected[1]-expected[2])
            terms = 2*np.outer(weights,weights)*(adj-ref)/(expected[1]+expected[2])
            i,j = np.unravel_index(np.argmax(np.abs(np.triu(terms,1))),terms.shape)
            largest = row["largest"]
            assert (largest["i"],largest["j"]) == (i,j)
            np.testing.assert_allclose(terms[i,j],largest["pp"],atol=1e-10)
        print(dates[0].date(),config["mode"],"matched covariances",len(gaps),
              "rescaled minus reference, pp",np.round(gaps,4).tolist())


def states(folder, cache, index, series, refresh, preview):
    from .test_blocks import reconcile
    body = (folder/"macro.json").read_bytes()
    assert hashlib.sha256(body).hexdigest() == index["sections"]["macro"]["rev"]
    doc = json.loads(body)
    assert doc["cutoff"] == index["cutoff"]
    old = {p["id"]:p for p in doc["data"]}
    at = pd.Timestamp(index["cutoff"])
    day = macro._day(at)
    src = macro._sources(cache,at,not refresh)
    # Replay the unfiltered cache through the production admission rules too.
    # At the archived morning cutoff even the preceding close awaited H.15.
    live = macro.pages(series,at,cache,offline=not refresh)
    publish.check_state_clocks(live,at)
    observed = next(p["state_blocks"]["observed"] for p in live if p["id"].startswith("macro-broad-")
                    and "state_blocks" in p)
    print("Production replay daily dates", observed)
    limits = macro.daily_limits(at)
    # Older public editions omit daily H.15 stamps. Restrict each replay to
    # the unique compatible date using the prior-month change in that input
    # alone, never the selected dates. Revised releases are not vintage data.
    rates = dict(src["H15"])
    for key in ("CP","TIPS"):
        row = old["macro-broad-input-"+key]["lines"][0]
        stop = pd.Timestamp(row["end"])
        values = rates[key].loc[:min(stop,limits[key])]
        base = values.loc[:stop.to_period("M").start_time-pd.Timedelta(days=1)].iloc[-1]
        candidates = values.loc[stop-pd.Timedelta(days=7):]
        compatible = candidates[(base-candidates-row["y"][-2]).abs()<5.1e-6]
        if row.get("observation"):
            stamp = pd.Timestamp(row["observation"])
            assert stamp in compatible.index
        else:
            assert len(compatible)==1, "No unique compatible H.15 date"
            stamp = compatible.index[0]
        rates[key] = values.loc[:stamp]
        assert observed[key] == stamp.date().isoformat()
        print("H.15 compatible date",key,stamp.date())
    # The dated US IP seed precedes the revision in the newer Countries tape.
    # Use it for the reference month only, when both stamps and units agree.
    country = dict(src["country"])
    ip = json.loads(Path("countries/seed_snapshot.json").read_text())["series"]["United States/industrial_production"]
    month = pd.Period(ip["observation_date"],freq="M")
    if month+2 == day.to_period("M") and pd.Timestamp(ip["last_success_utc"]) <= at:
        assert ip["unit"].startswith("% y/y") and ip["state"]=="ok"
        country["IP"] = country["IP"].copy()
        country["IP"].loc[month] = ip["value"]
        print("IP seed for",month,"as of",ip["last_success_utc"])
    x,prices = macro._features(series,{**src,"country":country,"H15":rates},day)
    pages = []
    for design,rank in ((macro.BROAD,False),(macro.BROAD,True),(macro.LONG,False)):
        group = macro._panel(x,prices,day,design,rank)
        page = group[0]
        z = page["state_blocks"]
        reconcile(x,z,rank)
        recorded = old[page["id"]]
        assert [r["label"] for r in recorded["lines"]] == [r["label"] for r in page["lines"]]
        assert [r["note"] for r in recorded["lines"][1:]] == [r["note"] for r in page["lines"][1:]]
        print(page["id"],"matched months",len(z["matches"]),"pool",z["pool"],"retained",
              [r["retained"] for r in z["omissions"]])
        pages.extend(group)
    if preview:
        shutil.copytree(folder,preview)
        blob = publish.encode({**doc,"data":pages})
        (preview/"macro.json").write_bytes(blob)
        index["sections"]["macro"].update(rev=hashlib.sha256(blob).hexdigest(),pages=len(pages))
        basket = json.loads((folder/"assets/BASKET.json").read_bytes())["data"]
        index["analog_context"] = publish.context(basket,pages)
        del index["build_id"]
        index["build_id"] = hashlib.sha256(publish.encode(index)).hexdigest()[:24]
        (preview/"index.json").write_bytes(publish.encode(index))
        publish.verify(preview)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--edition", type=Path, required=True)
    parser.add_argument("--macro-cache", type=Path)
    parser.add_argument("--refresh",action="store_true")
    parser.add_argument("--preview",type=Path,help="optional fresh local directory for renderer checks")
    args = parser.parse_args()
    index,assets,series = books(args.edition)
    print(index["cutoff"],index["build_id"])
    joint(series,assets["BASKET"])
    if args.macro_cache:
        states(args.edition,args.macro_cache,index,series,args.refresh,args.preview)
