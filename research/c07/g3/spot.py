"""Reconcile the published public books independently of the UI. No private input or series written."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from analogs import packed, publish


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


def joint(series):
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
        input=json.dumps(dict(legs=legs,edits=edits)).encode()))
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--edition", type=Path, required=True)
    args = parser.parse_args()
    index,assets,series = books(args.edition)
    print(index["cutoff"],index["build_id"])
    joint(series)
