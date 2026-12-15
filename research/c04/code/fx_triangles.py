"""Offline consistency audit for already accepted direct 17:00 New York rolls.

No requests, price replacements, reranking, inferred trades or forecasts. The
hourly check is independent of the roll builder. Route comparisons use closes
only. Require both the raw snapshot and the completed private wide scan.
"""
from __future__ import annotations

import argparse
import gzip
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd


NY = "America/New_York"
OHLC = ["open", "high", "low", "close"]
LIMIT = 100  # log basis points, descriptive source diagnostic only
HORIZONS = (5, 10, 20, 60)


def read_hours(root, asset, yahoo):
    """Verify cached payload identity. Keep the original timestamp on each hour."""
    folder = root / "raw" / ("yahoo_hour" if yahoo else "duka") / asset
    pages = []
    for path in sorted(folder.glob("*.gz")):
        receipt = json.loads(path.with_suffix(".meta").read_text())
        packed = path.read_bytes()
        body = gzip.decompress(packed)
        assert sha256(packed).hexdigest() == receipt["sha256"]
        assert sha256(body).hexdigest() == receipt["body_sha256"]
        query = parse_qs(urlsplit(receipt["url"]).query)
        if yahoo:
            chart = json.loads(body)["chart"]["result"][0]
            meta = chart["meta"]
            allowed = {asset + "=X"}
            if asset.startswith("USD"):
                allowed.add(asset[3:] + "=X")
            assert meta["symbol"] in allowed and meta["instrumentType"] == "CURRENCY"
            assert meta["dataGranularity"] in ("60m", "1h")
            block = pd.DataFrame(chart["indicators"]["quote"][0],
                                 index=pd.to_datetime(chart["timestamp"], unit="s", utc=True))
        else:
            assert query["instrument"] == [asset[:3] + "/" + asset[3:]]
            assert query["offer_side"] == ["BID"] and query["interval"] == ["1HOUR"]
            payload = body.strip()
            assert payload.startswith(b"a45(") and payload.endswith(b");")
            records = json.loads(payload[4:-2])
            if not records:
                continue
            block = pd.DataFrame(records, columns=["stamp", *OHLC, "volume"])
            block.index = pd.to_datetime(block.pop("stamp"), unit="ms", utc=True)
        pages.append(block)
    hourly = pd.concat(pages)
    if hourly.index.has_duplicates:
        copies = hourly.loc[hourly.index.duplicated(keep=False), OHLC]
        assert copies.groupby(level=0).nunique(dropna=False).max().max() <= 1
        hourly = hourly.loc[~hourly.index.duplicated(keep="last")]
    return hourly


def confirm_hours(root, asset, daily, yahoo, cutoff):
    """Reassemble accepted dates from the exact preceding 24 UTC hour starts."""
    ends = (daily.index + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
    assert (daily.index.weekday < 5).all() and ends.max() <= cutoff
    assert ends.equals(pd.DatetimeIndex(pd.to_datetime(daily.cut_utc, utc=True)))
    stamps = ends.tz_localize(None).to_numpy(dtype="datetime64[s]")[:, None]
    slots = stamps - np.arange(24, 0, -1) * np.timedelta64(1, "h")
    expected = pd.to_datetime(slots.ravel(), utc=True)
    assert expected.is_unique
    raw = read_hours(root, asset, yahoo).reindex(expected)
    if not yahoo:
        assert raw.volume.gt(0).all()
    values = raw[OHLC].to_numpy().reshape(-1, 24, 4)
    assert np.isfinite(values).all() and (values > 0).all()
    observed = np.column_stack((values[:, 0, 0], values[:, :, 1].max(axis=1),
                                values[:, :, 2].min(axis=1), values[:, -1, 3]))
    np.testing.assert_array_equal(observed, daily[OHLC].to_numpy(), err_msg=asset)


def verified_tapes(work, core, wide, cutoff):
    closes, providers, main = {}, {}, set()
    for folder, feed in ((core, "fx"), (wide, "extended_fx")):
        marker = folder / "as_of.txt"
        if marker.is_file():
            assert pd.Timestamp(marker.read_text().strip()) == cutoff
        archive = work / "raw" / feed / cutoff.strftime("%Y%m%dT%H%M%SZ")
        for r in pd.read_csv(folder / f"coverage_{feed}.csv").itertuples():
            asset = r.asset
            assert len(asset) == 6 and asset not in closes
            if folder == core:
                main.add(asset)
            p = folder / "bars" / f"{asset}.csv"
            if not r.n:
                closes[asset] = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
                providers[asset] = pd.Series(dtype=str, index=pd.DatetimeIndex([]))
                continue
            assert sha256(p.read_bytes()).hexdigest() == r.bars_sha256
            tape = pd.read_csv(p, parse_dates=["date"], float_precision="round_trip").set_index("date")
            assert tape.index.is_unique and tape.index.is_monotonic_increasing and len(tape) == r.n
            assert str(tape.index[-1].date()) == r.last
            native = len(tape) if "Yahoo" not in r.source else 0
            if native == 0 and "Dukascopy" in r.source:
                native = tape.index.get_loc(pd.Timestamp(r.native_prefix_end)) + 1
                assert (tape.index[native] - tape.index[native-1]).days > 14
            if native:
                confirm_hours(archive, asset, tape.iloc[:native], False, cutoff)
            if native < len(tape):
                cache = archive / "alternate" if "alias" in r.source else archive
                confirm_hours(cache, asset, tape.iloc[native:], True, cutoff)
            closes[asset] = tape.close
            providers[asset] = pd.Series(["Dukascopy BID"]*native + ["Yahoo hourly"]*(len(tape)-native),
                                         index=tape.index)
    return closes, providers, main


def routes(closes):
    """Each distinct currency triangle contributes once to each incident direct leg."""
    log = np.log(pd.concat(closes, axis=1)).sort_index()
    currencies = sorted({a[k:k+3] for a in closes for k in (0, 3)})
    paths = {a: {} for a in closes}
    coverage = []
    for a, b, c in combinations(currencies, 3):
        legs = []
        for u, v, via in ((a, b, c), (b, c, a), (c, a, b)):
            if u+v in closes:
                legs.append((u+v, 1, via))
            elif v+u in closes:
                legs.append((v+u, -1, via))
        if len(legs) != 3:
            continue
        gap = sum(sign*log[pair] for pair, sign, _ in legs).dropna() * 10000
        for pair, sign, via in legs:
            paths[pair][via] = sign*gap
        coverage.append(dict(legs=" ".join(pair for pair, _, _ in legs), common=len(gap),
                             first=gap.index.min().date() if len(gap) else "",
                             last=gap.index.max().date() if len(gap) else "",
                             large=int(gap.abs().gt(LIMIT).sum()),
                             latest_abs_log_bp=abs(gap.iloc[-1]) if len(gap) else None))
    return paths, pd.DataFrame(coverage)


def diagnostic(asset, paths, close, provider):
    z = pd.DataFrame(paths, index=close.index).sort_index(axis=1)
    n = z.count(axis=1)
    any_gap = z.abs().gt(LIMIT).any(axis=1)
    median = z.median(axis=1)
    same_side = z.mul(np.sign(median), axis=0).gt(LIMIT).sum(axis=1)
    repeated = median.abs().gt(LIMIT) & same_side.ge(2)
    assert not (repeated & ~any_gap).any()
    if not z.columns.size:
        assert not repeated.any() and not any_gap.any()
    summary = dict(asset=asset, rolls=len(close), verified_hours=24*len(close),
                   last=close.index.max().date() if len(close) else "",
                   one_or_more=int(n.ge(1).sum()), two_or_more=int(n.ge(2).sum()),
                   route_days=int(n.sum()), large_route_days=int(z.abs().gt(LIMIT).sum().sum()),
                   any_dates=int(any_gap.sum()), repeated_dates=int(repeated.sum()))
    alerts = []
    for dt in z.index[any_gap]:
        r = z.loc[dt].dropna()
        alerts.append(dict(asset=asset, date=dt.date(), provider=provider.loc[dt], routes=len(r),
                           repeated=bool(repeated.loc[dt]), median_log_bp=median.loc[dt],
                           same_side=int(same_side.loc[dt]),
                           via_log_bp=" ".join(f"{currency}={value:+.4f}" for currency, value in r.items())))
    return summary, alerts, {"any": any_gap.to_numpy(), "repeated": repeated.to_numpy()}


def traced_matches(asset, folder, dates, flags, core, summary):
    """Mark each affected input or continuation. Read dates only from the original picks."""
    count = summary["selections"]
    columns = ["asset", "window", "method", "rank", "start", "end"]
    picks = pd.read_parquet(folder / "matches.parquet", columns=columns) if count else pd.DataFrame()
    assert len(picks) == count
    w = picks.window.to_numpy(dtype=int) if count else np.array([], dtype=int)
    j = dates.get_indexer(pd.DatetimeIndex(picks.end)) if count else np.array([], dtype=int)
    t = len(dates)-1
    assert (j >= np.maximum(60, w)).all() and (j+60 < t-np.maximum(60, w)).all()
    if count:
        assert picks.asset.eq(asset).all() and np.array_equal(dates[j-w], pd.DatetimeIndex(picks.start))
        default = (w == min(120, int(w.max()))) & picks.method.eq("vol").to_numpy()
        age = json.loads((folder / "run.json").read_text())["age"]
    else:
        default = np.array([], dtype=bool)
        age = None
    summary["default_selections"] = int(default.sum())
    traces = []
    for screen, mask in flags.items():
        total = np.r_[0, np.cumsum(mask)]

        def inside(lo, hi):
            return total[hi+1] > total[lo]

        fields = dict(current_path=inside(t-w, t), current_scale=np.full(len(j), bool(count and inside(t-60, t))),
                      prior_path=inside(j-w, j), prior_scale=inside(j-60, j),
                      match_close=mask[j])
        inputs = np.logical_or.reduce(list(fields.values()))
        for h in HORIZONS:
            fields[f"through_{h}"] = inside(j+1, j+h)
            fields[f"move_{h}"] = mask[j] | mask[j+h]
        moves = np.logical_or.reduce([fields[f"move_{h}"] for h in HORIZONS])
        affected = inputs | fields["through_60"]
        for key, test in (("inputs", inputs), ("following", fields["through_60"]), ("moves", moves),
                          ("affected", affected), ("default", affected & default)):
            summary[f"{screen}_{key}"] = int(test.sum())
        if not affected.any():
            continue
        trace = picks.loc[affected].copy()
        trace["screen"] = screen
        trace["default_card"] = default[affected]
        labels = {v: str(v) for v in (20, 60, 120, 250)}
        if age:
            labels[age] = (labels[age]+" " if age in labels else "") + "turn"
        trace["core_windows"] = trace.window.map(labels).fillna("") if core else ""
        trace["current_start"] = dates[t-w[affected]]
        trace["as_of"] = dates[t]
        trace["current_scale_start"] = dates[t-60]
        trace["prior_scale_start"] = dates[j[affected]-60]
        marked = dates[mask].strftime("%Y-%m-%d").tolist()

        def stamps(left, right):
            return [" ".join(marked[lo:hi]) for lo, hi in zip(total[left], total[right+1])]

        k, radius = j[affected], np.maximum(w[affected], 60)
        trace["current_dates"] = stamps(t-radius, np.full_like(k, t))
        trace["prior_dates"] = stamps(k-radius, k)
        trace["following_dates"] = stamps(k+1, k+60)
        for key, values in fields.items():
            trace[key] = values[affected]
        for h in HORIZONS:
            trace[f"expiry_{h}"] = dates[j[affected]+h]
        traces.append(trace)
    return traces


def report(cov, routes, alerts, trace, main, cutoff):
    selected = int(cov.selections.sum())
    cards = int(cov.default_selections.sum())
    repeated = alerts.loc[alerts.repeated.eq(True)]
    common = routes.loc[routes.common.gt(0)]
    dated = trace.loc[trace.default_card.eq(True) & trace.screen.eq("repeated")]
    note = [
        "# Spot FX quote consistency",
        "",
        f"**On {len(repeated):,} pair dates the direct close differs materially from multiple routes.** "
        f"These dates touch {cov.repeated_affected.sum():,} of {selected:,} ranked rows, "
        f"including {len(dated)} of {cards} default chart matches. "
        f"In {cov.repeated_moves.sum():,} rows at least one displayed move uses a flagged endpoint. "
        "The direct bars and original selections are unchanged.",
        "",
        "This post-selection source check cannot identify a faulty leg. Bid spreads, thin trading and different "
        "last updates inside the closing hour can all separate the quotes. Alternate routes share sources. "
        "The comparison provides neither independent confirmations nor executable arbitrage.",
        "",
        "## Repeated discrepancies",
        "",
        "| Pair | Flagged dates | First | Last | Affected rows | Rows with flagged move endpoints | Default matches |",
        "|---|---:|---|---|---:|---:|---:|",
    ]
    for r in cov.sort_values(["repeated_dates", "asset"], ascending=[False, True]).itertuples():
        if r.repeated_dates:
            days = repeated.loc[repeated.asset.eq(r.asset), "date"]
            note.append(f"| {r.asset} | {r.repeated_dates} | {days.min()} | {days.max()} | "
                        f"{r.repeated_affected:,} | {r.repeated_moves:,} | {r.repeated_default} |")
    if len(dated):
        note += ["", "### Default charts touching these dates", ""]
        for r in dated.itertuples():
            nam = ("charts/" if r.asset in main else "wide/charts/") + r.asset + ".png"
            where = [title for key, title in (("current_path", "current path"), ("current_scale", "current scale"),
                     ("prior_path", "historical path"), ("prior_scale", "historical scale"),
                     ("through_60", "continuation")) if getattr(r, key)]
            affected = [f"+{h}" for h in HORIZONS if getattr(r, f"move_{h}")]
            moves = ("Check the move endpoints at " + ", ".join(affected) + "." if affected else
                     "Neither the match nor any horizon close has a repeated discrepancy.")
            places = " and ".join([", ".join(where[:-1]), where[-1]]) if len(where) > 1 else where[0]
            note.append(f"- [{r.asset} · {r.window} changes · rank {r.rank}]({nam}) from {r.start} to {r.end}. "
                        f"Flags touch the {places}. {moves}")
    if len(trace):
        moves = trace[[f"move_{h}" for h in HORIZONS]].any(axis=1)
        cards = trace.screen.eq("any") & trace.default_card
        panels = trace.screen.eq("repeated") & trace.core_windows.ne("")
        note += [
            "",
            "### Direct exposure at move endpoints",
            "",
            "The broader **any** screen marks every leg of a discrepant triangle. The narrower **repeated** "
            "screen requires agreement across multiple routes. The table lists any-route flags on default "
            "cards and repeated-route flags on all core panels. A flagged move uses the matched close or "
            "the indicated expiry close. The dates in the last column are the expiries.",
            "",
            "| Screen | Chart | Rank | Match | Horizon and expiry |",
            "|---|---|---:|---|---|",
        ]
        for r in trace.loc[moves & (cards | panels)].itertuples():
            horizons = ", ".join(f"+{h} {getattr(r, f'expiry_{h}').date()}" for h in HORIZONS
                                 if getattr(r, f"move_{h}"))
            if r.screen == "any":
                path = ("charts/" if r.asset in main else "wide/charts/") + r.asset + ".png"
                links = f"[{r.asset} · default]({path})"
            else:
                links = " / ".join(f"[{r.asset} · {label} · {r.method}]"
                                   f"(atlas.html#asset={r.asset}&window={label}&method={r.method})"
                                   for label in r.core_windows.split())
            note.append(f"| {r.screen} | {links} | {r.rank} | {r.end} | {horizons} |")
        today = trace.loc[trace.current_path & trace.screen.eq("any")]
        noted = [f"{a} from {int(d.window.min())} changes" for a, d in today.groupby("asset")]
        if noted:
            note += ["", "The latest paths touch an any-route discrepancy for " + ", ".join(noted) +
                     f". Across all pairs, {int(today.default_card.sum())} default matches have this exposure."]
    note += [
        "",
        "## Coverage and limits",
        "",
        f"- The observation cutoff is {cutoff.isoformat()}. All {cov.rolls.sum():,} accepted daily bars "
        f"match {cov.verified_hours.sum():,} archived hourly observations in the [core](../fx_notes.md) "
        "and [expanded](../extended_fx_notes.md) feeds. For each date the source symbol, payload hashes, "
        "daily timestamp and all four OHLC fields were checked against the 24 distinct hour starts in the "
        "roll ending at 17:00 New York. These checks identify the recorded interval. The final tick within "
        "each hour has no separate timestamp.",
        f"- Of {len(cov)} pairs, {cov.one_or_more.gt(0).sum()} have at least one matching route on some "
        f"date and {cov.two_or_more.gt(0).sum()} have at least two. At the individual close level "
        f"{cov.one_or_more.sum():,} have at least one route and {cov.two_or_more.sum():,} have two or more. "
        "The remaining closes cannot clear the corresponding diagnostic.",
        "- A route through a third currency requires both other direct closes on precisely the same New York "
        "date. The residual in log basis points equals "
        "`10,000 × (log direct − log leg 1 − log leg 2)` after orienting both legs. A positive residual "
        "means more units of the second currency per unit of the first on the direct leg. "
        "No route enters any price tape.",
        f"- **Any** marks every incident leg if a triangle exceeds {LIMIT} log basis points in absolute value. "
        f"{routes.large.sum():,} of {routes.common.sum():,} common triangle dates do so across {len(common)} "
        f"triangles with data. On each triangle’s own latest common date, "
        f"{common.latest_abs_log_bp.gt(LIMIT).sum()} exceed the threshold. Those dates differ across markets.",
        f"- **Repeated** requires two or more routes beyond {LIMIT} log basis points on the same side and the "
        "median signed residual across all available routes also beyond that limit on that side. The threshold "
        "is a descriptive diagnostic chosen during the source review. The broader screen includes the "
        f"narrower one. It touches {cov.any_affected.sum():,} ranked rows across "
        f"{cov.any_affected.gt(0).sum()} pairs, including {cov.any_default.sum()} default matches. "
        "Never sum the screens.",
        "",
        "## Trace to the atlas",
        "",
        "- [Pair coverage](fx_triangles.csv) counts direct observations, route checks, affected inputs and "
        "continuations. [Triangle coverage](fx_triangle_routes.csv) counts each currency triple once. "
        "[Dated flags](fx_triangle_dates.csv) list all incident legs and signed residuals by third currency. "
        "Classification precedes rounding.",
        "- [Ranked rows](fx_triangle_matches.csv.gz) join to the [full scan](wide/windows/) by asset, window, "
        "method and rank. Each row lists flagged dates in both inputs and the continuation, "
        "the scale start dates, all four expiry dates and whether the "
        "row belongs to a default card or [core window](analogs_now.csv). The same match may have multiple "
        "core labels. Repeated dates across windows and methods inflate row totals.",
        "- A path includes both endpoints. The scale uses the last 61 closes. A through flag covers any "
        "observation strictly after the match through that horizon, including intermediate extrema. A move "
        "flag concerns only the match or the horizon close. An unflagged move can still have a flagged "
        "normalization, path or excursion. A flagged observation outside these inputs can also affect the "
        "choice of a turn. The audit does not redetermine turns or rank alternative paths.",
        "",
        "[Elapsed time and gaps](fx_continuity.md) · [Code](../code/fx_triangles.py)",
    ]
    return "\n".join(note)+"\n"


def build(work: Path, out: Path, cutoff: pd.Timestamp, *, core=None, home=None):
    """Audit a completed C04 build. Only derived diagnostics are written to out."""
    if not __debug__:
        raise RuntimeError("Enable Python assertions for the raw-source audit")
    work, out = Path(work), Path(out)
    core = Path(core) if core is not None else work / "core"
    home = Path(home) if home is not None else work
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    closes, providers, main = verified_tapes(work, core, home / "wide", cutoff)
    lookup, triangles = routes(closes)
    scans = home / "scans"
    selected = pd.read_csv(scans / "status.csv").set_index("asset", verify_integrity=True).matches
    summaries, days, matched = [], [], []
    for a, x in sorted(closes.items()):
        row, dated, masks = diagnostic(a, lookup[a], x, providers[a])
        row["selections"] = int(selected[a])
        matched.extend(traced_matches(a, scans / a, x.index, masks, a in main, row))
        summaries.append(row)
        days.extend(dated)
    coverage = pd.DataFrame(summaries)
    assert coverage.route_days.sum() == 3*triangles.common.sum()
    assert coverage.large_route_days.sum() == 3*triangles.large.sum()
    alerts = pd.DataFrame(days, columns=["asset", "date", "provider", "routes", "repeated",
                                        "median_log_bp", "same_side", "via_log_bp"])
    trace = pd.concat(matched, ignore_index=True) if matched else pd.DataFrame(
        columns=["asset", "window", "method", "rank", "start", "end", "screen", "default_card"])
    trace.sort_values(["asset", "window", "method", "rank", "screen"], inplace=True)
    assert not trace.duplicated(["asset", "window", "method", "rank", "screen"]).any()
    for screen in ("any", "repeated"):
        assert (trace.screen == screen).sum() == coverage[f"{screen}_affected"].sum()
    out.mkdir(exist_ok=True, parents=True)
    for df, filename in [(coverage, "fx_triangles.csv"), (triangles, "fx_triangle_routes.csv"),
                         (alerts, "fx_triangle_dates.csv"), (trace, "fx_triangle_matches.csv.gz")]:
        data = df.to_csv(index=False, float_format="%.10g", lineterminator="\n").encode()
        if filename.endswith(".gz"):
            data = gzip.compress(data, mtime=0)
        (out / filename).write_bytes(data)
    (out / "fx_triangles.md").write_text(report(coverage, triangles, alerts, trace, main, cutoff),
                                         encoding="utf-8")
    return coverage


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cutoff", type=pd.Timestamp)
    args = parser.parse_args()
    when = args.cutoff or pd.Timestamp((args.work / "core" / "as_of.txt").read_text().strip())
    data = build(args.work, args.output, when)
    print(f"Checked {len(data)} pairs, {data.rolls.sum():,} rolls and {data.selections.sum():,} selections.")
