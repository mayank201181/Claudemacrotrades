"""C27 state at the last pre-Christmas observation. Replays from public extracts."""
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"
TABLES = ROOT / "tables"
CURRENT = 2026
ANCHOR = pd.Timestamp(CURRENT, 12, 24)
FEATURES = ["spx_gap_pct", "dxy_gap_pct", "us10_gap_bp", "vix_gap_pct", "curve_bp",
            "euraud_5_pct", "euraud_21_pct"]
TFF = ["EUR_lev_pct_oi", "AUD_lev_pct_oi"]
FLAGS = {
    "spx_above50": ("spx_gap_pct", ">", 0),
    "dxy_above50": ("dxy_gap_pct", ">", 0),
    "us10_above50": ("us10_gap_bp", ">", 0),
    "vix_below252median": ("vix_gap_pct", "<", 0),
    "curve_below50bp": ("curve_bp", "<", 50),
    "curve_flatter63": ("curve_change63_bp", "<", 0),
    "euraud_up5": ("euraud_5_pct", ">", 0),
    "euraud_up21": ("euraud_21_pct", ">", 0),
    "eur_lev_long": ("EUR_lev_pct_oi", ">", 0),
    "aud_lev_long": ("AUD_lev_pct_oi", ">", 0),
}
K = (3, 5, 7)


def save(df, stem):
    df.to_csv(TABLES / f"state_{stem}.csv", index=False, float_format="%.10g", date_format="%Y-%m-%d")


def market_state(y, panel, fx):
    """Each feature is formed on its own valid native observations."""
    asof = pd.Timestamp(y, 12, 24)
    row = {"year": y, "anchor": asof}

    def history(s, n, max_span):
        vals = s.loc[:asof].dropna().tail(n)
        if vals.empty or (asof - vals.index[-1]).days > 5:
            return vals.iloc[:0]
        if len(vals) == n:
            assert (asof - vals.index[0]).days <= max_span, (y, s.name, vals.index[0])
        return vals

    for ticker, n in (("SPX", 50), ("DXY", 50), ("US10", 50), ("VIX", 252)):
        label = ticker.lower()
        obs = history(panel[ticker], n, 390 if n == 252 else 95)
        if obs.empty:
            continue
        row[label + "_date"] = obs.index[-1]
        row[label] = obs.iloc[-1]
        if len(obs) == n:
            reference = obs.median() if n == 252 else obs.mean()
            row[label + ("_median252" if n == 252 else "_ma50")] = reference
            if ticker == "US10":
                row["us10_gap_bp"] = round(100 * (obs.iloc[-1] - reference), 9)
            else:
                row[f"{label}_gap_pct"] = round(100 * (obs.iloc[-1] / reference - 1), 10)
    spread = history(100 * (panel.US10 - panel.US2), 64, 115)
    if not spread.empty:
        row["curve_date"] = spread.index[-1]
        row["us2"] = panel.loc[row["curve_date"], "US2"]
        row["curve_bp"] = round(spread.iloc[-1], 8)
        if len(spread) == 64:
            row["curve_63_date"] = spread.index[0]
            row["curve_63_bp"] = round(spread.iloc[0], 8)
            row["curve_change63_bp"] = round(spread.iloc[-1] - spread.iloc[0], 8)
    spot = history(fx, 22, 45)
    if len(spot):
        row.update(euraud_date=spot.index[-1], euraud=spot.iloc[-1])
        for h in [5, 21]:
            if len(spot) > h:
                row[f"euraud_{h}_date"] = spot.index[-1 - h]
                row[f"euraud_{h}_prior"] = spot.iloc[-1 - h]
                row[f"euraud_{h}_pct"] = 100 * (spot.iloc[-1] / spot.iloc[-1 - h] - 1)
    return row


def position_state(y, tff):
    """Apply a conservative historical lag and explicitly label the current calendar."""
    if y < 2010 or y == 2025:
        return []
    asof = pd.Timestamp(y, 12, 24)
    live = y == CURRENT
    cutoff = pd.Timestamp("2026-12-21") if live else asof - pd.Timedelta(days=7)
    out = []
    for cc in ("EUR", "AUD"):
        frame = tff.loc[(tff.currency == cc) & (tff.position_date <= cutoff)].sort_values("position_date")
        row = frame.iloc[-1]
        age = (asof - row.position_date).days
        assert (age == 3 if live else 7 <= age <= 13)
        for group in ("lev", "am"):
            net = frame[group + "_long"] - frame[group + "_short"]
            pct = 100 * net / frame.open_interest
            # One observation per ISO week, including the latest report available that week.
            recent = pct.groupby(frame.position_date.dt.to_period("W-SUN")).last().tail(156)
            percentile = (recent.rank(method="average", pct=True).iloc[-1] * 100
                          if len(recent) == 156 else np.nan)
            out.append(dict(year=y, currency=cc, group=group, position_date=row.position_date,
                            age_on_dec24_days=age, scheduled_release_ny="2026-12-23 15:30" if live else "",
                            availability="CFTC calendar" if live else "assumed after seven days",
                            open_interest=row.open_interest,
                            long_contracts=row[group + "_long"], short_contracts=row[group + "_short"],
                            net_contracts=net.iloc[-1], net_pct_oi=pct.iloc[-1],
                            previous_report=frame.iloc[-2].position_date,
                            change_contracts_vs_previous_report=net.iloc[-1] - net.iloc[-2],
                            weeks=len(recent), pct_oi_percentile_156w=percentile))
    return out


def build_cases(panel, fx, tff, turns):
    selected = turns[(turns.pair == "EURAUD") &
                     (((turns.clock == "BIS") & (turns["sample"] == "fresh") &
                       turns.year.between(1985, 2004)) |
                      ((turns.clock == "NY17") & (turns["sample"] == "spent") &
                       turns.year.between(2005, 2025)))].copy()
    assert selected.year.is_unique and len(selected) > 0
    assert (selected.entry.dt.year == selected.year).all()
    assert (selected.entry.dt.month == 12).all() and (selected.entry.dt.day > 24).all()
    assert (selected.exit.dt.year == selected.year + 1).all()
    # Preserve any missing event years as missing, never as unchanged.
    rows, cot = [], []
    for y in range(1985, CURRENT + 1):
        clock = "BIS" if y <= 2004 else "NY17"
        sample = "fresh" if y <= 2004 else "spent" if y < CURRENT else "query"
        spot = fx[fx.clock == clock].set_index("date").EURAUD.sort_index()
        assert spot.index.is_unique
        row = dict(year=y, clock=clock, sample=sample)
        row.update(market_state(y, panel, spot))
        positions = position_state(y, tff)
        cot.extend(positions)
        for p in positions:
            row["position_date"] = p["position_date"]
            row[f"{p['currency']}_{p['group']}_pct_oi"] = p["net_pct_oi"]
        rows.append(row)
    result = pd.DataFrame(rows).merge(selected[["year", "entry", "split", "exit", "ret_pct",
                                                "dec_pct", "jan_pct"]], on="year", how="left",
                                       validate="one_to_one").set_index("year").sort_index()
    result["down"] = result.ret_pct.lt(0).where(result.ret_pct.notna()).astype("Int64")
    for flag, (label, op, level) in FLAGS.items():
        x = result[label]
        yes = (x > level) if op == ">" else (x < level)
        result[flag] = yes.where(x.notna()).astype("Int64")
    assert result.loc[CURRENT, FEATURES + TFF].notna().all()
    assert result.loc[CURRENT, ["entry", "exit", "ret_pct"]].isna().all()
    result["eligible"] = result[FEATURES + ["ret_pct"]].notna().all(axis=1)
    result["missing_for_primary"] = result[FEATURES + ["ret_pct"]].isna().apply(
        lambda r: "|".join(r.index[r]), axis=1)
    result.loc[CURRENT, "missing_for_primary"] = "query only"
    return result, pd.DataFrame(cot)


def summarize(group):
    """Group is already restricted to observations with a numeric outcome."""
    n = len(group)
    return dict(n=n, lower=int(group.down.sum()), down_pct=100 * group.down.mean() if n else np.nan,
                median_pct=group.ret_pct.median() if n else np.nan,
                mean_pct=group.ret_pct.mean() if n else np.nan,
                entry_dates="|".join(group.entry.dt.strftime("%Y-%m-%d")),
                outcomes_pct="|".join(f"{v:+.5f}" for v in group.ret_pct))


def cells(cases):
    keys = list(FLAGS)
    definitions = {key: [key] for key in keys}
    definitions.update(joint4=keys[:4], joint6=keys[:6], joint8=keys[:8], joint10=keys)
    past = cases[cases.ret_pct.notna()]
    result = []
    for name, flags in definitions.items():
        target = cases.loc[CURRENT, flags].astype(int)
        valid = past[flags].notna().all(axis=1)
        matched = past[flags].eq(target, axis="columns").all(axis=1) & valid
        for sample in ("pooled", "fresh", "spent"):
            this = past.index < CURRENT if sample == "pooled" else past["sample"] == sample
            for subset, mask in (("same", matched), ("other", valid & ~matched)):
                result.append(dict(cell=name, configuration="|".join(f"{f}={target[f]}" for f in flags),
                                   sample=sample, subset=subset, available=int((this & valid).sum()),
                                   missing=int((this & ~valid).sum()), **summarize(past[this & mask])))
    return pd.DataFrame(result)


def rank_cases(cases, features, eligible_columns):
    available = cases[eligible_columns].notna().all(axis=1)
    population = cases[available & (cases.ret_pct.notna() | (cases.index == CURRENT))].sort_index()
    # Average ranks handle ties. Divide by N after summing so ties remain exact.
    ranks = population[features].astype(float).rank(method="average")
    gaps = (ranks - ranks.loc[CURRENT]).abs()
    ranked = population.drop(index=CURRENT).copy()
    ranked["distance"] = gaps.sum(axis=1) / (len(population) * len(features))
    for f in features:
        ranked["gap_rank_" + f] = gaps[f] / len(population)
    return ranked.sort_values("distance", kind="stable")


def neighbours(cases):
    summary, details = [], []
    for design, features, required in (("primary", FEATURES, FEATURES),
                                       ("tff_years_no_tff", FEATURES, FEATURES + TFF),
                                       ("tff_years_with_tff", FEATURES + TFF, FEATURES + TFF)):
        ranked = rank_cases(cases, features, required)
        for sample in (("pooled", "fresh", "spent") if design == "primary" else ("pooled",)):
            group = ranked if sample == "pooled" else ranked[ranked["sample"] == sample]
            shown = group[["sample", "clock", "entry", "exit", "ret_pct", "down",
                           "dec_pct", "jan_pct", "distance"] + [f"gap_rank_{f}" for f in features]].copy()
            shown.insert(0, "rank", np.arange(1, 1 + len(group)))
            shown.insert(0, "comparison", sample)
            shown.insert(0, "design", design)
            details.append(shown.reset_index())
            for k in K:
                near, other = group.iloc[:k], group.iloc[k:]
                a, b = summarize(near), summarize(other)
                dn = a["down_pct"] - b["down_pct"]
                ret = a["median_pct"] - b["median_pct"]
                direction = "helps" if dn > 0 and ret < 0 else "hurts" if dn < 0 and ret > 0 else "indeterminate"
                summary.append(dict(design=design, comparison=sample, k=k, eligible=len(group),
                                    down_gap_pp=dn, median_gap_pct=ret, direction=direction,
                                    **{"near_" + key: v for key, v in a.items()},
                                    **{"rest_" + key: v for key, v in b.items()}))
    stats = pd.DataFrame(summary)
    main = stats[(stats.design == "primary") & (stats.comparison == "pooled")]
    assert set(main.k) == set(K) and (main.near_n == main.k).all() and (main.rest_n > 0).all()
    verdict = main.direction.iloc[0] if main.direction.nunique() == 1 else "indeterminate"
    stats["pooled_primary_all_k"] = np.where(
        (stats.design == "primary") & (stats.comparison == "pooled"), verdict, "")
    return pd.concat(details, ignore_index=True), stats


def snapshot(cases):
    row = cases.loc[CURRENT]
    dxy_cut = pd.read_csv(INPUTS / "state_dxy_cut.csv").iloc[0]
    assert np.isclose(row.dxy, dxy_cut.used_dxy_close, atol=1e-8)
    out = []
    for ticker, clock, field, date, reference, reference_date, gap, unit in [
        ("SPX", "Yahoo ^GSPC daily", "spx", "spx_date", "spx_ma50", None, "spx_gap_pct", "%"),
        ("DXY", f"Yahoo DX-Y.NYB NY bar {dxy_cut.last_dxy_bar_start_ny}", "dxy", "dxy_date",
         "dxy_ma50", None, "dxy_gap_pct", "%"),
        ("UST 10y", "Treasury par yield in %", "us10", "us10_date", "us10_ma50", None, "us10_gap_bp", "bp"),
        ("VIX", "Yahoo ^VIX daily", "vix", "vix_date", "vix_median252", None, "vix_gap_pct", "%"),
        ("UST 2y", "Treasury par yield in %", "us2", "curve_date", None, None, None, ""),
        ("UST 2s10s", "10y less 2y in bp", "curve_bp", "curve_date", "curve_63_bp", "curve_63_date",
         "curve_change63_bp", "bp"),
        ("EURAUD", "17:00 NY", "euraud", "euraud_date", "euraud_5_prior", "euraud_5_date",
         "euraud_5_pct", "%"),
        ("EURAUD", "17:00 NY", "euraud", "euraud_date", "euraud_21_prior", "euraud_21_date",
         "euraud_21_pct", "%")
    ]:
        age = int((ANCHOR - row[date]).days)
        out.append(dict(series=ticker, clock=clock, date=row[date], days_before_cut=age,
                        status=f"stale by {age} days" if age else "24 Dec close",
                        level=row[field], reference=reference or "", reference_value=row.get(reference),
                        reference_date=row.get(reference_date), gap=row.get(gap), unit=unit))
    return pd.DataFrame(out)


def main():
    panel = pd.read_csv(INPUTS / "state_daily.csv.gz", index_col="date", parse_dates=["date"])
    assert panel.index.is_monotonic_increasing and panel.index.is_unique and panel.index.max() == ANCHOR
    tff = pd.read_csv(INPUTS / "state_tff.csv.gz", parse_dates=["position_date"])
    fx = pd.concat([pd.read_csv(INPUTS / file, usecols=["date", "clock", "EURAUD"], parse_dates=["date"])
                    for file in ("fx_daily.csv.gz", "fx_europe.csv.gz")], ignore_index=True)
    events = pd.read_csv(TABLES / "fx_turns.csv", parse_dates=["entry", "split", "exit"])
    cases, cot = build_cases(panel, fx, tff, events)
    near, stats = neighbours(cases)
    flags = cells(cases)
    assert (flags.groupby(["cell", "sample"]).n.sum() == flags.groupby(["cell", "sample"]).available.max()).all()
    save(snapshot(cases), "snapshot")
    save(cot, "cftc")
    save(cases.reset_index(), "cases")
    save(flags, "cells")
    save(near, "nearest")
    save(stats, "comparison")
    print(stats.iloc[0].pooled_primary_all_k, int(cases.eligible.sum()), "eligible past turns")


if __name__ == "__main__":
    main()
