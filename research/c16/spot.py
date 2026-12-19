"""Reproduce the public Vol alert check. Keep CACHE and OUT outside the repository.

python -m research.c16.spot --publication VOL_DATA --cache CACHE --out OUT --fetch --find-five

VOL_DATA is an unpacked public vol-data edition, used to select the cutoff and
cross-check overlapping marks. Yahoo Finance supplies unadjusted spot bars
and the named Cboe indices. No private archive, interpolated tenor or proxy
underlier. The replay is a subset with different available history lengths.
"""
from __future__ import annotations

import argparse
import csv
from datetime import UTC, date, datetime, time, timedelta
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from vol import attention, audit, cboe, daily, engine, publish, source_bars, sources, views

SEED = 20261218  # Deterministic check. The engine retains its own established resampling seed.
NATIVE = [i for i in cboe.INDICES if i.sessions]
SYMBOLS = sorted({i.symbol for i in NATIVE})


def check_reference(publication, index):
    """Compare every completed scanner input with the actual published Vol tables, including FX."""
    assets = {m["symbol"]: json.loads((publication / "assets" / (m["symbol"] + ".json")).read_bytes())
              for m in index["universe"]}
    for tenor in engine.TENORS:
        snap = json.loads((publication / "snap" / f"{tenor}.json").read_bytes())
        assert snap["build_id"] == index["build_id"]
        seen = set()
        vega = gamma = 0
        for values in audit.decode(snap, views.SNAP_COLS, 2 * len(assets)):
            row = dict(zip(views.SNAP_COLS, values, strict=True))
            if row["mark"] != "completed":
                continue
            symbol = row["symbol"]
            assert symbol not in seen and assets[symbol]["build_id"] == index["build_id"]
            seen.add(symbol)
            d = assets[symbol]["tenors"][str(tenor)]
            cur = d["current"]
            assert row["iv_status"] == d["iv_info"]["status"] and row["iv_date"] == cur["iv_date"]
            for metric in (("iv", "ratio") if tenor in (5, 21) else ("iv",)):
                pos = snap["fields"].index(metric)
                assert cur[metric] == row["values"][pos]
                for i, look in enumerate(snap["histories"]):
                    rank = d["percentiles"][metric][look]
                    assert (rank["p"], rank["n"]) == (row["ranks"][i][pos], row["counts"][i][pos])
            vega += cur["iv"] is not None
            if tenor in (5, 21) and cur["ratio"] is not None:
                assert d["hits"]["basis"] == "IV" and cur["range"] > 0
                # Both factors and the breakeven are already rounded to eight places.
                tolerance = 1e-8 * (1 + cur["range"] + cur["ratio"])
                assert abs(cur["ratio"] * cur["range"] - d["hits"]["breakeven"]) <= tolerance
                gamma += 1
        assert seen == set(assets)
        print(publish.MATURITY[tenor], "completed assets", len(seen), "IV marks", vega, "Gamma inputs", gamma)


def fetch(root, cutoff):
    for folder, symbol, ticker, start in [
        *(("vol", s, sources.MARKETS[s][1], source_bars.START) for s in SYMBOLS),
        *(("iv", i.ticker, "^" + i.ticker, date(1990, 1, 1)) for i in NATIVE),
    ]:
        try:
            bars, _ = source_bars.yahoo(symbol, ticker, start, cutoff)
            if bars:
                sources.write_bars(root / folder, symbol, bars)
                print(ticker, len(bars), max(bars), flush=True)
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            print("Unavailable", ticker, type(exc).__name__)


def read(path):
    if not path.exists():
        return {}
    with path.open(newline="") as f:
        return {row["date"]: float(row["close"]) for row in csv.DictReader(f)}


def prepare(cache, temp, publication):
    # Adapt public index closes to the existing Cboe parser in an ephemeral
    # cache. The indices are quoted in hundredths of a vol point.
    target = temp / "vol/iv/cboe"
    target.mkdir(parents=True)
    matched = 0
    for spec in NATIVE:
        history = read(cache / "iv/ohlc" / f"{spec.ticker}.csv")
        if not history:
            print("No IV", spec.ticker)
            continue
        with gzip.open(target / f"{spec.ticker}.csv.gz", "wt") as f:
            writer = csv.writer(f)
            writer.writerow(["DATE", "CLOSE"])
            for day, value in history.items():
                writer.writerow([date.fromisoformat(day).strftime("%m/%d/%Y"), f"{value:.2f}"])
        asset = json.loads((publication / "assets" / f"{spec.symbol}.json").read_bytes())
        cur = asset["tenors"][str(spec.sessions)]["current"]
        mark = cur.get("iv_date")
        if mark in history:
            assert round(history[mark], 2) == cur["iv"], spec.ticker
            matched += 1
        print(spec.ticker, "N", len(history), "published", mark, "Yahoo through", max(history))
    print("Matched published IV on its own dated observation", matched, "/", len(NATIVE))


def replay(cache, temp, dest, day):
    stamp = day.isoformat()
    clock = datetime.combine(day + timedelta(days=1), time(), UTC)
    marks, coverage = cboe.fetch(temp, stamp, refresh=False)
    quotes = publish.cboe_rows(marks, coverage)
    for r in quotes:
        r["provider"] += " via Yahoo Finance"
    metadata = []
    for symbol in SYMBOLS:
        bars = read(cache / "vol/ohlc" / f"{symbol}.csv")
        dates = sorted(d for d in bars if d <= stamp)
        if dates:
            metadata.append(dict(sources.spec(symbol), provider="Yahoo Finance", status="ok",
                                 fixing="Unadjusted daily close on exchange date",
                                 range_source="Unadjusted daily high and low",
                                 first_date=dates[0], stale=dates[-1] != stamp, rows=len(dates)))
    stage = dest / stamp
    stage.mkdir(parents=True, exist_ok=False)
    samples = {}
    result = engine.build(cache / "vol", metadata, quotes, stamp, stage, attention_samples=samples,
                          known_on=clock.date().isoformat(), now_utc=clock, workers=3)
    universe, counts, brief = publish.brief_and_coverage(stage, metadata, result, stamp)
    index = dict(schema=1, as_of=stamp, universe=universe, coverage=counts, dtcc={},
                 cboe=publish.public_cboe(coverage), brief=brief, **views.write_views(stage, metadata, result))
    daily.generation(stage, index, brief)
    begin = monotonic()
    doc = attention.build(stage, samples, now=clock)
    engine.dump(stage / "attention.json", doc)
    audit.attention_report(stage / "attention.json", json.loads((stage / "vol.json").read_bytes()))
    print(stamp, "scanner seconds", round(monotonic() - begin, 3), "alerts", doc["count"],
          "other windows", {k: v["count"] for k, v in doc["lookbacks"].items()}, flush=True)
    audit.audit(stage)
    for rank, r in enumerate(doc["rows"][:5], 1):
        print(rank, r["label"], r["obs_date"], r["signal"], r["score"], r["pctl"], r["reason"],
              {k: r["x"].get(k) for k in ("value", "straddle", "range")}, flush=True)
    return sum(not r["stale"] for r in doc["rows"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("publication", "cache", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--find-five", action="store_true", help="Also test the latest session with five live alerts")
    args = parser.parse_args()
    index = json.loads((args.publication / "vol.json").read_bytes())
    cutoff = date.fromisoformat(index["as_of"])
    print("Reference", index["build_id"], cutoff, "seed", SEED)
    check_reference(args.publication, index)
    if args.fetch:
        fetch(args.cache, cutoff)
    with TemporaryDirectory() as tmp:
        temp = Path(tmp)
        prepare(args.cache, temp, args.publication)
        dates = sorted((date.fromisoformat(d) for d in read(args.cache / "vol/ohlc/SPX.csv")
                        if d <= str(cutoff)), reverse=True)
        assert dates and dates[0] == cutoff
        for day in dates[:63]:
            if replay(args.cache, temp, args.out, day) >= 5 or not args.find_five:
                return
        raise ValueError("Fewer than five live alerts on every date checked")


if __name__ == "__main__":
    main()
