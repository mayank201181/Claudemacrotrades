"""Explain the existing macro rankings using published Phase 3 tables only.

Call build(work, phase, cutoff) after macro_report.build. No raw inputs, new
neighbour search, forward windows or outcome-based selection.
"""
from pathlib import Path
import math

import pandas as pd


PANELS = ("FULL", "EX_VAL", "RANK", "RELEASE")
LEGS = {
    "SPX": "SPX", "RUT": "Russell 2000", "US10Y": "US 10Y nominal yield",
    "GZ_SPREAD": "GZ corporate spread", "VIX": "VIX", "EARN": "Trailing earnings",
    "CAPE": "CAPE",
}
# Rates in percentage points convert to basis points. A gap in a percentage
# change is a percentage-point difference, never a percentage of that change.
RATES = {"fed", "tips", "delta_fed"}


def show(v, unit="", signed=False):
    digits = 1 if unit == "bp" else 2
    v = round(float(v), digits) or 0.
    number = (f"{v:+.{digits}f}" if signed and v else f"{v:.{digits}f}").replace("-", "−")
    return number + ("" if unit in ("", "%", "×") else " ") + unit


def gap(feature, value, unit):
    if feature in RATES:
        return 100 * value, "bp"
    return value, {"%": "pp", "x": "turns"}.get(unit, unit)


def link(text, url):
    return f"[{text}]({url})" if url else text


def joined(items):
    return " and ".join([", ".join(items[:-1]), items[-1]]) if len(items) > 1 else "".join(items)


def inputs(phase):
    def read(file):
        return pd.read_csv(phase / (file + ".csv"), float_precision="round_trip")

    months = read("months")
    months = months[months.panel.isin(PANELS)].sort_values(["panel", "rank"])
    features = read("differences")
    states = read("state_now")
    paths = read("outcomes")
    paths = paths[paths.panel.isin(PANELS) & paths.asset.isin(LEGS)]
    markets = read("chart_map")
    signatures = read("signature_map")
    # Chart map rank is a display slot. The original selected rank is in label.
    idx = markets.set_index(["chart", "rank"], verify_integrity=True)
    for r in paths.itertuples():
        curve = idx.loc[(r.chart, r.slot)]
        if (curve.label, curve.match, curve.figure) != (f"#{r.rank}", r.match, r.figure):
            raise ValueError("Dated market overlay mismatch " + r.chart)
    dates = {(r.panel, f"#{r.rank}"): r.month for r in months.itertuples()}
    links = {}
    for r in signatures.itertuples():
        panel = r.chart.split("-", 1)[0]
        if r.role == "historical" and panel in PANELS:
            if dates.get((panel, r.label)) != r.match[:7]:
                raise ValueError("Dated state overlay mismatch " + r.chart)
            links[r.chart, r.label] = r.figure
    return months, features, states, paths, links


def economic_table(phase, full, details, states, links):
    """Widen only the two existing FULL ranks. Include all FULL observations in the ranges."""
    positions = full.month.tolist()[:2]
    rows = []
    d = details.loc[details.panel.eq("FULL")]
    for now in states.loc[states.panel.eq("FULL")].itertuples():
        obs = d.loc[d.feature.eq(now.feature)].set_index("month", verify_integrity=True)
        if set(obs.index) != set(full.month):
            raise ValueError("Incomplete FULL comparison for " + now.feature)
        low, high = obs.historical.min(), obs.historical.max()
        side = ("above" if now.observation > high else "below" if now.observation < low else
                "inside" if len(obs) and pd.notna(now.observation) else "")
        record = dict(feature=now.feature, field=now.field, block=now.block, unit=now.unit,
                      now=now.observation, reference=now.reference, available_utc=now.available_utc,
                      gap_unit=gap(now.feature, 0, now.unit)[1], n=len(obs), minimum=low, maximum=high,
                      current_vs_range=side, overlay=(links.get(("FULL-"+now.feature, "#1"))
                                                     or links.get(("FULL-"+now.feature, "#2"), "")))
        for rank in (1, 2):
            item = obs.loc[positions[rank-1]] if len(positions) >= rank else None
            if item is not None and not math.isclose(item.query, now.observation, abs_tol=1e-9):
                raise ValueError("Inconsistent current observation for " + now.feature)
            cols = dict(month=positions[rank-1], level=item.historical,
                        reference=item.historical_reference, available_utc=item.historical_availability_utc,
                        gap=gap(now.feature, item.difference, now.unit)[0], share_pct=item.share_pct,
                        squared_contribution=item.squared_contribution) if item is not None else {}
            for name in ("month", "level", "reference", "available_utc", "gap", "share_pct", "squared_contribution"):
                record[f"rank{rank}_{name}"] = cols.get(name)
        rows.append(record)
    frame = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["feature","field","block","unit","now","reference"])
    frame.to_csv(phase / "macro_contrast.csv", index=False, float_format="%.12g", lineterminator="\n")
    return frame


def explain_fit(lines, full, fields, refs):
    blocks = fields.groupby("block", sort=False)[["rank1_squared_contribution", "rank2_squared_contribution"]].sum()
    for i in (0, 1):
        if not math.isclose(blocks.iloc[:, i].sum(), full.iloc[i].distance**2, abs_tol=1e-9):
            raise ValueError("FULL fields do not reconcile with the published distance")
    advantage = (blocks.iloc[:, 1]-blocks.iloc[:, 0]).sort_values(ascending=False)
    first, second = advantage[advantage > 1e-12], advantage[advantage < -1e-12]
    a, b = refs
    if len(first) and len(second):
        offset = -100*second.sum()/first.sum()
        lines += [f"**{a} is closer in {len(first)} of {len(blocks)} FULL blocks**, led by "
                  f"{joined(list(first.index[:2]))}. {b} is closer on {joined(list(second.index[::-1]))}. "
                  f"On the squared distance used for ranking, those differences offset {offset:.0f}% "
                  "of the first date’s advantage elsewhere.", ""]
    else:
        lines += [f"{a} fits {len(first)} of {len(blocks)} blocks more closely than {b}. "
                  "The remaining blocks tie within rounding.", ""]
    moves = fields.loc[fields.feature.eq("delta_fed")]
    rates = fields.loc[fields.feature.eq("fed")]
    if len(moves) and len(rates) and moves[["rank1_gap","rank2_gap"]].abs().max().max() < 1e-9:
        r = rates.iloc[0]
        lines += [f"Both match the current six-month Fed move of {show(100*moves.iloc[0]['now'],'bp',True)}. "
                  f"The upper bounds were {show(r.rank1_level,'%')} and {show(r.rank2_level,'%')}, "
                  f"against {show(r['now'],'%')} now.", ""]
    for i, ref in enumerate(refs, 1):
        by = fields.groupby("block")[f"rank{i}_share_pct"].sum(min_count=1).dropna()
        if len(by):
            lines.append(f"- For {ref}, the **{by.idxmax()}** block accounts for {by.max():.1f}% of the squared mismatch.")
    for side, mode in (("above", "maximum"), ("below", "minimum")):
        extremes = []
        for r in fields.loc[fields.current_vs_range.eq(side)].itertuples():
            g = show(*gap(r.feature, abs(r.now-getattr(r, mode)), r.unit))
            extremes.append(link(r.field, r.overlay)+f" by {g}")
        if extremes:
            lines.append(f"- Current readings {side} all {len(full)} FULL matches include "
                         + joined(extremes)+".")
    lines += ["", "## The gaps in economic units", "",
              "Gaps are **earlier minus current**. Dates are observation references, including the last effective "
              "Fed change. Monthly labels can fall on the first or last day. The [level table](macro_contrast.csv) "
              "separates those dates from the available release times or timing proxies.", "",
              f"|FULL input|Current|{refs[0]} gap|{refs[1]} gap|", "|---|---:|---:|---:|"]
    for r in fields.itertuples():
        value = show(r.now, "×" if r.unit == "x" else r.unit)
        cells = [link(r.field, r.overlay), f"{value} · {r.reference}"]
        for k in (1, 2):
            v = show(getattr(r, f"rank{k}_gap"), r.gap_unit, True)
            cells.append(f"{v} · {getattr(r, f'rank{k}_reference')}")
        lines.append("|"+"|".join(cells)+"|")
    lines.append("")


def compare_paths(lines, full, paths):
    subset = paths.loc[paths.panel.eq("FULL")]
    legs = {}
    for key in LEGS:
        data = subset.loc[subset.asset.eq(key)].set_index("rank", verify_integrity=True)
        if {1, 2}.issubset(data.index):
            legs[key] = data
    lines += ["## Where the SPX paths separated", ""]
    if "SPX" not in legs:
        lines += ["At least one of the two matches lacks a complete SPX path. The paired return comparison is unavailable.", ""]
        return
    spx = legs["SPX"]
    def values(key, h=3):
        return legs[key].loc[[1, 2], f"next_{h}m"].tolist()
    def dates(row):
        return f"{row.match} → {row.end_1m} → {row.end_3m}"
    def direction(key):
        a, b = values(key)
        return "fell" if max(a, b) < 0 else "rose" if min(a, b) > 0 else ""

    a, b = values("SPX", 1)
    x, y = values("SPX")
    observations = [f"The two SPX returns were **{abs(a-b):.2f} pp apart at one month** "
                    f"and **{abs(x-y):.2f} pp apart at three months**."]
    other = spx.loc[~spx.index.isin([1, 2]), "next_3m"]
    if len(other):
        observations.append(f"The other {len(other)} observed FULL moves at three months ranged "
                            f"from {show(other.min(), '%', True)} to {show(other.max(), '%', True)}.")
    lines += [" ".join(observations), ""]
    facts = []
    if x*y < 0:
        common = [f"{title} {direction(k)}" for k, title in
                  (("US10Y", "the nominal 10Y yield"), ("EARN", "trailing earnings"))
                  if k in legs and direction(k)]
        if common:
            facts.append(f"In both episodes {joined(common)} over three months.")
        def tracks(key, sign):
            return key in legs and all(sign*s*z > 0 for h in (1,3)
                                       for s,z in zip(values(key,h), values("SPX",h)))
        if tracks("GZ_SPREAD",-1) and tracks("VIX",-1):
            facts.append("By month one the GZ spread and VIX had already fallen alongside the SPX gain "
                         "and risen alongside the loss. The split persisted at month three.")
        if tracks("RUT",1):
            facts.append("Small caps moved with SPX at both horizons.")
        if tracks("CAPE",1):
            facts.append("CAPE followed SPX too. Its price numerator makes that link partly mechanical.")
    lines += [" ".join(facts+["Concurrent moves do not establish what caused the equity gap."]), ""]
    lines += [f"|Cumulative move · +1m → +3m|{full.iloc[0].month}|{full.iloc[1].month}|", "|---|---:|---:|"]
    clocks = {}
    for key, data in legs.items():
        rows = [data.loc[rank] for rank in (1, 2)]
        cells = [link(LEGS[key], rows[0].figure)]
        for r in rows:
            cells.append(show(r.next_1m, r.unit, True)+" → "+show(r.next_3m, r.unit, True))
        lines.append("|"+"|".join(cells)+"|")
        clocks.setdefault(tuple(map(dates, rows)), []).append(LEGS[key])
    lines += ["", "Dates run from match to +1m and +3m. GZ, CAPE and earnings use monthly references. "
              "Earnings moves use Shiller’s trailing levels. The initial state uses lagged annual growth.", ""]
    for (one, two), names in clocks.items():
        lines.append(f"- {joined(names)} · {one} / {two}")
    lines.append("")


def compare_lenses(lines, phase, months, full, paths, gaps, states, links, refs):
    heading = "Does the ordering survive a different lens?" if len(refs) == 2 else "Available panels"
    note = "Compare ranks and distances within each row only. " if refs else ""
    lines += ["## "+heading, "", note+"The last column uses the full selected set with available SPX paths.", ""]
    matched = [f"{r} in set" for r in refs]
    lines += ["|Lens|"+"|".join(matched+["Shared with FULL", "SPX +3m · higher · range"])+"|",
              "|---|"+"---:|"*(len(matched)+2)]
    ledger = pd.read_csv(phase / "search.csv.gz", usecols=["panel","month","distance","complete","prior_to_chart","in_era"])
    ids = full.month.tolist()[:2]
    for key in PANELS:
        selected = months[months.panel.eq(key)]
        spx = paths[paths.panel.eq(key) & paths.asset.eq("SPX")]
        stats = spx.next_3m
        fallback = next((v for (tag, r),v in links.items() if tag.startswith(key+"-")), "")
        if len(spx):
            label = link(key, spx.figure.iloc[0])
        elif len(selected):
            label = link(f"{key} · {len(selected)} dates", fallback)
        else:
            label = key
        cells = [label]
        for ref in ids:
            row = selected[selected.month.eq(ref)]
            if len(row):
                r = row.iloc[0]
                text = f"#{r['rank']} · {r.distance:.3f}"
            elif len(selected):
                item = ledger[ledger.panel.eq(key) & ledger.month.eq(ref)]
                eligible = len(item) and item.iloc[0][["complete","prior_to_chart","in_era"]].all()
                text = f"Outside set · {item.distance.iloc[0]:.3f}" if eligible else "Ineligible"
            else:
                text = "—"
            cells.append(text)
        n = len(set(selected.month) & set(full.month))
        cells.append(f"{n}/{len(full)}" if len(full) and len(selected) else "—")
        cells.append((f"{int((stats>0).sum())}/{len(stats)} · {show(stats.min(),'%',True)} to "
                      f"{show(stats.max(),'%',True)}") if len(stats) else ("No SPX path" if len(selected) else "Unavailable"))
        lines.append("|"+"|".join(cells)+"|")
    lines += ["", f"The {len(months)} selections cover {months.month.nunique()} distinct months. "
              "EX_VAL removes earnings and CAPE. RANK compares percentiles of the FULL fields. "
              "RELEASE uses OECD first editions for production, prices and labour. It also omits fiscal "
              "and valuation data, switches production to a three-month change and measures unemployment "
              "relative to its 12-month low. These changes prevent isolating a vintage effect.", ""]
    # Contrast the two dated inflation readings for a month already selected
    # under both lenses. Never add an off-panel outcome for an omitted month.
    release = months.loc[months.panel.eq("RELEASE") & months.month.isin(ids)]
    if not len(release):
        return
    episode = release.iloc[0].month
    comparison = []
    for key, feature in (("FULL","delta_cpi"), ("RELEASE","vintage_delta")):
        cur = states[states.panel.eq(key) & states.feature.eq(feature)]
        hist = gaps[gaps.panel.eq(key) & gaps.feature.eq(feature) & gaps.month.eq(episode)]
        if cur.empty or hist.empty:
            return
        h, c = hist.iloc[0], cur.iloc[0]
        url = links.get((key+"-"+feature, "#"+str(h["rank"])))
        comparison.append(f"{link(key,url)} uses {show(c.observation,'pp',True)} ({c.reference}) now "
                          f"and {show(h.historical,'pp',True)} ({h.historical_reference}) then, "
                          f"a {show(h.difference,'pp',True)} gap.")
    lines += [f"**Six-month change in inflation for {episode}.** "+" ".join(comparison), ""]


def build(work, phase, cutoff):
    """Use the sibling tables only. work is accepted for the common driver."""
    phase = Path(phase)
    when = pd.Timestamp(cutoff)
    when = when.tz_localize("UTC") if when.tz is None else when.tz_convert("UTC")
    months, details, states, paths, links = inputs(phase)
    full = months.loc[months.panel.eq("FULL")]
    fields = economic_table(phase, full, details, states, links)
    refs = []
    for r in full.head(2).itertuples():
        spx = paths[paths.panel.eq("FULL") & paths.asset.eq("SPX") & paths["rank"].eq(r.rank)]
        fallback = next((url for (tag, label), url in links.items()
                         if tag.startswith("FULL-") and label == f"#{r.rank}"), "")
        refs.append(link(r.month, spx.figure.iloc[0] if len(spx) else fallback))
    lines = ["# How close are the two nearest macro states?", ""]
    if len(refs) == 2:
        explain_fit(lines, full, fields, refs)
        compare_paths(lines, full, paths)
    else:
        lines += ["Fewer than two FULL comparisons are available. No other panel supplies a replacement. "
                  "See [missing inputs](panels.csv).", ""]
    compare_lenses(lines, phase, months, full, paths, details, states, links, refs)
    lines += [f"Cutoff {when:%d %B %Y, %H:%M UTC}. [Method](macro_state.md) · "
              "[Original selections](months.csv) · [Field contributions](differences.csv) · "
              "[Inputs and dates](state_now.csv) · [Forward observations](outcomes.csv) · "
              "[Search coverage](search.csv.gz)", ""]
    (phase / "macro_contrast.md").write_text("\n".join(lines), encoding="utf-8")
    return fields
