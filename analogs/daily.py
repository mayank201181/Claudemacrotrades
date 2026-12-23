"""Build the weekly public atlas. Raw inputs live outside the checkout."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from . import capex, fx, macro, markets, packed, paths, publish, rates, reference, summary


def collect(cache, now, *, offline=False, previous=None):
    from . import credit

    rows = {}
    for module in (markets, rates, fx, reference, credit):
        options = {"previous": previous, "skip": reference.PAIRS} if module is fx else {}
        current = module.collect(cache, now, offline=offline, **options)
        if rows.keys() & current.keys():
            raise ValueError("Duplicate asset ID")
        rows.update(current)
        print(f"{module.__name__}: {sum(bool(len(r['series'])) for r in current.values())}/{len(current)} histories",
              flush=True)
    return rows


def clock(symbol):
    """Share one expected-close schedule across symbols on the same clock."""
    if symbol in markets.MARKETS:
        return markets.MARKETS[symbol][1], markets.expected
    if symbol in fx.PAIRS:
        return "FX", lambda _, stamp: fx.expected_dates(stamp)
    if symbol in publish.CREDIT:
        from . import credit
        return "OAS", credit.expected
    return "R"+symbol[:2], rates.expected


def timetable(symbol, now, expected, days=35):
    """Find changes in the latest completed date, to the minute, in UTC.

    This ages a weekly file on the phone even when the next refresh fails.
    Venue calendars and DST transitions come from the input adapters.
    """
    result = [[int(now.timestamp()), expected(symbol, now)]]
    start = int(now.timestamp())//60
    for t in range(start+720, start+days*1440+1, 720):
        target = expected(symbol, pd.Timestamp(t, unit="m", tz="UTC"))
        if target == result[-1][1]:
            continue
        lo, hi = t-720, t
        while hi-lo > 1:
            mid = (lo+hi)//2
            if expected(symbol, pd.Timestamp(mid, unit="m", tz="UTC")) == target:
                hi = mid
            else:
                lo = mid
        result.append([hi*60, target])
    return result


def withhold_receding(rows, previous):
    """Leave out a market whose source lost closes already published, and say why.

    One provider gap should not stop the other markets from refreshing. The six
    basket legs feed the shared pages, so they still fail closed in verify().
    """
    if previous is None:
        return rows
    old, result = publish.last_published(previous), {}
    for symbol, row in rows.items():
        x = row["series"].dropna()
        if symbol in old and symbol not in paths.BASKET and (
                not len(x) or x.index[-1] < pd.Timestamp(old[symbol])):
            ends = f"now ends {x.index[-1].date().isoformat()}" if len(x) else "returned no history"
            row = {**row, "series": row["series"].iloc[:0], "previous_last": old[symbol],
                   "issue": row.get("issue") if not len(x) and row.get("issue") else
                   f"Withheld: the source {ends}, before the {old[symbol]} close already shown"}
            print(f"{symbol} withheld: source {ends}, previously {old[symbol]}")
        result[symbol] = row
    return result


def prepare(rows, now):
    """Generate only derived display paths, never the downloaded panel."""
    universe, books, clocks, series = [], {}, {}, {}
    for symbol, row in sorted(rows.items()):
        if not publish.SYMBOL.fullmatch(symbol):
            raise ValueError("Unsafe asset ID")
        k, due = clock(symbol)
        if k not in clocks:
            clocks[k] = timetable(symbol, now, due)
        if clocks[k][0][1] != row["expected"]:
            raise ValueError(f"{symbol} session clock mismatch")
        x = row["series"].dropna().rename(symbol)
        if len(x) and x.index[-1] > pd.Timestamp(row["expected"]):
            raise ValueError(f"{symbol} beyond completed close")
        series[symbol] = x
    for symbol in [*series, "BASKET"]:
        if symbol == "BASKET":
            group = paths.BASKET
            frame = pd.DataFrame({s: series[s] for s in group}).dropna()
            row = dict(name="Six markets · common sessions", group="Basket",
                       expected=rows["SPX"]["expected"], source=" · ".join(group))
            venue = clock("SPX")[0]
        else:
            group = (symbol,)
            frame = series[symbol].to_frame()
            row = rows[symbol]
            venue = clock(symbol)[0]
        project = symbol in publish.CREDIT
        item = dict(symbol=symbol, name=row["name"], group=row["group"], source=row["source"],
                    expected=row["expected"], clock=venue, n=len(frame), projected=project)
        if "native_last" in row:
            item.update(native_last=row["native_last"], native_n=row["native_n"])
        if "previous_last" in row:
            item["previous_last"] = row["previous_last"]
        if len(frame):
            item.update(first=frame.index[0].date().isoformat(), last=frame.index[-1].date().isoformat())
        view = paths.daily(frame, {s: rows[s]["unit"] for s in group},
                           spx=series["SPX"] if project else None)
        if view:
            if not project and symbol != "BASKET":
                view = packed.compact(view, series[symbol])
            books[symbol] = view
            item["windows"] = list(view["groups"])
        else:
            item["issue"] = row.get("issue") or "No continuous, non-overlapping comparison"
        universe.append(item)
    return universe, books, clocks, {k: v for k, v in series.items() if len(v) and k not in publish.CREDIT}


def generate(rows, now, cache, *, offline=False):
    universe, books, clocks, series = prepare(rows, now)
    macro_pages = macro.pages(series, now, cache, offline=offline)
    capex_pages = capex.pages(series, now, cache, offline=offline)
    series["PAPER_BILL"] = macro.paper_bill(now, cache, offline=offline)
    report, cases = summary.build(series, now)
    return publish.build(now, universe, books, clocks, report,
                         {"cases": cases, "macro": macro_pages, "capex": capex_pages})


def run(cache, destination, now, *, offline=False, previous=None):
    cache, destination = Path(cache).resolve(), Path(destination).resolve()
    if cache.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep inputs outside the checkout")
    if cache.is_relative_to(destination) or destination.is_relative_to(cache):
        raise ValueError("Publication and raw cache must be separate")
    if destination.exists():
        raise ValueError("Choose a new, empty destination path")
    now = pd.Timestamp(now).tz_convert("UTC").floor("s")
    if now > pd.Timestamp.now(tz="UTC"):
        raise ValueError("The cutoff is in the future")
    prior = json.loads(Path(previous).read_text()) if previous else None
    rows = withhold_receding(collect(cache, now, offline=offline, previous=prior), prior)
    files = generate(rows, now, cache, offline=offline)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".analogs-", dir=destination.parent) as tmp:
        folder = Path(tmp)/"ready"
        for name, body in files.items():
            file = folder/name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(body)
        publish.verify(folder, prior)
        folder.rename(destination)
    print(f"Verified {len(files)} files · {sum(map(len, files.values())):,} bytes · {now.isoformat()}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", required=True, type=Path, help="Private working directory")
    p.add_argument("--out", required=True, type=Path, help="New publication directory")
    p.add_argument("--previous", type=Path, help="Previous public index.json")
    p.add_argument("--as-of", type=pd.Timestamp, default=pd.Timestamp.now(tz="UTC"))
    p.add_argument("--offline", action="store_true", help="Replay a captured public response set")
    args = p.parse_args()
    run(args.cache, args.out, args.as_of, offline=args.offline, previous=args.previous)


if __name__ == "__main__":
    main()
