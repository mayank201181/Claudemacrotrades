"""Reconstruct source rows and resolve floating-point ties without the daily adapter."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from datetime import datetime, time
from fractions import Fraction
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from oracle import percentile, weekly, window

NY = ZoneInfo("America/New_York")
FIELDS = ("open","high","low","close")


def hourly(root, asset, native, days):
    """Use each local 17:00 independently to obtain that date's 24 UTC stamps."""
    seen, quiet = {}, set()
    folder = root / ("duka" if native else "yahoo_hour") / asset
    for f in sorted(folder.glob("*.json.gz")):
        buf = gzip.decompress(f.read_bytes()).strip()
        if native:
            assert buf[:4] == b"a45(" and buf[-2:] == b");"
            for m, o, h, l, c, size in json.loads(buf[4:-2]) or []:
                seen[m//1000] = (o,h,l,c) if size > 0 else None
        else:
            doc = json.loads(buf)["chart"]["result"][0]
            q = doc["indicators"]["quote"][0]
            for i, t in enumerate(doc["timestamp"]):
                seen[t] = tuple(q[key][i] for key in FIELDS)
    if not native:
        prior = None
        gap = 0
        for t, values in sorted(seen.items()):
            if t % 3600:
                continue
            if all(x is None for x in values):
                gap += 1
                if prior is not None and gap <= 16:
                    seen[t] = (prior,) * 4
                    quiet.add(t)
            else:
                prior = values[-1]
                gap = 0
    result, carried = {}, {}
    for d in days:
        end = int(datetime.combine(d.date(), time(17), NY).timestamp())
        times = range(end-24*3600, end, 3600)
        records = [seen.get(t) for t in times]
        if any(not row or None in row for row in records):
            continue
        obs = np.asarray(records)
        result[d] = obs[0,0], obs[:,1].max(), obs[:,2].min(), obs[-1,3]
        carried[d] = sum(t in quiet for t in times)
    return result, carried


def daily(root, asset):
    result = {}
    for f in sorted((root / "yahoo_day" / asset).glob("*.json.gz")):
        rec = json.loads(gzip.decompress(f.read_bytes()))["chart"]["result"][0]
        q = rec["indicators"]["quote"][0]
        zone = ZoneInfo(rec["meta"]["exchangeTimezoneName"])
        for i, stamp in enumerate(rec["timestamp"]):
            d = datetime.fromtimestamp(stamp, zone).date()
            result[pd.Timestamp(d)] = tuple(q[key][i] for key in FIELDS)
    return result


def other_official(root, asset, days):
    from hybrid.market_sources import RBA, MOF
    from hybrid.transport import get_bytes

    params = {"csv.x":"yes", "Datefrom":days.min().strftime("%d/%b/%Y"),
              "Dateto":days.max().strftime("%d/%b/%Y"), "SeriesCodes":"IUDMNPY",
              "CSVF":"TN", "UsingCodes":"Y"}
    boe = "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
    sources = {
        "AU10Y": ([(RBA+"f2-data.csv", None)], "FCMYGBAG10D", "%d-%b-%Y"),
        "UK10Y": ([(boe+urlencode(params), 0)], "IUDMNPY", "%d %b %Y"),
        "JP10Y": ([(MOF+k, 1) for k in ("historical/jgbcme_all.csv","jgbcme.csv")], "10Y", "%Y/%m/%d"),
    }
    pages, tenor, date_format = sources[asset]
    path = root/"official_check"
    path.mkdir(exist_ok=True)
    result = {}
    for i,(url,skip) in enumerate(pages):
        local = path / f"{asset}_{days.min().date()}_{days.max().date()}_{i}.gz"
        if not local.is_file():
            body = get_bytes(url, timeout=30)
            local.write_bytes(gzip.compress(body,mtime=0))
        encoding = "cp932" if asset=="JP10Y" else "utf-8-sig"
        if skip is None:
            text = gzip.decompress(local.read_bytes()).decode(encoding)
            skip = next(i for i,line in enumerate(text.splitlines()) if "Series ID" in line)
        document = pd.read_csv(local, skiprows=skip, encoding=encoding, na_values=["-", ".."])
        dates = pd.to_datetime(document.iloc[:,0],format=date_format,errors="coerce")
        for d,r in zip(dates, document[tenor]):
            if pd.notna(d) and pd.notna(r):
                result[d] = (None,None,None,100*float(r))
    return result


def official(root, asset):
    result = {}
    if asset.startswith("EU"):
        doc = pd.read_csv(next((root / "fixings").glob(asset+"_*.gz")), compression="gzip")
        assert set(doc.KEY.dropna()) == {"YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_"+asset[2:]}
        for t,v in zip(doc.TIME_PERIOD, doc.OBS_VALUE):
            result[pd.Timestamp(t)] = (None,None,None,100*float(v))
    elif asset.startswith("US"):
        for f in sorted((root/"fixings").glob("ust*.gz")):
            frame = pd.read_csv(f, compression="gzip")
            frame.columns = [col.strip().title() for col in frame.columns]
            pair = asset[2:].strip("Y").split("Y")
            x = frame[pair[-1]+" Yr"]
            yields = x - frame[pair[0]+" Yr"] if len(pair)==2 else x
            for stamp, rate in zip(pd.to_datetime(frame.Date, format="%m/%d/%Y"), yields):
                result[stamp] = (None,None,None,100*float(rate))
    return result


def rational_ranks(close, n, actual, whole_bp):
    """Exact squared bandwidth ranks. Recover whole bp only on verified Treasury tick grids."""
    data = close.to_numpy()[-(n+78):]
    num, den = zip(*(x.as_integer_ratio() for x in (data.round() if whole_bp else data)))
    scale = max(den)
    ints = [x*(scale//d) for x,d in zip(num,den)]
    widths = []
    for end in range(20, len(ints)+1):
        row = ints[end-20:end]
        total = sum(row)
        widths.append(Fraction(20*sum(x*x for x in row), total**2) if total else None)
    floats = percentile(4*window(data,20,np.std)/abs(window(data,20)),n)
    for end in range(n, len(widths)+1):
        sample = widths[end-n:end]
        if None in sample:
            continue
        j = end - len(widths) - 1
        rank = (sum(x<sample[-1] for x in sample) + (sample.count(sample[-1])+1)/2)*100/n
        if round(rank,2) != round(floats[j],2) or round(rank,2) != round(actual.iloc[j],2):
            yield dict(date=str(close.index[j].date()), exact=round(rank,2), oracle=round(floats[j],2),
                       production=round(actual.iloc[j],2), tied=sample.count(sample[-1]))


def main(snapshot, root, out):
    from technicals import signals  # Only to compare production rank at displayed precision.
    entries = json.loads((snapshot/"indicators.json").read_bytes())["assets"]
    ledger = {r["asset"]:r for r in csv.DictReader((root/"native/acquired.csv").open())}
    records, ties, boundaries = [], [], []
    for item in entries:
        asset = item["id"]
        path = root/"tech"/(asset+".csv")
        if not path.is_file() or not item["daily"]:
            continue
        frame = pd.read_csv(path, parse_dates=["date"], index_col="date").loc[:item["daily"]]
        if len(frame) < 60:
            continue
        frame.attrs.update(asset=asset, asset_class=item["group"] if asset != "TLT" else "ETF")
        last = frame.tail(60)
        raw = root/"native/raw"
        src = ledger.get(asset,{}).get("source", "")
        carry = {}
        if asset != "DXY" and item["group"].startswith("FX"):
            kind = "Dukascopy hourly" if src.startswith("Dukascopy") else "Yahoo hourly"
            ref, carry = hourly(raw, asset, kind.startswith("Dukascopy"), last.index)
        elif src.startswith("Yahoo chart"):
            kind = "exchange daily"
            ref = daily(raw, asset)
        elif asset in {"UK10Y","AU10Y","JP10Y"}:
            kind = "BoE / RBA / MOF bp"
            ref = other_official(raw, asset, last.index)
        else:
            kind = "ECB / Treasury bp"
            ref = official(raw, asset)
        if ref:
            missing = set(last.index)-set(ref)
            common = [d for d in last.index if d not in missing]
            canonical = last.loc[common, list(FIELDS)].to_numpy(dtype=float)
            expected = np.asarray([ref[d] for d in common], dtype=float)
            okay = np.isclose(canonical, expected, equal_nan=True, rtol=1e-11, atol=1e-10).all(axis=1)
            records.append(dict(asset=asset, source=kind, checked=len(okay), different=int((~okay).sum()),
                                missing=len(missing), quiet_hours=sum(carry.values())))
        for tf, prices, n in (("D",frame,250), ("W",weekly(frame,item["weekly"]) if item["weekly"] else frame.iloc[:0],52)):
            if len(prices) < n+19:
                continue
            actual = signals.compute(prices,tf)[0]["bb_pct"]
            whole_bp = asset.startswith("US") and item["group"] == "Rates"
            if whole_bp:
                x = prices.close.to_numpy()
                assert np.allclose(x, np.rint(x), atol=1e-10, rtol=0)
                exact = np.sign(7*window(x.round(),5,np.sum)-window(x.round(),35,np.sum))
                prod = np.sign((prices.close.rolling(5).mean()-prices.close.rolling(35).mean()).to_numpy())
                oracle = np.sign(window(x,5)-window(x,35))
                for i in np.flatnonzero(np.isfinite(exact) & ((exact!=prod) | (exact!=oracle))):
                    if i >= len(prices)-60 or any(
                        np.any(np.maximum.accumulate(np.where((a<0) & (np.roll(a,1)>=0),
                                                               np.arange(len(a)),-1))[-60:] == j)
                        for a in (exact,prod,oracle) for j in (i,i+1)
                    ):
                        boundaries.append(dict(asset=asset, frame=tf, date=str(prices.index[i].date()),
                                               exact=int(exact[i]), production=int(prod[i]), oracle=int(oracle[i])))
            for row in rational_ranks(prices.close, n, actual, whole_bp):
                ties.append(dict(asset=asset, frame=tf, **row))
    report = {"sources":pd.DataFrame(records).groupby("source").agg(
        assets=("asset","size"), bars=("checked","sum"), missing=("missing","sum"),
        different=("different","sum"), quiet_hours=("quiet_hours","sum")).to_dict(orient="index"),
        "exceptions":[row for row in records if row["different"] or row["missing"]],
        "rank_checks":ties, "sma535_boundary_checks":boundaries}
    out.write_text(json.dumps(report,indent=2,default=float)+"\n")
    print(out.read_text())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("snapshot","cache","out"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    if args.cache.resolve().is_relative_to(Path.cwd().resolve()):
        p.error("Keep sources outside the checkout")
    main(args.snapshot,args.cache,args.out)
