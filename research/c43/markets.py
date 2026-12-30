"""C43 common daily universe. Reuse exact public reader revisions without checking them out."""

from __future__ import annotations

import csv
import importlib
import io
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd

from capture import C31, HERE, LEDGER, ROOT, WORK, blob, sha

PANEL = WORK / "panel"
OHLC = ["open", "high", "low", "close"]
CLASSES = ["FX", "yield", "equity", "commodity", "volatility"]


def readers():
    # Only import after a byte check. Source paths are independent of C43 output paths.
    base = WORK / "vendors"
    for pin in csv.DictReader((HERE / "pins.csv").open()):
        body = blob(pin["commit"], pin["path"])
        if sha(body) != pin["sha256"]:
            raise ValueError("Source mismatch for " + pin["path"])
        path = base / pin["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_bytes() != body:
            path.write_bytes(body)
    os.environ["C28_WORK"] = str(WORK / "markets/cache")
    os.environ["C24_WORK"] = str(WORK / "c24")
    sys.path[:0] = list(
        map(
            str,
            [
                base / "research/c28/code",
                base / "research/c24/code",
                base / "research",
                ROOT / "research/c05/reconciliation",
                ROOT,
            ],
        )
    )
    m = (
        "figures fx_fetch fx_bars fx_sources other_fetch other_roll other_yields other_sources "
        "factor_data factor_iv options_iv"
    ).split()
    r = SimpleNamespace(**{name: importlib.import_module(name) for name in m})
    for name in ("instruments", "acquire", "cash", "benchmarks", "quality", "fx"):
        setattr(r, name, importlib.import_module("c31.markets." + name))
    for mod in vars(r).values():
        if base not in Path(mod.__file__).resolve().parents:
            raise ValueError("Reader shadowed: " + mod.__name__)
    return r


def emit(name, rows):
    t = pd.DataFrame(rows)
    if t.empty or set(OHLC + ["iv", "level", "settle", "front"]) & set(t.columns):
        raise ValueError(f"Empty or includes prices: {name}")
    t.to_csv(HERE / (name + ".csv"), index=False, float_format="%.8g", date_format="%Y-%m-%d")


def receipts(r):
    records = []
    for line in r.quality.receipt_rows(r):
        records.append(dict(**line, status=200))
    records.extend(dict(book="C43", **line) for line in LEDGER.values())
    if len({(row["book"], row["url"]) for row in records}) != len(records):
        raise ValueError("Duplicated receipt")
    emit("sources", sorted(records, key=lambda x: (x["book"], x["url"])))
    # Price-free inventory for the separate raw-feed replication.
    chart_root = WORK / "markets/cache/raw/other/query1.finance.yahoo.com"
    inventory = {}
    for url in r.other_fetch.RECEIPTS:
        if urlsplit(url).hostname == "query1.finance.yahoo.com" and "interval=1d" in url:
            symbol = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
            if symbol.startswith("^"):
                inventory[symbol] = str(chart_root / sha(url.encode()))
    (WORK / "ticker_raw.json").write_text(json.dumps(inventory, indent=2))


def capture_panel(r):
    """Reproduce C31 on the shared names plus KOSDAQ and SOX. Prices stay in scratch."""
    PANEL.mkdir(exist_ok=True, parents=True)
    # The installed holidays 0.110 build does not supply XPHS. C43 does
    # not use C31's optional home-market holiday annotation for FX.
    r.acquire.VENUES = {k: v for k, v in r.acquire.VENUES.items() if v != "XPHS"}
    s, ins = r.other_sources, r.instruments
    keys = ins.SHARED + ["KOSDAQ", "SOX"]
    if len(set(ins.SHARED)) != 56:
        raise ValueError("Shared universe changed")
    checks, ledgers, inventory, terms, refs = [], [], [], [], defaultdict(set)
    digests = {}

    def save(symbol, x):
        digests[symbol] = r.acquire.save(symbol, x, PANEL)

    for symbol in ins.FX + ins.BULLION:
        save(symbol, r.fx.currency(symbol, r, True))
    for symbol, raw, _, _ in s.rates_books(checks):
        save(symbol, r.benchmarks.rates(symbol, raw, r, checks, True))
    for symbol in keys:
        if symbol in digests:
            continue
        if symbol == "CSI300":
            save(symbol, r.benchmarks.recent_china(r, checks))
        elif symbol in {"SX5E", "TOPIX", "NIFTY"}:
            save(symbol, r.cash.extend_index(symbol, r, checks, True))
        elif symbol == "KOSDAQ":
            save(symbol, r.cash.local_index(symbol, r, checks, True))
        else:
            s.write_market(
                symbol, s.exchange(symbol, checks), r.other_fetch.BARS, ledgers, inventory, refs, terms
            )
            save(symbol, read_panel(symbol, r.other_fetch.BARS))
    assert set(digests) == set(keys)
    emit("rolls", ledgers)
    emit("fx_dates", r.fx_sources.DIAGNOSTICS)
    emit("fx_clock_checks", r.fx_sources.ARCHIVE)
    emit("fx_exceptions", r.fx_sources.EVENTS)
    emit("cash_checks", checks)
    return digests


def read_panel(symbol, path=PANEL):
    return pd.read_csv(
        path / (symbol + ".csv"), parse_dates=["date"], index_col="date", float_precision="round_trip"
    )


def standardize(change, floor):
    normal = 1.2533 * change.abs().rolling(21, min_periods=21).mean().shift()
    return change / normal.clip(lower=floor), normal.lt(floor), normal.clip(lower=floor)


def daily(symbol, x, ins):
    """Include only honest NY closes. No London substitutes in an analytical denominator."""
    boundary = x.source.ne(x.source.shift()) | x.index.to_series().diff().dt.days.gt(7)
    if symbol in ins.FX:
        eligible = x.clock.eq("NY17") & x.fresh_clock.eq("NY17") & x.stale.eq(0)
        boundary |= ~eligible | ~eligible.shift(1, fill_value=False)
        grid = pd.bdate_range(x.index[0], x.index[-1])
        grid = grid[~(((grid.month == 1) & (grid.day == 1)) | ((grid.month == 12) & (grid.day == 25)))]
        boundary |= pd.Series(grid.get_indexer(x.index), index=x.index).diff().ne(1)
    else:
        eligible = pd.Series(True, index=x.index)
    if symbol in ins.RATES:
        move, floor, unit = x.close.diff(), 0.25, "yield bp"
    elif symbol in ins.FUTURES:
        move = 100 * x.close.diff() / x.front.shift().abs().clip(lower=1.0)
        floor, unit = 0.05, "% prior absolute front"
    else:
        move = 100 * np.log(x.close).diff()
        floor = 0.01 if symbol in ins.FX and symbol not in ins.MANAGED else 0.05
        unit = "log % in quoted direction"
    move = move.mask(boundary)
    z, clipped, normal = standardize(move, floor)
    return pd.DataFrame(
        dict(r=move, z=z, clipped=clipped, normal=normal, eligible=eligible, floor=floor, unit=unit),
        index=x.index,
    )


def costs():
    raw = pd.read_csv(io.BytesIO(blob(C31, "research/c31/markets/costs.csv")))
    base = raw.set_index("market")
    base.loc["510050"] = [0.25, "%", "AQR B1 + C43", "Assumed local ETF stress"]
    base.loc["K200"] = base.loc["KOSPI"]
    return base


def contextual_breadth(series):
    """Fraction of active markets with a big day. Last completed global information only."""
    calendar = pd.date_range("2000-01-01", "2026-12-25")
    out = pd.DataFrame(index=calendar)
    for cls, fields in series.items():
        z = pd.concat(fields, axis=1)
        share = z.abs().ge(2).where(z.notna()).mean(axis=1).dropna()
        # This is a lagged feature, never an invented close.
        out[cls] = share.astype(float).reindex(calendar).ffill(limit=4).shift()
    return out[CLASSES]


def quality(r, digests, vi_clocks, spots):
    ins = r.instruments
    clocks, coverage, segments, big = [], [], [], []
    cls_z = defaultdict(dict)
    fees = costs()
    for symbol, digest in digests.items():
        x = read_panel(symbol)
        assert sha((PANEL / (symbol + ".csv")).read_bytes()) == digest
        t = daily(symbol, x, ins)
        market_class = ins.category(symbol)
        # Deferred publication and uncertain generic cash times are excluded as predictors.
        z = t.z.copy()
        if market_class == "yield":
            z = z.where(x.source.str.startswith("Cboe_"))
        if symbol in ins.SHARED:
            cls_z[market_class][symbol] = z
        v = x.loc[t.eligible]
        row = dict(
            market=symbol,
            asset=market_class,
            shared=int(symbol in ins.SHARED),
            first=x.index.min().date(),
            last=x.index.max().date(),
            n=len(x),
            ohlc=len(x[OHLC].dropna()),
            accepted=len(v),
            accepted_ohlc=len(v[OHLC].dropna()),
            accepted_first=v.index.min().date(),
            accepted_last=v.index.max().date(),
            floor=t.floor.iloc[0],
            units=t.unit.iloc[0],
            floor_used=t.clipped.sum(),
            london_only=x.clock.eq("LON00_proxy").sum(),
            repeats=x.stale.sum(),
            early_close=x.clock.str.endswith("_last").sum(),
            z_early=t.z.loc[:"2018"].count(),
            z_late=t.z.loc["2019":].count(),
            sha256=digest,
        )
        coverage.append(row)
        for name, block in x.groupby("source"):
            segments.append(
                dict(
                    market=symbol,
                    source=name,
                    description=r.quality.provenance(symbol, name, r, {}),
                    first=block.index[0].date(),
                    last=block.index[-1].date(),
                    n=len(block),
                    ohlc=len(block[OHLC].dropna()),
                    accepted=t.eligible.loc[block.index].sum(),
                )
            )
        for clock, b in x.groupby("clock"):
            clocks.append(
                dict(
                    market=symbol,
                    clock=clock,
                    n=len(b),
                    accepted=t.eligible.loc[b.index].sum(),
                    **r.quality.clock_fields(clock),
                )
            )
        b = t.loc[t.z.abs() >= 2, ["z", "clipped"]].copy()
        big.append(b.assign(market=symbol, asset=market_class).reset_index())
    for k, wall in [("K200", "15:30 Asia/Seoul"), ("510050", "15:00 Asia/Shanghai")]:
        x = spots[k]
        clocks.append(dict(market=k, clock=wall, n=len(x), accepted=len(x), **r.quality.clock_fields(wall)))
        move = (100 * np.log(x.close).diff()).where(x.index.to_series().diff().dt.days.le(14))
        z, clip, _ = standardize(move, 0.05)
        coverage.append(
            dict(
                market=k,
                asset="equity",
                shared=0,
                first=x.index[0].date(),
                last=x.index[-1].date(),
                n=len(x),
                ohlc=len(x.dropna()),
                accepted=len(x),
                accepted_ohlc=len(x.dropna()),
                accepted_first=x.index[0].date(),
                accepted_last=x.index[-1].date(),
                floor=0.05,
                units="log %",
                floor_used=clip.sum(),
                z_early=z.loc[:"2018"].count(),
                z_late=z.loc["2019":].count(),
                sha256=sha(x.to_csv().encode()),
            )
        )
        big.append(
            pd.DataFrame(dict(z=z, clipped=clip, market=k, asset="equity")).loc[z.abs() >= 2].reset_index()
        )
    for k, (wall, n) in vi_clocks.items():
        clocks.append(dict(market=k + " (IV)", clock=wall, n=n, accepted=n, **r.quality.clock_fields(wall)))
    clock = pd.DataFrame(clocks)
    for p in ("jan", "jul"):
        clock[p + "_order"] = clock[p + "_minutes"].rank(method="dense").astype(int)
    emit("clocks", clock.sort_values(["jan_minutes", "market"]))
    emit("markets", coverage)
    emit("segments", segments)
    emit("big_days", pd.concat(big, ignore_index=True).sort_values(["date", "market"]))
    fee = fees.loc[[*digests, "510050", "K200"]].rename(columns={"cost": "rt_from_2003"}).reset_index()
    fee["rt_to_2002"] = 2 * fee.rt_from_2003
    emit("costs", fee)
    return contextual_breadth(cls_z)
