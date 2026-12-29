"""Public marks and C12 pre-event functions for the 29 Dec scan.

Run from this checkout. Cached raw data stay in ignored .cache. C12 = PR 676.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

D = Path(__file__).resolve().parents[1]
CACHE = D / ".cache/common"
CACHE.mkdir(exist_ok=True, parents=True)
END = pd.Timestamp("2026-12-28")
C12 = "ba4d863e9534369c48c5da76053eee7df9c95d18"
C24 = "9565b1ed99593c02856414964d0bfcf63778697b"
INPUTS = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
NY = "America/New_York"
AUDIT = pd.date_range("2026-12-22", END)
FIELDS = ["w5", "w21", "ma50", "ma200", "rv", "y5", "y21", "pos", "pctile"]


def blob(rev, path):
    return subprocess.check_output(["git", "show", f"{rev}:{path}"], cwd=D)


def fetch(name, url):
    dest = CACHE / name
    meta = CACHE / (name + ".meta")
    if not dest.exists():
        r = requests.get(url, headers={"User-Agent": "D15-public-research/1.0", "Accept": "*/*"},
                         timeout=65, allow_redirects=False)
        if r.status_code != 200:
            raise ValueError(f"{name}: HTTP {r.status_code} {url}")
        now = datetime.now(UTC).isoformat(timespec="seconds")
        digest = sha256(r.content).hexdigest()
        doc = dict(file=name, fetched=now, sha256=digest, url=url)
        temp = dest.with_name(name + f".{os.getpid()}.part")
        temp.write_bytes(r.content)
        meta.write_text(json.dumps(doc))
        temp.replace(dest)
    receipt = json.loads(meta.read_text())
    assert receipt["url"] == url and receipt["sha256"] == sha256(dest.read_bytes()).hexdigest()
    return dest


def sources():
    root = "https://www.cftc.gov/"
    yield "back.zip", root + "files/dea/history/fin_fut_txt_2006_2016.zip"
    for year in range(2010, 2027):
        yield f"tff{year}.zip", f"{root}files/dea/history/fut_fin_txt_{year}.zip"
    yield "dec16.html", root + "sites/default/files/files/dea/cotarchives/2026/futures/financial_lf121626.htm"
    yield "dec21.html", root + "sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm"
    yield "fed.csv", ("https://www.federalreserve.gov/datadownload/Output.aspx?filetype=csv&label=include"
                      "&lastObs=&layout=seriescolumn&rel=H15&series=bf17364827e38702b42a58cf8eaa3f78&type=package")
    daily = pd.read_csv(BytesIO(blob(C24, "research/c24/market_receipts.csv")))
    for url in daily.url:
        if "par-yield-curve-rates-" in url or "OANDA_USDJPY_USDJPY/" in url and "/D/" in url:
            yield url.split("/")[-1], url
    yield "JPYH1.json", ("https://query1.finance.yahoo.com/v8/finance/chart/USDJPY%3DX"
                         "?interval=1h&range=729d")


def download():
    def one(pair):
        try:
            path = fetch(*pair)
            print(path.name, path.stat().st_size, flush=True)
        except (requests.RequestException, ValueError) as e:
            print(e, flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, reversed(list(sources()))))


@lru_cache(None)
def treasury():
    """H.15 before 1990, daily Treasury par thereafter, checked against H.15."""
    fed = pd.read_csv(CACHE / "fed.csv", skiprows=5, index_col=0, parse_dates=True,
                      na_values="ND")[["RIFLGFCY02_N.B", "RIFLGFCY10_N.B"]]
    fed.columns = ["2 yr", "10 yr"]
    frames = []
    for file in sorted(CACHE.glob("par-yield-curve-rates-*.csv")):
        d = pd.read_csv(file, index_col=0)
        d.index = pd.to_datetime(d.index, format="%m/%d/%Y")
        d.columns = d.columns.str.lower()
        frames.append(d[["2 yr", "10 yr"]].astype(float))
    daily = pd.concat(frames).sort_index().loc[:END]
    assert daily.index.is_unique
    match = (fed - daily).abs().dropna()
    assert len(match) > 8000 and (match < .011).all(axis=1).mean() > .997
    # Both tenors ND on Columbus Day. It is a bond closure, not a missing session.
    if pd.Timestamp("2010-10-11") in daily.index:
        assert daily.loc["2010-10-11"].isna().all()
        daily = daily.drop(pd.Timestamp("2010-10-11"))
    return daily.combine_first(fed.dropna(how="all")).sort_index().loc[:END]


def y2():
    return treasury()["2 yr"].loc["1976-06-01":].copy()


def y10():
    return treasury()["10 yr"].copy()


@lru_cache(None)
def usdjpy():
    """C33 pricing clock. Exclude synthetic Christmas/New Year prints."""
    d = pd.concat([pd.read_parquet(p) for p in sorted(CACHE.glob("OANDA_*parquet"))])
    d = d.loc[d.volume.gt(0) & d.high.gt(d.low) & d.close.between(d.low, d.high)]
    stamp = pd.to_datetime(d.time, unit="s", utc=True).dt.tz_convert(NY)
    dates = stamp.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    valid = (stamp.dt.hour == 17) & (stamp.dt.minute == 0)
    close = pd.Series(d.close.values[valid], index=dates[valid]).sort_index().loc["2005":]
    q, = json.loads((CACHE / "JPYH1.json").read_text())["chart"]["result"]
    assert q["meta"]["symbol"] in ("USDJPY=X", "JPY=X")
    t = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert(NY)
    h = pd.Series(q["indicators"]["quote"][0]["close"], index=t)
    h = h[(t.hour == 16) & (t.minute == 0) & (t.second == 0)]
    h.index = h.index.tz_localize(None).normalize()
    check = (h / close - 1).dropna().abs()
    assert len(check) > 250 and check.quantile(.95) < .002
    x = pd.concat([close.loc[:"2026-09-30"], h.loc["2026-10-01":END]])
    x = x[(x.index.weekday < 5) & ~x.index.strftime("%m-%d").isin(["01-01", "12-25"])]
    assert x.index.is_unique and x.index.is_monotonic_increasing
    # Make any blank on the international FX grid explicit, including observed holiday gaps.
    expected = pd.bdate_range(x.index[0], END)
    expected = expected[~expected.strftime("%m-%d").isin(["01-01", "12-25"])]
    return x.reindex(x.index.union(expected)).rename("USDJPY")


@lru_cache(None)
def early_usdjpy():
    """Pepperstone MT5 minute opens in naive UTC. C12 early_fx.py clock test."""
    inputs = pd.read_csv(BytesIO(blob(C12, "research/c12/code/early_sources.csv")))
    src = inputs[inputs.input.str.fullmatch(r"USDJPY_PS_M1_(?:1999|200[0-4])\.csv\.gz")]
    assert len(src) == 6
    frames = []
    for r in src.itertuples():
        path = fetch(r.input, r.url)
        assert sha256(path.read_bytes()).hexdigest() == r.sha256
        frames.append(pd.read_csv(path, usecols=["ts", "open", "high", "low", "close", "tick_volume"]))
    m = pd.concat(frames, ignore_index=True)
    clock = pd.DatetimeIndex(pd.to_datetime(m.pop("ts"), unit="s")) - pd.Timedelta(hours=7)
    m.index = clock
    assert m.pop("tick_volume").gt(0).all() and m.close.between(m.low, m.high).all()
    assert m.open.between(m.low, m.high).all() and m.low.gt(0).all()
    assert clock.is_unique and clock.is_monotonic_increasing and (clock.second == 0).all()
    path = fetch("h10.zip", inputs.loc[inputs.input == "h10.zip", "url"].item())
    with ZipFile(path) as archive:
        xml = archive.read("H10_data.xml").decode()
    body = xml.split('SERIES_NAME="RXI_N.B.JA"')[1].split("SERIES_NAME=")[0]
    obs = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', body)
    h10 = pd.Series({pd.Timestamp(d): float(v) for v, d in obs if "1999" <= d[:4] <= "2004"})
    # Check dated noon H.10 against ending minutes at 11, 12 and 13 NY.
    errors = pd.DataFrame(index=h10.index)
    for hour in [11, 12, 13]:
        target = h10.index + pd.Timedelta(hours=hour)
        j = clock.searchsorted(target) - 1
        valid = (j >= 0) & (target - clock[j] <= pd.Timedelta(minutes=45))
        errors[hour] = (1e4 * (m.close.values[j] / h10 - 1)).abs().where(valid)
    errors = errors.dropna()
    seasons = [bool(t.dst()) for t in errors.index.tz_localize(NY)]
    checks = errors.groupby([errors.index.year, seasons])
    assert len(checks) == 12 and checks.size().min() >= 40 and checks.median().idxmin(axis=1).eq(12).all()
    m.index = clock.tz_localize(NY).tz_convert("UTC").tz_localize(None)
    return m


def long_usdjpy():
    """Extend NY17 with the last positive print in the closing hour, 1999–2004."""
    m = early_usdjpy().close.copy()
    m.index = m.index.tz_localize("UTC").tz_convert(NY).tz_localize(None)
    m = m[(m.index.hour == 16) & (m.index.weekday < 5)]
    p = m.groupby(m.index.normalize()).last()
    full = pd.bdate_range("1999-01-04", "2004-12-31")
    p = p.reindex(full[~full.strftime("%m-%d").isin(["01-01", "12-25"])])
    return pd.concat([p, usdjpy()]).rename("USDJPY")


@lru_cache(None)
def tff_raw():
    cols = ["As_of_Date_In_Form_YYMMDD", "CFTC_Contract_Market_Code",
            "Lev_Money_Positions_Long_All", "Lev_Money_Positions_Short_All",
            "FutOnly_or_Combined"]
    def parse(p):
        f = pd.read_csv(p, usecols=cols, dtype=str, encoding="latin-1")
        assert f[cols[4]].str.strip().eq("FutOnly").all()
        return pd.DataFrame({"obs": pd.to_datetime(f[cols[0]].str.strip(), format="%y%m%d"),
                             "code": f[cols[1]].str.strip(),
                             "pos": f[cols[2]].astype(float) - f[cols[3]].astype(float)})
    raw = pd.concat([parse(p) for p in sorted(CACHE.glob("tff*.zip"))])
    old = parse(CACHE / "back.zip")
    raw = pd.concat([old[old.obs < "2010-07-20"], raw[raw.obs >= "2010-07-20"]])
    raw = raw[raw.obs <= "2026-12-21"].sort_values("obs")
    assert not raw.duplicated(["code", "obs"]).any()
    cal = pd.read_csv(BytesIO(blob(C12, "research/c12/code/tff_calendar.csv")),
                      parse_dates=["position_date", "usable_ny", "usable_dxy_ny"])
    cal = cal.set_index("position_date")
    second = (CACHE / "dec16.html").read_text(encoding="latin-1")
    assert "Updated December 18, 2026" in second and "as of December 16, 2026" in second
    cal.loc[pd.Timestamp("2026-12-16"), ["usable_ny", "usable_dxy_ny"]] = pd.Timestamp("2026-12-18")
    added = (CACHE / "dec21.html").read_text(encoding="latin-1")
    assert "Updated December 23, 2026" in added and "as of December 21, 2026" in added
    cal.loc[pd.Timestamp("2026-12-21"), ["usable_ny", "usable_dxy_ny"]] = pd.Timestamp("2026-12-23")
    raw["release"] = raw.obs.map(cal.usable_ny)
    usd = raw.code == "098662"
    raw.loc[usd, "release"] = raw.loc[usd, "obs"].map(cal.usable_dxy_ny)
    raw.loc[raw.obs < "2010-07-20", "release"] = pd.Timestamp("2010-12-03")
    assert raw.release.notna().all(), raw.loc[raw.release.isna(), ["obs","code"]].head(20)
    return raw


@lru_cache(None)
def tff(code):
    """C12 tff.py, with the 21 Dec report added. Net in native contract units."""
    frame = tff_raw()
    f = frame.loc[frame.code == code].copy()
    if not len(f):
        raise KeyError(f"Unknown TFF code {code}")
    date, val, gate = f.obs.values, f.pos.values, f.release.values
    start = np.searchsorted(date, (f.obs - pd.DateOffset(years=3)).values, side="right")
    rows = []
    for i in np.flatnonzero(date >= np.datetime64("2010-07-20")):
        # Some CFTC annual history predates publication of the backfill.
        prior = slice(start[i], i + 1)
        x = val[prior][gate[prior] <= gate[i]]
        p = (100 * ((x < val[i]).sum() + .5 * (x == val[i]).sum()) / len(x)
             if len(x) >= 52 else np.nan)
        rows.append((gate[i], date[i], val[i], p))
    out = pd.DataFrame(rows, columns=["release", "obs", "pos", "pctile"])
    out = out.sort_values(["release", "obs"]).drop_duplicates("release", keep="last")
    return out.loc[out.obs == out.obs.cummax()].set_index("release")


def state(x, code=None, *, rates=None, early=False, yield_asset=False):
    """C12 fx.state + tff.state. All observations through the index date.

    Supply a session grid with explicit NaNs for missing closes. For markets
    that close before New York, early=True lags US marks by a calendar day.
    For a yield use bp differences, including bp changes for the RV ratio.
    """
    x = x.astype(float)
    assert x.index.is_unique and x.index.is_monotonic_increasing
    s = pd.DataFrame(index=x.index)
    def change(a, b):
        return 100 * (a - b if yield_asset else a / b - 1)
    for n in (5, 21):
        s[f"w{n}"] = change(x, x.shift(n)).where(x.rolling(n + 1).count() == n + 1)
    for n in (50, 200):
        s[f"ma{n}"] = change(x, x.rolling(n).mean())
    r = x.diff() * 100 if yield_asset else np.log(x.where(x > 0)).diff()
    vol = r.rolling(20).std() * np.sqrt(252)
    s["rv"] = vol / vol.shift().rolling(252).median().replace(0, np.nan)
    asof = x.index - pd.Timedelta(days=int(early))
    y = y2() if rates is None else rates
    for n, days in [(5, 12), (21, 40)]:
        span = y.index.to_series().diff(n).dt.days
        dy = y.diff(n).mul(100).where((span <= days) & (y.rolling(n+1).count() == n+1))
        s[f"y{n}"] = dy.reindex(asof, method="ffill", tolerance=pd.Timedelta(days=5)).values
    s[["pos", "pctile"]] = np.nan
    if code:
        weekly = tff(code)
        s[["pos", "pctile"]] = weekly[["pos", "pctile"]].reindex(asof, method="ffill").values
    return s


def nearest(historical_df, target_row):
    """Adapted from C12 neighbours.ranked. No outcomes in the distance."""
    h = historical_df.copy()
    groups = [("w5", "w21"), ("ma50", "ma200"), ("y5", "y21"), ("pos", "pctile"), ("rv",)]
    loss = {}
    overlap = pd.Series(0, index=h.index, dtype=int)
    for block in groups:
        parts = {}
        for name in block:
            if name not in h or not np.isfinite(target_row.get(name, np.nan)):
                continue
            sd = h[name].astype(float).std()
            if np.isfinite(sd) and sd > 1e-10:
                parts[name] = ((h[name] - target_row[name]) / sd)**2
        if parts:
            z = pd.DataFrame(parts)
            overlap += z.notna().any(axis=1).astype(int)
            loss[block[0]] = z.fillna(1.).mean(axis=1)
    h["distance"] = pd.DataFrame(loss, index=h.index).mean(axis=1).pow(.5)
    h["blocks"] = overlap
    by = ["distance", "date"] if "date" in h else ["distance"]
    return h[overlap >= 3].sort_values(by, ascending=[True, False][:len(by)], kind="stable").head(5)


if __name__ == "__main__":
    download()
    print(pd.concat([y2(), y10(), usdjpy()], axis=1).reindex(AUDIT))
    print(state(usdjpy(), "097741").tail(4).to_string())
    print("Long USDJPY", long_usdjpy().count())
    ledger = [json.loads(m.read_text()) for m in sorted(CACHE.glob("*.meta"))]
    pd.DataFrame(ledger).to_csv(D / "common_sources.csv", index=False)
