"""Independent checks of the direct FX gap audit and the partial KRW comparison.

Run after the broad scan with WORK and PHASE as positional arguments. The
only file written is WORK/fx_continuity_checks.csv. No network is required.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
import gzip
import json
from pathlib import Path
from statistics import correlation
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd


WIDTHS = np.arange(5, 757)
METHODS = ("vol", "shape", "dtw")
NY = ZoneInfo("America/New_York")
WEEK = timedelta(days=7)


def inventory(work):
    for folder, name in (("core", "fx"), ("wide", "extended_fx")):
        for r in pd.read_csv(work / folder / f"coverage_{name}.csv").itertuples(index=False):
            yield folder, r


def tape(work, folder, row):
    if not row.n:
        return pd.Series(index=pd.DatetimeIndex([]), dtype=float)
    path = work / folder / "bars" / (row.asset + ".csv")
    assert sha256(path.read_bytes()).hexdigest() == row.bars_sha256, row.asset
    data = pd.read_csv(path, parse_dates=["date"], float_precision="round_trip")
    assert data.date.is_unique and data.date.is_monotonic_increasing and len(data) == row.n
    local = pd.to_datetime(data.cut_utc, utc=True, format="ISO8601").dt.tz_convert(NY)
    assert (local.dt.tz_localize(None) == data.date + pd.Timedelta(hours=17)).all()
    return data.set_index("date").close


def check_support(work, phase):
    """Sum disjoint eligible intervals instead of calculating a maximum width per endpoint."""
    pairs = pd.read_csv(phase / "fx_continuity.csv").set_index("asset", verify_integrity=True)
    grid = pd.read_csv(phase / "fx_continuity_windows.csv.gz")
    sources = list(inventory(work))
    assert len(sources) == len(pairs) == len({r.asset for _, r in sources})
    assert set(grid.asset) == set(pairs.index) == {r.asset for _, r in sources}
    assert len(grid) == len(pairs) * len(WIDTHS)
    k = np.maximum(60, WIDTHS)
    for folder, row in sources:
        name = row.asset
        rec = pairs.loc[name]
        counts = grid.loc[grid.asset == name].sort_values("window")
        np.testing.assert_array_equal(counts.window, WIDTHS)
        close = tape(work, folder, row)
        assert rec.n == len(close) and rec.mondays == (close.index.weekday == 0).sum(), name
        if not len(close):
            assert (counts.drop(columns=["asset", "window"]) == 0).all().all()
            continue
        assert rec["last"] == row.last and rec.stale_days == row.stale_days
        t = len(close)-1
        days = close.index.to_numpy(dtype="datetime64[D]")
        group = np.r_[0, np.cumsum(np.busday_count(days[:-1], days[1:]) > 1)]
        assert rec.max_consecutive_weekdays == np.bincount(group).max()
        # Count only non-degenerate trailing 60-change scales. Segment bounds
        # enforce that these 60 changes do not include an excluded gap.
        scale = close.pct_change(fill_method=None).mul(100).rolling(60).std(ddof=1)
        usable = np.r_[0, np.cumsum(scale.to_numpy() > 1e-12)]
        for gap in (7, 14):
            breaks = np.flatnonzero(np.diff(days) > np.timedelta64(gap, "D"))+1
            starts, ends = np.r_[0, breaks], np.r_[breaks-1, t]
            sizes = ends - starts + 1
            assert (rec[f"gaps_gt_{gap}d"], rec[f"longest_segment_{gap}d"], rec[f"latest_segment_{gap}d"]) == (
                len(breaks), sizes.max(), sizes[-1])
            legal = np.zeros_like(WIDTHS)
            if rec.stale_days <= 14 and scale.iloc[-1] > 1e-12:
                for start, end in zip(starts, ends):
                    low = start + k
                    high = np.minimum(end-60, t-k-61)
                    ok = high >= low
                    legal[ok] += usable[high[ok]+1] - usable[low[ok]]
                legal[k > t-starts[-1]] = 0
            np.testing.assert_array_equal(legal, counts[f"eligible_{gap}d"], err_msg=name)
            assert (legal > 0).sum() == rec[f"widths_{gap}d"]
        assert rec.gaps_8_to_14d == rec.gaps_gt_7d - rec.gaps_gt_14d
    return f"{len(pairs):,} pairs and {len(grid):,} pair-window rows. Both gap limits checked from bounded date intervals."


def check_flags(work, phase):
    """Locate gaps directly in each historical/current footprint, including every continuation."""
    status = pd.read_csv(work / "scans" / "status.csv").set_index("asset")
    pairs = pd.read_csv(phase / "fx_continuity.csv").set_index("asset")
    flags = pd.read_csv(phase / "fx_continuity_flags.csv.gz")
    windows = pd.read_csv(phase / "fx_continuity_windows.csv.gz")
    keys = ["window", "method", "rank"]
    assert not flags.duplicated(["asset", *keys]).any()
    assert set(flags.asset) <= set(pairs.index)
    selected = rejected = 0
    for folder, row in inventory(work):
        name = row.asset
        rec = pairs.loc[name]
        grid = windows[windows.asset == name].sort_values("window")
        observed = flags[flags.asset == name].sort_values(keys).reset_index(drop=True)
        assert rec.selected_14d == status.loc[name, "matches"]
        if not rec.selected_14d:
            assert observed.empty and not rec.flagged_union and not rec.retained_7d
            assert (grid.filter(regex=r"^(selected|retained)_") == 0).all().all()
            continue
        day = tape(work, folder, row).index.to_numpy(dtype="datetime64[D]")
        picks = pd.read_parquet(work / "scans" / name / "matches.parquet")
        assert len(picks) == rec.selected_14d and picks.asset.eq(name).all()
        end = day.searchsorted(picks.end.to_numpy(dtype="datetime64[D]"))
        size = picks.window.to_numpy(dtype=int)
        span = np.maximum(60, size)
        t = len(day)-1
        assert (end >= span).all() and (end + 60 < t - span).all()
        assert (day[end] == picks.end.to_numpy(dtype="datetime64[D]")).all()
        assert (day[end-size] == picks.start.to_numpy(dtype="datetime64[D]")).all()
        expected = picks[["asset", *keys, "start", "end"]].copy()
        expected["current_start_with_scale"] = (day[t-span]).astype(str)
        expected["historical_start_with_scale"] = (day[end-span]).astype(str)
        expected["continuation_end"] = (day[end+60]).astype(str)
        masks = {col: np.zeros(len(end), dtype=bool) for col in (
            "cross_current", "cross_history", "cross_next_5", "cross_next_10", "cross_next_20", "cross_next_60")}
        for i in np.flatnonzero(np.diff(day) > np.timedelta64(7, "D")) + 1:
            masks["cross_current"] |= t-span < i
            masks["cross_history"] |= (end-span < i) & (i <= end)
            for h in (5, 10, 20, 60):
                masks[f"cross_next_{h}"] |= (end < i) & (i <= end+h)
        reject = np.logical_or.reduce(list(masks.values()))
        target = expected.assign(**masks).loc[reject].sort_values(keys).reset_index(drop=True)
        assert set(target.columns) == set(observed.columns)
        if len(target) or len(observed):
            pd.testing.assert_frame_equal(target[observed.columns], observed, check_dtype=False)
        assert rec.flagged_union == reject.sum() and rec.retained_7d == (~reject).sum()
        assert rec.distinct_flagged_endpoints == len(np.unique(end[reject]))
        assert abs(rec.flagged_pct - 100*reject.mean()) < 1e-7
        for label in ("cross_current", "cross_history", "cross_continuation"):
            assert rec[label] == masks["cross_next_60" if label == "cross_continuation" else label].sum()
        for method in METHODS:
            group = picks.method.eq(method).to_numpy()
            for column, mask in (("selected", group), ("retained", group & ~reject)):
                reference = pd.Series(size[mask]).value_counts().reindex(WIDTHS, fill_value=0)
                np.testing.assert_array_equal(reference, grid[f"{column}_{method}"])
        for key, suffix in (("selected", "14d"), ("retained", "7d")):
            np.testing.assert_array_equal(grid[[key+"_"+m for m in METHODS]].sum(axis=1), grid[f"{key}_{suffix}"])
        selected += len(picks)
        rejected += len(observed)
    assert rejected == len(flags)
    return (f"All {selected:,} original selections checked. {rejected:,} flagged ranks match by date, "
            "method, width, rank, both lookbacks and each 5/10/20/60-session crossing.")

def hourly_record(folder, asset, cutoff):
    """Reconstruct the raw comparison clock one local hour at a time with zoneinfo."""
    hours = {}
    for path in sorted((folder / "raw" / "yahoo_hour" / asset).glob("*.gz")):
        data = gzip.decompress(path.read_bytes())
        assert sha256(data).hexdigest() == json.loads(path.with_suffix(".meta").read_text())["body_sha256"]
        series = json.loads(data)["chart"]["result"][0]
        assert series["meta"]["dataGranularity"] in ("60m", "1h")
        q = series["indicators"]["quote"][0]
        for i, stamp in enumerate(series["timestamp"]):
            instant = datetime.fromtimestamp(stamp, timezone.utc)
            if cutoff-timedelta(days=730) <= instant <= cutoff-timedelta(hours=1):
                o, h, l, c = (q[key][i] for key in ("open", "high", "low", "close"))
                hours[instant] = None not in (o, h, l, c) and 0 < l <= min(o, c) <= max(o, c) <= h
    if not hours:
        return None
    first = min(hours)
    day = first.astimezone(NY).date()
    finish = cutoff.astimezone(NY).date()
    days, counts, mondays = [], [], []
    while day <= finish:
        stop = datetime.combine(day, time(17), NY)
        start = stop-timedelta(days=1)
        if day.weekday() < 5 and start >= first and stop <= cutoff:
            missing = [f"{(17+h)%24:02d}" for h in range(24) if not hours.get(start+timedelta(hours=h))]
            days.append(day)
            counts.append(24-len(missing))
            if day.weekday() == 0:
                mondays.append(("17" not in missing, not missing))
        day += timedelta(days=1)
    if not days:
        return None
    return dict(asset=asset, first=str(days[0]), last=str(days[-1]), weekdays=len(days),
                complete=counts.count(24), missing_one=counts.count(23), mondays=len(mondays),
                monday_first_hour=sum(ok for ok, _ in mondays), monday_complete=sum(ok for _, ok in mondays),
                last_hours=counts[-1], last_absent_NY_hour_starts=" ".join(missing))


def check_hours(work, phase):
    cut = datetime.fromisoformat((work/"core"/"as_of.txt").read_text().strip()).astimezone(timezone.utc)
    expected = []
    for folder, r in inventory(work):
        if r.n and "Yahoo" not in str(r.source):
            continue
        key = "fx" if folder == "core" else "extended_fx"
        snapshot = work / "raw" / key / cut.strftime("%Y%m%dT%H%M%SZ")
        record = hourly_record(snapshot, r.asset, cut)
        if record:
            expected.append(record)
    source = phase / "fx_continuity_hourly.csv"
    if not expected:
        assert not source.exists() or pd.read_csv(source).empty
        return "No primary hourly comparison was available to audit."
    got = pd.read_csv(source, keep_default_na=False, dtype={"last_absent_NY_hour_starts": str})
    reference = pd.DataFrame(expected).sort_values("asset").reset_index(drop=True)
    pd.testing.assert_frame_equal(reference, got, check_dtype=False)
    return (f"Verified {len(expected)} primary feeds, {got.weekdays.sum():,} weekday slots and "
            f"{got.mondays.sum():,} Mondays from archived hours. No carried prices.")


def friday_reference(series):
    """Compare week slices as relative calendar-day tuples. Never back up to an earlier week if a prior Friday is missing."""
    closes = {stamp.date(): float(v) for stamp, v in series.items()}
    fridays = [d for d in closes if d.weekday() == 4]
    if not fridays:
        return []
    current = fridays[-1]
    def sample(end):
        return [end - timedelta(days=i) for i in range(7, -1, -1) if end - timedelta(days=i) in closes]
    now = sample(current)
    if len(now) < 4 or current-WEEK not in closes or len({closes[d] for d in now}) == 1:
        return []
    result = []
    for day in fridays:
        if day + WEEK >= current-WEEK or day + WEEK not in closes:
            continue
        before = sample(day)
        if [day-d for d in before] != [current-d for d in now] or len({closes[d] for d in before}) == 1:
            continue
        rho = correlation([closes[d] for d in now], [closes[d] for d in before])
        following = sample(day+WEEK)[1:]
        result.append(dict(start=str(day-WEEK), end=str(day), next_friday=str(day+WEEK), correlation=rho,
                           following_pct=100*(closes[day+WEEK] / closes[day] - 1),
                           matched_dates=" ".join(map(str, before)), following_dates=" ".join(map(str, following))))
    if result:
        closest = max(result, key=lambda r: r["correlation"])
        for row in result:
            row["closest"] = row is closest
    return result


def compare_fridays(actual, expected):
    assert len(actual) == len(expected)
    if not expected:
        return
    for column in ("start", "end", "next_friday", "matched_dates", "following_dates", "closest"):
        assert list(actual[column]) == [r[column] for r in expected], column
    for column in ("correlation", "following_pct"):
        np.testing.assert_allclose(actual[column], [r[column] for r in expected], rtol=1e-9, atol=1e-10)


def capacity(positions, spacing):
    """Maximum compatible subset by interval scheduling with dynamic programming."""
    take = [0]
    for i, match in enumerate(positions):
        prior = bisect_right(positions, match-spacing, hi=i)
        take.append(max(take[-1], take[prior]+1))
    return take[-1]


def check_default_clocks(work, phase):
    """Reconstruct displayed time spans independently from the public snapshot dates."""
    cards = pd.read_csv(phase / "wide" / "analogs_now.csv")
    links = pd.read_csv(phase / "wide" / "chart_index.csv").set_index("asset").default_png
    summary = (phase / "fx_continuity.md").read_text()
    table = summary.split("## Elapsed time by pair\n", 1)[1].split("\n## ", 1)[0]
    printed = [line for line in table.splitlines() if line.startswith("| [")]
    expected = []
    count = 0
    for folder, row in inventory(work):
        name = row.asset
        selected = cards.loc[cards.asset == name]
        if selected.empty:
            assert name not in links.index
            continue
        assert selected.method.eq("vol").all() and selected["as_of"].eq(row.last).all()
        assert selected.window.nunique() == selected.current_start.nunique() == 1
        width = int(selected.window.iloc[0])
        dates = tape(work, folder, row).index
        assert str(dates[-1-width].date()) == selected.current_start.iloc[0]
        current = len(pd.bdate_range(selected.current_start.iloc[0], row.last, inclusive="right"))
        prior, short, long = [], [], []
        for r in selected.itertuples():
            j = dates.get_loc(r.end)
            assert str(dates[j-width].date()) == r.start
            prior.append(len(pd.bdate_range(r.start, r.end, inclusive="right")))
            for h, store in ((20, short), (60, long)):
                expiry = pd.Timestamp(getattr(r, f"expiry_{h}"))
                assert dates[j+h] == expiry
                store.append((expiry - pd.Timestamp(r.end)).days)
        def bounds(values):
            return "–".join(map(str, sorted({min(values), max(values)})))
        png = (phase / "wide" / links[name]).resolve()
        assert png.is_file()
        path = png.relative_to(phase.resolve()).as_posix()
        expected.append(f"| [{name} · {row.last}]({path}) | {width} | {current} | {bounds(prior)} | "
                        f"{len(selected)} | {bounds(short)} | {bounds(long)} |")
        count += len(selected)
    assert sorted(printed) == sorted(expected)
    return (f"{len(expected)} dated FX cards and {count} matches. Current and prior weekday counts, "
            "calendar days to +20 and +60, and chart links independently verified.")


def check_fridays(work, phase):
    folder, row = next((folder, r) for folder, r in inventory(work) if r.asset == "USDKRW")
    series = tape(work, folder, row)
    expected = friday_reference(series)
    actual = pd.read_csv(phase / "fx_continuity_krw.csv")
    compare_fridays(actual, expected)
    if not expected:
        return "No eligible Friday comparison. The published table has no match."
    step = [int(series.index.get_loc(pd.Timestamp(r["end"]))) for r in expected]
    days = [pd.Timestamp(r["end"]).date().toordinal() for r in expected]
    return (f"{len(expected)} exact Friday templates verified, {capacity(days, 15)} with no shared dates, "
            f"{capacity(step, 60)} with 60-session spacing. Closest flag, dates, correlations and "
            "Friday changes checked to 1e-9 relative or 1e-10 absolute tolerance.")

def check_refresh_cases(work, phase):
    # The main checks above use no production selection code. Here only,
    # exercise the public reader against controlled variants of its calendar.
    if __package__:
        from .fx_continuity import krw_fridays
    else:
        from fx_continuity import krw_fridays

    folder, row = next((f, r) for f, r in inventory(work) if r.n >= 106)
    cutoff = pd.Timestamp((work/"core"/"as_of.txt").read_text().strip())
    first = cutoff.tz_convert(NY).tz_localize(None).normalize() + pd.offsets.Week(weekday=4)
    future = pd.bdate_range(first, periods=106)
    # These are calendar test fixtures, not actual future observations.
    data = pd.Series(tape(work, folder, row).to_numpy()[-len(future):], index=future)
    one = data.iloc[:21].copy()
    changed = one.copy()
    changed.iloc[6:11] = data.iloc[-5:].to_numpy()
    cases = {
        "no rolls": data.iloc[:0],
        "no Fridays": data[data.index.weekday != 4],
        "short archive": data.iloc[:6],
        "single candidate": one,
        "different continuation": changed,
        "missing following Friday": one.drop(one.index[10]),
        "missing midweek release": one.drop(one.index[7]),
        "prior Friday holiday": data.drop(data.index[-6]),
        "latest Friday holiday": data.iloc[:-1],
        "sparse latest week": data.drop(data.index[-5:-2]),
        "constant latest week": data.mask(data.index >= data.index[-6], data.iloc[-1]),
        "Mondays absent": data[data.index.weekday != 0],
        "new Monday": data[(data.index.weekday != 0) | (data.index == data.index[-5])],
        "all weekdays": data,
    }
    output = {}
    for label, series in cases.items():
        reference = friday_reference(series)
        summary, rows, lines = krw_fridays(series.index.to_numpy(dtype="datetime64[D]"), series.to_numpy())
        compare_fridays(rows, reference)
        assert bool(summary["issue"]) == (not reference), label
        assert summary["count"] == len(reference), label
        positions = [int(series.index.get_loc(pd.Timestamp(r["end"]))) for r in reference]
        dates = [pd.Timestamp(r["end"]).date().toordinal() for r in reference]
        assert summary["disjoint"] == capacity(dates, 15), label
        assert summary["spacing"] == capacity(positions, 60), label
        if reference:
            assert len(lines) == len(reference)+1
            assert sum(role == "closest" for role, _, _ in lines) == 1
            assert rows.loc[rows.closest, "end"].item() == summary["closest"]
            assert all(np.diff(offsets).max() <= 7 for _, offsets, _ in lines)
        else:
            assert not lines
        output[label] = reference
    for label in ("no rolls", "no Fridays", "short archive", "prior Friday holiday", "sparse latest week",
                  "constant latest week", "missing following Friday", "new Monday"):
        assert not output[label], label
    assert len(output["all weekdays"]) > 1 and output["latest Friday holiday"] and output["Mondays absent"]
    assert len(output["single candidate"]) == len(output["missing midweek release"]) == 1
    for field in ("start", "end", "closest", "correlation"):
        assert output["single candidate"][0][field] == output["different continuation"][0][field]
    assert output["single candidate"][0]["following_pct"] != output["different continuation"][0]["following_pct"]
    return (f"{len(cases)} isolated calendar fixtures. Holidays, short or empty tapes, new Mondays, "
            "spacing capacity and selection unchanged after perturbing only a continuation.")


def run(work: Path, phase: Path) -> bool:
    """Check the published files offline and save results in the private work directory."""
    work, phase = Path(work), Path(phase)
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    records = []
    for name, routine in (
        ("FX eligibility", check_support),
        ("FX gap flags", check_flags),
        ("FX primary hourly clock", check_hours),
        ("FX elapsed time on default cards", check_default_clocks),
        ("USDKRW Friday templates", check_fridays),
        ("USDKRW refresh cases", check_refresh_cases),
    ):
        try:
            detail = routine(work, phase)
            status = "PASS"
        except Exception as exc:
            status = "FAIL"
            detail = f"{type(exc).__name__} in {routine.__name__}: {str(exc).strip()[:280]}"
        records.append(dict(check=name, status=status, detail=detail))
    pd.DataFrame(records).to_csv(work / "fx_continuity_checks.csv", index=False, lineterminator="\n")
    return all(row["status"] == "PASS" for row in records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, metavar="WORK")
    parser.add_argument("phase", type=Path, metavar="PHASE")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
