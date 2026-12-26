"""Fetch public inputs, verify source identities and construct unscored contract grids.

The C32 and main readers share their public EIA and exchange decoders. The
pin, not a floating draft branch, is part of the input specification.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import warnings

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
END = pd.Timestamp("2026-12-24")
C32 = "65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2"
C33 = "b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba"
C29 = "85e0eaee1f104a1478f2aaca121d048fb825d427"
GAS = "yieldchaser/Nat-Gas-Price-His/8f20fe8312aa0a7211038ca13bfd6d04423c0f92/"
ICE = ("guptarjun117/Regime-Conditioned-Daily-Stress-Bounds-for-the-TTF-Gas-Curve/"
       "aab551a377a1320b04398901dafecd9641c9d9d6/")
CO = "Jorge2215/BreantMonitor/7454a392af93562246f2a081a3315f453c850893/"
COT = "https://www.cftc.gov/"
ICE_FUNDS = ("https://raw.githubusercontent.com/mayank201181/Cftcastra/"
             "001bac951ca0c9ff4d34e28500da52cba44366c0/data/research-inputs.json")
CODES = {"067651": "WTI", "06765T": "BRENT", "023651": "NG",
         "111659": "RB", "022651": "HO", "023B98": "TTF"}
RANKS = [1, 2, 3, 6, 7, 12, 13]
MON = "FGHJKMNQUVXZ"
LEGACY = ("CLX26", "CLZ26", "BZZ26", "BZF27", "BZG28", "CLG28")


def obj(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)


def stage(work: Path):
    if work.resolve().is_relative_to(ROOT):
        raise ValueError("Raw files must stay outside the checkout")
    code = obj(C32, "research/c32/energy.py")
    if hashlib.sha256(code).hexdigest() != "83b79a48b1ef9bd4d6444373fa2ac62624ec6829747aa29dbed0c723b5c4ef6a":
        raise ValueError("C32 energy reader changed")
    dest = work / "readers/research/c32/energy.py"
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_bytes(code)
    spec = importlib.util.spec_from_file_location("c32_energy", dest)
    e = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e)
    # A December anchor for the first January window. No pre-2000 tests.
    e.START = "1999-12-01"
    return e


def store(work, offline):
    e = stage(work)
    s = e.Store(work, offline)
    for k in ("eex", "henry", "spot", "BRNspot", "WTIspot", "NGspot"):
        del s.urls[k]
    for k in (3, 6, 7):
        s.urls[f"co{k}"] = e.GH + e.ICE + f"CO{k}.csv"
    for k in LEGACY:
        s.urls[f"{k}.NYM"] = e.GH + e.CLJAN.replace("CLF27", k)
    for root in ("HO", "RB", "NG"):
        for code in [m+"27" for m in MON] + ["F28"]:
            key = root + code + ".NYM"
            s.urls[key] = e.YH + key + "?interval=1d&period1=946684800&period2=1798156800"
    for k, tail in {
        "yh_ng": GAS+"data/hh.json", "yh_ttf": GAS+"data/ttf.json",
        "ng_docs": GAS+"README.md", "tf_data": ICE+"data/ttf_forward_curve_with_dates.csv",
        "tf_docs": ICE+"README.md", "br_extra": CO+"Data/raw.json",
        "br_docs": CO+"README.md",
    }.items():
        s.urls[k] = e.GH + tail
    s.urls["ng3"] = e.EIA + "ng/hist_xls/RNGC3d.xls"
    for root in ("CL", "NG", "HO", "RB", "BZ"):
        s.urls[root+"_1h"] = e.YH+root+"%3DF?interval=1h&range=730d"
    return e, s


def positions(work, offline=True):
    """Disaggregated, futures only. C33 calendar reflects holidays and shutdowns."""
    root = work / "position"
    root.mkdir(exist_ok=True, parents=True)
    urls = {str(y)+".zip": COT+f"files/dea/history/fut_disagg_txt_{y}.zip"
            for y in range(2017, 2027)}
    urls["hist.zip"] = COT+"files/dea/history/fut_disagg_txt_hist_2006_2016.zip"
    urls["europe.json"] = ICE_FUNDS
    for name, page in [("history", "HistoricalCompressed"), ("notices", "HistoricalSpecialAnnouncements"),
                       ("schedule", "ReleaseSchedule")]:
        urls[name+".html"] = COT+"MarketReports/CommitmentsofTraders/"+page+"/index.htm"
    receipts, blocks = [], []
    for key, url in urls.items():
        path, meta = root/key, root/(key+".meta.json")
        if not path.is_file() and not offline:
            r = requests.get(url, timeout=90, allow_redirects=False, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            if r.status_code != 200:
                raise ValueError("Unexpected redirect")
            meta.write_text(json.dumps(dict(url=url, utc=datetime.now(timezone.utc).isoformat(),
                                            sha256=hashlib.sha256(r.content).hexdigest())))
            path.write_bytes(r.content)
        info = json.loads(meta.read_text())
        if info["url"] != url or info["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f"Wrong CFTC file {key}")
        receipts.append(dict(file=key, **info))
        if key.endswith(".zip"):
            df = pd.read_csv(path, usecols=[0, 2, 3, 7, 13, 14], dtype=str, encoding="latin1")
            if [x.strip().lower() for x in df] != [
                "market_and_exchange_names", "report_date_as_yyyy-mm-dd", "cftc_contract_market_code",
                "open_interest_all", "m_money_positions_long_all", "m_money_positions_short_all"
            ]:
                raise ValueError("Disaggregated futures columns changed")
            df.columns = ["name", "report", "code", "oi", "long", "short"]
            df.code = df.code.str.strip()
            blocks.append(df[df.code.isin(CODES)])
    pd.DataFrame(receipts).to_csv(root/"receipts.csv", index=False)
    a = pd.concat(blocks, ignore_index=True)
    a.report = pd.to_datetime(a.report)
    # The original backfill was unavailable contemporaneously. Use full
    # calendar years after the September 2009 introduction.
    a = a[a.report.between("2010-01-01", END)].copy()
    if a.duplicated(["code", "report"]).any():
        raise ValueError("Duplicate position report")
    clock = pd.read_csv(BytesIO(obj(C33, "research/c33/sources/cot_releases.csv")),
                        parse_dates=["asof"])
    a = a.merge(clock[["asof", "release", "timing"]], left_on="report", right_on="asof",
                how="left", validate="m:1")
    a["published"] = pd.to_datetime(a.release, utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    a = a[a.published.notna() & (a.published < END + pd.Timedelta(days=1))].copy()
    for x in ["oi", "long", "short"]:
        a[x] = pd.to_numeric(a[x])
    if (a.oi <= 0).any() or (a.published <= a.report).any() or (a[["long", "short"]] < 0).any().any():
        raise ValueError("Invalid position or report timing")
    a["market"] = a.code.map(CODES)
    europe = json.loads((root/"europe.json").read_bytes())
    # Separate categories and exchanges. The CFTC series never changes basis.
    panels = [a]
    for group, code, basis, who, market in [
        ("ice", "ice:B", "FutOnly", "Managed money", "ICE_BRENT"),
        ("ttf", "esma:TFM", "FUTR", "Investment funds", "ENDEX_TTF")]:
        records = pd.DataFrame(europe[group])
        x = records[(records.code == code) & (records.basis == basis)].copy()
        unit = "(CONTRACTS OF 1,000 BARRELS)" if group == "ice" else "MWHO"
        if (x.empty or x.date.duplicated().any() or not x.group.eq(who).all()
                or not x.units.eq(unit).all() or (x.oi <= 0).any()
                or not np.allclose(x.long-x.short, x.net)):
            raise ValueError("European position file or units changed")
        x["market"] = market
        x["report"] = pd.to_datetime(x.date)
        if group == "ice":
            x["timing"] = "ICE managed money, 10-day assumption"
            x["published"] = x.report + pd.Timedelta(days=10, hours=23, minutes=59)
        else:
            x["timing"] = "ESMA investment funds, publication timestamp, derived OI"
            x["published"] = pd.to_datetime(x.publishedAt, utc=True).dt.tz_convert(
                "America/New_York").dt.tz_localize(None)
        if (x.published <= x.report).any() or x.published.isna().any():
            raise ValueError("Incorrect publication time")
        panels.append(x.loc[x.published < END + pd.Timedelta(days=1),
                            ["code", "report", "long", "short", "oi", "market", "published", "timing"]])
    a = pd.concat(panels, ignore_index=True).sort_values(["market", "published", "report"])
    a[["market", "code", "report", "published", "timing"]].to_csv(root/"dates.csv", index=False)
    return a


def _archive(e, s, root):
    doc = json.loads(s.read("yh_" + root.lower()))
    meta = doc["meta"]
    if meta["market"] != {"TTF": "TTF", "NG": "HH"}[root] or meta["unit"] != (
            "EUR/MWh" if root == "TTF" else "USD/MMBtu"):
        raise ValueError("Wrong unit or archive")
    contracts = {}
    prefix = "TG" if root == "TTF" else "NG"
    for key, data in doc["contracts"].items():
        if not re.fullmatch(prefix + r"[FGHJKMNQUVXZ]\d\d", key):
            raise ValueError(key)
        year = int(key[-2:]) + (1900 if int(key[-2:]) > 80 else 2000)
        if year < 2000:
            continue
        dates = pd.Timestamp(data["d0"]) + pd.to_timedelta(np.cumsum(data["dt"]), unit="D")
        t = pd.Series(data["p"], index=dates, dtype=float).dropna()
        if (len(t) == 0 or t.index.has_duplicates or not t.index.is_monotonic_increasing
                or (t <= 0).any() or t.index.max() > pd.Timestamp(data["x"])):
            raise ValueError(f"Invalid named contract {key}")
        contracts[root + key[-3] + str(year)] = t
    x = pd.DataFrame(contracts).sort_index().loc[e.START:e.END]
    x = x.loc[x.index.dayofweek < 5]
    s.stamp("yh_" + root.lower(), x.index)
    return x


def _calendar_grid(e, named, root, calendar, dates):
    data = named.reindex(dates)
    near = e._delivery(calendar, dates)
    return pd.DataFrame({n: e._select(data, e._names(root, near+n-1)) for n in RANKS})


def _dated_gas(e, s, root, dates, cal):
    named = _archive(e, s, root)
    return named, _calendar_grid(e, named, root, cal, dates)


def _extra_yahoo(e, s, key):
    """Pre-delisting snapshots have the same metadata but no chart wrapper."""
    if key.removesuffix(".NYM") not in LEGACY:
        return e._yahoo(s, key)
    raw = json.loads(s.read(key))
    meta = raw["meta"]
    if (meta["symbol"], meta["exchangeName"], meta["instrumentType"],
            meta["exchangeTimezoneName"], meta["currency"]) != (
            key, "NYM", "FUTURE", "America/New_York", "USD"):
        raise ValueError("Mislabeled archived chart")
    ix = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    f = pd.DataFrame(raw["indicators"]["quote"][0], index=ix.tz_localize(None).normalize())
    f = e._clip(f[~f.index.duplicated(keep="last")])
    s.stamp(key, f.index)
    return e._candles(f[f.volume.gt(0) & f.close.gt(0)])


def _eia(e, s, yahoo):
    table = e._eia(s)
    for root, sheet, field in [("WTI", 1, "RCLC3"), ("NG", 2, "RNGC3"),
                               ("RB", 3, "EER_EPMRR_PE3_Y35NY_DPG"),
                               ("HO", 4, "EER_EPD2F_PE3_Y35NY_DPG")]:
        gas = root == "NG"
        now = e._eia_sheet(s, "ng3" if gas else "pet", 1 if gas else sheet, [field])[field]
        old = e._eia_sheet(s, "ng_old" if gas else "pet_old", sheet, [field])[field]
        table[root]["f3"] = e._restore(now, old.dropna())
        table[root] = e._sessions(table[root], yahoo[e.ROOTS[root]+"=F"])
        if gas:
            s.stamp("ng3", now.dropna().index)
    return table


def _us(e, s, official, cal):
    import rdata

    raw = pd.DataFrame.from_records(json.loads(s.read("us")))
    raw.index = pd.to_datetime(raw.pop("date"))
    raw = raw.sort_index()
    s.stamp("us", raw.index)
    if not raw.index.is_unique:
        raise ValueError("Repeated strip quote")
    out = {}
    for code in ("WTI", "NG", "RB", "HO"):
        root = e.ROOTS[code]
        ref = official[code]
        pieces = []
        if code == "WTI":
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message='Missing constructor for R class "Date".*')
                names = rdata.read_rda(BytesIO(s.read(root)))["futuresDF"]
            names.index = pd.to_datetime(names.pop("Date"), unit="D", origin="unix")
            s.stamp(root, names.index)
            if names.index.has_duplicates:
                raise ValueError("Invalid CL history")
            pieces.append(_calendar_grid(e, names.astype(float), root, cal[root],
                                         ref.loc[:"2006-12-31"].index))
        fields = [f"{root}{k:02d}" for k in RANKS]
        part = raw[fields].copy()
        part.columns = RANKS
        pieces.append(part)
        strip = pd.concat(pieces).rename(columns=lambda n: f"f{n}")
        strip = e._same_day_pair(strip, ref, e._eia_tolerance(code, ref))
        out[code] = strip.rename(columns=lambda v: int(v[1:]))
    return out


def _brent(e, s, bz):
    co = e._brent(s)
    for k in [3, 6, 7]:
        data = s.read(f"co{k}").decode("utf-8-sig")
        if f"CO{k} Comdty" not in data.splitlines()[0] or "Currency,USD," not in data.splitlines()[:7]:
            raise ValueError("Wrong ICE rank")
        x = pd.read_csv(BytesIO(data.encode()), skiprows=6, na_values=["#N/A N/A"])
        x.index = pd.to_datetime(x.pop("Date"), format="%m/%d/%Y")
        x = e._clip(x.rename(columns={"PX_LAST": "close", "PX_VOLUME": "volume"}))
        co[k] = x[x.volume.gt(0) & x.close.gt(0)]
        s.stamp(f"co{k}", x.index)
    x = pd.DataFrame({k: co[k].close for k in RANKS}).dropna(subset=[1])
    extra = pd.read_json(BytesIO(s.read("br_extra")), convert_dates=["Date"]).set_index("Date")
    extra = extra[[f"CO{k}" for k in RANKS[:5]]].rename(columns=lambda v: int(v[2:]))
    if extra.index.has_duplicates or not extra.index.is_monotonic_increasing:
        raise ValueError("Ambiguous CO strip dates")
    for n in extra.columns:
        _check(extra[n], x[n], .0051, 300, .95)
    s.stamp("br_extra", extra.index)
    extra = extra[extra.index > x.index.max()]
    # No late generic substitutes unless the front corroborates that day.
    extra = extra[extra[1].sub(bz.close.reindex(extra.index)).abs().lt(.0051)]
    return x, extra


def _check(a, b, tolerance, minimum, share):
    diff = a.sub(b).abs().dropna()
    if len(diff) < minimum or diff.le(tolerance).mean() < share:
        raise ValueError(f"Archive identity check failed on {len(diff)} shared prices")
    return len(diff), int(diff.le(tolerance).sum())


def _ice(s):
    f = pd.read_csv(BytesIO(s.read("tf_data")))
    if not (f.rtype.eq(35) & f.publisher_id.eq(58) & f.symbol.str.fullmatch(r"TFM\.c\.\d+")).all():
        raise ValueError("Unexpected ICE gas instrument")
    f["rank"] = f.symbol.str.split(".").str[-1].astype(int) + 1
    f["date"] = pd.to_datetime(f.ts_event, utc=True).dt.tz_localize(None)
    if f.date.dt.hour.ne(0).any() or f.duplicated(["date", "rank"]).any():
        raise ValueError("Ambiguous Dutch exchange bin")
    prices = f.pivot(index="date", columns="rank", values="close")
    ids = f.pivot(index="date", columns="rank", values="instrument_id")
    prices = prices.where(f.pivot(index="date", columns="rank", values="volume") > 0)
    prices = prices[prices.index.weekday < 5]
    s.stamp("tf_data", prices.index)
    return prices, ids.loc[prices.index]


def contracts(work, offline=True):
    e, s = store(work, offline)
    for k in ("ng_docs", "tf_docs", "br_docs"):
        s.read(k)
    cal = e._calendar(s)
    y = {k: _extra_yahoo(e, s, k) for k in s.urls if k.endswith(("=F", ".NYM"))}
    official = _eia(e, s, y)
    co, extension = _brent(e, s, y["BZ=F"])
    ric = e._ttf(s)
    strips = _us(e, s, official, cal)
    glbx = e._utc_wti(s)
    ice, ids = _ice(s)
    gas, ranked, audit = {}, {}, []
    for root in ("NG", "TTF"):
        ix = y[root+"=F"].index
        # The first TTF contract expires in December 2017.
        if root == "TTF":
            ix = ix[ix >= "2018-01-01"]
        else:
            ix = official[root].index.union(ix[ix > official[root].index.max()])
        gas[root], ranked[root] = _dated_gas(e, s, root, ix, cal[root])
        if root == "NG":
            pairs = [(1, official[root].f1, .0051, 3000), (2, official[root].f2, .0051, 3000)]
        else:
            pairs = [(1, y["TTF=F"].close, .05, 500)]
        for k, ref, tol, minimum in pairs:
            n, agree = _check(ranked[root][k], ref, tol, minimum, .80)
            audit.append(dict(market=root, rank=k, reference="EIA" if root == "NG" else "Yahoo",
                              n=n, agree=agree, tolerance=tol))
    hours = {}
    for name, root in (("WTI", "CL"), ("BRENT", "BZ"), ("NG", "NG"), ("RB", "RB"), ("HO", "HO")):
        key = root+"_1h"
        raw = json.loads(s.read(key))["chart"]["result"][0]
        meta = raw["meta"]
        if (meta["symbol"], meta["dataGranularity"], meta["exchangeName"],
                meta["exchangeTimezoneName"], meta["currency"]) != (
                root+"=F", "1h", "NYM", "America/New_York", "USD"):
            raise ValueError(key)
        dt = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        ds = pd.DataFrame(raw["indicators"]["quote"][0], index=dt.tz_localize(None))
        ds = ds.loc[(ds.index.hour == 10) & (ds.index.minute == 0) & (ds.index.weekday < 5)]
        ds.index = ds.index.normalize()
        hours[name] = e._candles(e._clip(ds[ds.volume.gt(0)]))
        s.stamp(key, hours[name].index)
    s.write()
    pd.DataFrame(audit).to_csv(s.root/"checks.csv", index=False)
    return dict(cal=cal, y=y, eia=official, co=co, extension=extension, ric=ric,
                us=strips, glbx=glbx, ice=ice, ids=ids, gas=gas, ranked=ranked, hours=hours)


def events():
    shocks = pd.read_csv(BytesIO(obj(C33, "research/c33/events.csv")))
    calendar = pd.read_csv(BytesIO(obj(C29, "research/c29/sources/commodities.csv")), low_memory=False)
    return shocks[shocks.kind.isin([1, 2])].copy(), calendar


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    positions(args.work, args.offline)
    contracts(args.work, args.offline)
    events()
