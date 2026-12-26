"""Public intraday readers and clock tests for C19.

Adapted from D12 t7_inputs/t8_bars/common and D12b i2_sources. Git inputs
are pinned. The rolling Yahoo endpoints can expire. Use markets.py --saved
for a replay from the dated event ledger without downloading anything.
"""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".cache" / "markets"
TABLES = ROOT / "tables"
NY = "America/New_York"
D12 = "4cda3f50f4bffda443337e70f429acc256d8f292"
D12B = "5d029abea1c24619fb5ced2683fc6d3b383eecb8"
FILES = pd.read_csv(TABLES / "market_sources.csv").set_index("file", verify_integrity=True)


def ref(name, confirm=True):
    rev, project = (D12B, "d12b") if confirm else (D12, "d12")
    path = f"{rev}:research/{project}/tables/{name}.csv"
    data = subprocess.check_output(["git", "show", path], cwd=ROOT)
    return pd.read_csv(BytesIO(data))


def cache():
    """Static archives fail on a changed byte. Also check live quotes downstream."""
    DATA.mkdir(exist_ok=True, parents=True)
    for name, rec in FILES.iterrows():
        path = DATA / name
        assert path.parent == DATA and rec.url.startswith(
            ("https://api.github.com/repos/", "https://raw.githubusercontent.com/",
             "https://query1.finance.yahoo.com/v8/finance/chart/"))
        if not path.exists():
            hdr = {"User-Agent": "Mozilla/5.0"}
            if rec.url.startswith("https://api.github"):
                hdr["Accept"] = "application/vnd.github.raw+json"
            for attempt in range(3):
                try:
                    with urlopen(Request(rec.url, headers=hdr), timeout=120) as response:
                        payload = response.read()
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)
            path.write_bytes(payload)
        if sha256(path.read_bytes()).hexdigest() != rec.sha256:
            if not rec.url.startswith("https://query1.finance.yahoo.com/"):
                raise ValueError(f"Unexpected file digest for {name}")
            print(f"{name} has changed since 26 Dec 2026. Rechecking against the dated records.")


def yahoo(symbol, gran, start):
    x, = json.loads((DATA / f"{symbol}_{gran}_{start}.json").read_text())["chart"]["result"]
    assert x["meta"]["symbol"] == symbol and x["meta"]["dataGranularity"] == gran
    zone = x["meta"]["exchangeTimezoneName"] if gran == "1d" else NY
    t = pd.to_datetime(x["timestamp"], unit="s", utc=True).tz_convert(zone)
    if gran == "1d":
        t = t.tz_localize(None).normalize()
    assert t.is_unique and t.is_monotonic_increasing
    df = pd.DataFrame(x["indicators"]["quote"][0], index=t, dtype=float)
    return df.loc[:"2026-12-24"]


@dataclass
class Tape:
    asset: str
    name: str
    width: int
    prices: pd.Series
    end_hour: int | None
    daily: pd.Series | None
    sessions: pd.Index


def make_tape(asset, name, width, prices, calendar, end_hour=None, daily=None):
    assert prices.index.is_unique and prices.index.is_monotonic_increasing
    assert str(prices.index.tz) == NY and prices.dropna().gt(0).all()
    assert (daily is None) != (end_hour is None)
    if daily is not None:
        daily = daily.copy()
        daily.index = daily.index.date
    # Count the union, so equity holidays with a live US rates or FX session
    # cannot turn a three-session interval into a two-session observation.
    additional = prices.dropna().between_time("08:00", "15:00").index
    sessions = pd.Index(sorted(set(calendar.date) | set(additional.date)), dtype=object)
    return Tape(asset, name, width, prices, end_hour, daily, sessions)


def futures(symbol):
    x = pd.read_csv(DATA / f"{symbol}-5minHLV.csv")
    x.columns = x.columns.str.lower()
    x = x.loc[x.date.str[-4:] >= "2009"].copy()
    t = pd.to_datetime(x.pop("date") + " " + x.pop("time"), format="%m/%d/%Y %H:%M")
    zone = NY if symbol == "DX" else "America/Chicago"
    x.index = pd.DatetimeIndex(t).tz_localize(zone).tz_convert(NY) - pd.Timedelta(minutes=5)
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert (x.index.minute % 5 == 0).all() and x.close.between(x.low, x.high).all()
    return x


def controls():
    frames = {}
    for code in ("ZN", "6E"):
        x = pd.read_csv(DATA / f"{code}_5m.csv", parse_dates=["datetime"], index_col="datetime")
        assert x.index.is_unique and x.index.is_monotonic_increasing
        if code == "ZN":
            meta = json.loads((DATA / "ZN_5m.json").read_text())
            assert meta["symbol"] == code and meta["timeframe"] == "5m"
            assert len(x) == 398572 and int(meta["bar_count"]) == 281561
            assert x.index[0] == pd.Timestamp(meta["start_date"])
            assert x.index[-1] == pd.Timestamp(meta["end_date"])
        frames[code] = x.between_time("10:30", "15:00").tz_localize(NY)
    dollar = pd.read_csv(DATA / "dxy_2018_2026_5m.csv", index_col=0, parse_dates=[0])
    assert dollar.index.is_unique and dollar.index.is_monotonic_increasing
    frames["DOLLARIDXUSD"] = dollar.tz_convert(NY).between_time("10:30", "15:00")
    return frames


def compare(rows, symbol, source, primary, other, level=False):
    """Market-clock diagnostic at midday, away from the two ISM event windows."""
    left = primary.between_time("12:00", "13:55").rename("left")
    shifts = (0, -1, 1, -5, 5, -60, 60) if level else (0, -5, 5, -60, 60)
    changes = []
    for minutes in shifts:
        right = other.shift(freq=pd.Timedelta(minutes=minutes)).rename("right")
        both = pd.concat([left, right], axis=1, join="inner").dropna()
        est = (both.index - both.index.tz_localize(None).tz_localize("UTC")).total_seconds() == 18000
        for zone, mask in (("EST", est), ("EDT", ~est)):
            g = both.loc[mask]
            assert len(g) > 2000
            corr = g.left.corr(g.right) if not level else np.nan
            match = (g.left - g.right).abs().lt(.05).mean() if level else np.nan
            changes.append(dict(asset=symbol, reference=source, zone=zone, shift_min=minutes,
                                n=len(g), move_correlation=corr, fraction_within_005=match))
    for name, g in pd.DataFrame(changes).groupby("zone"):
        metric = g.fraction_within_005 if level else g.move_correlation
        aligned = metric[g.shift_min == 0].item()
        assert aligned > (.99 if level else .50) and aligned > metric[g.shift_min != 0].max()
    rows.extend(changes)


def futures_book(calendar, rows):
    refs = controls()
    out = {}
    for symbol, controls_used in (("TY", ["ZN"]), ("TU", ["ZN"]), ("DX", ["6E", "DOLLARIDXUSD"])):
        x = futures(symbol)
        for key in controls_used:
            r = refs[key]
            compare(rows, symbol, key if key != "6E" else "negative 6E",
                    x.close - x.open, (r.close - r.open) * (-1 if key == "6E" else 1))
        out[symbol] = [make_tape(symbol, f"{symbol} 5m", 5, x.close.where(x.volume > 0),
                                 calendar, end_hour=15)]
    # Exact replication of the independent TY alignment test used in D12b.
    check = ref("i2_zn_clock")
    ours = pd.DataFrame(rows).query("asset == 'TY'")
    assert ours.n.tolist() == check.n.tolist()
    np.testing.assert_allclose(ours.move_correlation, check["corr"], atol=1e-9)
    return out


def spx_book(daily, rows):
    frames = []
    for name in FILES.index:
        if not name.startswith(("t8_historical_data_", "t8_intraday")):
            continue
        x = pd.read_csv(DATA / name)
        ib = name.startswith("t8_historical_data_")
        if ib:
            x.index = pd.to_datetime(x.date, utc=True).dt.tz_convert(NY)
        else:
            x.index = pd.to_datetime(x.date + " " + x.time).dt.tz_localize(NY)
        d = x.index.tz_localize(None).normalize()
        assert daily.loc[d.min():d.max()].index.equals(d.unique())
        assert x.close.notna().all()
        assert x.close.between(daily.low.reindex(d).values - .05,
                               daily.high.reindex(d).values + .05).all()
        if ib:
            np.testing.assert_allclose(x.open.groupby(d).first(), daily.open.reindex(d.unique()),
                                       atol=.001, rtol=0)
        else:
            check = yahoo("^GSPC", "5m", "2026-10-29").close.dropna()
            both = check.index.intersection(x.index)
            assert len(both) >= 3000
            np.testing.assert_allclose(check[both], x.close[both], atol=.001, rtol=0)
        frames.append(x.close)
    main = pd.concat(frames).round(2)
    direct = make_tape("SPX", "D12 cash 5m", 5, main, daily.index, daily=daily.close.round(2))
    # 1m end labels. A complete five-minute block must have all five minutes.
    early = pd.read_csv(DATA / "SPX_1min.csv", parse_dates=["DateTime"], index_col="DateTime")
    assert early.Symbol.eq("SPX").all() and early.index.is_unique and early.index.is_monotonic_increasing
    x = early.between_time("09:31", "16:00")
    d = x.index.normalize()
    assert daily.loc[d.min():d.max()].index.equals(d.unique())
    in_range = x.Close.between(daily.low.reindex(d).values - .05, daily.high.reindex(d).values + .05)
    opening = x.Open.groupby(d).first().sub(daily.open.reindex(d.unique())).abs()
    valid = x.Close.where(in_range & d.isin(opening[opening <= .05].index)).tz_localize(NY)
    ref_close = valid.between_time("10:30", "15:00")
    compare(rows, "SPX", "1m end vs D12 5m", main, ref_close.shift(freq="-5min"), level=True)
    window = valid.rolling(5, min_periods=5).count().eq(5)
    gap = valid.index.to_series().diff(4).eq(pd.Timedelta(minutes=4))
    prices = valid.where(window & gap)[valid.index.minute % 5 == 0].shift(freq="-5min")
    backup = make_tape("SPX", "1m to 5m", 5, prices, daily.index, daily=daily.close.round(2))
    return [direct, backup]


def dxy_book(calendar):
    spot = yahoo("DX-Y.NYB", "1d", "1996-01-01").close.round(3)
    old = pd.read_csv(DATA / "AFRP_DXY_1h.csv", index_col=0, parse_dates=[0]).tz_convert(NY)
    assert old.source.eq("Yahoo Finance / DX-Y.NYB").all() and old.frequency.eq("1h").all()
    hour = yahoo("DX-Y.NYB", "1h", "2025-01-01").close
    error = (old.close - hour).abs().dropna()
    assert len(error) > 9300 and (error < .001).mean() > .995 and error.max() < .03
    joined = pd.concat([old.close.loc[:"2024-12-31"], hour]).round(3)
    minute = yahoo("DX-Y.NYB", "5m", "2026-10-29").close.round(3)
    # These are separate paths. If a 5m path is incomplete an hourly path
    # can still supply +60m, never +30m or Chicago's 09:45 anchor.
    return [make_tape("DXY", "DX-Y.NYB 5m", 5, minute, calendar, daily=spot),
            make_tape("DXY", "DX-Y.NYB 1h", 60, joined, calendar, daily=spot)]


def cash_book(calendar):
    assert "US10Y son exportaciones OHLC de TradingView" in (DATA / "t8_FUENTES_DATOS.txt").read_text()
    tv = pd.read_csv(DATA / "t8_US10Y_1h.csv", index_col=0, parse_dates=[0]).tz_convert(NY).round(4)
    assert len(tv) == 42173 and (tv.index.minute == 0).all() and tv.close.between(tv.low, tv.high).all()
    tnx = yahoo("^TNX", "5m", "2026-10-29")[["high", "low", "close"]].dropna().round(3)
    assert tnx.close.between(tnx.low, tnx.high).all()
    checkpoint = ref("i2_tnx_bars").set_index("open_utc")
    checkpoint.index = pd.to_datetime(checkpoint.index, utc=True).tz_convert(NY)
    assert len(checkpoint) == 70
    np.testing.assert_allclose(checkpoint, tnx.loc[checkpoint.index])
    return [make_tape("US10Y", "TradingView US10Y 1h", 60, tv.close, calendar, end_hour=17),
            make_tape("US10Y", "^TNX 5m", 5, tnx.close, calendar, end_hour=15)]


def load_tapes():
    cache()
    daily = yahoo("^GSPC", "1d", "1996-01-01").dropna(subset=["close"])
    rows = []
    book = futures_book(daily.index, rows)
    book["SPX"] = spx_book(daily, rows)
    book["US10Y"] = cash_book(daily.index)
    book["DXY"] = dxy_book(daily.index)
    pd.DataFrame(rows).to_csv(TABLES / "market_clocks.csv", index=False, float_format="%.10g")
    return book


def reconcile(events):
    """Match coincident horizons to D12b (rates) and D12 (equity and DXY)."""
    old = ref("i2_events")
    old = old[old.series.isin(["ISM manufacturing", "ISM services"])].set_index("release")
    pre = ref("t7_reactions", confirm=False)
    x = events.loc[events.status == "observed"].copy()
    x["release"] = x.release_ny.str[:10]
    checks = []

    def compare_path(asset, reference, left, right, scale=1., tolerance=1e-5):
        q = pd.concat([left, right * scale], axis=1, join="inner").dropna()
        assert len(q) and q.index.is_unique
        error = (q.iloc[:, 0] - q.iloc[:, 1]).abs()
        assert error.max() <= tolerance, (asset, reference, q.loc[error.idxmax()])
        checks.append(dict(asset=asset, reference=reference, horizon=left.name,
                           n=len(q), max_abs_error=error.max(), tolerance=tolerance))

    for asset in ("TY", "US10Y"):
        q = x[x.asset == asset].set_index("release")
        for label in ("30", "60"):
            if asset == "TY":
                compare_path(asset, "D12b ticks", q["ticks" + label], old["zn_ticks" + label])
            else:
                compare_path(asset, "D12b yield bp", q["m" + label], old["bp" + label])
        if asset == "US10Y":
            compare_path(asset, "D12b yield bp", q.close, old.bp_close)
    for asset in ("SPX", "DXY"):
        q = x[(x.target == "M") & (x.asset == asset)].set_index("release")
        if asset == "DXY":
            q = q[q.bar_minutes == 60]
        r = pre[pre.asset == asset].set_index("release")
        compare_path(asset, "D12 price bp", q.m60, r.pre10_to_11, 100)
        compare_path(asset, "D12 price bp", q.close, r.pre10_to_D0, 100)
    pd.DataFrame(checks).to_csv(TABLES / "market_reconciliation.csv", index=False, float_format="%.10g")


if __name__ == "__main__":
    load_tapes()
