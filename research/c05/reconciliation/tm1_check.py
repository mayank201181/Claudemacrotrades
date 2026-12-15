"""TM1 ensemble in Python, cross-checked against the pure TypeScript on each date."""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from collect_tm1 import ETFS
from tl1_check import NY, read_bars


def ensemble(c, rates=False):
    # TM1 native "up" for rates means lower yields. Invert only at the comparison boundary.
    z = -100*c if rates else np.log(c)
    ma = {}
    for f, s in ((10,50), (20,100), (50,200)):
        spread = z.rolling(f).mean() - z.rolling(s).mean()
        ma[f] = np.sign(spread.mask(spread.abs() <= 1e-9, 0))
    trend = sum(ma.values()) / len(ma)
    ts = sum(np.sign(z.diff(n)) for n in (21,63,126,252)) / 4
    channel = 0
    for n in (20,55,120,250):
        bounds = z.shift().rolling(n)
        changes = np.select([z > bounds.max(), z < bounds.min()], [1., -1.], np.nan)
        channel += pd.Series(changes, index=z.index).ffill().fillna(0) / 4
    total = (trend + ts + channel)/3
    rank = pd.cut(total, [-np.inf,-0.67,-0.33,0.33,0.67,np.inf], labels=[
        "STRONG_DOWN", "DOWN", "NEUTRAL", "UP", "STRONG_UP"])
    # Ensembles are rational on a 1/36 grid, so equality at +/-0.33 and +/-0.67 cannot occur.
    return pd.DataFrame(dict(state=rank, ma=trend, ts=ts, channel=channel, score=total, middle=ma[20]))


def window(doc):
    end = pd.Timestamp(doc["generated_utc"]).tz_convert(NY).normalize()
    return (end - pd.DateOffset(years=2)).date().isoformat(), end.date().isoformat()


def prepare(doc, cache):
    out, sources = {}, {}
    for r in doc["rows"]:
        asset = r["asset"]
        if asset in ("DXY", "USDMXN", "USDBRL", "USDZAR"):
            continue
        original = cache/"tm1"/(asset+".csv")
        if original.is_file():
            source = ETFS[asset] + " adj" if asset in ETFS else "FRED" if asset.startswith("UST") else (
                "510300.SS" if asset == "CSI300" else "Yahoo native")
            c = read_bars(original).close
        else:
            source = ("NY17 clock proxy" if asset in ("USDCNH", "USDINR", "USDIDR") else
                      "Treasury proxy" if asset.startswith("UST") else
                      "Yahoo hourly NY17" if r["cls"] == "fx" else
                      "MOF" if asset == "JGB10Y" else "ECB" if asset == "EUR10Y_AAA" else None)
            if not source:
                raise ValueError("TM1 input unavailable for " + asset)
            c = read_bars(cache/"tl1"/(asset+".csv")).close
        out[asset], sources[asset] = c, source
    return out, sources


def check(repo, cache, release, out):
    doc = json.loads((release/"labels.json").read_text())
    frames, sources = prepare(doc, cache)
    start, end = window(doc)
    rates = {r["asset"] for r in doc["rows"] if r["cls"] == "rates"}
    args = dict(series={a:list(x.items()) for a,x in frames.items()}, run_utc=doc["generated_utc"], start=start)
    script = Path(__file__).with_name("verify_tm1.mjs")
    result = subprocess.run(["node", script, repo], input=json.dumps(args), text=True, stdout=subprocess.PIPE, check=True)
    actual = json.loads(result.stdout)
    assert frames.keys() == actual.keys()
    rows = []
    for a, c in frames.items():
        calc = ensemble(c, a in rates)
        calc = calc[(calc.index > start) & (calc.index <= end)].dropna()
        observed = pd.DataFrame(actual[a], columns=["date", *calc.columns]).set_index("date")
        assert observed.index.equals(calc.index)
        row = dict(asset=a, input=sources[a], first=calc.index[0], last=calc.index[-1], n=len(calc),
                   state_differences=int((observed.state != calc.state).sum()))
        row.update({"max_delta_"+k:abs(observed[k]-calc[k]).max() for k in calc.columns if k!="state"})
        rows.append(row)
    pd.DataFrame(rows).to_csv(out/"tm1_diffs.csv", index=False, float_format="%.12g")
    print(pd.DataFrame(rows).describe().to_string())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "cache", "release", "out"]:
        p.add_argument("--" + key, required=True, type=Path)
    check(**vars(p.parse_args()))
