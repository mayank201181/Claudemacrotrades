"""C32 public FX inputs and date-label falsification.

Run as `python -m research.c32.fx --work EXTERNAL_DIRECTORY` from repository
root for download only. Actual session builds and diagnostics are separate.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import subprocess
from time import sleep
from urllib.parse import quote, urlencode, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[2]
C18 = "5ebdd803ee0c5f39d6aea6764f5180e471320acc"
NY = "America/New_York"
START = pd.Timestamp("2000-01-01")
END = pd.Timestamp("2026-12-24")
CUT = pd.Timestamp("2026-12-24 17:00", tz=NY)
COLUMNS = ["open", "high", "low", "close"]
G10 = "EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK".split()
PAIRS = G10 + "USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR".split()
EXT = {"USDMXN": "bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c",
       "USDZAR": "03b2ab93582b9fd395e7335fe1068962b21bf928"}
BROKERS = G10 + ["USDCNH", "USDTHB", "USDSGD", *EXT]
MT5 = ["EURUSD", "USDJPY"]
MT4 = [p for p in G10 if p not in MT5]
YH = "https://query1.finance.yahoo.com/v8/finance/chart/"
FED = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip"
ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+PHP.EUR.SP00.A?"
       "startPeriod=2000-01-01&endPeriod=2026-12-24&format=csvdata")


def _root(work: Path):
    root = (Path(work) / 'fx').resolve()
    if root == REPO or REPO in root.parents:
        raise ValueError("Store FX data outside git")
    return root


@lru_cache
def _source_pins():
    """Use the C18 public input catalogue, never its derived histories."""
    raw = subprocess.check_output(["git", "show", C18 + ":research/c18/tables/sources.csv"], cwd=REPO)
    if sha256(raw).hexdigest() != "1a2947726174c77d746374dd06c07d97be6d72c8933a75ace547a131e8f5cd65":
        raise ValueError("C18 manifest changed")
    out = {}
    for r in pd.read_csv(BytesIO(raw)).itertuples():
        name = r.file
        if (name.startswith("OANDA_")
                or (name.startswith("qhs_") and name[4:10] in MT4)
                or name == "qhs_xquotes_dictionary_candles.hpp"
                or ("_PS_M1_" in name and name[:6] in MT5 and name[13:17] >= "2000")):
            if urlsplit(r.url).hostname != "raw.githubusercontent.com" or Path(name).name != name:
                raise ValueError(name)
            out[name] = r.url, r.sha256
    for p, revision in EXT.items():
        for year in [2000, 2010, 2020]:
            name = f"OANDA_{p}_{p}_D_{year}-01-01_to_{year+9}-12-31.parquet"
            url = f"https://raw.githubusercontent.com/bunqii/OANDA_{p}_{p}/{revision}/D/{name}"
            out[name] = url, ""
    return out


def _symbol(p):
    return (p[3:] if p.startswith("USD") else p) + "=X"


def _vendor_file(p, freq):
    tag = "_730d" if freq == "1h" and p not in BROKERS else ""
    return f"{p}{tag}_{freq}.json"


def _joblist():
    yield from ((f, u, h) for f, (u, h) in _source_pins().items())
    yield "h10.zip", FED, ""
    yield "ecb.csv", ECB, ""
    for p in PAIRS:
        url = YH + quote(_symbol(p), safe="") + "?"
        for freq in ["1h", "1d"]:
            start = "2024-12-29" if freq == "1h" else "2000-01-01"
            query = urlencode(dict(period1=int(pd.Timestamp(start, tz="UTC").timestamp()),
                                   period2=int(CUT.timestamp()), interval=freq))
            if freq == "1h" and p not in BROKERS:
                # The 730-day chart counts trading dates. It covers a longer
                # interval than the same number of calendar days.
                query = "interval=1h&range=730d"
            yield _vendor_file(p, freq), url + query, ""


def _get(root, name, url, expected=""):
    target = root / name
    receipt = root / (name + ".meta")
    if receipt.exists() and target.exists():
        row = json.loads(receipt.read_text())
        if (row["url"] != url or row["sha256"] != sha256(target.read_bytes()).hexdigest()
                or (expected and expected != row["sha256"])):
            raise ValueError("Cache mismatch on " + name)
        return row
    for delay in (0, 4, 12):
        sleep(delay)
        try:
            response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"},
                                    timeout=120, allow_redirects=False)
            if response.status_code < 500:
                break
        except requests.RequestException:
            if delay == 12:
                raise
    raw = response.content
    digest = sha256(raw).hexdigest()
    row = dict(file=name, url=url, fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               bytes=len(raw), status=response.status_code, sha256=digest)
    if response.status_code == 200:
        if expected and digest != expected:
            raise ValueError("Input pin failed on " + name)
        target.write_bytes(raw)
    receipt.write_text(json.dumps(row))
    print(name, row["status"], len(raw), flush=True)
    sleep(3 if url.startswith(YH) else .85)
    return row


def fetch(work):
    """Cache only public responses and receipts, without running the analysis."""
    root = _root(work)
    root.mkdir(parents=True, exist_ok=True)
    jobs = {}
    for name, url, expected in _joblist():
        jobs.setdefault(urlsplit(url).hostname, []).append((name, url, expected))

    def batch(group):
        rows = []
        for job in group:
            row = _get(root, *job)
            rows.append(row)
            if row["status"] in (401, 403, 429, 451):
                break
        return rows

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = [row for group in pool.map(batch, jobs.values()) for row in group]
    receipts = pd.DataFrame(rows).sort_values("file")
    receipts.to_csv(root / "receipts.csv", index=False)
    if len(receipts) != sum(map(len, jobs.values())) or not receipts.status.eq(200).all():
        raise OSError("Incomplete FX acquisition. Inspect fx/receipts.csv")
    return receipts


def receipts(work):
    """Verify every archived body against its download receipt before use."""
    root = _root(work)
    rows = []
    for file, url, expected in _joblist():
        row = json.loads((root / (file + ".meta")).read_bytes())
        raw = (root / file).read_bytes()
        if (row["status"] != 200 or row["file"] != file or row["url"] != url
                or len(raw) != row["bytes"] or row["sha256"] != sha256(raw).hexdigest()
                or (expected and expected != row["sha256"])):
            raise ValueError("Receipt mismatch on " + file)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("file").reset_index(drop=True)


def _calendar(index):
    from technicals.feeds import fx_closed
    # C18 broker-wide observed closures in addition to Christmas and New Year.
    extra = pd.to_datetime(["2016-12-26", "2017-01-02", "2022-12-26"])
    return ((index >= START) & (index <= END) & (index.weekday < 5)
            & ~fx_closed(index) & ~index.isin(extra))


def _valid(a):
    x = a[COLUMNS]
    return (np.isfinite(x).all(axis=1) & x.low.gt(0) &
            x.low.le(x[["open", "close"]].min(axis=1)) &
            x.high.ge(x[["open", "close"]].max(axis=1)))


def _empty():
    return pd.DataFrame(index=pd.DatetimeIndex([], name="date"), columns=COLUMNS, dtype=float)


def _broker_days(a):
    """C18 broker() with the source open retained. Epoch is candle START."""
    ts = pd.to_datetime(a.time, unit="s", utc=True).dt.tz_convert(NY)
    if not ((ts.dt.hour == 17) & (ts.dt.minute == 0) & (ts.dt.second == 0)).all():
        raise ValueError("Broker stamp is not the New York roll")
    a = a.copy()
    a.index = pd.DatetimeIndex(ts.dt.tz_localize(None).dt.normalize()) + pd.Timedelta(days=1)
    if not a.index.is_unique:
        raise ValueError("Duplicate broker sessions")
    eligible = _calendar(a.index) & (a.index < "2026-12-01")
    accepted = eligible & _valid(a) & a.volume.gt(0) & a.high.gt(a.low)
    return a.loc[accepted, COLUMNS].sort_index().rename_axis("date")


def _broker(root, p):
    names = sorted(name for name in _source_pins() if name.startswith(f"OANDA_{p}_"))
    if len(names) != (2 if p == "USDCNH" else 3):
        raise ValueError("Missing broker segment " + p)
    chunks = [pd.read_parquet(root / name, columns=["time", *COLUMNS, "volume"]) for name in names]
    return _broker_days(pd.concat(chunks, ignore_index=True))


def _minute_days(t, values):
    """C18 minute_sessions() with the source open and a complete-hours check."""
    if t.tz is not None or not t.is_monotonic_increasing or not t.is_unique:
        raise ValueError("Expected ordered New York minute labels")
    frame = pd.DataFrame(values, index=t, columns=COLUMNS)
    frame = frame.loc[_valid(frame)].copy()
    if frame.empty:
        return _empty()
    x = frame.index
    frame["hour"] = x.hour
    g = frame.groupby((x + pd.Timedelta(hours=7)).normalize())
    day = g.agg(dict(open="first", high="max", low="min", close="last"))
    day.loc[g.hour.nunique() < 24, ["open", "high", "low"]] = np.nan
    return day.loc[_calendar(day.index) & g.hour.last().eq(16), COLUMNS].rename_axis("date")


def _mt5(root, p, before):
    """The C12/C18 MT5 wall clock is seven hours ahead of New York."""
    chunks = []
    for year in range(2000, before.year + 1):
        source = root / f"{p}_PS_M1_{year}.csv.gz"
        a = pd.read_csv(source, usecols=["ts", *COLUMNS, "tick_volume"])
        a = a[a.tick_volume > 0]
        wall = pd.DatetimeIndex(pd.to_datetime(a.ts, unit="s")) - pd.Timedelta(hours=7)
        chunks.append(_minute_days(wall, a[COLUMNS].to_numpy(dtype=float)))
    return pd.concat(chunks).sort_index()


def _mt4(root, p, before):
    """C18 qhs(). Read fixed-width numeric candles, never execute remote code."""
    import zstandard as zstd
    data = (root / f"qhs_{p}.qhs4").read_bytes()
    header = (root / "qhs_xquotes_dictionary_candles.hpp").read_text()
    dictionary = bytes(int(c, 16) for c in re.findall(r"0x([0-9A-Fa-f]{2})", header))
    if len(dictionary) != 102400:
        raise ValueError("Unexpected QHS dictionary")
    reader = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    offset, = struct.unpack_from("<I", data)
    n, = struct.unpack_from("<I", data, offset)
    if offset + 8 + n * 10 != len(data):
        raise ValueError("Unexpected QHS directory")
    times, bars = [], []
    lo = START.value // pd.Timedelta(days=1).value
    hi = before.value // pd.Timedelta(days=1).value
    for day, size, start in struct.iter_unpack("<HII", data[offset + 4:-4]):
        if not lo <= day <= hi:
            continue
        if start < 4 or start + size > offset:
            raise ValueError("QHS record outside data section")
        buf = reader.decompress(data[start:start + size], max_output_size=1440 * 16)
        raw = np.frombuffer(buf, dtype="<u4").reshape(1440, 4)
        slots = np.flatnonzero(raw[:, 3] > 0)
        if len(slots) > 1:  # Isolated daily observations do not verify a New York cut.
            times.append(day * 1440 + slots)
            bars.append(raw[slots])
    if not bars:
        return _empty()
    t = pd.to_datetime(np.concatenate(times), unit="m", utc=True).tz_convert(NY).tz_localize(None)
    return _minute_days(t, np.concatenate(bars) / 100000.)


def _yahoo(root, p, freq):
    """C18/C23 local symbol and timestamp checks. Drop any appended quote."""
    d, = json.loads((root / _vendor_file(p, freq)).read_bytes())["chart"]["result"]
    m = d["meta"]
    if (m.get("instrumentType") != "CURRENCY" or m["symbol"] not in (_symbol(p), p + "=X")
            or m.get("shortName", "").replace("/", "") != p
            or m["dataGranularity"] not in ({"1h", "60m"} if freq == "1h" else {"1d"})):
        raise ValueError("Wrong FX response " + p)
    t = pd.to_datetime(d.get("timestamp", []), unit="s", utc=True)
    if not len(t):
        return _empty()
    x = pd.DataFrame(d["indicators"]["quote"][0], index=t).reindex(columns=COLUMNS).astype(float)
    if freq == "1h":
        x = x[(t == t.floor("h")) & (t + pd.Timedelta(hours=1) <= CUT)]
    else:
        x.index = t.tz_convert(m["exchangeTimezoneName"]).tz_localize(None).normalize()
        x = x[_calendar(x.index)]
    return x[~x.index.duplicated(keep="first")].sort_index()


def _hour_days(hours):
    """C13 last-hour rule and C23 no-imputation rule on 17:00 New York bars."""
    from research.c13.technical_prices import _ny_closes
    if hours.empty:
        return _empty()
    t = hours.index
    if t.tz is None or not t.is_unique or not t.is_monotonic_increasing:
        raise ValueError("Expected ordered and zoned hourly starts")
    x = hours.loc[(t == t.floor("h")) & (t + pd.Timedelta(hours=1) <= CUT) & _valid(hours)].copy()
    if x.empty:
        return _empty()
    # An unchanged single quote may be a carry after a local market shut.
    # Keep an active hour, or a new print versus the preceding observed hour.
    adjacent = x.index.to_series().diff().eq(pd.Timedelta(hours=1))
    fresh = x.high.gt(x.low) | (adjacent & x.close.ne(x.close.shift()))
    last = _ny_closes(x.loc[fresh])
    wall = x.index.tz_convert(NY).tz_localize(None)
    x["day"] = (wall + pd.Timedelta(hours=7)).normalize()
    g = x.groupby("day")
    day = g.agg(dict(open="first", high="max", low="min", close="last"))
    # C23 isolated wick screen. Only the supplied OHLC bounds are suppressed.
    upper = (x.high > 1.02 * x[["open", "close"]].max(axis=1)) & (x.high > 1.0025 * x.high.shift())
    lower = (x.low < .98 * x[["open", "close"]].min(axis=1)) & (x.low < .9975 * x.low.shift())
    bad = x.loc[upper | lower, "day"].unique()
    complete = g.size().eq(24) & day.high.gt(day.low) & ~day.index.isin(bad)
    day.loc[~complete, ["open", "high", "low"]] = np.nan
    day["close"] = last
    return day.loc[_calendar(day.index) & day.close.notna(), COLUMNS].rename_axis("date")


def _parts(root, p):
    if p in BROKERS:
        broker = _broker(root, p)
        if broker.empty:
            raise ValueError("Broker data unavailable for " + p)
        if p in G10:
            first = broker.index[0]
            source, decode = ("MT5", _mt5) if p in MT5 else ("MT4", _mt4)
            early = decode(root, p, first)
            yield source + " minutes", early.loc[early.index < first]
        yield "OANDA", broker
    hours = _hour_days(_yahoo(root, p, "1h"))
    yield "Yahoo hourly", (hours.loc["2026-12-01":] if p in BROKERS else hours)


def load(work: Path):
    """Return NY 17:00 frames. Only diagnostics access Yahoo daily and official fixes."""
    root = _root(work)
    receipts(work)
    result, coverage = {}, []
    for p in PAIRS:
        parts = []
        for source, a in _parts(root, p):
            if a.empty:
                continue
            coverage.append(dict(symbol=p, source=source, first=str(a.index[0].date()),
                                 last=str(a.index[-1].date()), closes=len(a), ohlc=len(a.dropna())))
            parts.append(a)
        frame = pd.concat(parts) if parts else _empty()
        if (not frame.index.is_unique or not frame.index.is_monotonic_increasing
                or frame.close.isna().any() or not _calendar(frame.index).all()):
            raise ValueError("Non-session or duplicate FX rows on " + p)
        result[p] = frame
    pd.DataFrame(coverage).to_csv(root / "coverage.csv", index=False)
    return result


def _reference(root):
    """C23 h10() and ECB simultaneous EUR crosses for the date test only."""
    out = {}
    unbanked = set(PAIRS) - set(BROKERS)
    with ZipFile(root / "h10.zip") as archive, archive.open("H10_data.xml") as body:
        for _, node in ElementTree.iterparse(body):
            if not node.tag.endswith("}Series"):
                continue
            name = node.get("SERIES_NAME", "")
            p = "USD" + node.get("CURRENCY", "")
            if name.startswith("RXI_N.B.") and p in unbanked:
                cells = {o.get("TIME_PERIOD"): float(o.get("OBS_VALUE")) for o in node
                         if o.tag.endswith("}Obs") and o.get("OBS_STATUS") == "A"}
                s = pd.Series(cells, dtype=float).rename(index=pd.Timestamp).sort_index()
                out[p] = ("Fed H.10 noon NY", s.loc[START:END])
            node.clear()
    ecb = pd.read_csv(root / "ecb.csv", usecols=["KEY", "CURRENCY", "TIME_PERIOD", "OBS_VALUE",
                                               "OBS_STATUS", "UNIT_MULT"], parse_dates=["TIME_PERIOD"])
    if (not ecb.UNIT_MULT.eq(0).all() or set(ecb.CURRENCY) != {"USD", "IDR", "PHP"}
            or not (ecb.KEY == "EXR.D." + ecb.CURRENCY + ".EUR.SP00.A").all()):
        raise ValueError("Unexpected ECB units or identities")
    x = ecb[ecb.OBS_STATUS == "A"].pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    for c in ["IDR", "PHP"]:
        out["USD" + c] = ("ECB EUR cross", (x[c] / x.USD).dropna())
    if set(out) != unbanked:
        raise ValueError("Official references incomplete")
    return out


def _alignment(yahoo, other, start, end):
    """k = −1 means relabel a Yahoo date to the PREVIOUS weekday.

    Difference before aligning and require common dates for all three
    offsets. No filling missing returns, crossing periods or changing inputs.
    """
    index = pd.bdate_range(start, end)

    def moves(s):
        return np.log(s.where(s > 0).reindex(index)).diff()

    target = moves(other)
    change = moves(yahoo)
    variants = {"minus1": change.shift(-1), "same": change, "plus1": change.shift(1)}
    pair = pd.DataFrame(dict(ref=target, **variants)).dropna()
    out = {"n": len(pair), "first": "", "last": "", "best_relabel": ""}
    if len(pair):
        out.update(first=pair.index[0].date().isoformat(), last=pair.index[-1].date().isoformat())
    for k in variants:
        comparable = len(pair) >= 30 and pair.ref.nunique() > 1 and pair[k].nunique() > 1
        out["corr_" + k] = pair.ref.corr(pair[k]) if comparable else np.nan
        out["med_abs_gap_bp_" + k] = (pair.ref - pair[k]).abs().median() * 10000 if comparable else np.nan
    if all(np.isfinite(out["corr_" + k]) for k in variants):
        best = max(out["corr_" + k] for k in variants)
        tied = [k for k in variants if abs(out["corr_" + k] - best) < 1.e-12]
        out["best_relabel"] = tied[0] if len(tied) == 1 else "tie"
    return out


def diagnostic(work: Path):
    """The date comparison never changes a study input or selects a time series."""
    root = _root(work)
    receipts(work)
    references = _reference(root)
    rows = []
    for p in PAIRS:
        ref, other = (("OANDA NY 17", _broker(root, p).close) if p in BROKERS else references[p])
        daily = _yahoo(root, p, "1d").close
        checks = [("daily", daily)]
        if p == "USDCNH":
            # A provider metadata-only response cannot establish a daily date.
            # Keep the missing daily row and separately verify the hourly roll.
            checks.append(("hourly NY 17", _hour_days(_yahoo(root, p, "1h")).close))
        for source, y in checks:
            for period, start, end in [("through 2018", START, "2018-12-31"),
                                       ("2019-2026", "2019-01-01", END)]:
                rows.append(dict(symbol=p, yahoo=source, period=period, reference=ref,
                                 **_alignment(y, other, start, end)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    fetch(parser.parse_args().work)
