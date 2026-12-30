"""C25 public indices and option benchmarks. Write only dated receipts to the repo.

Reuses C13's rate-limited chart reader, C23 exchange-frame checks (b4c4555),
C15's trailing-year routine, the Analogs identity floors and the Cboe parser.
"""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import gzip
import json
from types import SimpleNamespace
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests

from config import ASOF, CACHE, CASH, NY, OUT, START
from clocks import cash_time, schedule
from research.c13 import prices
from analogs.markets import _FLOORS
from vol.cboe import parse

ROOT = CACHE / "cash"
GH = "https://raw.githubusercontent.com/"
CBOE = GH + ("rellis3/MacroFXModel/f8e52b0cdd8dbc1ed0575231540cf1a4f266f1c1/"
             "analysis/surfaces/cboe/{}.csv")
ARCHIVES = {
    "jpx": GH + "keroppa88/202608/58bdcb17b92c69227ef33a296fdf30363479ed56/data/jpx_index.csv",
    "jpx2": GH + "keroppa88/jpx_data/dbb605a351d2f0c5965d4e650b761ad4e0c00716/data/TOPIX%20%28%E6%9D%B1%E8%A8%BC%E6%A0%AA%E4%BE%A1%E6%8C%87%E6%95%B0%29.csv",
    "topix": GH + "kohta-MGU/2026_DataVisualization/7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv",
    "tpx_tail": GH + "yingjieli176-art/macro_dashboard/7326db9286f1747bc00406c7a366d1ba0d47cfd0/data_snapshots/topix_daily.json",
    "csi3": GH + "flexfengfeng/CSI300_QUANT_TEST/05e3ecf535c5ea1f17780446469dc6414ad4093e/webapp/data/daily_CN_000300.csv",
    "csi1": GH + "rliu0145-netizen/csi300-housing-data-2011-2025/ffbb3c48b6dc2da4c6e06f9b4b69d8efb190ce2d/data/raw/stock/csi300_official_daily_2011_2025.json",
    "csi4": GH + "404-Karma/csi300-pcr/c918c8e5f543a263948ed8977e88dbbf8a1ab3ec/csi300_pcr_output/csi300_pcr_index.csv",
    "rvx": GH + "ai93560137/20260918/26be8246379a1d2c7e55d49b095f52f574c6bc60/research/macro_data/fred_RVXCLS.csv",
    "NavyBlueCheese": GH + "NavyBlueCheese/eurusd-rv-bvs/7308fb8d58d29a47db618d62cd7e170169e55ce9/data/raw/EVZCLS.csv",
    "ai93560137": GH + "ai93560137/20260918/26be8246379a1d2c7e55d49b095f52f574c6bc60/research/macro_data/fred_EVZCLS.csv",
    "bis22achart": "https://www.bis.org/publications/statistics-r-qt2212a-stats_0.xlsx",
    "bis22bchart": "https://www.bis.org/publications/statistics-qt2209c-stats_1.xlsx",
}
FIELDS = ["open", "high", "low", "close"]
# Begin when the series can be used in real time. Keep historical revisions in mind.
IV_FROM = {"VIX": "2003-09-22", "EVZ": "2009-09-18", "OVX": "2009-09-18",
           "GVZ": "2009-09-18", "VXN": "2003-09-22", "RVX": "2006-05-01",
           "VIX9D": "2014-01-01", "VVIX": "2013-01-01", "VXFXI": "2013-01-01"}
CBOE_NAMES = {"RVX": "rvx2", "VXD": "vxdc", "VXSLV": "vxslv", "VXEWZ": "vxewz",
              "VIX9D": "vix9d", "VVIX": "vvix", "VXFXI": "vxfxi",
              "VIX": "vix2", "VXN": "vxnc", "OVX": "ovxc", "GVZ": "gvzc"}


class Reader:
    def __init__(self, offline=False):
        self.ctx = SimpleNamespace(cache=ROOT, as_of=ASOF, missing=set())
        self.offline = offline
        self.receipts, self.checks = [], []
        ROOT.mkdir(parents=True, exist_ok=True)

    def note(self, key, path, url, raw):
        fetched = pd.Timestamp(path.stat().st_mtime, unit="s", tz="UTC")
        self.receipts.append(dict(source=key, url=url, sha256=sha256(raw).hexdigest(),
                                  fetched_utc=fetched.isoformat()))

    def archive(self, key, url=None):
        url = url or ARCHIVES[key]
        path = ROOT / (key + (".xlsx" if key.endswith("chart") else ".raw"))
        if not path.exists() and not self.offline:
            r = requests.get(url, timeout=50, headers={"User-Agent": "Mozilla/5.0"},
                             allow_redirects=False)
            if r.status_code != 200 or r.content.lstrip().lower().startswith(b"<html"):
                raise ValueError(f"Bad archive {key}, HTTP {r.status_code}")
            path.write_bytes(r.content)
        raw = path.read_bytes()
        self.note(key, path, url, raw)
        return raw

    def yahoo(self, ticker):
        key = quote(ticker, safe="")
        path = ROOT / "yahoo" / ASOF / (key + "-1d.json.gz")
        if self.offline and not path.exists():
            raise FileNotFoundError(path)
        doc = prices._chart(self.ctx, ticker, "1d")
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{key}?interval=1d"
               f"&period1=946684800&period2={int(pd.Timestamp(ASOF, tz='UTC').timestamp())+86400}")
        self.note(ticker, path, url, gzip.decompress(path.read_bytes()))
        meta = doc["meta"]
        if (meta["symbol"] != ticker or meta["instrumentType"] != "INDEX"
                or meta["dataGranularity"] != "1d" or len(doc.get("timestamp", [])) < 200):
            raise ValueError(f"Wrong symbol, instrument, interval or snapshot: {ticker}")
        ix = pd.to_datetime(doc["timestamp"], unit="s", utc=True)
        ix = ix.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
        x = pd.DataFrame(doc["indicators"]["quote"][0], index=ix).astype(float)
        x = x.loc[~x.index.duplicated(keep="last")].sort_index().loc[START:ASOF]
        return x[x.close.gt(0) & (x.index.weekday < 5)].copy()

    def compare(self, key, a, b, minimum, tolerance, share):
        error = (a - b).abs().dropna()
        coverage = (error <= tolerance).mean()
        if len(error) < minimum or coverage < share:
            raise ValueError(f"{key} identity check failed ({len(error)}, {coverage})")
        self.checks.append(dict(check=key, first=error.index.min().date(), last=error.index.max().date(),
                                common=len(error), tolerance=tolerance, fraction_within=coverage,
                                median_abs_difference=error.median(), max_abs_difference=error.max()))

    def topix(self):
        x = pd.read_csv(BytesIO(self.archive("topix")), index_col=0, parse_dates=True)
        x.columns = x.columns.str.lower()
        recent = pd.read_csv(BytesIO(self.archive("jpx")), index_col=0, parse_dates=True)
        recent = recent[recent.name.eq("TOPIX")][FIELDS]
        alt = pd.read_csv(BytesIO(self.archive("jpx2")), index_col=0, parse_dates=True)
        alt.columns = alt.columns.str.lower()
        for field in FIELDS:
            self.compare("TOPIX archived " + field, x[field], recent[field], 5000, .011, .999)
            self.compare("TOPIX second " + field, alt[field], recent[field], 5400, .011, .999)
        tail = json.loads(self.archive("tpx_tail"))
        if tail["symbol"] != "998405.T":
            raise ValueError("Wrong TOPIX continuation")
        y = pd.DataFrame(tail["records"]).set_index("observation_date")
        y.index = pd.to_datetime(y.index)
        self.compare("TOPIX to Japanese history", x.close, y.close, 700, .011, .99)
        self.compare("TOPIX recent to Yahoo Japan", recent.close, y.close, 1200, .011, .999)
        recent["source"] = "JPX TOPIX archive"
        alt["source"], y["source"] = "JPX TOPIX second archive", "Yahoo Japan 998405.T closes"
        return recent.combine_first(alt).combine_first(y).assign(volume=np.nan)

    def csi(self):
        x = pd.read_csv(BytesIO(self.archive("csi3")), index_col=0, parse_dates=True)
        ref = pd.DataFrame(json.loads(self.archive("csi1"))["data"])
        if not ref.indexCode.eq("000300").all():
            raise ValueError("Wrong CSI symbol")
        ref.index = pd.to_datetime(ref.tradeDate, format="%Y%m%d")
        ref = ref[~ref.index.duplicated()]
        self.compare("CSI 300 to CSI archive", x.close, ref.close, 3500, .02, .98)
        tail = pd.read_csv(BytesIO(self.archive("csi4")), usecols=["date", "close"])
        tail.index = pd.to_datetime(tail.date, format="%Y%m%d")
        self.compare("CSI 300 to second history", x.close, tail.close, 440, .02, .98)
        x["source"] = "CSI 300 daily_CN_000300"
        return x

    def cash(self, key):
        if key == "TOPIX":
            x = self.topix()
        elif key == "CSI300":
            x = self.csi()
        else:
            ticker = CASH[key][0]
            x = self.yahoo(ticker)
            x["source"] = "Yahoo " + ticker
        x = x.sort_index().loc[max(START, _FLOORS.get(key, START)):ASOF].copy()
        if key == "VIX":
            x = x.loc[IV_FROM[key]:].copy()
        if x.index.has_duplicates or (x.index.weekday > 4).any():
            raise ValueError(f"Non-session in {key}")
        x = clean_cash(x, key)
        x["market"] = key
        x["close_utc"] = cash_time(key, x.index).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        x["break_before"] = x.index.to_series().diff().gt("14D").astype(int)
        if key == "TOPIX":
            x.loc[x.index == "2007-06-07", "break_before"] = 1
        x.iloc[0, x.columns.get_loc("break_before")] = 1
        return x.rename_axis("date").reset_index()[["market", "date", *FIELDS, "close_utc", "source",
                                                     "quality", "break_before"]]

    def move(self):
        """Do not trust the Yahoo shortName. Gate use on independent BIS observations."""
        x = self.yahoo("^MOVE").close
        daily = pd.read_excel(BytesIO(self.archive("bis22achart")), sheet_name="Gr2_Overview",
                              usecols="B:C", skiprows=9, header=None, index_col=0).iloc[:, 0]
        monthly = pd.read_excel(BytesIO(self.archive("bis22bchart")), sheet_name=0,
                                usecols="F:G", skiprows=9, header=None, index_col=0).iloc[:, 0]
        self.compare("MOVE vs BIS Dec 2022 Graph 2 daily", x, daily, 150, .051, .99)
        self.compare("MOVE vs BIS Sep 2022 Graph 1 monthly", x.resample("ME").mean(),
                     monthly, 220, .50, .90)
        return x

    def fred(self, key):
        x = pd.read_csv(BytesIO(self.archive(key)), na_values=".", index_col=0, parse_dates=True)
        if x.columns.to_list() != [("RVX" if key == "rvx" else "EVZ") + "CLS"]:
            raise ValueError("Wrong IV archive")
        return x.iloc[:, 0].dropna()

    def implied(self, vix):
        data = {"MOVE": self.move(), "EVZ": self.fred("NavyBlueCheese")}
        self.compare("EVZ two FRED copies", data["EVZ"], self.fred("ai93560137"), 4000, 1e-9, 1.)
        for name, key in CBOE_NAMES.items():
            raw = self.archive(key, CBOE.format(name))
            cb = pd.Series(parse(raw, name)).mul(100.)
            cb.index = pd.to_datetime(cb.index)
            if name in {"VXD", "VXEWZ", "VIX9D", "VVIX", "VXFXI"}:
                data[name] = cb
                continue
            if name == "RVX":
                y = self.fred("rvx")
            elif name == "VIX":
                y = vix
            else:
                y = self.yahoo("^" + name).close
            self.compare(f"{name} against Cboe archive", y, cb, 300 if name == "VXSLV" else 800, .051, .95)
            # The primary-source copy has priority on shared dates.
            data[name] = cb.combine_first(y)
            if name == "VIX":
                data[name] = data[name].loc[data[name].index.isin(schedule("XNYS").index)]
        out = []
        for name, values in data.items():
            d = values.sort_index().loc[IV_FROM.get(name, START):ASOF].dropna()
            if d.index.has_duplicates or (d <= 0).any():
                raise ValueError("Repeated or nonpositive IV")
            # Broad US closing clock for Cboe series. MOVE's cutoff is uncertain,
            # so withhold its daily reading from intraday state until the next day.
            stamp = cash_time("VIX", d.index)
            if name == "MOVE":
                stamp = pd.Series((d.index + pd.Timedelta(hours=23, minutes=59))
                                  .tz_localize(NY).tz_convert("UTC"), index=d.index)
            out.append(pd.DataFrame(dict(iv_index=name, date=d.index, iv=d.values,
                                         available_utc=stamp.dt.strftime("%Y-%m-%dT%H:%M:%SZ").values)))
        return pd.concat(out, ignore_index=True)


def clean_cash(x, key):
    """C23's non-trading flat and invalid-candle screens. No invented opens."""
    stale = x.high.eq(x.low) & x.close.eq(x.close.shift()) & x.volume.fillna(0).eq(0)
    x = x.loc[~stale & x.close.gt(0)].copy()
    if key in {"VIX", "SPX", "RUT", "NDX", "DJI", "SOX"}:
        x = x.loc[x.index.isin(schedule("XNYS").index)].copy()
    valid = (x.low.gt(0) & x.high.gt(x.low) & x.close.between(x.low, x.high)
             & x.open.between(x.low, x.high))
    x.loc[~valid, ["open", "high", "low"]] = np.nan
    x["quality"] = np.where(valid, "ohlc", "close")
    return x


def run(offline=False, export=False):
    reader = Reader(offline)
    frames = {k: reader.cash(k) for k in CASH}
    vol = reader.implied(frames["VIX"].set_index("date").close)
    frame = pd.concat(frames.values(), ignore_index=True)
    for name, data in [("bars", frame), ("iv", vol)]:
        data.to_csv(ROOT / (name + ".csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})
    ledgers = {"cash_sources": reader.receipts, "identity_checks": reader.checks}
    for name, data in ledgers.items():
        pd.DataFrame(data).to_csv((OUT if export else ROOT) / (name + ".csv"), index=False)
    print(frame.groupby("market").agg(first=("date", "min"), last=("date", "max"),
                                      n=("close", "size"), candles=("open", "count")))
    print(vol.groupby("iv_index").date.agg(["min", "max", "size"]))


if __name__ == "__main__":
    ap = ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--export", action="store_true")
    run(**vars(ap.parse_args()))
