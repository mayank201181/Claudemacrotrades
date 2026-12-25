"""D05 topic 8. Run python code/gaps.py from research/d05 after prices.py.

The event set uses only dates and closes. A separate editorial pass matches
dated wire headlines by (asset, date), never by the subsequent five-day move.
A clean bootstrap produces work/gaps/hits.csv before matching. Use
--require-wires to fail on absent or unmatched attribution keys.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import LIMIT, nearest, price, split, states

WORK = Path("work/gaps")
CODE = Path("code")
WINDOW = "21 Dec through 2 Jan inclusive, Dec seasons 2005–25"
BASE = "3 Jan through 20 Dec inclusive, years 2005–25"
THRESHOLDS = {"DXY": 1.0, "USDJPY": 1.0, "Brent": 1.0, "SPX": 2.5}
END = pd.Timestamp("2026-12-18")
NAVY, TEAL, RUST, GRID = "#16324f", "#007f79", "#b34727", "#dce5eb"


def save(df, name):
    df.to_csv(CODE / f"gaps_{name}.csv", index=False, float_format="%.10g",
              date_format="%Y-%m-%d", lineterminator="\n")


def history(asset):
    """One shock candidate per prior-to-current observed close. No fills."""
    x = price(asset)
    assert x.index.is_monotonic_increasing and x.index.is_unique and x.gt(0).all()
    assert x.index.max() == END
    d = x.index.to_series()
    threshold = THRESHOLDS[asset]
    raw = pd.DataFrame({
        "asset": asset, "date": d, "pre": d.shift(), "end": d.shift(-5),
        "prior_mark": x.shift(), "shock_mark": x, "end_mark": x.shift(-5),
        "abs_threshold_pct": threshold,
        "gap_pct": (x / x.shift() - 1) * 100,
        "post5_pct": (x.shift(-5) / x - 1) * 100,
        "prior_to_5_pct": (x.shift(-5) / x.shift() - 1) * 100,
        "year_end_print": d.dt.month.eq(12) & d.shift(-1).dt.month.eq(1),
        "first_jan_print": d.dt.month.eq(1) & d.shift().dt.month.eq(12),
        "session_no": np.arange(len(d)),
    }).loc["2005-01-01":"2026-01-02"].copy()
    raw["hit"] = raw.gap_pct.abs() >= threshold
    raw["signed_post5_pct"] = np.sign(raw.gap_pct) * raw.post5_pct
    raw["pre_lag_days"] = (raw.date - raw.pre).dt.days
    raw["horizon_days"] = (raw.end - raw.date).dt.days
    md = raw.date.dt.strftime("%m-%d")
    seasonal = (md >= "12-21") | (md <= "01-02")
    # Same number of complete seasons for each asset, independently observed.
    # 1 and 2 Jan 2005 fell on a weekend. Do not substitute the first session.
    assert not (raw.date < "2005-01-03").any()
    z = raw.loc[seasonal].copy()
    z["season"] = z.date.dt.year - z.date.dt.month.eq(1)
    assert set(z.season.unique()) == set(range(2005, 2026))
    assert z.pre_lag_days.between(1, 7).all() and z.horizon_days.between(5, 13).all()
    assert ((z.pre < z.date) & (z.date < z.end)).all()
    assert np.array_equal(x.index.get_indexer(z.end), x.index.get_indexer(z.date) + 5)
    assert np.array_equal(x.index.get_indexer(z.pre), x.index.get_indexer(z.date) - 1)
    assert np.allclose((1 + z.gap_pct / 100) * (1 + z.post5_pct / 100),
                       1 + z.prior_to_5_pct / 100)
    # Independent decimal threshold check, before rounding for display.
    for r in z.itertuples():
        a, b = Decimal(str(r.prior_mark)), Decimal(str(r.shock_mark))
        assert (100 * abs(b - a) >= Decimal(str(threshold)) * a) == r.hit
    other = raw.loc[~seasonal & raw.pre_lag_days.le(7)]
    skipped = raw.loc[~seasonal & raw.pre_lag_days.gt(7), "date"]
    # Conservative US controls for earlier Brent settlements and shortened
    # Christmas Eve SPX sessions. Other daily marks follow the shared convention.
    local = asset == "Brent"
    if asset == "SPX":
        local = d.dt.strftime("%m-%d").eq("12-24").to_numpy()
    st = states(asset, local=local)
    previous = st.loc[z.pre].copy()
    previous.index = z.index
    assert previous.pre.equals(z.pre) and previous.ydate.le(z.pre).all()
    assert (previous.released.isna() | previous.released.le(z.pre)).all()
    assert np.allclose(previous.level, z.prior_mark)
    z = z.join(previous.drop(columns=["level", "pre"]))
    z["hit_pct"] = 100 * z.hit.astype(int)
    peak = z.loc[z.gap_pct.abs().idxmax()]
    summary = dict(asset=asset, threshold_pct=threshold, window=WINDOW,
                   closes=len(z), hits=int(z.hit.sum()), hit_pct=z.hit_pct.mean(),
                   top_date=peak.date, top_pct=peak.gap_pct, comparison=BASE,
                   other_closes=len(other), other_hits=int(other.hit.sum()),
                   other_pct=100 * other.hit.mean(), omitted_over_7d=" ".join(skipped.dt.strftime("%Y-%m-%d")),
                   seasonal_min_pairs_per_year=z.groupby("season").size().min(),
                   seasonal_max_pairs_per_year=z.groupby("season").size().max())
    return z, st.iloc[-1], summary


def brent_checks(futures):
    """Check holiday bars against adjacent duplicate quotes and the early overlap.

    Some old futures bars have a bad/zero intraday range even though the close
    is corroborated. Check settlement proxies separately and never use highs
    or lows to define a shock.
    """
    root = Path("work/markets")
    data, = json.loads((root / "Brent.json").read_text())["chart"]["result"]
    raw = pd.DataFrame(data["indicators"]["quote"][0],
                       index=pd.to_datetime(data["timestamp"], unit="s", utc=True)
                       .tz_convert("America/New_York").tz_localize(None).normalize())
    assert raw.index.is_unique
    raw = raw.dropna(subset=["close"])
    ohlc = raw[["open", "high", "low", "close"]]
    repeated = ohlc.eq(ohlc.shift()).all(axis=1)
    window = futures.index.intersection(raw.index)
    assert not repeated.loc[window].any() and not raw.close.diff().loc[window].eq(0).any()
    assert raw.volume.loc[window].gt(0).all()
    assert np.allclose(raw.close.loc[window], futures.shock_mark.loc[window])
    assert not futures.shock_mark.eq(futures.prior_mark).any()
    spread_ok = (raw.high > raw.low) & raw.close.between(raw.low, raw.high)
    archive = pd.read_csv(root / "BRENT_W.csv", parse_dates=[0], index_col=0)
    near = archive[(archive.index.hour == 23) & (archive.index.weekday < 5)].loc["2005":"2011", "CARRY"]
    near.index = near.index.normalize()
    supplementary = futures.index.difference(window).intersection(near.index)
    assert np.allclose(near[supplementary], futures.shock_mark.loc[supplementary])
    both = window.intersection(near.index)
    assert len(both) > 0 and (near[both] - raw.close[both]).abs().max() < .011
    flags = window.difference(spread_ok[spread_ok].index)
    assert all(raw.volume.loc[flags] > 0)
    futures["brent_range_flag"] = pd.Series(~spread_ok, dtype="boolean").reindex(futures.index)
    futures["brent_source"] = np.select(
        [futures.index.isin(window), futures.index.isin(supplementary)],
        ["BZ=F", "BRENT_W"], default="BrentAlt")
    return futures


def alternative(futures):
    """A different nearby futures chain, restricted to the same winter sessions.

    The two panels share a small number of observations in the main series
    filled from the alternate one. Check actual holiday closes and +5 endpoints
    explicitly rather than assuming that the session calendars coincide.
    """
    x = price("BrentAlt")
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
    d = x.index.to_series()
    alt = pd.DataFrame({
        "pre": d.shift(), "end": d.shift(-5),
        "alt_gap_pct": 100 * (x / x.shift() - 1),
        "alt_post5_pct": 100 * (x.shift(-5) / x - 1),
        "alt_prior_to_5_pct": 100 * (x.shift(-5) / x.shift() - 1),
    }).loc["2005":"2026-01-02"]
    md = alt.index.strftime("%m-%d")
    alt = alt[(md >= "12-21") | (md <= "01-02")].copy()
    assert futures.index.equals(alt.index)
    assert futures[["pre", "end"]].equals(alt[["pre", "end"]])
    shared = futures.brent_source.eq("BrentAlt")
    assert np.allclose(futures.shock_mark[shared], x.loc[alt.index[shared]])
    alt["alt_hit"] = alt.alt_gap_pct.abs().ge(THRESHOLDS["Brent"])
    comp = futures[["date", "pre", "end", "brent_source", "hit", "gap_pct", "post5_pct",
                    "prior_to_5_pct"]].join(alt.drop(columns=["pre", "end"]))
    comp["continued"] = (comp.gap_pct * comp.post5_pct).gt(0).astype("boolean").where(comp.hit)
    comp["alt_continued"] = (comp.alt_gap_pct * comp.alt_post5_pct).gt(0).astype("boolean").where(comp.alt_hit)
    assert comp.loc[comp.hit, "alt_hit"].all()
    assert (comp.loc[comp.hit, "gap_pct"] * comp.loc[comp.hit, "alt_gap_pct"]).gt(0).all()
    assert list(comp.index[comp.hit != comp.alt_hit]) == [pd.Timestamp("2016-12-30")]
    assert list(comp.index[comp.continued != comp.alt_continued]) == [pd.Timestamp("2025-12-22")]
    save(comp[comp.hit | comp.alt_hit], "brent_comparison")
    return comp


def spot_check(futures):
    """Only compare EIA observations with the exact same pair of dates."""
    x = price("BrentSpot")
    d = x.index.to_series()
    p = x.pct_change(fill_method=None) * 100
    same_dates = d.shift().reindex(futures.index) == futures.pre
    futures["eia_same_pair"] = same_dates
    futures["eia_gap_pct"] = p.reindex(futures.index).where(same_dates)
    aligned = np.sign(futures.eia_gap_pct) == np.sign(futures.gap_pct)
    futures["eia_confirmed"] = (aligned & futures.eia_gap_pct.abs().ge(1)).astype("boolean").where(same_dates)
    assert futures.eia_confirmed.notna().equals(same_dates)
    return futures


def cluster(events):
    """Merge date intervals sharing any day, including a prior +5 endpoint."""
    ev = events.reset_index(drop=True).sort_values(["date", "asset"], ignore_index=True)
    assert not ev.duplicated(["date", "asset"]).any()
    right = ev.end.cummax().shift()
    ev["cluster"] = (right.isna() | ev.date.gt(right)).cumsum()
    ev["assets_on_date"] = ev.groupby("date").asset.transform("size")
    ev["cluster_hits"] = ev.groupby("cluster").asset.transform("size")
    ev["cluster_dates"] = ev.groupby("cluster").date.transform("nunique")
    ev["first_asset_hit_of_season"] = ~ev.duplicated(["asset", "season"])
    assert ev.groupby("cluster").season.nunique().eq(1).all()
    return ev


def audit_wires(events, required):
    # Keep the external wire register independent of the numerical results.
    path = CODE / "wires.csv"
    if not path.is_file():
        if required:
            raise FileNotFoundError(path)
        return
    w = pd.read_csv(path, parse_dates=["date"])
    keys = ["asset", "date"]
    assert set("asset date wire_date source headline cause url status".split()).issubset(w.columns)
    known = events[keys].merge(w[keys], on=keys, how="outer", validate="one_to_one", indicator=True)
    assert known._merge.eq("both").all(), known.loc[known._merge.ne("both")]
    assert w.status.notna().all()


def splits(asset, z, h):
    # The first row type measures frequency over all seasonal closes.
    # The others start from events only and report raw and signed D0 to +5.
    frequency = split(z, ["hit_pct"]).rename(columns={"n": "closes", "up": "hits",
                                                      "mean": "incidence_pct"})
    outcome = split(h, ["post5_pct", "signed_post5_pct", "prior_to_5_pct"])
    result = outcome.merge(frequency[["feature", "bucket", "closes", "hits", "incidence_pct"]],
                           on=["feature", "bucket"], how="left", validate="many_to_one")
    assert result.n.eq(result.hits).all() and result.n.eq(result.up + result.down + result.flat).all()
    result.insert(0, "asset", asset)
    result["threshold"] = [LIMIT.get(f, 0) if b in {">", "<="} else None
                           for f, b in zip(result.feature, result.bucket)]
    return result


def analogues(asset, z, h, target):
    # Include seven unfiltered in-season closes for every market. Even with
    # no threshold hits (DXY), these provide a distinct unconditional context.
    yield dict(asset=asset, sample="18 Dec 2026 setup", rank=0, **target.to_dict())
    for tag, frame in [("all eligible sessions", z), ("threshold hits", h)]:
        if frame.empty:
            continue
        near = nearest(frame, target, ["post5_pct"], k=7)
        assert len(near) == min(7, len(frame)) and near.distance.is_monotonic_increasing
        for i, row in enumerate(near.to_dict("records"), 1):
            row.pop("session_no", None)
            row["level"] = row.pop("prior_mark")
            yield dict(sample=tag, rank=i, **row)


def path_stats(h):
    v = h.signed_post5_pct
    return dict(n=len(h), dates=h.date.nunique(), seasons=h.season.nunique(),
                continued=int(v.gt(0).sum()), reversed=int(v.lt(0).sum()), flat=int(v.eq(0).sum()),
                median_signed_pct=v.median(), median_post_pct=h.post5_pct.median(),
                min_signed_pct=v.min(), max_signed_pct=v.max())


def paths(asset, h):
    tests = {
        "all": h,
        "up shock": h[h.gap_pct > 0], "down shock": h[h.gap_pct < 0],
        "first per season": h[h.first_asset_hit_of_season],
        "same day other asset": h[h.assets_on_date > 1],
        "single asset day": h[h.assets_on_date == 1],
        "pre RV above median": h[h.rv > 1], "pre RV at/below median": h[h.rv <= 1],
    }
    if asset == "Brent":
        tests.update({
            "excluding final Dec print": h[~h.year_end_print],
            "excluding final Dec and first Jan prints": h[~(h.year_end_print | h.first_jan_print)],
            "same EIA dates": h[h.eia_same_pair.eq(True)],
            "same EIA dates, sign and threshold": h[h.eia_confirmed.eq(True)],
        })
    for label, group in tests.items():
        yield dict(asset=asset, group=label, start="shock close", end="fifth subsequent close",
                   **path_stats(group))


def chart(compare, follow):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    fig, (left, right) = plt.subplots(1, 2, figsize=(10.8, 4.8), dpi=160)
    fig.subplots_adjust(left=.127, right=.966, top=.733, bottom=.225, wspace=.70)
    fig.text(.026, .927, "Big daily moves were less frequent around year-end",
             fontsize=16, color=NAVY, fontweight="bold")
    fig.text(.027, .857, "2005–25    •    Absolute move from the prior observed close    •    1% or more for DXY, USDJPY and Brent, 2.5% for SPX",
             fontsize=9.5, color="#425e73")
    for ax in (left, right):
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID, linewidth=.8)
        ax.tick_params(axis="both", colors=NAVY, labelsize=9, pad=6, length=0)
        ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    left.set_title("Closes beyond the threshold", fontsize=11.5, color=NAVY,
                   loc="left", weight="bold", pad=14)
    names = ["Brent", "USDJPY", "SPX", "DXY"]
    lookup = compare.set_index("asset")
    pos = np.arange(len(names))[::-1]
    for name, axis_shift, color, label in [
        ("hit_pct", .18, TEAL, "21 Dec–2 Jan"), ("other_pct", -.18, "#91a7b8", "3 Jan–20 Dec")
    ]:
        values = lookup.loc[names, name].to_numpy()
        left.barh(pos + axis_shift, values, height=.30, color=color, label=label)
        for y, v in zip(pos + axis_shift, values):
            left.text(v + 1.5, y, f"{v:.1f}%", va="center", fontsize=8.8, color=NAVY)
    left.set_xlim(0, 67)
    left.set_xticks([0, 20, 40, 60])
    left.set_yticks(pos, names)
    left.legend(frameon=False, loc="lower right", fontsize=8.8, labelcolor=NAVY)

    right.set_title("Brent continuation by close +5", fontsize=11.5,
                    color=NAVY, loc="left", weight="bold", pad=14)
    oil = follow.loc[follow.asset == "Brent"].set_index("group")
    samples = [("All hits", "all"), ("First per winter", "first per season"),
               ("Prior RV high", "pre RV above median"), ("Prior RV low", "pre RV at/below median"),
               ("Spot confirmed", "same EIA dates, sign and threshold")]
    pos = np.arange(len(samples))[::-1]
    right.axvline(50, color="#7b94a5", linewidth=1.1, zorder=1, linestyle="--")
    for y, (_, key) in zip(pos, samples):
        row = oil.loc[key]
        rate = 100 * row.continued / row.n
        right.hlines(y, 0, rate, colors=GRID, linewidth=4, zorder=2)
        right.scatter(rate, y, color=TEAL if rate >= 50 else RUST, s=65, zorder=3)
        right.text(rate + 4.2, y, f"{row.continued}/{row.n}", color=NAVY, fontsize=9,
                   weight="bold", va="center", backgroundcolor="white")
    right.set_xlim(0, 100)
    right.set_ylim(-.48, pos.max() + .48)
    right.set_xticks([0, 25, 50, 75, 100])
    right.set_yticks(pos, [a for a, _ in samples])
    fig.text(.028, .093, "Continuation means a move in the same direction from the hit close to close +5. High RV exceeds its prior 252-session median.",
             color="#425e73", fontsize=8.5)
    fig.text(.028, .038, "Spot confirmation requires a same-sign EIA move of at least 1% over the same dates. Sources include Yahoo, OANDA, pysystemtrade and EIA.",
             color="#425e73", fontsize=8.5)
    fig.savefig("charts/gaps.png", facecolor="white", metadata={"Software": "D05"})
    plt.close(fig)


def write_note(compare, follow, ev, target, alt):
    h = compare.set_index("asset")
    f = follow.set_index(["asset", "group"])
    oil = f.loc["Brent"]
    first, spot = oil.loc["first per season"], oil.loc["same EIA dates, sign and threshold"]
    rv_lo, rv_hi = oil.loc["pre RV at/below median"], oil.loc["pre RV above median"]
    rv = target["Brent"].rv
    days = ev.date.nunique()
    together = ev.loc[ev.assets_on_date > 1, "date"].nunique()
    assert rv <= 1 and h.hit_pct.lt(h.other_pct).all()
    assert f.at[("SPX", "all"), "continued"] == 0
    table = [
        "| Asset / absolute move | 21 Dec–2 Jan | 3 Jan–20 Dec | Continued to +5 | Median signed +5 |",
        "|---|---:|---:|---:|---:|",
    ]
    for asset in ["Brent", "USDJPY", "SPX", "DXY"]:
        row, path = h.loc[asset], f.loc[(asset, "all")]
        ext = f"{path.continued}/{path.n}" if path.n else "—"
        med = f"{path.median_signed_pct:+.2f}%" if path.n else "—"
        table.append(f"| {asset} ≥{row.threshold_pct:g}% | {row.hits}/{row.closes} ({row.hit_pct:.1f}%) "
                     f"| {row.other_hits:,}/{row.other_closes:,} ({row.other_pct:.1f}%) | {ext} | {med} |")
    body = "\n".join(table)
    same = oil.loc["same EIA dates"]
    extra = alt.loc["2016-12-30"]
    change = alt.loc["2025-12-22"]
    text = f"""## 8. Holiday gaps · 21 Dec–2 Jan

**Avoid chasing the first 1% Brent move.** Each market crossed its threshold less often during the holidays. Brent extended in {first.continued}/{first.n} winters after its first hit, with a median signed move of {first.median_signed_pct:+.2f}% over the next five closes.

Absolute close-to-close moves from 21 Dec through 2 Jan inclusive, compared with 3 Jan–20 Dec of each starting year (2005–25). Signed +5 is the return from the shock close to the fifth subsequent observed close, multiplied by the shock’s sign. Positive means continuation. Intraday extremes are outside this screen.

{body}

- **Brent** had 20-day RV at {rv:.2f}× its prior 252-session median on 18 Dec. At or below median before a hit, {rv_lo.continued}/{rv_lo.n} continued vs {rv_hi.continued}/{rv_hi.n} above. Nearby rolls can distort changes. Of {same.n} hits with matching EIA dates, {spot.n} also cleared 1% in the same direction in spot. Futures extended in {spot.continued}/{spot.n}.
- **Contract check.** The [alternate nearby series](code/gaps_brent_comparison.csv) retained all {alt.hit.sum()} Brent hits and their signs across {len(alt)} sessions. It added [30 Dec 2016](code/wire_supplement.csv) at {extra.alt_gap_pct:+.2f}% vs {extra.gap_pct:+.2f}% in BZ=F, then {extra.alt_post5_pct:+.2f}% to {extra.end:%-d %b %Y}. Only 22 Dec 2025 flipped continuation ({change.post5_pct:+.2f}% vs {change.alt_post5_pct:+.2f}% to {change.end:%-d %b}). The two chains share some marks.
- **Overlap matters.** {len(ev)} hits on {days} dates, {together} with multiple assets. Grouping paths that share any date leaves {ev.cluster.nunique()} episodes. All four SPX moves retraced at least partly. Two came on 24 and 26 Dec 2018. DXY’s largest absolute move was {abs(h.at['DXY', 'top_pct']):.3f}% on {h.at['DXY', 'top_date']:%-d %b %Y}.

[Every shock and +5](code/gaps_events.csv) · [Dated headlines and attribution gaps by asset/date](code/wires.csv) · [Counts](code/gaps_incidence.csv) · [Continuation](code/gaps_paths.csv) · [Pre-event splits](code/gaps_splits.csv) · [Nearest hits and separately nearest sessions](code/gaps_nearest.csv) · [Market sources](code/market_sources.csv)

![Holiday versus rest-of-year threshold incidence, with conditional Brent continuation](charts/gaps.png)
"""
    brent = h.loc["Brent"]
    digest = dict(
        topic="Holiday gaps",
        headline=(f"Brent moved at least 1% on {brent.hits}/{brent.closes} Dec 21–Jan 2 closes. "
                  f"Only {first.continued}/{first.n} first hits per winter extended from the shock close to close +5."),
        n=int(first.n),
        caveat=("Dec 2005–25 seasons. Repeated hits overlap, nearby futures can roll and "
                "close-to-close moves omit intraday tails."),
        assets=list(THRESHOLDS), as_of="2026-12-18")
    (WORK / "section.md").write_text(text)
    (WORK / "digest.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2) + "\n")
    (WORK / "wanted.md").write_text(
        "- **Holiday gaps** — Exact Brent contract switches and a comparable Brent leveraged-fund series. "
        "Yahoo returned HTTP 429 for expired March 2024 and 2026 futures (BZH24.NYM and BZH26.NYM). No threshold event has a truncated +5.\n")


def main(require_wires=False):
    WORK.mkdir(parents=True, exist_ok=True)
    panel, targets, comparisons = {}, {}, []
    for asset in THRESHOLDS:
        z, targets[asset], row = history(asset)
        panel[asset] = spot_check(brent_checks(z)) if asset == "Brent" else z
        comparisons.append(row)
    compare = pd.DataFrame(comparisons)
    alt = alternative(panel["Brent"])
    ev = cluster(pd.concat([z[z.hit] for z in panel.values()], ignore_index=True))
    assert len(ev) == compare.hits.sum() and ev.post5_pct.notna().all()
    ev[["asset", "date", "gap_pct"]].to_csv(WORK / "hits.csv", index=False)
    audit_wires(ev, require_wires)

    segment, observations, path_rows = [], [], []
    for asset, z in panel.items():
        h = ev.loc[ev.asset == asset].copy()
        segment.append(splits(asset, z, h))
        observations.extend(analogues(asset, z, h, targets[asset]))
        path_rows.extend(paths(asset, h))
    follow = pd.DataFrame(path_rows)
    assert follow.n.eq(follow.continued + follow.reversed + follow.flat).all()
    save(compare, "incidence")
    save(follow, "paths")
    save(ev.drop(columns=["session_no", "hit", "hit_pct"]), "events")
    save(pd.concat(segment, ignore_index=True), "splits")
    save(pd.DataFrame(observations).drop(columns="hit_pct"), "nearest")
    chart(compare, follow)
    write_note(compare, follow, ev, targets, alt)
    print(f"Holiday gaps: {len(ev)} hits on {ev.date.nunique()} dates in {ev.cluster.nunique()} clusters")
    print(compare[["asset", "closes", "hits", "other_closes", "other_hits"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-wires", action="store_true")
    main(parser.parse_args().require_wires)
