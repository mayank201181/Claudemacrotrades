"""Recover C08 cash dates and a private close panel. No event scoring.

Run with --work outside Git and --fetch, then --replay on the retained responses.
Requires the pinned C08 and analogs-data Git objects. The seven refreshed daily
histories without an exact C08 OHLC fingerprint have a second Yahoo endpoint
check. Their session calendars are determined by C04 plus the C08 count and
end date. No synthetic session enters the panel.

Dates are hashed as ISO dates with LF terminators. close_sha256 hashes a two
column CSV (date,close). The frame hash includes high, low, close and availability
using C08's serializer. raw_set_sha256 covers a sorted compact JSON list of
[URL, payload SHA-256] pairs. For Nikkei the individual monthly HTML responses
enter that hash and are omitted from the displayed URL and file hash lists.
Retain the first capture for exact replay. Intraday metadata rolls off and
publishers can revise historical data. The published date and close digests
must still match on replay, even when transport or OHLC metadata change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
C08 = "8846f188b0bd13b90871bacee41f002330182bb3"
CUT = pd.Timestamp("2026-12-16")
REFRESHED = {"NDX", "FTSE", "BOVESPA", "KLSE", "TSX", "FTSEMIB", "OMX30"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(work):
    if REPO in (work, *work.parents):
        raise ValueError("Use a private cache outside the checkout")
    root = work / "cash/research/c08"
    root.mkdir(parents=True, exist_ok=True)
    for file in ("markets.py", "rates_extra.py", "snapshots.py", "revisions.json", "markets_coverage.csv"):
        data = subprocess.check_output(["git", "show", f"{C08}:research/c08/{file}"], cwd=REPO)
        path = root / file
        if not path.exists():
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"Wrong C08 version of {file}")
    sys.path[:0] = [str(root.parents[1]), str(REPO)]
    from research.c08 import markets as m
    if m.HERE != root or m.END != CUT:
        raise RuntimeError("Run cash_inputs.py as a separate process")
    m.RAW = work / "cash"
    m.snapshots.REPO = REPO
    m.OTHER = ("VIX", "GOLD", "COPPER")
    m.cash.MARKETS["SP500TR"] = ("^SP500TR", "US", "I", "S&P 500 Total Return")
    return m


def frame_hash(m, key, frame):
    available = m.known_dates(key, frame.index)
    table = frame.assign(available=available).rename_axis("date")
    return sha(table.to_csv(date_format="%Y-%m-%d", lineterminator="\n").encode())


def restored_frame(m, store, symbol, daily, target):
    """Accept a restored last row only against C08's full-frame fingerprint."""
    frame = daily.copy()
    if frame_hash(m, symbol, frame) == target.sha256:
        return frame, "daily"
    if frame.high.count() == target.high_low_n + 1:
        # A previously absent candle can now have an intraday range.
        frame.loc[target["last"], ["high", "low"]] = np.nan
        if frame_hash(m, symbol, frame) == target.sha256:
            return frame, "C08 last range absent"
    if "1m" in target.feed:
        # Some charts now carry the next session. Check both native captures
        # and use only a representation that reproduces the complete C08 file.
        candidates = []
        for interval in ("1m", "5m"):
            bars, meta, seen = m.cash._chart(store, symbol, m.CLOCK, interval)
            stamp = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC")
            day = stamp.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
            if stamp > seen or not (bars.index.normalize() == m.END).any():
                raise ValueError(f"Undated terminal comparison for {symbol}")
            if day == m.END and symbol != "GOLD":
                candidates.append({"last": meta["regularMarketPrice"]})
            else:
                fields = {"previous": meta["previousClose"]}
                if "fulldayPrice" in meta and "fulldayChange" in meta:
                    diff = meta["fulldayPrice"] - meta["fulldayChange"]
                    fields.update(implied=diff, published_precision=round(diff, meta["priceHint"]))
                candidates.append(fields)
        left, right = candidates
        for name, value in left.items():
            if name not in right or not np.isclose(value, right[name], rtol=1e-6):
                continue
            frame.loc[m.END, "close"] = value
            if frame_hash(m, symbol, frame) == target.sha256:
                if symbol == "NZX50":
                    # C08 used this five-day endpoint. The later daily bar
                    # disagrees. Keep it only to reproduce the frozen study.
                    if (not np.isclose(value, daily.at["2026-12-14", "close"], rtol=1e-5)
                            or np.isclose(value, daily.at[m.END, "close"], rtol=1e-5)):
                        raise ValueError("Changed New Zealand endpoint discrepancy")
                    return frame, "C08 stale terminal field matches 14 Dec within 0.1 bp"
                return frame, "C08 paired intraday fields"
    raise ValueError(f"Cannot recover C08 frame for {symbol}")


def checked_refresh(m, store, symbol, frame, target):
    """Validate date support separately from a changed high/low/close hash."""
    reference = m.reference(symbol)
    expected_count = int(target.c04_agree_common.split("/")[1])
    tail = pd.bdate_range(reference.index[-1] + pd.Timedelta(days=1), target["last"])
    # All of C04 is required by the reported overlap. All possible subsequent
    # weekdays are required by the total. Check actual dates, never reindex.
    if (len(reference) != expected_count or not frame.index.equals(reference.index.append(tail))
            or frame.high.count() != target.high_low_n):
        raise ValueError(f"Unverified C08 calendar for {symbol}")

    class Check(m.Captures):
        def get(self, key, url):
            return store.get("check/" + key, url.replace("query1.finance.", "query2.finance."))

    observed = m.cash._clean(m.cash._chart(Check(), symbol, m.CLOCK)[0], symbol)
    pd.testing.assert_series_equal(frame.close, observed.close.loc[:target["last"]],
                                   check_exact=True, check_names=False)
    return "C04 plus all tail sessions. Both Yahoo hosts agree. C08 frame differs"


def receipt(symbol, x, store, *, check, overlap="", frame="", expected=""):
    if (x.empty or not x.index.is_unique or not x.index.is_monotonic_increasing or x.index.hasnans
            or not np.isfinite(x).all() or (not symbol.startswith("US") and not x.gt(0).all())):
        raise ValueError(f"Invalid history for {symbol}")
    raw = sorted((v["url"], v["sha256"]) for v in store.receipts.values())
    if not raw:
        raise ValueError(f"Missing market receipts for {symbol}")
    shown = [(url, digest) for url, digest in raw if "nkave/statistics/dataload?" not in url]
    close = x.rename("close").rename_axis("date").to_csv(date_format="%Y-%m-%d", lineterminator="\n")
    age = (CUT - x.index[-1]).days
    if age < 0:
        raise ValueError(f"Past study cut for {symbol}")
    status = f"stale by {age} days" if age else "at cut"
    if symbol == "NZX50":
        status = "stale by 2 days on C08 terminal field"
    return dict(instrument=symbol, first=x.index[0].date(), last=x.index[-1].date(), n=len(x),
                status=status, check=check, c04_agree_common=overlap,
                dates_sha256=sha(x.index.strftime("%Y-%m-%d\n").str.cat().encode()),
                close_sha256=sha(close.encode()), frame_sha256=frame, c08_frame_sha256=expected,
                exact_c08_frame=int(frame == expected) if expected else "", raw_files=len(raw),
                raw_set_sha256=sha(json.dumps(raw, separators=(",", ":")).encode()),
                urls="|".join(url for url, _ in shown), raw_sha256="|".join(digest for _, digest in shown))


def build(m, fetch):
    cover = pd.read_csv(m.HERE / "markets_coverage.csv", index_col="instrument",
                        parse_dates=["first", "last"], keep_default_na=False)
    store = m.Captures(fetch)
    panel, sources = {}, []
    us = m.rates._us(store.read, m.END.date())
    for tenor, values in us.items():
        symbol = f"US{tenor}Y"
        x = values.loc[:m.END]
        good, total, _ = m.check_overlap(x, m.reference(symbol), bp=True)
        frame = expected = ""
        if symbol in cover.index:
            frame = frame_hash(m, symbol, x.rename("close").to_frame().reindex(columns=m.COLUMNS))
            expected = cover.at[symbol, "sha256"]
            if frame != expected:
                raise ValueError(f"C08 rate history changed for {symbol}")
        panel[symbol] = x
        sources.append(receipt(symbol, x, store, check="H.15 then Treasury par", overlap=f"{good}/{total}",
                               frame=frame, expected=expected))
    store.receipts.clear()
    for symbol, data, _, _, match in m.market_prices(store):
        target = cover.loc[symbol]
        daily = data.loc[:target["last"]]
        if (len(daily) != target.n or daily.index[0] != target["first"] or daily.index[-1] != target["last"]
                or daily.index.to_series().diff().dt.days.max() != target.longest_gap_days
                or match != target.c04_agree_common):
            raise ValueError(f"Changed C08 support for {symbol}")
        if symbol in REFRESHED:
            frame = daily
            check = checked_refresh(m, store, symbol, frame, target)
        else:
            frame, check = restored_frame(m, store, symbol, daily, target)
        panel[symbol] = frame.close
        sources.append(receipt(symbol, frame.close, store, check=check, overlap=match,
                               frame=frame_hash(m, symbol, frame), expected=target.sha256))
        store.receipts.clear()
    for symbol in ("RUT", "SPXEW", "SP500TR"):
        x = m.chart(store, symbol)[0].close
        if symbol == "SP500TR":
            index = panel["SPX"].loc[x.index.min():x.index.max()].index
            if not x.index.equals(index):
                raise ValueError("Total return and price index sessions differ")
            gap = (x.pct_change() - panel["SPX"].loc[index].pct_change()).abs()
            if list(gap[gap > .01].index.strftime("%Y-%m-%d")) != ["1990-01-24", "1990-01-25"]:
                raise ValueError("Changed total return discrepancy history")
            check = "Price index session match. Daily return gap over 1 pp on 24 and 25 Jan 1990"
            match = ""
        else:
            good, total, _ = m.check_overlap(x, m.reference(symbol))
            check, match = "Daily index and C04 overlap", f"{good}/{total}"
        panel[symbol] = x
        sources.append(receipt(symbol, x, store, check=check, overlap=match))
        store.receipts.clear()
    return pd.DataFrame(panel).sort_index().rename_axis("date"), pd.DataFrame(sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    panel, sources = build(stage(work), args.fetch)
    reference = Path(__file__).with_name("cash_sources.csv")
    if reference.exists():
        frozen = pd.read_csv(reference, index_col="instrument")
        keys = ["dates_sha256", "close_sha256"]
        pd.testing.assert_frame_equal(frozen[keys], sources.set_index("instrument")[keys])
    folder = work / "inputs"
    folder.mkdir(exist_ok=True, parents=True)
    pending = folder / "cash.pending"
    panel.to_csv(pending, lineterminator="\n")
    restored = pd.read_csv(pending, index_col="date", parse_dates=["date"], float_precision="round_trip")
    pd.testing.assert_frame_equal(panel, restored, check_exact=True)
    sources.to_csv(work / "cash/cash_sources.csv", index=False, lineterminator="\n")
    pending.replace(folder / "cash.csv")
    print("Cash series", len(sources), "exact C08 frames", int(sources.exact_c08_frame.eq(1).sum()))


if __name__ == "__main__":
    main()
