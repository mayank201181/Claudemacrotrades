"""D17 public inputs. D16/C24 source conventions, with missing sessions explicit."""
from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile
import json
import os
import re
import sys
import threading

D = Path(__file__).resolve().parents[1]
CACHE = D / ".cache" / "common"
CACHE.mkdir(exist_ok=True, parents=True)
os.environ.setdefault("MPLCONFIGDIR", str(D / ".cache" / "mpl"))
import numpy as np
import pandas as pd

END = pd.Timestamp("2026-12-30")
AUDIT = pd.date_range("2026-12-22", END)
NY = "America/New_York"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
FED = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
FIELDS = ["open", "high", "low", "close", "volume"]
READ = set()
FXREF = {
    "EURUSD": "9cf33603df4a6c66573fca4ffbeee03e5557c64c",
    "USDJPY": "4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5",
    "AUDUSD": "50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba",
}
CASH = "^GSPC ^NDX ^N225 ^KS11 ^GDAXI ^HSI ^IXIC ^DJI ^FTSE ^VIX".split()
FUTURES = "ZN=F GC=F CL=F ES=F NQ=F NKD=F 6E=F 6J=F 6A=F".split()
CORE = CASH + FUTURES + [s + "=X" for s in FXREF]


class Direct(HTTPRedirectHandler):
    """Do not follow external redirects to different sources."""
    def redirect_request(self, *args):
        return None


def fetch(name, url):
    """Download once, retain the raw digest, retrieval timestamp and exact URL."""
    path = CACHE / name
    if path.parent != CACHE or not url.startswith("https://"):
        raise ValueError("Expected a cache filename and a direct HTTPS source")
    meta = CACHE / (name + ".meta")
    if not path.exists():
        req = Request(url, headers={"User-Agent": "D17-public-research/1.0", "Accept": "*/*"})
        with build_opener(Direct).open(req, timeout=60) as response:
            data = response.read()
        receipt = dict(file=name, fetched=datetime.now(UTC).isoformat(timespec="seconds"),
                       sha256=sha256(data).hexdigest(), url=url)
        suffix = f".{os.getpid()}-{threading.get_ident()}.part"
        tmp = CACHE / (name + suffix)
        tmp.write_bytes(data)
        info = CACHE / (name + ".meta" + suffix)
        info.write_text(json.dumps(receipt))
        info.replace(meta)
        tmp.replace(path)
    doc = json.loads(meta.read_text())
    if doc["url"] != url or doc["sha256"] != sha256(path.read_bytes()).hexdigest():
        raise ValueError(f"Source mismatch for {name}")
    READ.add(name)
    return path


def fred(code):
    path = fetch(code + ".csv", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + code)
    return pd.read_csv(path, index_col=0, parse_dates=True, na_values=".")[code].loc[:END]


def yahoo(symbol, hourly=False):
    interval = "1h" if hourly else "1d"
    key = f"Y_{symbol}_{interval}.json"
    args = "interval=1h&range=729d" if hourly else "interval=1d&period1=-2208988800&period2=1798675200"
    path = fetch(key, YAHOO + quote(symbol, safe="") + "?" + args)
    doc, = json.loads(path.read_bytes())["chart"]["result"]
    meta = doc["meta"]
    if meta["symbol"] not in {symbol, symbol.removeprefix("USD")}:
        raise ValueError((symbol, meta["symbol"]))
    if meta["dataGranularity"] not in (["1h", "60m"] if hourly else ["1d"]):
        raise ValueError(meta["dataGranularity"])
    stamps = pd.to_datetime(doc["timestamp"], utc=True, unit="s")
    raw = pd.DataFrame(doc["indicators"]["quote"][0], index=stamps).reindex(columns=FIELDS)
    if hourly:
        return raw.tz_convert(NY)
    if symbol.endswith("=F"):
        # A quote timestamped after 17:00 ET belongs to the next exchange day.
        raw = raw.loc[raw.index.tz_convert(NY).tz_localize(None) <= END + pd.Timedelta(hours=17)]
    raw.index = raw.index.tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
    return raw.sort_index().loc[:END].rename_axis("date")


def fxfiles(pair):
    for year in (2000, 2010, 2020):
        base = f"OANDA_{pair}_{pair}"
        name = f"{base}_D_{year}-01-01_to_{year+9}-12-31.parquet"
        yield fetch(name, f"https://raw.githubusercontent.com/bunqii/{base}/{FXREF[pair]}/D/{name}")


# XNYS is the comparison grid for US daily futures settlements. Preserve
# extra dated trading bars. Never count a holiday null as a zero return.
VENUES = {"^N225": "XTKS", "^KS11": "XKRX", "^HSI": "XHKG", "^FTSE": "XLON",
          "^GDAXI": "XETR", "^AEX": "XAMS", "^OMX": "XSTO", "^STOXX50E": "XPAR",
          "000001.SS": "XSHG", "000300.SS": "XSHG"}
if (D / ".cache/deps").is_dir():
    sys.path.append(str(D / ".cache/deps"))


@lru_cache(None)
def calendar(venue):
    import exchange_calendars as xc
    start = {"XTKS": "1997-01-01", "XKRX": "1996-01-01", "XSHG": "1999-01-01",
             "XNYS": "1927-12-01"}.get(venue, "1970-01-01")
    return xc.get_calendar(venue, start=start, end=END).sessions


def market_grid(sym, x):
    """Include absent exchange dates, except non-trading weekends in daily files."""
    venue = VENUES.get(sym, "XNYS")
    cal = calendar(venue)
    expected = cal[(cal >= x.index.min()) & (cal.dayofweek < 5)]
    if sym == "^KS11":
        import holidays
        # XKRX lacks these two statutory closures. Only remove confirmed nonprints.
        kr = holidays.KR(years=[1998, 2026])
        for key in ["1998-06-04", "2026-07-17"]:
            assert key in kr and pd.isna(x.close.get(pd.Timestamp(key), np.nan))
            expected = expected.difference([pd.Timestamp(key)])
    if sym == "^N225":
        import holidays
        # Pre-1997 the venue library lacks XTKS. Retain unclassified blanks.
        jp = holidays.country_holidays("JP", years=range(1965, 1997))
        extra = [v for v in x.index if v < cal[0] and v not in jp
                 and v.strftime("%m-%d") not in ("01-02", "01-03", "12-31")]
        expected = expected.union(pd.DatetimeIndex(extra))
    if sym == "^VIX":
        return x.reindex(expected)
    return x.reindex(expected.union(x.index[x.close.notna()])).sort_index()


def fill_last(sym, x):
    """Use a separately stamped final hourly observation, never the live quote."""
    if END not in x.index or pd.notna(x.at[END, "close"]):
        return x
    h = yahoo(sym, True)
    if sym.endswith("=F"):
        local = h.index.tz_localize(None)
        ok = ((local >= END - pd.Timedelta(hours=6)) & (local <= END + pd.Timedelta(hours=16))
              & (local.minute == 0) & (local.second == 0))
        bars = h[ok]
        if len(bars) == 23 and bars.close.notna().all():
            x.loc[END] = [bars.open.iloc[0], bars.high.max(), bars.low.min(),
                          bars.close.iloc[-1], bars.volume.sum()]
        elif len(bars) and bars.index[-1].hour == 16:
            x.loc[END, FIELDS[:3]] = np.nan
            x.loc[END, "close"] = bars.close.iloc[-1]
    else:
        meta = json.loads((CACHE / f"Y_{sym}_1d.json").read_bytes())["chart"]["result"][0]["meta"]
        z = meta["exchangeTimezoneName"]
        time = pd.to_datetime(meta["regularMarketTime"], unit="s", utc=True).tz_convert(z)
        dated = h.tz_convert(z)
        dated = dated[dated.index.tz_localize(None).normalize() == END].close.dropna()
        if (time.date() == END.date() and len(dated)
                and np.isclose(dated.iloc[-1], meta["regularMarketPrice"], rtol=2e-6)
                and x.at[END, "low"] <= dated.iloc[-1] <= x.at[END, "high"]):
            x.at[END, "close"] = dated.iloc[-1]
    return x


def fx_bar(pair):
    """C24/D16 convention. Timestamp is the start of the OANDA NY17 session."""
    raw = pd.concat([pd.read_parquet(p) for p in fxfiles(pair)])
    t = pd.DatetimeIndex(pd.to_datetime(raw.time, unit="s", utc=True)).tz_convert(NY)
    assert ((t.hour == 17) & (t.minute == 0)).all()
    raw.index = t.tz_localize(None).normalize() + pd.Timedelta(days=1)
    ok = (raw.volume > 0) & (raw.high > raw.low) & raw.close.between(raw.low, raw.high)
    old = raw.loc[ok, FIELDS].sort_index().loc["2005":"2026-11-30"]
    h = yahoo(pair+"=X", True)
    h = h[(h.index.minute == 0) & (h.index.second == 0)]
    bars = h.groupby((h.index.tz_localize(None) + pd.Timedelta(hours=7)).normalize())
    days = bars.agg({"open": "first", "high": "max", "low": "min", "volume": "sum"})
    final = h.loc[h.index.hour == 16, "close"].copy()
    final.index = final.index.tz_localize(None).normalize()
    days["close"] = final
    days.loc[bars.close.count() < 20, ["open", "high", "low"]] = np.nan
    checks = (final / old.close - 1).abs().dropna()
    checks = checks[(checks.index.dayofweek < 5) & ~checks.index.strftime("%m-%d").isin(["01-01", "12-25"])]
    assert len(checks) > 250 and checks.quantile(.95) < .002, (pair, checks.describe())
    x = pd.concat([old, days.loc["2026-12-01":END, FIELDS]])
    grid = pd.bdate_range(x.index[0], END)
    return x.reindex(grid[~grid.strftime("%m-%d").isin(["01-01", "12-25"])])


@lru_cache(None)
def _daily(sym):
    if sym in {p+"=X" for p in FXREF}:
        x = fx_bar(sym[:-2])
    else:
        raw = yahoo(sym)
        # The final futures item can be a live quote from the next session.
        if raw.index.duplicated().any():
            assert (raw.index[raw.index.duplicated()] == END).all()
            raw = raw[~raw.index.duplicated(keep="first")]
        x = fill_last(sym, market_grid(sym, raw))
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.max() <= END
    x.index.name = "date"
    return x.astype(float)


def daily(sym):
    return _daily(sym).copy()


@lru_cache(None)
def h15(code):
    with ZipFile(fetch("H15.zip", FED)) as z:
        xml = z.read("H15_data.xml").decode()
    series = xml.split('SERIES_NAME="' + code + '"')[1].split("</kf:Series>")[0]
    values = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', series)
    return pd.Series({pd.Timestamp(d): float(v) for v, d in values}, name=code).sort_index().loc[:END]


@lru_cache(None)
def policy():
    """BIS historical US target, then the H.15 effective proxy if BIS is stale."""
    p = fetch("bis.zip", "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip")
    with ZipFile(p) as a:
        lines = a.open(a.namelist()[0])
        rows = [b.split(b",", 7)[5:7] for b in lines if b",D: Daily,US: United States," in b]
    series = pd.Series({pd.Timestamp(k.decode()): float(v) for k, v in rows if v}).sort_index().loc[:END]
    return series.rename("BIS_policy")


@lru_cache(None)
def us_states():
    v = daily("^VIX").close
    vm = v.rolling(252).median()
    vx = pd.Series(np.where(v > vm, "high", "low"), index=v.index).where(vm.notna(), "unknown")
    b = policy()
    e = h15("RIFSPFF_N.D")
    grid = pd.date_range(e.index.min(), END)
    # US close knows the prior effective rate. Compare like with like across splices.
    ref = grid - pd.Timedelta(days=1)
    before = ref - pd.DateOffset(months=3)
    use_bis = (ref <= b.index[-1]) & (before >= pd.Timestamp("1985-12-19"))
    def select(dates):
        return np.where(use_bis, b.reindex(dates).to_numpy(), e.reindex(dates).to_numpy())
    diff = select(ref) - select(before)
    ff = pd.Series(np.where(diff > 0, "raising", "other"), index=grid).where(np.isfinite(diff), "unknown")
    return vx, ff


def states(close_series, early=False):
    """Classify known information only. VIX official close comes after US equities."""
    x = close_series.astype(float)
    out = pd.DataFrame(index=x.index)
    m, n = x.rolling(50).mean(), x.rolling(200).mean()
    out["trend"] = (pd.Series(np.where(x > m, "A", "B"), index=x.index)
                    + np.where(x > n, "A", "B")).where(n.notna(), "unknown")
    for k in (5, 21):
        ok = x.rolling(k+1).count() == k+1
        out[f"w{k}"] = np.where(ok, np.where(x > x.shift(k), "up", "down"), "unknown")
    vx, ff = us_states()
    prior = x.index - pd.Timedelta(days=1)
    out["vix"] = vx.reindex(prior, method="ffill", tolerance=pd.Timedelta(days=5)).fillna("unknown").values
    out["fed"] = ff.reindex(prior if early else x.index).fillna("unknown").values
    out["era"] = np.where(x.index.year < 2010, "pre2010", "post2009")
    return out
