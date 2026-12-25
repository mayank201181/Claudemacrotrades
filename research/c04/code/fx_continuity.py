"""Seven-calendar-day gap sensitivity for the direct spot FX atlas.

Run after the core and wide scans. No source requests, fills, new full-length
rankings or raw price exports. The separate KRW illustration is descriptive.
"""
from __future__ import annotations

import argparse
import gzip
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd


WINDOWS = np.arange(5, 757)
HORIZONS = (5, 10, 20, 60)
METHODS = ("vol", "shape", "dtw")
G10 = set("AUD CAD CHF EUR GBP JPY NOK NZD SEK USD".split())
RV, FOLLOW, SPACING = 60, 60, 60
NY = "America/New_York"


def write(frame, path):
    data = frame.to_csv(index=False, float_format="%.10g", lineterminator="\n").encode()
    if path.suffix == ".gz":
        data = gzip.compress(data, compresslevel=6, mtime=0)
    path.write_bytes(data)


def load_tape(folder, row, cutoff):
    if not int(row.n):
        return pd.DatetimeIndex([]), np.empty(0)
    path = folder / "bars" / (row.asset + ".csv")
    if sha256(path.read_bytes()).hexdigest() != row.bars_sha256:
        raise ValueError("Unverified bars for " + row.asset)
    frame = pd.read_csv(path, parse_dates=["date"], float_precision="round_trip")
    dates = pd.DatetimeIndex(frame.date)
    clocks = pd.DatetimeIndex(pd.to_datetime(frame.cut_utc, utc=True, format="ISO8601"))
    local = clocks.tz_convert(NY).tz_localize(None)
    assert len(dates) == int(row.n) and dates.is_monotonic_increasing and dates.is_unique
    assert (local == dates + pd.Timedelta(hours=17)).all() and (dates.weekday < 5).all()
    assert clocks.max() <= cutoff and (frame.close > 0).all()
    assert dates[-1] == pd.Timestamp(row.last)
    return dates, frame.close.to_numpy()


def segments(dates, gap):
    return np.r_[0, np.cumsum(np.diff(dates).astype(int) > gap)]


def support(prices, run):
    """Count legal endpoints at every width from the maximum admissible width per date."""
    t = len(prices) - 1
    zero = np.zeros_like(WINDOWS)
    if t < 2 * RV + FOLLOW + 1:
        return zero
    change = 100 * np.diff(prices) / prices[:-1]
    vol = np.std(np.lib.stride_tricks.sliding_window_view(change, RV), axis=1, ddof=1)
    valid = np.r_[np.zeros(RV, dtype=bool), (vol > 1e-12) & (run[RV:] == run[:-RV])]
    if not valid[t]:
        return zero
    endpoints = np.arange(RV, t - RV - FOLLOW)
    j = endpoints[valid[endpoints] & (run[endpoints] == run[endpoints + FOLLOW])]
    if not len(j):
        return zero
    back = j - np.searchsorted(run, run[j])
    today = t - np.searchsorted(run, run[t])
    limit = np.minimum(np.minimum(back, today), t - j - FOLLOW - 1)
    # Shape has the same eligible set here. Only a constant window could
    # invalidate Pearson correlation after the volatility test.
    if (np.ptp(np.lib.stride_tricks.sliding_window_view(prices, WINDOWS[0] + 1), axis=1) == 0).any():
        raise ValueError("Review constant FX shape before using common counts")
    return np.bincount(np.minimum(limit, WINDOWS[-1]), minlength=WINDOWS[-1] + 1)[::-1].cumsum()[::-1][WINDOWS]


def default_clock(dates, picks, endpoints):
    """Elapsed time in the displayed volatility matches, before any seven-day screen."""
    window = min(120, int(picks.window.max()))
    ends = endpoints[(picks.method.eq("vol") & picks.window.eq(window)).to_numpy()]
    assert len(ends)
    def extent(values):
        low, high = int(values.min()), int(values.max())
        return str(low) if low == high else f"{low}–{high}"
    return dict(window=window, last=str(dates[-1]), n=len(ends),
                weekdays=int(np.busday_count(dates[-1-window], dates[-1])),
                prior=extent(np.busday_count(dates[ends-window], dates[ends])),
                **{f"days{h}": extent((dates[ends+h]-dates[ends]).astype(int)) for h in (20, 60)})


def audit_pair(folder, scans, row, cutoff, status):
    dates, prices = load_tape(folder, row, cutoff)
    x = dates.to_numpy(dtype="datetime64[D]")
    t, name = len(x) - 1, row.asset
    selected = int(status.loc[name, "matches"])
    days_old = int(row.stale_days) if t >= 0 else None
    group = "G10" if {name[:3], name[3:]} <= G10 else "Asia/EM"
    summary = dict(asset=name, group=group, n=len(x), last=str(x[-1]) if t >= 0 else "",
                   stale_days=days_old, selected_14d=selected)
    widths = pd.DataFrame(dict(asset=name, window=WINDOWS))
    for gap in (14, 7):
        run = segments(x, gap) if t >= 0 else np.array([], dtype=int)
        counts = support(prices, run) if t >= 0 and days_old <= 14 else np.zeros_like(WINDOWS)
        lengths = np.bincount(run)
        summary[f"gaps_gt_{gap}d"] = int(run[-1]) if len(run) else 0
        summary[f"latest_segment_{gap}d"] = int(lengths[-1]) if len(lengths) else 0
        summary[f"longest_segment_{gap}d"] = int(lengths.max(initial=0))
        widths[f"eligible_{gap}d"] = counts
        summary[f"widths_{gap}d"] = int((counts > 0).sum())
    assert (widths.eligible_7d <= widths.eligible_14d).all()
    summary["mondays"] = int((dates.weekday == 0).sum())
    summary["max_consecutive_weekdays"] = int(np.bincount(
        np.r_[0, np.cumsum(np.busday_count(x[:-1], x[1:]) > 1)]).max()) if len(x) else 0
    summary["gaps_8_to_14d"] = summary["gaps_gt_7d"] - summary["gaps_gt_14d"]
    ref = scans / name / "support.parquet"
    if ref.is_file() and len(x) > 120 and days_old <= 14:
        published = pd.read_parquet(ref)
        assert published.asset.eq(name).all() and published.as_of.eq(str(x[-1])).all()
        for method in METHODS:
            original = published.set_index("window")["eligible_" + method].reindex(WINDOWS, fill_value=0)
            if not np.array_equal(original, widths.eligible_14d):
                raise ValueError("Published eligibility mismatch " + name + "/" + method)
    else:
        assert not widths.eligible_14d.any()
    widths["selected_14d"] = 0
    widths["retained_7d"] = 0
    for method in METHODS:
        widths["selected_" + method] = 0
        widths["retained_" + method] = 0
    summary.update(cross_current=0, cross_history=0, cross_continuation=0,
                   flagged_union=0, retained_7d=0, distinct_flagged_endpoints=0)
    flags = clock = None
    if selected:
        original = pd.read_parquet(scans / name / "matches.parquet")
        assert len(original) == selected and original.asset.eq(name).all()
        w = original.window.to_numpy(dtype=int)
        k = np.maximum(RV, w)
        j = np.searchsorted(x, original.end.to_numpy(dtype="datetime64[D]"))
        assert (j >= k).all() and (j + FOLLOW < t - k).all()
        assert np.array_equal(x[j], original.end.to_numpy(dtype="datetime64[D]"))
        assert np.array_equal(x[j-w], original.start.to_numpy(dtype="datetime64[D]"))
        clock = default_clock(x, original, j)
        old = segments(x, 14)
        assert (old[j-k] == old[j+FOLLOW]).all() and (old[t-k] == old[t]).all()
        past, current, after = run[j-k] != run[j], run[t-k] != run[t], run[j] != run[j+FOLLOW]
        reject = past | current | after
        summary.update(cross_current=int(current.sum()), cross_history=int(past.sum()),
                       cross_continuation=int(after.sum()), flagged_union=int(reject.sum()),
                       retained_7d=int((~reject).sum()), distinct_flagged_endpoints=len(np.unique(j[reject])))
        flags = original.loc[reject, ["asset", "window", "method", "rank", "start", "end"]].copy()
        flags["current_start_with_scale"] = x[t-k[reject]]
        flags["historical_start_with_scale"] = x[(j-k)[reject]]
        flags["cross_current"] = current[reject]
        flags["cross_history"] = past[reject]
        for h in HORIZONS:
            flags[f"cross_next_{h}"] = (run[j] != run[j+h])[reject]
        flags["continuation_end"] = x[j[reject]+FOLLOW]
        for method in METHODS:
            take = original.method.to_numpy() == method
            for key, mask in (("selected", take), ("retained", take & ~reject)):
                count = np.bincount(w[mask], minlength=WINDOWS[-1]+1)[WINDOWS]
                widths[key + "_" + method] = count
                widths[key + ("_14d" if key == "selected" else "_7d")] += count
            assert (widths["retained_" + method] <= widths.eligible_7d).all()
        assert int(widths.selected_14d.sum()) == selected
        assert int(widths.retained_7d.sum()) == summary["retained_7d"]
    summary["flagged_pct"] = 100 * summary["flagged_union"] / selected if selected else np.nan
    return summary, widths, flags, (x, prices), clock

def hourly_coverage(work, cutoff, asset, folder):
    """Study gaps in the primary 60-minute comparison, before daily quote cleaning."""
    root = work / "raw" / folder / cutoff.strftime("%Y%m%dT%H%M%SZ")
    chunks = []
    for path in sorted((root / "raw" / "yahoo_hour" / asset).glob("*.gz")):
        receipt = json.loads(path.with_suffix(".meta").read_text())
        packed = path.read_bytes()
        payload = gzip.decompress(packed)
        assert sha256(packed).hexdigest() == receipt["sha256"]
        assert sha256(payload).hexdigest() == receipt["body_sha256"]
        block = json.loads(payload)["chart"]["result"][0]
        assert block["meta"]["dataGranularity"] in ("60m", "1h")
        stamp = pd.to_datetime(block["timestamp"], unit="s", utc=True)
        values = block["indicators"]["quote"][0]
        chunks.append(pd.DataFrame({k: values[k] for k in ("open", "high", "low", "close")}, index=stamp))
    if not chunks:
        return None
    data = pd.concat(chunks)
    data = data[~data.index.duplicated(keep="last")].sort_index()
    hour = pd.Timedelta(hours=1)
    data = data.loc[(data.index >= cutoff - pd.Timedelta(days=730)) & (data.index + hour <= cutoff)]
    if data.empty:
        return None
    valid = (data.notna().all(axis=1) & (data.low > 0)
             & (data.low <= data[["open", "close"]].min(axis=1))
             & (data.high >= data[["open", "close"]].max(axis=1))
             & (data.index.minute == 0) & (data.index.second == 0))
    # Build a grid of expected timestamps only. No price enters an empty hour.
    local = cutoff.tz_convert(NY).tz_localize(None)
    days = pd.bdate_range(data.index.min().tz_convert(NY).date(), local.date())
    ends = (days + 17*hour).tz_localize(NY).tz_convert("UTC")
    keep = (ends <= cutoff) & (ends - 24*hour >= data.index.min())
    days, ends = days[keep], ends[keep]
    if not len(days):
        return None
    ok = np.stack([(ends - h*hour).isin(data.index[valid]) for h in range(24, 0, -1)], axis=1)
    count = ok.sum(axis=1)
    monday = days.weekday == 0
    absent = [str((17+i) % 24).zfill(2) for i in np.flatnonzero(~ok[-1])]
    return dict(asset=asset, first=days[0].date(), last=days[-1].date(), weekdays=len(days),
                complete=int((count == 24).sum()), missing_one=int((count == 23).sum()),
                mondays=int(monday.sum()), monday_first_hour=int(ok[monday, 0].sum()),
                monday_complete=int((count[monday] == 24).sum()), last_hours=int(count[-1]),
                last_absent_NY_hour_starts=" ".join(absent))


def krw_fridays(x, prices):
    """Match the exact calendar offsets and require a printed next Friday.

    Record only the closest path as a match. All other rows are unranked.
    The dates needed to assess continuation coverage enter eligibility. Only
    the prices up to the endpoint enter the correlation or the tie-break.
    """
    summary = dict(count=0, disjoint=0, spacing=0, issue="")
    empty = pd.DataFrame(columns=["start", "end", "next_friday", "closest", "correlation",
                                  "following_pct", "matched_dates", "following_dates"])
    fridays = np.flatnonzero(pd.DatetimeIndex(x).weekday == 4)
    week = np.timedelta64(7, "D")
    if not len(fridays):
        summary["issue"] = "No complete Friday roll."
        return summary, empty, []
    t = int(fridays[-1])
    first = np.searchsorted(x, x[t]-week)
    summary.update(current_start=str(x[first]), current_end=str(x[t]))
    if x[first] != x[t]-week or t-first < 3:
        summary["issue"] = "Latest Friday pair lacks both Friday closes and at least two intervening closes."
        return summary, empty, []
    w = t-first
    shape = prices[first:t+1]
    if np.ptp(shape) == 0:
        summary["issue"] = "The latest Friday path is constant."
        return summary, empty, []
    template = x[first:t+1]-x[t]
    summary["changes"] = w
    summary["current_dates"] = ", ".join(map(str, x[first:t+1]))
    run = segments(x, 7)
    candidates = []
    for j in fridays:
        if j < w or x[j] + week >= x[first]:
            continue
        if not np.array_equal(x[j-w:j+1] - x[j], template):
            continue
        end = int(np.searchsorted(x, x[j]+week))
        if x[end] != x[j]+week or run[end] != run[j-w]:
            continue
        past = prices[j-w:j+1]
        if np.ptp(past) == 0:
            continue
        rho = float(np.corrcoef(shape, past)[0, 1])
        candidates.append((int(j), end, rho))
    if not candidates:
        summary["issue"] = "No earlier matching weekday pattern has an eligible following Friday."
        return summary, empty, []
    best = max(candidates, key=lambda r: (r[2], -r[0]))[0]
    # Equal calendar lengths make earliest finish an exact maximum packing.
    boundary, last = -1, -SPACING
    for j, end, _ in candidates:
        if j-w > boundary:
            summary["disjoint"] += 1
            boundary = end
        if j-last >= SPACING:
            summary["spacing"] += 1
            last = j
    summary.update(count=len(candidates), closest=str(x[best]),
                   closest_start=str(x[best-w]), next_friday=str(x[best]+week),
                   first=str(x[candidates[0][0]]), last=str(x[candidates[-1][0]]),
                   endpoint_span=candidates[-1][0]-candidates[0][0],
                   segments=int(len(set(run[j] for j, _, _ in candidates))))
    table, lines = [], []

    def path(i, j, z):
        return (x[i:z+1]-x[j]).astype(int), 100*(prices[i:z+1]/prices[j]-1)

    for j, end, rho in candidates:
        assert end < first and x[end] - x[j] == week
        u, v = path(j-w, j, end)
        chosen = j == best
        lines.append(("closest" if chosen else "other", u, v))
        table.append(dict(start=str(x[j-w]), end=str(x[j]), next_friday=str(x[end]), closest=chosen,
                          correlation=rho, following_pct=float(v[-1]),
                          matched_dates=" ".join(map(str, x[j-w:j+1])),
                          following_dates=" ".join(map(str, x[j+1:end+1]))))
    lines.append(("latest", *path(first, t, t)))
    result = pd.DataFrame(table)
    assert result.closest.sum() == 1 and result.end.is_monotonic_increasing
    return summary, result, lines


def krw_plot(report, rows, lines, out):
    import matplotlib as mpl
    with mpl.rc_context():
        mpl.rcdefaults()
        return _draw_krw(report, rows, lines, out)


def _draw_krw(report, rows, lines, out):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    ink, chosen, live, muted = "#142943", "#1468ad", "#a84309", "#54677d"
    height = 7.05 + .315*min(len(rows), 14)
    fig = Figure(figsize=(8.4, height), dpi=165, facecolor="white")
    FigureCanvasAgg(fig)
    def title(x, y, text, size, color=ink, weight="normal", **kw):
        fig.text(x, 1-y/height, text, ha="left", va="top", fontsize=size, fontweight=weight,
                 color=color, **kw)

    title(.07, .23, "USDKRW   /   PARTIAL COMPARISON", 11, chosen, "bold")
    title(.07, .52, "Friday to Friday", 24, ink, "bold")
    if report["issue"]:
        title(.07, 1.15, report["issue"], 11, muted)
        fig.savefig(out)
        return
    n = len(rows)
    rank = rows.loc[rows.closest].iloc[0]
    title(.07, 1.02, f"Latest  {report['current_start']} to {report['current_end']}", 12, live, "bold")
    title(.07, 1.33, f"Closest  {rank.start} to {rank.end}     ·     correlation {rank.correlation:+.2f}",
          12, chosen, "bold")
    title(.07, 1.66, f"{n} eligible histories, at most {report['disjoint']} with no shared dates. "
          "Only the closest is ranked.", 10, muted)
    ax = fig.add_axes([.115, 1-5.04/height, .82, 2.85/height])
    ax.axvspan(0, 7.2, color="#eff5f9", zorder=0)
    ax.grid(axis="y", color="#dce5ed", linewidth=.7)
    ax.axvline(0, color="#93a1b2", linewidth=.9)
    ax.axhline(0, color="#93a1b2", linewidth=.9)
    for role in ("other", "closest", "latest"):
        color, width, alpha, marker = {"other": ("#8496a6", .95, .58, 2.2),
                                       "closest": (chosen, 2.55, 1, 5.3),
                                       "latest": (live, 2.85, 1, 5.3)}[role]
        for kind, days, vals in lines:
            if role != kind:
                continue
            for i in range(len(days)-1):
                style = ":" if days[i+1]-days[i] > 1 else "-"
                ax.plot(days[i:i+2], vals[i:i+2], color=color, lw=width, ls=style, alpha=alpha)
            ax.plot(days, vals, "o", color=color, markersize=marker, alpha=alpha)
    ax.set_xlim(-7.25, 7.25)
    ticks = np.unique(np.concatenate([offsets for _, offsets, _ in lines]))
    ax.set_xticks(ticks, [("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[(4+i) % 7] for i in ticks])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}%"))
    ax.set_title("Change from matching Friday close" + " "*15 + "Historical follow-through", loc="left",
                 fontsize=10, color=muted, pad=9)
    ax.tick_params(length=0, colors=muted, labelsize=9, pad=5)
    for side in ax.spines.values():
        side.set_visible(False)
    title(.07, 5.43, "Dots are complete 17:00 New York rolls. Dotted lines span omitted dates.", 10, muted)
    title(.07, 5.68, "Gray paths show overlapping context. The most recent path stops at the center.", 10, muted)
    columns = [.07, .265, .46, .665, .81]
    for x, label in zip(columns, ["Start", "Match", "Next Friday", "Corr.", "Next week"]):
        title(x, 6.12, label, 10, muted, "bold")
    if n > 14:
        visible = pd.concat([rows.loc[rows.closest], rows.loc[~rows.closest].tail(13)]).sort_values("end")
    else:
        visible = rows
    for pos, item in enumerate(visible.itertuples()):
        color = chosen if item.closest else ink
        for x, value in zip(columns, [item.start, item.end, item.next_friday,
                                      f"{item.correlation:+.2f}", f"{item.following_pct:+.2f}%"]):
            title(x, 6.43+pos*.315, value, 10.25, color, "bold" if item.closest else "normal",
                  fontfamily="DejaVu Sans Mono")
    title(.07, height-.39, "All dates in the companion CSV. This is a short historical illustration only.", 10, muted)
    fig.savefig(out)

def clock_text(clocks):
    """Link each snapshot to the dated PNG and show how much calendar time its labels cover."""
    dates = sorted(clocks, key=lambda x: (-x["weekdays"], x["asset"]))
    longest = [r for r in dates if r["window"] == 120][:3]
    caution = "**The horizon counts completed rolls.**"
    if longest:
        details = []
        for r in longest:
            count = "one match" if r["n"] == 1 else f'{r["n"]} matches'
            details.append(f'[{r["asset"]} through {r["last"]}]({r["png"]}) spans {r["weekdays"]} weekdays '
                           f'({count}, +20 in {r["days20"]} calendar days and +60 in {r["days60"]})')
        caution = ("**A +20 label counts completed rolls. Missing weekdays can stretch the horizon.** "
                   "These current 120-change windows span the most weekdays. " + ". ".join(details) + ". "
                   "[Elapsed time by pair](#elapsed-time-by-pair) gives the exact range for each card.")
    lines = [
        "## Elapsed time by pair",
        "",
        "The [default volatility cards](wide/chart_index.csv) use 120 observed changes where possible. "
        "The weekday columns count Monday through Friday, including holidays, after the starting close "
        "through the endpoint. The last two columns count all calendar days from each historical endpoint "
        "through the indicated observation. Ranges span the selected matches before the seven-day check. "
        "A single match supplies no dispersion estimate.",
        "",
        "| Pair and last roll | Changes | Current weekdays | Prior weekdays | Matches | Days to +20 | Days to +60 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in dates:
        lines.append(f'| [{r["asset"]} · {r["last"]}]({r["png"]}) | {r["window"]} | {r["weekdays"]} | '
                     f'{r["prior"]} | {r["n"]} | {r["days20"]} | {r["days60"]} |')
    return caution, lines


def report_text(pairs, windows, krw, krw_dates, cutoff, hourly, clocks):
    caution, durations = clock_text(clocks)
    total = int(pairs.selected_14d.sum())
    lost = int(pairs.flagged_union.sum())
    affected = pairs.loc[pairs.flagged_union > 0].sort_values(["flagged_pct", "asset"], ascending=[False, True])
    have = pairs.loc[pairs.selected_14d > 0]
    g10 = pairs.loc[pairs.group.eq("G10")]
    blocked = pairs.loc[pairs.widths_7d.eq(0), "asset"].tolist()
    w14 = int((windows.eligible_14d > 0).sum())
    w7 = int((windows.eligible_7d > 0).sum())
    lines = [
        "# FX continuity at a seven-day limit",
        "",
        f"**{lost:,} of {total:,} selected rows ({100*lost/max(1,total):.1f}%) cross a gap longer than "
        f"seven calendar days.** {len(affected)} of the {len(have)} pairs with a selection are affected. "
        f"Of {w14:,} available pair and window combinations, {w7:,} still have at least one eligible "
        "historical date. Repeated dates across lengths, ranks and metrics count separately in the row totals.",
        "",
        caution,
        "",
        f"The audit covers {len(pairs)} direct spot pairs through {cutoff.isoformat()}. "
        f"{int((g10.widths_7d > 0).sum())} of {len(g10)} G10 pairs retain some support. "
        "DXY has its own exchange clock. All FX rolls still require 24 observed hours ending at "
        "17:00 New York. The seven-day rule is an additional sensitivity check on the [atlas](method.md).",
        "",
        "**Pairs without a qualifying window under the seven-day rule**  " + (", ".join(blocked) or "None") + ".",
        "",
        "## USDKRW on a shorter clock",
        "",
    ]
    q = pairs.set_index("asset").loc["USDKRW"]
    lines += [
        f"The tape contains {q.n:,} completed rolls, {q.mondays:,} on Mondays. The longest sequence "
        f"covering every weekday has {q.max_consecutive_weekdays} rolls. A break after more than seven calendar days "
        f"divides the history into {q.gaps_gt_7d+int(q.n>0)} segments, with {q.latest_segment_7d} rolls "
        f"in the last and {q.longest_segment_7d} in the longest. The standard search requires at least "
        f"{RV+1+FOLLOW} closes within the historical segment before checking separation from the current path.",
        "",
    ]
    clock = hourly.loc[hourly.asset == "USDKRW"] if len(hourly) else hourly
    if len(clock):
        item = clock.iloc[0]
        missing = ", ".join(h + ":00" for h in item.last_absent_NY_hour_starts.split())
        detail = f" Missing New York hour starts were {missing}." if missing else ""
        lines += [f"The [primary hourly feed](fx_continuity_hourly.csv) has {item.monday_complete} "
                  f"complete Mondays out of {item.mondays} covered. The required Sunday 17:00 bar "
                  f"was valid in {item.monday_first_hour} of those weeks. The {item['last']} session "
                  f"supplied {item.last_hours} valid hours.{detail} No earlier close substitutes for them.", ""]
    if krw["issue"]:
        lines.append(krw["issue"])
    else:
        rank = krw_dates.loc[krw_dates.closest].iloc[0]
        segments_word = "segment" if krw["segments"] == 1 else "segments"
        selection_word = "selection" if krw["spacing"] == 1 else "selections"
        lines += [
            f"**Separate illustration.** The last qualifying Friday path uses {krw['changes']} observed "
            f"changes on {krw['current_dates']}. Earlier Friday paths must share precisely these calendar "
            "offsets and have an actual close seven days later, strictly before the current window. "
            "No missing close is filled. The following week may have a different number of intermediate observations.",
            "",
            f"{krw['count']} eligible endpoints run from {krw['first']} to {krw['last']} in "
            f"{krw['segments']} {segments_word}. At most {krw['disjoint']} complete lookback and continuation "
            f"intervals share no dates. The endpoints are {krw['endpoint_span']} observed sessions apart. The atlas "
            f"spacing of {SPACING} observations allows at most {krw['spacing']} {selection_word}.",
            "",
            f"The single closest path runs from {rank.start} through {rank.end} "
            f"(Pearson correlation {rank.correlation:+.3f}). USDKRW moved {rank.following_pct:+.2f}% "
            f"through the next Friday, {rank.next_friday}. Positive means more won per dollar. "
            "Correlation compares closing levels through the match. The earlier date wins a tie. "
            "Only this short illustration omits the 60-return volatility scale and uses a one-week "
            "calendar continuation. The other paths overlap. They supply no independent hit rate or forecast.",
            "",
            "[Dated overlay](fx_continuity_krw.png) · [All eligible templates](fx_continuity_krw.csv)",
        ]
    lines += [
        "",
        "## Where selected rows cross a gap",
        "",
        "A row can cross gaps in several places. The union counts each such row once.",
        "",
        "| Pair | Selected | Current | Historical | Following | Union | Share |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in affected.itertuples():
        lines.append(f"| {r.asset} | {r.selected_14d:,} | {r.cross_current:,} | {r.cross_history:,} | "
                     f"{r.cross_continuation:,} | {r.flagged_union:,} | {r.flagged_pct:.2f}% |")
    lines += [
        "",
        *durations,
        "",
        "## What was checked",
        "",
        f"- All {len(WINDOWS):,} daily widths from {WINDOWS[0]} to {WINDOWS[-1]} changes were evaluated "
        "for every pair. Fixed windows and turn lengths appearing in the core dashboard are covered by "
        "the same numeric widths. The turn itself is not redated.",
        "- Both endpoints require the full lookback and the 60-return scale inside one segment. "
        "The entire next 60 observed sessions must stay inside the historical segment. Its final close "
        "must precede the start of both current inputs. The original freshness cutoff is unchanged.",
        "- Eligibility counts use dates and valid trailing scales. The recomputed 14-day counts are "
        "checked against each published distance method. At seven days, the search counts all surviving "
        "eligible dates before spacing. Retained selections are the existing picks that still pass, "
        "without substitutions or reranking. The seven-day limit still permits missing weekdays.",
        "",
        "- The [hourly audit](fx_continuity_hourly.csv) counts valid primary Yahoo hours before "
        "daily cleaning for fallback and missing pairs. The denominator covers every weekday roll "
        "fully inside the time range, including holidays. Older provider epochs are excluded.",
        "",
        "[Pair summary](fx_continuity.csv) · [Every width](fx_continuity_windows.csv.gz) · "
        "[Flagged ranks and affected horizons](fx_continuity_flags.csv.gz) · "
        "[Code](../code/fx_continuity.py)",
    ]
    return "\n".join(lines)+"\n"


def build(work: Path, output: Path, cutoff: pd.Timestamp, *, core=None, home=None):
    work, output = Path(work), Path(output)
    home = Path(home) if home is not None else work
    core = Path(core) if core is not None else work / "core"
    wide, scans = home / "wide", home / "scans"
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    for marker in (core / "as_of.txt", wide / "as_of.txt"):
        if marker.is_file() and cutoff != pd.Timestamp(marker.read_text().strip()):
            raise ValueError("FX sensitivity cutoff mismatch")
    status = pd.read_csv(scans / "status.csv").set_index("asset")
    pairs, widths, flagged, hours, clocks = [], [], [], [], []
    for folder, filename in ((core, "coverage_fx.csv"), (wide, "coverage_extended_fx.csv")):
        src = pd.read_csv(folder / filename)
        for row in src.itertuples(index=False):
            summary, grid, flags, tape, clock = audit_pair(folder, scans, row, cutoff, status)
            if clock:
                subdir = "charts" if folder == core else "wide/charts"
                clocks.append(dict(asset=row.asset, png=f"{subdir}/{row.asset}.png", **clock))
            if "Yahoo" in str(row.source) or not row.n:
                source = "fx" if folder == core else "extended_fx"
                audit = hourly_coverage(work, cutoff, row.asset, source)
                if audit:
                    hours.append(audit)
            pairs.append(summary)
            widths.append(grid)
            if flags is not None:
                flagged.append(flags)
            if row.asset == "USDKRW":
                krw, krw_dates, lines = krw_fridays(*tape)
    pairs = pd.DataFrame(pairs).sort_values("asset", ignore_index=True)
    widths = pd.concat(widths, ignore_index=True).sort_values(["asset", "window"], ignore_index=True)
    flagged = pd.concat(flagged, ignore_index=True).sort_values(["asset", "window", "method", "rank"],
                                                               ignore_index=True)
    assert pairs.asset.is_unique and "DXY" not in pairs.asset.to_list()
    assert len(widths) == len(pairs) * len(WINDOWS)
    assert not flagged.duplicated(["asset", "window", "method", "rank"]).any()
    assert len(flagged) == pairs.flagged_union.sum() == (widths.selected_14d - widths.retained_7d).sum()
    output.mkdir(parents=True, exist_ok=True)
    hourly = pd.DataFrame(hours)
    if len(hourly):
        hourly.sort_values("asset", inplace=True)
        write(hourly, output / "fx_continuity_hourly.csv")
    write(pairs, output / "fx_continuity.csv")
    write(widths, output / "fx_continuity_windows.csv.gz")
    write(flagged, output / "fx_continuity_flags.csv.gz")
    write(krw_dates, output / "fx_continuity_krw.csv")
    krw_plot(krw, krw_dates, lines, output / "fx_continuity_krw.png")
    body = report_text(pairs, widths, krw, krw_dates, cutoff, hourly, clocks)
    (output / "fx_continuity.md").write_text(body, encoding="utf-8")
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cutoff", type=pd.Timestamp)
    args = parser.parse_args()
    when = args.cutoff or pd.Timestamp((args.work / "core" / "as_of.txt").read_text().strip())
    results = build(args.work, args.output, when)
    print(f"Checked {len(results)} pairs and {results.selected_14d.sum():,} selections.")
