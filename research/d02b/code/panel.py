"""Construct Seoul sessions. Data from the prior D02 scan never enter this module."""
from __future__ import annotations

import json

import exchange_calendars as xc
import numpy as np
import pandas as pd

from sources import END, RAW, START, archive, sha

DEVELOPMENT_END = "2016-12-31"
# Null/absent Yahoo target dates as at retrieval. Keep the same source even if backfilled.
INDEX_GAPS = ("2007-03-02", "2011-10-04", "2017-09-22", "2017-12-20", "2022-01-03",
              "2022-05-09", "2026-12-15")


def calendar(end):
    """Pinned exchange_calendars 4.13.4 plus two 2026 calendar corrections."""
    schedule = xc.get_calendar("XKRX", start=START, end=END).schedule.copy()
    schedule = schedule.drop(pd.Timestamp("2026-07-17"))  # Constitution Day restored
    schedule.loc["2026-11-19", "close"] = pd.Timestamp("2026-11-19 07:30Z")  # CSAT
    return schedule["close"].loc[:end]


def vendor(key):
    """Yahoo bars are start-stamped. Use the bar only if its close is observed."""
    payload = (RAW / key).read_bytes()
    meta = json.loads((RAW / (key + ".receipt.json")).read_text())
    if sha(payload) != meta["sha256"]:
        raise ValueError(f"Corrupt Yahoo snapshot {key}")
    doc = json.loads(payload)["chart"]["result"][0]
    is_fx = key.startswith("y_fx")
    assert doc["meta"]["symbol"] == ("KRW=X" if is_fx else "^KS11")
    starts = pd.to_datetime(doc["timestamp"], unit="s", utc=True)
    x = pd.Series(doc["indicators"]["quote"][0]["close"], index=starts, dtype=float)
    x = x.loc[np.isfinite(x) & (x > 0)].sort_index()
    if key.endswith("_1d"):
        tz = "Europe/London" if is_fx else "Asia/Seoul"
        x.index = x.index.tz_convert(tz).tz_localize(None).normalize()
    else:
        x = x[x.index == x.index.floor("h")]  # no floating live tail
        x.index = x.index + pd.Timedelta(hours=1)
    assert x.index.is_unique
    return x


def archived_series(pairs, start, end):
    selected = [(pd.Timestamp(k), float(v)) for k, v in pairs if start <= k <= end]
    idx, vals = zip(*selected)
    y = pd.Series(vals, index=idx, dtype=float).sort_index()
    assert y.index.is_unique and (y > 0).all() and np.isfinite(y).all()
    return y


def build_panel(holdout=False):
    end = END if holdout else DEVELOPMENT_END
    auction = calendar(end)
    dates = auction.index
    bok = archive("bok")
    assert bok["source"] == "ecos_731Y003_0000003"
    fx = archived_series(bok["rates"].items(), START, end).reindex(dates)
    assert fx.notna().all()
    index = archive("kospi")
    assert index["id"] == "kospi"
    ecos = archived_series(index["series"], START, end)
    assert dates.equals(ecos.index)
    ks = vendor("y_eq_1d").loc[:end].reindex(dates)
    fill_dates = dates.intersection(pd.to_datetime(INDEX_GAPS))
    eq_source = pd.Series("Yahoo ^KS11", index=dates)
    ks.loc[fill_dates] = ecos.loc[fill_dates]
    eq_source.loc[fill_dates] = "ECOS 802Y001"
    if holdout:
        last = archive("krx_last")
        assert last["meta"]["as_of_trading_day"] == END
        ref = last["benchmarks"]["코스피"]
        assert ref["sector_en"] == "KOSPI"
        ks.loc[END] = float(ref["close"])
        eq_source.loc[END] = "KRX via K-Export Stars"
    if ks.isna().any():
        raise ValueError("Yahoo coverage changed, use the original raw response")

    # ECOS is the daytime FX close. Pre-hourly days need only session ordering.
    # On delayed auction days don't assume that this mark moved with equities.
    cut = pd.Series(dates.tz_localize("Asia/Seoul").tz_convert("UTC"), index=dates)
    cut += pd.Timedelta(hours=15)
    cut.loc["2016-08-01":] += pd.Timedelta(minutes=30)
    entry_ok = cut >= auction
    fx_source = pd.Series("ECOS 731Y003", index=dates)
    hours = pd.Series(index=pd.DatetimeIndex([], tz="UTC"), dtype=float, name="fx")
    if holdout:
        hours = vendor("y_fx_60m").loc[:auction.iloc[-1]].rename("fx")
        for date in dates[~entry_ok]:
            aligned = auction[date].ceil("h")
            ny = (date.tz_localize("America/New_York") + pd.Timedelta(hours=17)).tz_convert("UTC")
            for ts, name in [(aligned, "Yahoo post-auction"), (ny, "Yahoo NY17")]:
                if ts in hours.index:
                    cut[date], fx[date], fx_source[date] = ts, hours[ts], name
                    entry_ok[date] = True
                    break
    out = pd.DataFrame(dict(fx=fx, kospi=ks, cut_utc=cut, entry_ok=entry_ok,
                            fx_source=fx_source, eq_source=eq_source))
    out.index.name = "date"
    hours.index.name = "end_utc"
    assert out.cut_utc.is_monotonic_increasing and out.cut_utc.is_unique
    assert ((out.cut_utc >= auction) == out.entry_ok).all()
    assert np.isfinite(out[["fx", "kospi"]]).all().all()
    assert (out[["fx", "kospi"]] > 0).all().all()
    return out, hours
