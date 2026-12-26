"""D12b.2 public inputs. The scan's pinned cash ledger defines the tested sample.

Adapted from D12 code/t7_inputs.py (calendar, quotes), code/t8_bars.py (us10y)
and code/t7.py (paths, turn). Do not replace missing clocks with daily prices.
"""
import csv
from datetime import datetime, timezone
import io
import json
from hashlib import sha256
import time

import pandas as pd
import numpy as np
import requests

from shared import CACHE, TABLES, d12

DIR = CACHE / "i2"
DIR.mkdir(exist_ok=True)
NY = "America/New_York"
END = pd.Timestamp("2026-12-25")  # exclusive
TICK = "^TNX_5m_2026-10-29.json"
TICK_SHA = "839b86b0a1baceec1f3e3ee5e5fd944e162651e4863988d64d462d0c94bb7c8e"
TICK_FETCHED = "2026-12-26T02:51:34+00:00"
CHECKPOINT = TABLES / "i2_tnx_bars.csv"
CHECKPOINT_SHA = "468bce076bad6dffd3fc49a710a169dcac7f215019612bcb96af151a19522555"
CURRENT = "tv_latest.json"
CURRENT_URL = ("https://api.github.com/repos/worrawoot-git/economic-calendar/contents/"
               "data.json?ref=cd26bb5653032e8c6002e1e7297506a8b9e9cf12")
CURRENT_SHA = "d760ad9c6844dec620def83e8813a3b77eb7951d27df517df614ef3f3376809a"
HOURLY = "t8_US10Y_1h.csv"
DAILY = "tnx1d.raw"
DAILY_URL = ("https://query1.finance.yahoo.com/v8/finance/chart/%5ETNX?"
             "period1=1541030400&period2=1798243200&interval=1d")
SERIES = {"ISM Manufacturing PMI": "ISM manufacturing",
          "ISM Services PMI": "ISM services",
          "Flash Manufacturing PMI": "S&P Global flash manufacturing"}
MFG, SVC, FLASH = SERIES.values()


def scan(name):
    return pd.read_csv(io.BytesIO(d12("tables/t7_" + name + ".csv")))


def write(data, name):
    data.to_csv(TABLES / ("i2_" + name + ".csv"), index=False, float_format="%.10g")


def source_files():
    refs = scan("sources").set_index("file")
    items = []
    for name in ("ff.csv", "tv_current.json", CURRENT, "t8_FUENTES_DATOS.txt",
                 HOURLY, TICK, DAILY, *FUTURES):
        if name in FUTURES:
            url = FUTURES[name][0]
        elif name == CURRENT:
            url = CURRENT_URL
        elif name == DAILY:
            url = DAILY_URL
        else:
            url = refs.at[name, "url"]
        path = DIR / name
        if name == TICK and CHECKPOINT.exists() and not path.exists():
            # The provider rolls away old five-minute bars. Record the original
            # receipt, never a current timestamp for an archived observation.
            assert sha256(CHECKPOINT.read_bytes()).hexdigest() == CHECKPOINT_SHA
            items.append(dict(file=TICK, url=url, sha256=TICK_SHA, fetched_utc=TICK_FETCHED))
            continue
        if not path.exists():
            for attempt in range(3):
                headers = {"User-Agent": "Mozilla/5.0"}
                if url.startswith("https://api.github.com/"):
                    headers["Accept"] = "application/vnd.github.raw+json"
                response = requests.get(url, headers=headers, timeout=90)
                if response.ok:
                    break
                time.sleep(int(response.headers.get("Retry-After", "2")))
            response.raise_for_status()
            path.write_bytes(response.content)
        digest = sha256(path.read_bytes()).hexdigest()
        if name in FUTURES:
            assert digest == FUTURES[name][1]
        elif name == CURRENT:
            assert digest == CURRENT_SHA
        elif name not in (TICK, DAILY):
            assert digest == refs.at[name, "sha256"], name
        items.append(dict(file=name, url=url, sha256=digest,
                          fetched_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
                          .replace(microsecond=0).isoformat()))
    assert "US10Y son exportaciones OHLC de TradingView" in (DIR / "t8_FUENTES_DATOS.txt").read_text()
    write(pd.DataFrame(items), "sources")


def releases():
    """Each series has its own expanding sample SD. Missing surveys never become zero."""
    with (DIR / "ff.csv").open() as f:
        rows = [(r[0], SERIES[r[3]], r[4], r[5]) for r in csv.reader(f)
                if r[1] == "USD" and r[3] in SERIES]
    cal = pd.DataFrame(rows, columns=["utc", "series", "actual", "consensus"])
    stamp = pd.to_datetime(cal.pop("utc"), utc=True).dt.tz_convert(NY)
    cal["release"] = stamp.dt.strftime("%Y-%m-%d")
    cal["time_ny"] = stamp.dt.strftime("%H:%M")
    cal["source"] = "ForexFactory"
    cal = cal.sort_values(["series", "release"]).reset_index(drop=True)
    assert not cal.duplicated(["series", "release"]).any()
    for key in ("actual", "consensus"):
        cal[key] = pd.to_numeric(cal[key], errors="coerce")
    cal["error"] = (cal.actual - cal.consensus).round(6)
    grouped = cal.groupby("series").error
    cal["prior_n"] = grouped.transform(lambda x: x.notna().cumsum() - x.notna().astype(int))
    cal["prior_sd"] = grouped.transform(lambda x: x.shift().expanding(2).std(ddof=1))
    z = cal["z"] = cal.error / cal.prior_sd.where(cal.prior_sd > 0)
    cal["group"] = np.select([z <= -1, z >= 1, z.isna()],
                             ["Miss", "Beat", "Unscored"], default="Ordinary")
    ref = scan("calendar")
    m = cal[cal.series == MFG].reset_index(drop=True)
    assert m.release.equals(ref.release) and m.time_ny.equals(ref.time_NY)
    for k, j in (("actual", "actual"), ("consensus", "forecast"), ("z", "z")):
        np.testing.assert_allclose(m[k], ref[j], atol=1e-7, equal_nan=True)
    assert m.group.equals(ref.group.replace("Warm-up", "Unscored"))
    return cal


def yahoo(path):
    raw = json.loads((DIR / path).read_text())["chart"]["result"][0]
    assert raw["meta"]["symbol"] == "^TNX"
    t = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert(NY)
    x = pd.DataFrame(raw["indicators"]["quote"][0], index=t)[["open", "high", "low", "close"]]
    # Daily reference and 5m quotes are reported in yield percentage points.
    x = x.loc[t < END.tz_localize(NY)].dropna().round(3)
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert x.close.between(x.low, x.high).all()
    return x


def recent_bars():
    """Only H/L/C for five events, with 13 consecutive bars and one close apiece."""
    if (DIR / TICK).exists():
        source = yahoo(TICK)
        cal = releases()
        blocks = []
        for r in cal.loc[cal.release >= "2026-10-29"].itertuples():
            start = pd.Timestamp(r.release + " " + r.time_ny, tz=NY)
            idx = pd.date_range(start - pd.Timedelta(minutes=5), periods=13, freq="5min")
            end = start.normalize() + pd.Timedelta(hours=14, minutes=55)
            idx = idx.append(pd.DatetimeIndex([end]))
            blocks.append(source.loc[idx, ["high", "low", "close"]])
        bars = pd.concat(blocks).sort_index().tz_convert("UTC")
        assert len(bars) == 70 and bars.index.is_unique
        data = bars.rename_axis("open_utc").reset_index().to_csv(index=False, float_format="%.10g")
        assert sha256(data.encode()).hexdigest() == CHECKPOINT_SHA
        if not CHECKPOINT.exists():
            CHECKPOINT.write_text(data)
    assert sha256(CHECKPOINT.read_bytes()).hexdigest() == CHECKPOINT_SHA
    recent = pd.read_csv(CHECKPOINT, parse_dates=["open_utc"], index_col="open_utc")
    assert recent.close.between(recent.low, recent.high).all()
    return recent.tz_convert(NY)


def tapes():
    tv = pd.read_csv(DIR / HOURLY, index_col="timestamp_utc", parse_dates=["timestamp_utc"])
    tv = tv.tz_convert(NY)[["open", "high", "low", "close"]].round(4)
    assert tv.index.is_unique and tv.index.is_monotonic_increasing and len(tv) == 42173
    assert (tv.index.minute == 0).all() and tv.close.between(tv.low, tv.high).all()
    return [("TradingView US10Y 1h", tv, 60, 17),
            ("^TNX 5m", recent_bars(), 5, 15)]


def atr_daily():
    """Arithmetic ATR in bp. Strictly prior 20 completed sessions of one cash index."""
    x = yahoo(DAILY)
    x.index = x.index.tz_localize(None).normalize()
    assert x.index.is_unique
    p = x.close.shift()
    x["prev_close"] = p
    x["tr_bp"] = (100 * pd.concat([x.high - x.low, (x.high - p).abs(),
                                  (x.low - p).abs()], axis=1).max(axis=1)).round(6).where(p.notna())
    return x


def path(release, assets):
    """Use the close of the bar immediately before the announcement, excluding its range.

    Require a continuous grid *within* the tested window. The scan begins at a
    10:00 release. The flash report's 09:45 start needs its own precise bar.
    """
    day = pd.Timestamp(release.release)
    dt = pd.Timestamp(release.release + " " + release.time_ny, tz=NY)
    if day < pd.Timestamp("2019-01-01") or day >= END:
        return {}
    for name, tape, width, close_hour in assets:
        if dt.minute % width != 0:
            continue
        delta = pd.Timedelta(minutes=width)
        stamps = pd.date_range(dt - delta, periods=1 + 60 // width, freq=delta)
        if stamps[0] < tape.index[0] or stamps[-1] > tape.index[-1]:
            continue
        block = tape.reindex(stamps)
        if block.close.isna().any():
            continue
        entry = block.close.iloc[0]
        hold = block.iloc[1:]
        close_at = (day + pd.Timedelta(hours=close_hour)).tz_localize(NY)
        at_close = tape.close.get(close_at - delta, np.nan)
        at_half = hold.close.iloc[30 // width - 1] if 30 % width == 0 else np.nan
        def change(end):
            return round(100 * (end - entry), 7)
        return dict(tape=name, pre_bar_open_ny=stamps[0].isoformat(),
                    end_ny=(dt + pd.Timedelta(hours=1)).isoformat(),
                    close_clock_ny=f"{close_hour}:00", pre=entry, at30=at_half,
                    at60=hold.close.iloc[-1], end_close=at_close, high=hold.high.max(),
                    low=hold.low.min(), bp30=change(at_half), bp60=change(hold.close.iloc[-1]),
                    bp_close=change(at_close), adverse_bp=max(0., change(hold.high.max())),
                    favourable_bp=max(0., -change(hold.low.min())))
    return {}


def manufacturing_audit(x):
    """Reconcile eligibility and every endpoint to the pinned D12 cash observations."""
    r = scan("reactions").query("asset == '10y'").set_index("release")
    w = scan("states").query("asset == '10y'").set_index("release")
    turn = scan("turn").query("asset == '10y' and field == 'w'").set_index("release")
    assert r.index.is_unique and w.index.is_unique
    m = x.loc[x.series == MFG].set_index("release")
    assert m.index.equals(r.index)
    for mine, theirs in (("pre", "pre10"), ("at60", "at11"), ("end_close", "timed_close"),
                         ("bp60", "pre10_to_11"), ("bp_close", "pre10_to_D0")):
        np.testing.assert_allclose(m[mine], r[theirs], atol=1e-6, equal_nan=True)
    assert m.tape.fillna("").equals(r.tape.fillna(""))
    daily = r[["pre_date", "prior", "close", "prior_to_D0", "year_end",
               "prior_to_year_end", "year_end_to_D0"]].rename(columns={
                   "prior": "prior_cmt", "close": "close_cmt", "prior_to_D0": "daily_bp",
                   "year_end": "daily_turn", "prior_to_year_end": "daily_to_turn_bp",
                   "year_end_to_D0": "daily_from_turn_bp"})
    daily["week_bp"] = w.w
    for col in ("start", "year_end", "end", "to_year_end", "from_year_end"):
        daily["week_" + col] = turn[col]
    check = daily.dropna(subset=["week_year_end"])
    np.testing.assert_allclose(check.week_bp, check.week_to_year_end + check.week_from_year_end)
    check = daily.dropna(subset=["daily_turn"])
    np.testing.assert_allclose(check.daily_bp, check.daily_to_turn_bp + check.daily_from_turn_bp)
    return daily.assign(series=MFG).reset_index()


# TY is the CBOT ten-year note future. Its Chicago session ends each
# five-minute bar 07:25 through 14:00. ZN.c.0 in US/Eastern checks alignment.
# Keep futures fully separate from the cash series and compare native ticks.
DEX = "3d4a27fdb14982ba25fee2dac2f05a0a071eba83"
BASE_ZN = "https://api.github.com/repos/DexWilder/algo-lab/contents/data/processed/"
FUTURES = {
    "ZN_5m.csv": (BASE_ZN + "ZN_5m.csv?ref=" + DEX,
                  "4cb7d2552028d278bb023b977fcdfeb2b2a924d04395c8a4e78b5f1f64cfdaf0"),
    "ZN_5m.json": (BASE_ZN + "ZN_5m.json?ref=" + DEX,
                   "5c5f92da955a7e0aab7db0dcae40dbdefe4d213dcbc9b10acae198dca6069609"),
    "TY-5minHLV.csv": (
        "https://api.github.com/repos/nl2992/MATH5360_Final_Project/contents/data/"
        "TY-5minHLV.csv?ref=51afcb113e2139577df1b1408463231b2e1e0eaf",
        "f27735447d748b6602fcd478d486ec6a3d81a1bd9cba9adadb9acfe825096a79"),
}


def audit_futures(tape):
    """Validate Chicago end labels against a second public tape in both DST states.

    A calendar front may differ from the active contract around expiry. Use
    five-minute open-to-close changes away from all study events. Compare the
    stipulated alignment with ±5 minutes and ±1 hour, without optimizing it.
    """
    meta = json.loads((DIR / "ZN_5m.json").read_text())
    assert meta["symbol"] == "ZN" and meta["timeframe"] == "5m"
    ref = pd.read_csv(DIR / "ZN_5m.csv", parse_dates=["datetime"], index_col="datetime")
    # The pinned vendor mirror CSV includes more rows than its stale
    # sidecar count. Validate the actual file and disclose both counts.
    assert len(ref) == 398572 and ref.index.is_unique and ref.index.is_monotonic_increasing
    assert ref.index[0] == pd.Timestamp(meta["start_date"])
    assert ref.index[-1] == pd.Timestamp(meta["end_date"])
    ref = ref.between_time("10:30", "15:00").tz_localize(NY)
    ref_move = (ref.close - ref.open) * 64
    main = tape.between_time("12:00", "13:55")
    main_move = (main.close - main.open) * 64
    rows = []
    for shift in (0, -5, 5, -60, 60):
        other = ref_move.shift(freq=pd.Timedelta(minutes=shift))
        both = pd.concat([main_move.rename("ty"), other.rename("zn")], axis=1,
                         join="inner").dropna()
        for zone in ("EST", "EDT"):
            group = both.loc[both.index.strftime("%Z") == zone]
            rows.append(dict(reference="ZN.c.0", csv_n=398572, metadata_n=meta["bar_count"],
                             zone=zone, shift_minutes=shift, n=len(group),
                             corr=group.ty.corr(group.zn), exact=group.ty.eq(group.zn).mean(),
                             within_one_tick=(group.ty - group.zn).abs().le(1).mean()))
    audit = pd.DataFrame(rows)
    write(audit, "zn_clock")
    for zone, part in audit.groupby("zone"):
        stipulated = part.loc[part.shift_minutes == 0, "corr"].item()
        assert stipulated > .5 and stipulated > part.loc[part.shift_minutes != 0, "corr"].max(), zone


def zn_tapes():
    f = pd.read_csv(DIR / "TY-5minHLV.csv")
    f.columns = f.columns.str.lower()
    clock = pd.to_datetime(f.pop("date") + " " + f.pop("time"), format="%m/%d/%Y %H:%M")
    f.index = pd.DatetimeIndex(clock).tz_localize("America/Chicago").tz_convert(NY)
    f.index -= pd.Timedelta(minutes=5)  # one clock convention in all lookup routines
    f = f.loc[f.index.year >= 2006].sort_index()
    f = f.loc[~f.index.duplicated(keep=False)]
    assert f.index.is_unique and (f.index.minute % 5 == 0).all()
    audit_futures(f)
    # Arithmetic 20-session ATR on the same regular-hours futures tape.
    dates = f.index.tz_localize(None).normalize()
    daily = f.groupby(dates).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    previous = daily.close.shift(1)
    daily["tr_ticks"] = pd.concat([daily.high - daily.low, (daily.high - previous).abs(),
                                   (daily.low - previous).abs()], axis=1).max(axis=1) * 64
    return f, daily


def zn_path(row, frames):
    """A positive TY move faces in the direction of lower yield. One tick = 1/64."""
    if row.series == MFG and row.time_ny != "10:00":
        return {}
    if row.series != MFG and row.release < "2019-01-01":
        return {}
    tape, daily = frames
    dt = pd.Timestamp(row.release + " " + row.time_ny, tz=NY)
    idx = pd.date_range(dt - pd.Timedelta(minutes=5), periods=13, freq="5min")
    if idx[0] < tape.index[0] or idx[-1] > tape.index[-1]:
        return {}
    block = tape.reindex(idx)
    if block.close.isna().any() or not block.close.between(block.low, block.high).all():
        return {}
    pre = block.close.iloc[0]
    active = block.iloc[1:]
    window = daily.loc[daily.index < row.release, "tr_ticks"].tail(20)
    assert len(window) == 20 and window.mean() > 0
    atr = window.mean()
    adverse = max(0., (pre - active.low.min()) * 64)
    favorable = max(0., (active.high.max() - pre) * 64)
    earlier = window.loc[window.index.year < dt.year]
    later = window.loc[window.index.year == dt.year]
    return dict(zn_pre=pre, zn_30=block.close.iloc[6], zn_60=block.close.iloc[12],
                zn_ticks30=(block.close.iloc[6] - pre) * 64,
                zn_ticks60=(block.close.iloc[12] - pre) * 64,
                zn_adverse_ticks=adverse, zn_favourable_ticks=favorable, zn_atr_ticks=atr,
                zn_adverse_atr=adverse / atr, zn_favourable_atr=favorable / atr,
                zn_tr_n_pre_turn=len(earlier), zn_tr_sum_pre_turn=earlier.sum(),
                zn_tr_n_post_turn=len(later), zn_tr_sum_post_turn=later.sum(),
                zn_pre_open_ny=idx[0].isoformat(), zn_last_open_ny=idx[-1].isoformat())
