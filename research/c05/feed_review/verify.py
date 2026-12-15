"""Replay cash-index revisions and check exact slope ranks and the Brent venue offline."""
import argparse
import gzip
import importlib.util
import json
from bisect import bisect_left, bisect_right, insort
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from technicals import data, feeds, signals
from technicals.publish import load_frames


def raw(native, symbol):
    files = (native / "raw" / "yahoo_day" / symbol).glob("*.json.gz")
    latest = max(files, key=lambda path: int(path.with_suffix("").with_suffix(".fetched").read_text()))
    observed = pd.Timestamp(int(latest.with_suffix("").with_suffix(".fetched").read_text()), unit="s", tz="UTC")
    meta = json.loads(gzip.decompress(latest.read_bytes()))["chart"]["result"][0]["meta"]
    assert feeds.yahoo_ticker(symbol) == meta["symbol"]
    return meta, observed


def cash(native, symbol, late):
    """Apply the observed null mask to a prior, known-complete session and test revisions."""
    meta, observed = raw(native, symbol)
    target = data.clock(symbol, late)[0]
    df, zone = feeds.yahoo_frame(symbol, native, False)
    holes = df.loc[target, feeds.OHLC].isna()
    assert holes.any()
    complete = df.loc[:target].dropna(subset=feeds.OHLC)
    last = complete.index[-1]
    at = last.tz_localize("UTC") + pd.Timedelta(hours=22)
    assert last < target and last == data.clock(symbol, at)[0]
    new = df.loc[:last].copy()
    with (TemporaryDirectory() as scratch, patch.object(feeds, "fetch_yahoo", lambda *a: None),
          patch.object(feeds, "verified_last_close", lambda *a, **kw: None),
          patch.object(feeds, "yahoo_frame", lambda *a: (new.copy(), zone))):
        root = Path(scratch)
        first, _ = data.get(symbol, root, at, "refresh")
        assert first["status"] == "fresh"
        data.atomic_csv(pd.DataFrame([first]), root / "coverage.csv")
        file = root / "bars" / f"{symbol}.csv"
        initial = file.read_bytes()
        new.loc[last, holes[holes].index] = float("nan")
        later = at + pd.Timedelta(minutes=30)
        with patch.object(feeds, "previous_cash_bar", lambda *args: False):
            missed, _ = data.get(symbol, root, later, "refresh")
            assert missed["status"] == "stale" and missed["last"] < first["last"]
        file.write_bytes(initial)
        second, _ = data.get(symbol, root, later, "refresh")
        assert second["status"] == "fresh" and "prior completed" in second["reason"]
        assert initial == file.read_bytes()
        conflict = new.copy()
        conflict.loc[last, "high"] = df.at[last, "high"] * 1.001
        assert not feeds.previous_cash_bar(symbol, root, last, conflict)
        new.loc[last, feeds.OHLC] = df.loc[last, feeds.OHLC]
        new.at[last, "close"] = new.at[last, "low"]
        revised, _ = data.get(symbol, root, at + pd.Timedelta(minutes=45), "refresh")
        assert revised["status"] == "fresh" and "prior completed" not in revised["reason"]
        assert initial != file.read_bytes()
    return dict(symbol=meta["symbol"], public_target=str(target.date()), public_probe=observed.isoformat(),
                missing_fields=list(holes[holes].index), masked_prior_session=str(last.date()),
                without_guard=missed["last"], with_guard=second["last"],
                byte_identical=True, conflict_rejected=True, complete_revision_accepted=True)


def rational_ranks(values, count):
    """Use exact integer pairwise differences, rational ordering and midranks."""
    assert (values.round().sub(values).abs() < 1e-8).all()
    bp = values.round().astype(int).tolist()
    sample, active, ranks = [], [], {}
    for end in range(20, len(bp) + 1):
        x = bp[end - 20:end]
        total = sum(x)
        # Sum of squared pairwise distances divided by the squared total is
        # proportional to squared bandwidth. A zero total has no ratio.
        width = Fraction(sum((a-b)**2 for i, a in enumerate(x) for b in x[:i]), total**2) if total else None
        sample.append(width)
        if width is not None:
            insort(active, width)
        if len(sample) > count:
            gone = sample[-count-1]
            if gone is not None:
                active.pop(bisect_left(active, gone))
        if len(active) == count:
            ranks[values.index[end - 1]] = 50 * (bisect_left(active, width) + bisect_right(active, width) + 1) / count
    return pd.Series(ranks)


def compare_ranks(baseline, frame, tf):
    old, old_flags = baseline.compute(frame, tf)
    new, new_flags = signals.compute(frame, tf)
    pd.testing.assert_frame_equal(old_flags, new_flags)
    pd.testing.assert_frame_equal(old.drop(columns="bb_pct"), new.drop(columns="bb_pct"))
    pd.testing.assert_series_equal(old.bb_pct.isna(), new.bb_pct.isna())
    width = 250 if tf == "D" else 52
    exact = rational_ranks(frame.close, width)
    errors = old.bb_pct.loc[exact.index].sub(exact).abs()
    after = new.bb_pct.loc[exact.index].sub(exact).abs()
    assert after.notna().all() and after.max() < 1e-10
    changes = old.bb_pct.sub(new.bb_pct).abs()
    switched = new.bb_pct.le(10) != old.bb_pct.le(10)
    assert not switched.any()
    return dict(rows=len(frame), exact_windows=len(exact), zero_sum_windows=len(frame)-19-width+1-len(exact),
                exact_mismatches_early=int(errors.gt(1e-10).sum()), exact_mismatches_patched=0,
                rank_changes=int(changes.gt(1e-10).sum()), max_pp_change=round(float(changes.max()), 5),
                recent_rank_changes=int(changes.tail(60).gt(1e-10).sum()),
                recent_dates=[str(i.date()) for i in changes.tail(60)[changes.tail(60).gt(1e-10)].index],
                cutoff_crossings=0, altered_flag_rows=0)


def venue(native, coverage, start, year):
    result = {}
    for s in ("BRENT", "WTI", "DXY"):
        meta, _ = raw(native, s)
        result[s] = dict(symbol=meta["symbol"], exchange=meta["exchangeName"],
                         venue=meta["fullExchangeName"], weekly=data.WEEK_CALENDARS[s])
    assert result["BRENT"]["exchange"] == result["WTI"]["exchange"] == "NYM"
    assert result["BRENT"]["weekly"] == result["WTI"]["weekly"] == "CMES"
    assert result["DXY"]["weekly"] == "ICE"
    days = data.scheduled_dates("ICE", start, year).symmetric_difference(data.scheduled_dates("CMES", start, year))
    frames = load_frames(native, coverage["BRENT"])
    with patch.dict(data.WEEK_CALENDARS, {"BRENT": "ICE"}):
        old = load_frames(native, coverage["BRENT"])["W"]
    pd.testing.assert_frame_equal(frames["W"], old)
    return dict(listings=result, calendar_years=[start, year], different_days=[str(d.date()) for d in days],
                brent_sample_start=str(frames["D"].index[0].date()), weeks=len(old), different_brent_weeks=0)


def recopy(native, prior, s, row):
    """Measure the sensitivity to an extra CSV serialization used by the 60-session audit."""
    df = pd.read_csv(native.parent / "tech" / (s + ".csv"), index_col="date", parse_dates=["date"])
    df.attrs.update(asset=s, asset_class=row["asset_class"])
    frames = {"D": df, "W": data.weekly_bars(df, row["last_week"])}
    changes = {}
    for tf, frame in frames.items():
        frame.attrs.update(df.attrs)
        before = prior.compute(frame, tf)[0].bb_pct.tail(60)
        after = signals.compute(frame, tf)[0].bb_pct.tail(60)
        changes[f"{s} {tf}"] = [str(d.date()) for d in before.index[before.sub(after).abs().gt(1e-10)]]
    return changes


def main(native, baseline, ledger, output):
    receipt = json.loads(ledger.read_text())
    at = pd.Timestamp(receipt["late"]["snapshot_utc"])
    coverage = pd.read_csv(native / "acquired.csv", dtype=str, keep_default_na=False)
    coverage = {r["asset"]: r for r in coverage.to_dict("records")}
    spec = importlib.util.spec_from_file_location("technicals.baseline_signals", baseline / "technicals/signals.py")
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    rows, copied = {}, {}
    for s in sorted(feeds.SLOPES):
        copied.update(recopy(native, prior, s, coverage[s]))
        for tf, frame in load_frames(native, coverage[s]).items():
            rows[f"{s} {tf}"] = compare_ranks(prior, frame, tf)
    start = min(pd.Timestamp(coverage[s]["first"]).year for s in feeds.SLOPES)
    totals = {key: sum(item[key] for item in rows.values()) for key in next(iter(rows.values()))
              if key not in ("max_pp_change", "recent_dates")}
    totals.update(max_pp_change=max(item["max_pp_change"] for item in rows.values()),
                  recent_rank_changes_reserialized=sum(map(len, copied.values())))
    report = dict(seed=20261215, treasury=rows, totals=totals, recent_reserialized=copied,
                  calendars=venue(native, coverage, start, at.year),
                  cash={s: cash(native, s, at) for s in receipt["date_regressions"]})
    output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native", type=Path)
    p.add_argument("baseline", type=Path)
    p.add_argument("ledger", type=Path)
    p.add_argument("output", type=Path)
    main(**vars(p.parse_args()))
