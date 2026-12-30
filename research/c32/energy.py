"""Dated energy inputs only. No signals, inference or charting.

Run python -m research.c32.energy --work /path/outside/repo to acquire raw
files. Import load(work) for the market frames. See energy_sources.md for
the clock, contract and source boundaries.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
import re
from time import sleep
from urllib.parse import quote
import warnings
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from analogs import markets

REPO = Path(__file__).resolve().parents[2]
START, END = "2000-01-01", "2026-12-24"
MON = "FGHJKMNQUVXZ"
ROOTS = dict(WTI="CL", NG="NG", BRN="BZ", TTF="TTF", RB="RB", HO="HO")
OHLC = ["open", "high", "low", "close"]
EIA = "https://www.eia.gov/dnav/"
YH = "https://query1.finance.yahoo.com/v8/finance/chart/"
GH = "https://raw.githubusercontent.com/"
CAL = "tradingview-dev/idc-expchains/54cf73ce1e92fe1041d556ab96db3d8c36f2a4ce/expchains/"
MAZ = "MazamaScience/marketFutures/3ef09b170f3b615c1664350881ec7892626dad1a/Databrowser/data_local/"
US = ("bbcho/risktools-dev/1d11115807c79f7393c47fac4ce66f2dca2c6491/"
      "src/risktools/data/dfwide.json")
DBN = "gwino/futures-project-group3/332f0fe4f9efe3c07d0e8d1a0757b0f1efcfc91d/data/"
ICE = ("ashish1610dhiman/statistical_factors_brent/"
       "dbc6103978166944ef5bd4fffd7d7692087d28be/data/Crude%20oil/")
RIC = "ckoopmann/GasPricePrediction/6c20695897ecd6a178e253e2585809af46a87284/Data/"
CLJAN = ("Data4ThePeople/spr-exchange/f46fa7d299c9ec0074b43a9c851eaa23b70e227e/"
         "data/raw/futures/CLF27.NYM.json")
EEX = ("https://codeload.github.com/vsevolodnedora/eex_collector/zip/"
       "acfbc667c36156dab3dd49297d023cb77fd00ed0")
APRIL = "https://www.eia.gov/petroleum/weekly/archive/2020/200422/includes/analysis_print.php"
OIL = "datasets/oil-prices/d7aac2c394dd8bcb6569c15ac337c6592d0212d6/data/"
GAS = "datasets/natural-gas/ca0c898154463f1d688bd7d85b6ce02ce0bbe8e8/data/"
VINTAGE = ("SSEconomics/eia-daily-oil-spot-audit/"
           "ec35e3af35254d9ebbaf9868c79f130a477a3e1a/FuturesData/")
EXPIRES = ("nymex_2_a", "nymex_2_b", "iceeur_commodity")
EIA_UNIT = dict(WTI=.01, NG=.001, RB=.001, HO=.001)


def _instruments():
    yield from (r + "=F" for r in ROOTS.values())
    # At this cut, the generic January CL contract has already expired.
    # The original response below was archived before delisting.
    for root, codes in [("CL", MON[1:]), ("NG", MON), ("BZ", MON[1:])]:
        for m in codes:
            yield f"{root}{m}27.NYM"
        if root in {"CL", "BZ"}:
            yield f"{root}F28.NYM"
    for m in "FGHK":
        yield f"TTF{m}27.NYM"
    yield "HOF27.NYM"
    yield "RBF27.NYM"


def _urls():
    out = {
        "pet": EIA + "pet/xls/PET_PRI_FUT_S1_D.xls",
        "pet_old": GH + VINTAGE + "PET_PRI_FUT_S1_D_2026_05.xls",
        "ng_old": GH + VINTAGE + "NG_PRI_FUT_S1_D_2026_07.xls",
        "spot": EIA + "pet/xls/PET_PRI_SPT_S1_D.xls",
        "henry": EIA + "ng/hist_xls/RNGWHHDd.xls",
        "us": GH + US, "dbn": GH + DBN + "raw/crude_oil_all_daily.dbn",
        "ids": GH + DBN + "processed/cl_daily_contract_quality.csv",
        "ric": GH + RIC + "Input/InputData.csv",
        "ric_labels": GH + RIC + "DataLists/DataListTTF.csv",
        "CLF27.NYM": GH + CLJAN, "eex": EEX, "apr20": APRIL,
        "BRNspot": GH + OIL + "brent-daily.csv",
        "WTIspot": GH + OIL + "wti-daily.csv",
        "NGspot": GH + GAS + "daily.csv",
    }
    for key in EXPIRES:
        out[key] = GH + CAL + key + "_futures.csv"
    for n in (1, 2, 4):
        out[f"ng{n}"] = EIA + f"ng/hist_xls/RNGC{n}d.xls"
    for n in (1, 2, 12, 13):
        out[f"co{n}"] = GH + ICE + ("Jun23.csv" if n == 1 else f"CO{n}.csv")
    for root in ("CL", "NG"):
        out[root] = GH + MAZ + root + "_Settle.RData"
    for ticker in _instruments():
        out[ticker] = (YH + quote(ticker, safe="") +
                       "?interval=1d&period1=946684800&period2=1798156800")
    return out


class Store:
    """C23 source_fetch.get cache pattern with explicit per-symbol receipts."""

    def __init__(self, work, offline=False):
        self.offline = offline
        self.root = (Path(work) / "energy").resolve()
        if self.root == REPO or REPO in self.root.parents:
            raise ValueError("Use a work directory outside the repository")
        self.raw = self.root / "raw"
        self.raw.mkdir(exist_ok=True, parents=True)
        self.urls = _urls()
        self.records = {}
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Mozilla/5.0"})

    def read(self, key):
        url = self.urls[key]
        path = self.raw / key
        sidecar = self.raw / (key + ".meta.json")
        if not path.is_file():
            if self.offline:
                raise FileNotFoundError(path)
            for attempt in range(3):
                if url.startswith(YH):
                    sleep(.65)
                try:
                    r = self.session.get(url, timeout=75, allow_redirects=False)
                    if r.status_code < 500:
                        break
                except (requests.Timeout, requests.ConnectionError):
                    if attempt == 2:
                        raise
                if attempt < 2:
                    sleep(2**attempt)
            if r.status_code != 200:
                raise ValueError(f"{key} HTTP {r.status_code}")
            metadata = dict(url=url, utc=datetime.now(timezone.utc).isoformat(),
                            sha256=sha256(r.content).hexdigest())
            sidecar.write_text(json.dumps(metadata))
            tmp = self.raw / (key + ".partial")
            tmp.write_bytes(r.content)
            tmp.replace(path)
        payload = path.read_bytes()
        metadata = json.loads(sidecar.read_bytes())
        if url != metadata["url"] or sha256(payload).hexdigest() != metadata["sha256"]:
            raise ValueError(f"Mixed energy cache for {key}")
        self.records.setdefault(key, dict(file=key, **metadata, size=len(payload)))
        return payload

    def get(self, key, url):
        """Adapter for the shared, keyless analogs.markets._curve reader."""
        code = {"eia_cl": "pet", "gasf": "ng1", "eia_gas2": "ng2"}[key]
        if self.urls[code] != url:
            raise ValueError("Unexpected EIA reader URL")
        return self.read(code), url

    def stamp(self, key, dates):
        ix = pd.DatetimeIndex(dates).dropna()
        if len(ix):
            self.records[key].update(first=str(ix.min().date()), last=str(ix.max().date()), n=len(ix))

    def write(self):
        dest = self.root / "receipts.csv"
        rows = pd.DataFrame(self.records.values()).sort_values("file")
        if "n" in rows:
            rows["n"] = rows["n"].astype("Int64")
        rows.to_csv(dest, index=False)


def acquire(work):
    store = Store(work)
    for key in store.urls:
        store.read(key)
    store.write()


def _calendar(store):
    tables = []
    for key in EXPIRES:
        t = pd.read_csv(BytesIO(store.read(key)), header=None, dtype=str, usecols=[0, 3, 4])
        t = t[t[3].isin(["CL", "NG", "RB", "HO", "TTF", "BRN"])].copy()
        t[4] = pd.to_datetime(t[4], format="%Y%m%d")
        store.stamp(key, t[4])
        tables.append(t)
    dates = {}
    for root, g in pd.concat(tables).groupby(3):
        codes = g[0].str.extract(r"^" + root + r"([FGHJKMNQUVXZ])(\d{4})$")
        months = pd.PeriodIndex([f"{year}-{MON.index(let)+1:02d}" for let, year in codes.values],
                                freq="M")
        calendar = pd.Series(g[4].values, index=months).sort_index()
        if not (calendar.index.is_unique and calendar.is_unique and calendar.is_monotonic_increasing):
            raise ValueError(f"Disordered {root} expiry master")
        dates[root] = calendar
    # The exchange master states 23 April for CLK20. EIA names 21 April
    # explicitly and the usual US rule gives the same date.
    if b"set to expire on April 21, 2020" not in store.read("apr20"):
        raise ValueError("Check May 2020 WTI expiry source")
    store.stamp("apr20", ["2020-04-22"])
    dates["CL"].loc[pd.Period("2020-05", "M")] = pd.Timestamp("2020-04-21")
    return dates


def _delivery(calendar, dates, rank=1):
    """The contract expiring today is still the nearby. No open-interest look-ahead."""
    if len(dates) == 0:
        return pd.PeriodIndex([], freq="M")
    pos = pd.DatetimeIndex(calendar.values).searchsorted(dates, side="left")
    if pos.max() >= len(calendar):
        raise ValueError("Contract expiry master ends too early")
    return calendar.index[pos] + (rank - 1)


def _names(root, months):
    return np.array([f"{root}{MON[p.month-1]}{p.year}" for p in months])


def _clip(frame):
    x = frame.sort_index().loc[START:END].copy()
    x = x.loc[(x.index.dayofweek < 5) & np.isfinite(x.close)]
    if x.index.has_duplicates or (x.index != x.index.normalize()).any():
        raise ValueError("Duplicate or intraday close labels")
    return x


def _candles(x):
    """Keep settlements outside ranges as close-only, never invent OHL."""
    x = x.copy()
    for f in ("open", "high", "low", "volume"):
        if f not in x:
            x[f] = np.nan
    valid = (x.high.gt(x.low) & x.open.between(x.low, x.high) &
             x.close.between(x.low, x.high) & np.isfinite(x[OHLC]).all(axis=1))
    x.loc[~valid, ["open", "high", "low"]] = np.nan
    return x


def _yahoo(store, ticker):
    # Public C23 Yahoo raw-front convention, including the New York date label.
    doc = json.loads(store.read(ticker))
    raw = doc if ticker == "CLF27.NYM" else doc["chart"]["result"][0]
    meta = raw["meta"]
    if (meta["symbol"] != ticker or meta["instrumentType"] != "FUTURE"
            or meta["exchangeName"] != "NYM" or meta["exchangeTimezoneName"] != "America/New_York"
            or meta["currency"] != ("EUR" if ticker.startswith("TTF") else "USD")):
        raise ValueError("Unverified futures identity " + ticker)
    dates = pd.to_datetime(raw["timestamp"], unit="s", utc=True)
    dates = dates.tz_convert("America/New_York").tz_localize(None).normalize()
    x = pd.DataFrame(raw["indicators"]["quote"][0], index=dates, dtype=float)
    x = _clip(x[~x.index.duplicated(keep="last")])
    store.stamp(ticker, x.index)
    # Volume must back every active Yahoo input. The historical settlement
    # archives below do not always publish exchange volume.
    x = x.loc[x.volume.gt(0)]
    x = x[x.close.ne(0) if ticker.startswith("CL") else x.close.gt(0)]
    return _candles(x)


def _eia_sheet(store, key, sheet, codes):
    data = pd.read_excel(BytesIO(store.read(key)), sheet_name=f"Data {sheet}",
                         header=1, index_col=0, engine="xlrd")
    if not set(codes) <= set(data):
        raise ValueError(f"Unexpected series on {key}/{sheet}")
    data = data.loc[data.index != "Date", list(codes)].copy()
    data.index = pd.to_datetime(data.index)
    if not data.index.is_unique:
        raise ValueError("Repeated EIA observation date")
    return data.apply(pd.to_numeric, errors="raise").sort_index().loc[START:END]


def _eia(store):
    tape = {}
    for market, alias in [("WTI", "WTI"), ("NG", "NATGAS")]:
        f = markets._curve(store, alias).loc[START:END].copy()
        extra = (("pet", 1, ["RCLC4"]) if market == "WTI" else ("ng4", 1, ["RNGC4"]))
        f["f4"] = _eia_sheet(store, *extra).iloc[:, 0]
        tape[market] = f
    for key, n in [("ng1", 1), ("ng2", 2), ("ng4", 4)]:
        store.stamp(key, tape["NG"][f"f{n}"].dropna().index)
    for symbol, sheet, root in [("RB", 3, "EER_EPMRR_PE"), ("HO", 4, "EER_EPD2F_PE")]:
        prices = _eia_sheet(store, "pet", sheet, [root + f"{i}_Y35NY_DPG" for i in (1, 2)])
        prices.columns = ["f1", "f2"]
        tape[symbol] = prices
    store.stamp("pet", tape["WTI"].f1.dropna().index)
    for symbol, key, sheet, fmt in [
        ("WTI", "pet_old", 1, "RCLC{}"),
        ("NG", "ng_old", 2, "RNGC{}"),
        ("RB", "pet_old", 3, "EER_EPMRR_PE{}_Y35NY_DPG"),
        ("HO", "pet_old", 4, "EER_EPD2F_PE{}_Y35NY_DPG"),
    ]:
        current = tape[symbol]
        old = _eia_sheet(store, key, sheet, [fmt.format(c[1:]) for c in current])
        old.columns = current.columns
        if symbol in ("WTI", "NG"):
            store.stamp(key, old.f1.dropna().index)
        tape[symbol] = pd.DataFrame({
            c: _restore(current[c], old[c].dropna()) for c in current
        }).sort_index()
    return tape


def _spot(store):
    oil = _eia_sheet(store, "spot", 1, ["RWTC", "RBRTE"])
    ng = _eia_sheet(store, "henry", 1, ["RNGWHHD"])
    store.stamp("spot", oil.index)
    store.stamp("henry", ng.index)
    restored = {}
    for key, official in (("BRNspot", oil.RBRTE), ("WTIspot", oil.RWTC), ("NGspot", ng.RNGWHHD)):
        archive = pd.read_csv(BytesIO(store.read(key)), index_col="Date", parse_dates=["Date"])
        prices = archive.Price.sort_index().loc[START:END].dropna()
        store.stamp(key, prices.index)
        restored[key] = _restore(official, prices)
    return restored


def _restore(official, older):
    """EIA removed historical records in September 2026. Only restore
    identical definitions after testing all overlapping archived observations.
    """
    now = official.dropna()
    common = now.index.intersection(older.index)
    if (not now.index.is_unique or not older.index.is_unique or len(common) < 1000
            or not np.allclose(now.loc[common], older.loc[common], rtol=0, atol=1e-8)):
        raise ValueError("EIA archive and contemporary observations disagree")
    return now.combine_first(older).sort_index()


def _brent(store):
    out = {}
    for n in (1, 2, 12, 13):
        content = store.read(f"co{n}").decode("utf-8-sig")
        header = content.splitlines()[:7]
        if (header[0].split(",")[1].strip() != f"CO{n} Comdty" or header[3] != "Period,D,"
                or header[4] != "Currency,USD," or header[6] != "Date,PX_LAST,PX_VOLUME"):
            raise ValueError("Unexpected Brent instrument")
        f = pd.read_csv(BytesIO(content.encode()), skiprows=6, na_values=["#N/A N/A"])
        f.index = pd.to_datetime(f.pop("Date"), format="%m/%d/%Y")
        f = _clip(f.rename(columns={"PX_LAST": "close", "PX_VOLUME": "volume"}))
        store.stamp(f"co{n}", f.index)
        out[n] = f[f.close.gt(0) & f.volume.gt(0)]
    return out


def _ttf(store):
    content = pd.read_csv(BytesIO(store.read("ric")), low_memory=False)
    labels = pd.read_csv(BytesIO(store.read("ric_labels")), sep=";").set_index("Name").Id
    store.records["ric_labels"]["n"] = len(labels)
    if labels.at["TTFFM"] != "TRNLTTFMc1" or labels.at["TTFDA"] != "TRNLTTFD1":
        raise ValueError("TTF RIC mapping changed")
    content = content[content.name.str.startswith("TTF", na=False)].copy()
    content.index = pd.to_datetime(content.pop("Date"), format="%Y-%m-%d")
    store.stamp("ric", content.index)
    frames = {}
    for code, group in content.groupby("name"):
        if not re.fullmatch(r"TTF(?:FM|DA|\d{4})", code):
            continue
        frame = group.rename(columns=str.lower)
        x = _clip(frame[OHLC].apply(pd.to_numeric))
        x = _candles(x[x.close.gt(0)])
        holiday = x.index.strftime("%m-%d").isin(["01-01", "12-25", "12-26"])
        stale = x.open.isna() & x.close.eq(x.close.shift())
        frames[code] = x[~holiday & ~stale]
    return frames


def _eex_day_ahead(store):
    """Extract one day-ahead mark per delivered gas day, never hourly returns.

    The collector's README documents its old reversed headers and factor.
    Discard conflicts, zeroes and possible carries, including genuine ties.
    """
    by_day = defaultdict(set)
    with ZipFile(BytesIO(store.read("eex"))) as archive:
        for name in sorted(archive.namelist()):
            if "/data/ttf_" not in name or not name.endswith(".csv"):
                continue
            with archive.open(name) as source:
                rows = csv.reader(TextIOWrapper(source, encoding="utf-8"))
                header = next(rows)
                if header == ["date", "EOD"]:
                    continue  # ambiguous old one-column exports
                if header not in (["date", "EOD", "EGSI"], ["date", "EGSI", "EOD"]):
                    raise ValueError("Unrecognised TTF archive variant")
                for stamp, _, value in rows:
                    # 12 UTC falls inside the same 06:00 Berlin gas day
                    # irrespective of daylight saving.
                    if stamp.endswith(" 12:00:00") and value and float(value) > 0:
                        by_day[pd.Timestamp(stamp[:10])].add(round(float(value) / 9.7694, 6))
    s = pd.Series({d: next(iter(v)) if len(v) == 1 else np.nan for d, v in by_day.items()})
    s = s.sort_index().asfreq("D")
    store.stamp("eex", s.dropna().index)
    confirmed = s.notna() & s.shift().notna() & s.ne(s.shift())
    return _clip(s[confirmed].to_frame("close"))


def _eia_tolerance(symbol, official):
    """Half the published increment plus float32 quote slack."""
    unit = pd.Series(EIA_UNIT[symbol], index=official.index)
    if symbol == "NG":
        # The archived EIA strip prints to cents on these days, apart from
        # 27 Feb 2009. Require cent precision on all three legs to allow it.
        rounded = official.round(2).eq(official).all(axis=1)
        span = (official.index >= "2008-07-22") & (official.index <= "2010-11-12")
        unit.loc[rounded & span] = .01
    return unit / 2 + .00001


def _sessions(x, chart):
    """Reject apparent holiday padding in EIA, including 2018–19."""
    front = x[["f1", "f2"]]
    copied = front.eq(front.shift()).all(axis=1)
    return x[~(copied & ~x.index.isin(chart.index))]


def _same_day_pair(x, official, tol):
    """Require simultaneous front and second-month agreement with EIA.

    Mazama's data array has calendar-day slots including carry dates. Limit
    admissible rows to EIA trading sessions and test both near maturities.
    Missing rows do not cause a contract on either side to move up a rank.
    """
    ref = official.reindex(x.index)
    if isinstance(tol, pd.Series):
        tol = tol.reindex(x.index)
    valid = (x.f1.sub(ref.f1).abs().le(tol) & x.f2.sub(ref.f2).abs().le(tol))
    return x[valid]


def _select(matrix, names):
    """Column-by-name lookup. Missing delivery means missing, never next available."""
    positions = matrix.columns.get_indexer(names)
    if len(names) != len(matrix) or not matrix.columns.is_unique:
        raise ValueError("Non-unique contract or mismatched dates")
    out = np.full(len(matrix), np.nan)
    valid = positions >= 0
    out[valid] = matrix.to_numpy(dtype=float, na_value=np.nan)[np.where(valid)[0], positions[valid]]
    return pd.Series(out, index=matrix.index)


def _mazama(store, root, ref, calendar):
    """Read inert dated numeric arrays only. No R code is run."""
    import rdata

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message='Missing constructor for R class "Date".*')
        data = rdata.read_rda(BytesIO(store.read(root)))["futuresDF"]
    data.index = pd.to_datetime(data.pop("Date"), unit="D", origin="unix")
    if not data.index.is_unique or not all(re.fullmatch(root + r"[FGHJKMNQUVXZ]\d{4}", c)
                                            for c in data.columns):
        raise ValueError("Unexpected marketFutures contract panel")
    store.stamp(root, data.index)
    ix = data.index.intersection(ref.index)
    data = data.loc[ix[ix < "2015-01-01"]].astype(float)
    delivery = _delivery(calendar, data.index)
    x = pd.DataFrame({f"f{n}": _select(data, _names(root, delivery + n - 1))
                      for n in (1, 2, 4, 5, 12, 13)})
    x = x[x.f12.gt(0)]
    return _same_day_pair(x, ref, _eia_tolerance("WTI" if root == "CL" else "NG", ref))


def _us_strip(store, root, ref):
    raw = pd.DataFrame.from_records(json.loads(store.read("us")))
    raw.index = pd.to_datetime(raw.pop("date"), format="%Y-%m-%d")
    raw = raw.sort_index()
    store.stamp("us", raw.index)
    if not raw.index.is_unique:
        raise ValueError("Duplicated US strip")
    # The earlier dated archive ends in early 2015. Transfer WTI to
    # GLBX at the start of the final partial quarter here.
    stop = "2023-10-19" if root == "NG" else "2023-09-30"
    fields = [1, 2, 4, 5, 12, 13]
    x = raw.loc["2015-01-01":stop, [f"{root}{n:02}" for n in fields]].copy()
    x.columns = [f"f{n}" for n in fields]
    tol = _eia_tolerance("WTI" if root == "CL" else "NG", ref)
    return _same_day_pair(x[x.f12.gt(0)], ref, tol)


def _utc_wti(store):
    """CME Globex OHLCV, UTC midnight bins. Keep each UTC date unchanged.

    The public archive also has spreads, packs and butterflies. Read only the
    named outright instruments in the ID map. Verify against the raw file's
    date-bounded symbol mappings. No model, signals or return files enter.
    """
    import databento_dbn as dbn
    import zstandard as zstd

    ids = pd.read_csv(BytesIO(store.read("ids")), usecols=["contract_id", "instrument_id"])
    store.records["ids"]["n"] = len(ids)
    ids = ids[ids.contract_id.str.fullmatch(r"CL[FGHJKMNQUVXZ]202[34567]")]
    names = ids.set_index("instrument_id", verify_integrity=True).contract_id.to_dict()
    decoder = dbn.DBNDecoder()
    allowed = {}
    rows = []
    lo, hi = (pd.Timestamp(d).value for d in ("2023-01-01", "2026-01-01"))
    with zstd.ZstdDecompressor().stream_reader(BytesIO(store.read("dbn"))) as stream:
        while chunk := stream.read(1 << 22):
            decoder.write(chunk)
            for row in decoder.decode():
                if isinstance(row, dbn.Metadata):
                    if (row.dataset != "GLBX.MDP3" or str(row.schema) != "ohlcv-1d"
                            or row.symbols != ["CL.FUT"] or str(row.stype_out) != "instrument_id"):
                        raise ValueError("Unexpected WTI bin or instrument")
                    for symbol, periods in row.mappings.items():
                        if not re.fullmatch(r"CL[FGHJKMNQUVXZ]\d{1,2}", symbol):
                            continue
                        for period in periods:
                            ident = int(period["symbol"])
                            contract = names.get(ident, "")
                            if contract and symbol[2] == contract[2] and contract.endswith(symbol[3:]):
                                allowed.setdefault(ident, []).append(
                                    (pd.Timestamp(period["start_date"]).value,
                                     pd.Timestamp(period["end_date"]).value))
                    continue
                t, ident = row.ts_event, row.instrument_id
                if not lo <= t < hi or ident not in names or not row.volume:
                    continue
                if not any(start <= t < end for start, end in allowed.get(ident, [])):
                    raise ValueError("WTI delivery ID did not match raw symbology")
                rows.append((t, names[ident], row.open, row.high, row.low, row.close, row.volume))
    x = pd.DataFrame(rows, columns=["date", "code", *OHLC, "volume"])
    x["date"] = pd.to_datetime(x.date, unit="ns")
    if (x.empty or not x.date.eq(x.date.dt.normalize()).all()
            or x.duplicated(["date", "code"]).any()):
        raise ValueError("Bad UTC contract dates")
    x = x[x.date.dt.weekday < 5].copy()
    x[OHLC] = x[OHLC].astype(float) / dbn.FIXED_PRICE_SCALE
    if (x.close <= 0).any() or not x.close.between(x.low, x.high).all():
        raise ValueError("Bad UTC crude bar")
    store.stamp("dbn", x.date)
    return {code: group.set_index("date").drop(columns="code") for code, group in x.groupby("code")}


def _link(x, root, months, segment, next_close=None, sessions=None, incoming=None):
    """Additive close changes on the *same* contract, never raw roll returns."""
    x = _candles(x)[OHLC + ["volume"]].copy()
    if len(months) != len(x) or not x.index.is_unique or not x.index.is_monotonic_increasing:
        raise ValueError("Wrong contract assignment")
    gaps = x.index.to_series().diff().dt.days.gt(7).cumsum()
    x["segment"] = gaps.map(lambda i: f"{segment} / {i+1}" if i else segment)
    x["contract"] = _names(root, months) if root else ""
    previous = x.close.shift()
    change = x.contract.ne(x.contract.shift())
    change.iloc[0:1] = False
    x["roll"] = change
    # A prior second-contract mark can bridge a one-month switch, and only
    # if it was quoted on the exact preceding observation date.
    if next_close is not None:
        consecutive = pd.Series(months.asi8, index=x.index).diff().eq(1)
        alt = next_close.reindex(x.index).shift().where(consecutive)
        if incoming is not None:
            # A generic Yahoo print must match the traded named month today.
            alt = alt.where(incoming.reindex(x.index).sub(x.close).abs().le(1e-5))
        previous = previous.mask(change, alt)
    else:
        previous = previous.mask(change)
    valid = x.index.to_series().diff().dt.days.le(7)
    if sessions is not None:
        ix = sessions.get_indexer(x.index)
        if (ix < 0).any():
            raise ValueError("Missing front session")
        valid &= pd.Series(ix, index=x.index).diff().eq(1)
    x["delta"] = (x.close - previous).where(valid)
    x["roll_method"] = np.select(
        [change & x.delta.notna(), change],
        ["incoming close on both dates", "omitted"], default="")
    x["roll_rule"] = (x.segment + " / " + x.roll_method).where(change)
    x.index.name = "date"
    return x


def _combine(parts):
    pieces = [part for part in parts if len(part)]
    table = pd.concat(pieces)
    if table.empty or not table.index.is_unique or not table.index.is_monotonic_increasing:
        raise ValueError("Duplicated, empty or out-of-order energy segments")
    if (table.index.min() < pd.Timestamp(START) or table.index.max() > pd.Timestamp(END)
            or not np.isfinite(table.close).all() or (table.index.weekday >= 5).any()):
        raise ValueError("Invalid or out-of-range energy date")
    return table


def _anchored(front, chart, tolerance):
    """Attach OHL only on sessions with matching unadjusted closes."""
    y = chart.reindex(front.index).copy()
    matching = (front - y.close).abs().le(tolerance)
    y.loc[~matching, :] = np.nan
    y["close"] = front
    return y


def _front(symbol, curve, inputs, calendar):
    root = ROOTS[symbol]
    chart = inputs[root + "=F"]
    front = curve.f1.dropna()
    y = _anchored(front, chart, _eia_tolerance(symbol, curve).reindex(front.index))
    a = _link(y, root, _delivery(calendar, y.index), "EIA", curve.f2)
    z = chart.loc[chart.index > front.index.max()]
    b = _yahoo_front(z, root, inputs, calendar)
    return _combine([a, b])


def _brent_front(co, inputs, calendar):
    # BZ is a NYMEX financial contract. Use the ICE price as the historical
    # close authority and allow a NYMEX range proxy only on exact-close days.
    bz = inputs["BZ=F"]
    early = _anchored(co[1].close, bz, 1e-5)
    early["volume"] = co[1].volume
    late = bz.loc[bz.index > early.index.max()]
    return _combine([
        _link(early, "BRN", _delivery(calendar, early.index), "ICE archive", co[2].close),
        _yahoo_front(late, "BZ", inputs, calendar),
    ])


def _strip_pair(root, calendar, panel, segment, sessions):
    """Co-observed futures on a rank-labelled historical strip."""
    x = panel.dropna(subset=["f1", "f12"]).copy()
    months = _delivery(calendar, x.index)
    pair = []
    for rank in (1, 12):
        quote = pd.DataFrame({"close": x[f"f{rank}"]})
        if f"v{rank}" in x:
            quote["volume"] = x[f"v{rank}"]
        pair.append(_link(quote, root, months + rank - 1, segment, x.get(f"f{rank+1}"), sessions))
    return tuple(pair)


def _dated(bars, root, months, index):
    """Gather the specified deliveries without shifting ranks around missing legs."""
    parts = []
    for p in months.unique():
        code = _names(root, [p])[0]
        if code in bars:
            parts.append(bars[code].reindex(index[months == p]))
    if not parts:
        return pd.DataFrame(index=index, columns=OHLC + ["volume"], dtype=float)
    return pd.concat(parts).reindex(index)


def _traded(bars, root, months, dates):
    x = _dated(bars, root, months, dates)
    return x.close.where(x.volume.gt(0))


def _yahoo_bars(root, inputs):
    return {f"{root}{code[-7]}20{code[-6:-4]}": val for code, val in inputs.items()
            if code.startswith(root) and code.endswith(".NYM")}


def _yahoo_front(x, root, inputs, calendar):
    months = _delivery(calendar, x.index)
    bars = _yahoo_bars(root, inputs)
    incoming = _traded(bars, root, months, x.index)
    second = _traded(bars, root, months + 1, x.index)
    return _link(x, root, months, "Yahoo", second, incoming=incoming)


def _named_pair(bars, root, calendar, sessions, segment, nearby=None):
    """Direct named curves, or a dated deferred against the traded Yahoo nearby."""
    months = _delivery(calendar, sessions)
    listed = _dated(bars, root, months, sessions)
    a = listed if nearby is None else nearby.reindex(sessions)
    incoming = listed.close.where(listed.volume.gt(0)) if nearby is not None else None
    a2 = _traded(bars, root, months + 1, sessions)
    b = _dated(bars, root, months + 11, sessions)
    b2 = _traded(bars, root, months + 12, sessions)
    ok = a.close.notna() & b.close.notna() & a.volume.gt(0) & b.volume.gt(0)
    return (_link(a.loc[ok], root, months[ok], segment, a2, sessions, incoming),
            _link(b.loc[ok], root, months[ok] + 11, segment, b2, sessions))


def _yahoo_pair(symbol, inputs, calendar):
    root = ROOTS[symbol]
    bars = _yahoo_bars(root, inputs)
    near = inputs[root + "=F"].loc["2026-01-01":]
    return _named_pair(bars, root, calendar, near.index, "Yahoo dated", near)


def _fourth(symbol, official, early, later, calendar):
    x = official[["f4"]].rename(columns={"f4": "close"}).dropna()
    panel = pd.concat([early, later]).reindex(x.index)
    tol = _eia_tolerance(symbol, official).reindex(x.index)
    exact = panel.f4.sub(x.close).abs().le(tol)
    fifth = panel.f5.where(exact & panel.f5.gt(0))
    return _link(x, ROOTS[symbol], _delivery(calendar, x.index, 4), "EIA", fifth, official.index)


def _eikon(raw, rank):
    # The thesis uses the next calendar month as the front throughout.
    # Check all overlaps with the explicit month codes before linking.
    x = raw["TTFFM"].loc["2010-01-04":]
    months = x.index.to_period("M") + rank
    dated = {k: v for k, v in raw.items() if k not in {"TTFFM", "TTFDA"}}

    def lookup(leg, field):
        panel = pd.concat({k: v[field] for k, v in dated.items()}, axis=1).reindex(x.index)
        return _select(panel, leg.strftime("TTF%m%y"))

    same = lookup(months, "close")
    link = lookup(months + 1, "close")
    if rank == 1:
        if same.dropna().empty or same.sub(x.close).dropna().abs().gt(1e-8).any():
            raise ValueError("TTF dated month disagrees with the front")
        return _link(x, "TTF", months, "Eikon front", link)
    bars = pd.DataFrame({field: lookup(months, field) for field in OHLC})
    ok = same.notna()
    return _link(bars.loc[ok], "TTF", months[ok], "Eikon dated", link, x.index)


def load(work: Path, offline=False):
    """Return a dict of clean daily tapes. Keys ending in 1 pair with 12."""
    store = Store(work, offline=offline)
    cals = _calendar(store)
    eia = _eia(store)
    yahoo = {k: _yahoo(store, k) for k in [*_instruments(), "CLF27.NYM"]}
    frames = {}
    for symbol, curve in eia.items():
        root = ROOTS[symbol]
        curve = eia[symbol] = _sessions(curve, yahoo[root + "=F"])
        frames[symbol] = _front(symbol, curve, yahoo, cals[root])

    co = _brent(store)
    frames["BRN"] = _brent_front(co, yahoo, cals["BRN"])
    ttf = _ttf(store)
    tf = yahoo["TTF=F"]
    frames["TTF4"] = _eikon(ttf, 4)
    frames["TTF"] = _combine([_eikon(ttf, 1),
                              _yahoo_front(tf, "TTF", yahoo, cals["TTF"])])

    for code, values in _spot(store).items():
        x = _clip(values.to_frame("close"))
        frames[code] = _link(x, None, x.index.to_period("M"), "EIA spot")
    day = ttf["TTFDA"]
    eex = _eex_day_ahead(store)
    frames["TTFspot"] = _combine([
        _link(day, None, day.index.to_period("M"), "Eikon day ahead"),
        _link(eex, None, eex.index.to_period("M"), "EEX delivery"),
    ])

    for symbol in ("WTI", "NG", "BRN", "TTF"):
        root = ROOTS[symbol]
        calendar = cals["BRN" if symbol == "BRN" else root]
        parts = []
        if symbol in ("WTI", "NG"):
            official = eia[symbol]
            sessions = official.f1.dropna().index
            early = _mazama(store, root, official, calendar)
            later = _us_strip(store, root, official)
            frames[symbol + "4"] = _fourth(symbol, official, early, later, calendar)
            parts += [_strip_pair(root, calendar, early, "Mazama", sessions),
                      _strip_pair(root, calendar, later, "US archive", sessions)]
            if symbol == "WTI":
                ix = frames["WTI"].loc["2023-10":"2025"].index
                parts.append(_named_pair(_utc_wti(store), root, calendar, ix, "GLBX UTC"))
        elif symbol == "BRN":
            panel = pd.DataFrame({f"f{i}": co[i].close for i in co})
            for i in (1, 12):
                panel[f"v{i}"] = co[i].volume
            parts.append(_strip_pair("BRN", calendar, panel, "ICE archive", co[1].index))
        parts.append(_yahoo_pair(symbol, yahoo, calendar))
        frames[symbol + "1"] = _combine([p[0] for p in parts])
        frames[symbol + "12"] = _combine([p[1] for p in parts])
    store.write()
    return frames


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    acquire(parser.parse_args().work)
