"""D07 OANDA M1 proxy. The direct Dukascopy archive and chart were unavailable."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache

import numpy as np
import pandas as pd

from i01.sources_uk import END, FOLDER, OUT, scan
from inference import export

ASSETS = ("EURGBP", "GBPUSD")
SEED = 2026122101
SWITCH = pd.Timestamp("2020-03-31")
SPREAD = 1.2e-4  # Published assumption, 1.2 pips per round trip. See i01/rules.md.


def clocks(d):
    """D07 labels the minute by its start, with the close at the end of that minute."""
    london = "09:30" if d < SWITCH else "07:00"
    release = pd.Timestamp(f"{d:%F} {london}", tz="Europe/London")
    start = release + pd.Timedelta(minutes=30)
    end = pd.Timestamp(f"{d:%F} 17:00", tz="America/New_York")
    assert release < start < end
    return london, release, start, end


@lru_cache(maxsize=4)
def minute_prices(pair, month):
    z = pd.read_parquet(FOLDER / "inputs" / f"{pair}-{month}.parquet", columns=["time", "close"])
    prices = z.set_index("time").close
    assert prices.index.is_unique and prices.index.is_monotonic_increasing
    assert (prices.index % 60 == 0).all()
    return prices


def marks(d, pair, start, end):
    m = minute_prices(pair, d.strftime("%Y-%m"))
    # Same as t12.minute_marks. The two legs may have different final active minutes.
    end_sec = int(end.timestamp())
    first = m.get(int(start.timestamp()) - 60, np.nan)
    last = m.loc[end_sec-3600:end_sec-60]
    if not len(last):
        return first, np.nan, np.nan
    return first, last.iloc[-1], int((end_sec - last.index[-1]) // 60)


def reaction(asset, d):
    london, release, start, end = clocks(d)
    first, last, lag = marks(d, "GBPUSD", start, end)
    row = dict(asset=asset, date=d, era="pre" if d.year < 2008 else "main", entry=d, exit=d,
               stratum=london, release_sgt=release.tz_convert("Asia/Singapore").strftime("%H:%M"),
               entry_utc=start.tz_convert("UTC").strftime("%H:%M"),
               exit_utc=end.tz_convert("UTC").strftime("%H:%M"), gbp_bar_lag=lag)
    if asset == "EURGBP":
        eur_first, eur_last, eur_lag = marks(d, "EURUSD", start, end)
        row["eur_bar_lag"] = eur_lag
        first, last = eur_first / first, eur_last / last
        lag = np.maximum(lag, eur_lag)
    if not np.isfinite(first) or first <= 0:
        return dict(row, failure="no exact +30 minute")
    if not np.isfinite(last) or last <= 0:
        return dict(row, failure="no NY cut hour")
    if lag > 5:
        return dict(row, failure="NY bar start more than 5 minutes old")
    # One quote-unit post-cost return on entry notional, irrespective of trade direction.
    return dict(row, gross=100 * (last / first - 1), cost=100 * SPREAD / first,
                gross_pips=(last-first)*1e4)


def calendar(events):
    """Permute within each year-month, weekday and release-clock cell, before seeing prices."""
    dates = set(events)
    assert len(dates) == len(events)
    pools = defaultdict(list)
    for d in pd.bdate_range("2007-01-01", END):
        if d not in dates:
            pools[d.year, d.month, d.weekday(), d >= SWITCH].append(d)
    rng = np.random.default_rng(SEED)
    for group in pools.values():
        rng.shuffle(group)
    return [("event", [x]) for x in sorted(dates)] + [
        ("control", group) for group in pools.values()
    ]


def batch(ledger):
    groups = calendar(ledger.event)
    rows = []
    for category, group in groups:
        for asset in ASSETS:
            for k, date in enumerate(group):
                candidate = reaction(asset, date)
                rows.append(dict(role=category, reserve_index=k, **candidate))
                if "failure" not in candidate:
                    break
    z = pd.DataFrame(rows)
    # D07 was a scan and left one stale flag in the sample. The frozen age cap removes it.
    rejected = z.loc[z.role.eq("event") & z.failure.notna()]
    assert sorted(rejected.asset) == sorted(ASSETS)
    assert rejected.date.eq(pd.Timestamp("2010-07-12")).all() and rejected.gbp_bar_lag.eq(57).all()
    valid = z[z.failure.isna()]
    controls = valid[valid.role.eq("control")]
    assert not controls.date.isin(ledger.event).any()
    assert not controls.duplicated(["asset", "date"]).any()
    events = valid[valid.role.eq("event")]
    matched = events[events.era.eq("main")].merge(
        scan("intraday").assign(date=lambda x: pd.to_datetime(x.event)),
        on=["date", "asset"], validate="one_to_one")
    assert len(matched) == 148
    np.testing.assert_allclose(matched.gross, matched.after30_to_ny, atol=1e-9)
    assert matched.release_sgt.eq(matched.sgt).all()
    # No raw prices or non-event return time series leave the scratch directory.
    export(z[["date", "asset", "role", "era", "stratum", "reserve_index", "entry_utc", "exit_utc",
              "gbp_bar_lag", "eur_bar_lag", "failure"]], OUT / "minute_checks.csv")
    export(z, FOLDER / "all_spot.csv")
    return events, controls
