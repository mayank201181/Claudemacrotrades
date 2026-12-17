"""FX after a dated equity recovery, by index and currency, with exact matched controls."""
from __future__ import annotations

import argparse
from itertools import chain, combinations, product
from math import comb, prod

import numpy as np
import pandas as pd

import panel
import regimes
from positioning import FX
from snapshots import CACHE, DRAWS, ROOT

HORIZONS = (5, 10, 20, 40)
PRIMARY = "joint"
ALL = "all_stabilisations"
INCREMENT = "joint_vs_unstretched"
KEY = ["pair", "equity", "comparison", "sessions"]
EXACT_LIMIT = 10_000
PROPOSAL_LIMIT = 50_000


def grid(equities, joint_indices):
    """Give each pair its local index and SPX once. No country pooling."""
    for pair in FX:
        local = panel.LOCAL[regimes.CURRENCIES[pair]][1]
        extra = set(equities) if pair == "DXY" else set(joint_indices)
        for equity in sorted(extra | {"SPX", local}):
            if equity not in equities:
                raise ValueError("Missing equity metadata for " + equity)
            scope = "spx" if equity == "SPX" else ("local" if equity == local else "other")
            comparisons = [PRIMARY] if scope == "other" else [PRIMARY, ALL, INCREMENT]
            yield pair, equity, scope, comparisons


def forwards(prices, h):
    """Exact anchor and h subsequent observed sessions on the pair's own clock."""
    dates = prices.index
    if (h <= 0 or not dates.is_monotonic_increasing or not dates.is_unique or dates.hasnans
            or not dates.equals(dates.normalize()) or (dates.weekday >= 5).any()
            or not prices.gt(0).all() or not np.isfinite(prices).all()):
        raise ValueError("Bad FX close sequence")
    result = np.full(len(dates), np.nan)
    if len(dates) <= h:
        return result
    d = dates.to_numpy(dtype="datetime64[D]")
    segment = np.r_[0, np.cumsum(np.diff(d).astype(int) > 7)]
    days = np.busday_count(d[:-h], d[h:]) + 1
    eligible = (segment[h:] == segment[:-h]) & (5 * (h + 1) >= 4 * days)
    x = prices.to_numpy(dtype=float)
    result[:-h] = np.where(eligible, 100 * np.log(x[h:] / x[:-h]), np.nan)
    return result


def frozen_joint(stabs, frozen):
    """Reconcile every episode and recognition day to the release-dated USD7 join."""
    if (not frozen.family.eq("crowded").all() or not frozen.event.eq("stabilisation").all()
            or frozen.episode.duplicated().any() or not frozen.date.eq(frozen.known).all()
            or not stabs.date.eq(stabs.known).all() or stabs.episode.duplicated().any()):
        raise ValueError("Ambiguous stabilisation calendar")
    joint = stabs.peak_to_trough_sessions.between(21, 42) & stabs["rank"].gt(.8)
    keys = ["economy", "instrument", "episode", "date", "known", "peak_to_trough_sessions"]
    expected = stabs.loc[joint, keys].sort_values("episode").reset_index(drop=True)
    actual = frozen[keys].sort_values("episode").reset_index(drop=True)
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False, check_exact=True)
    return frozen


def disjoint(ids, h):
    """The windows (i, i+h] and (i+h, i+2h] may share one close only."""
    keep = []
    for i in ids:
        if not keep or i - keep[-1] >= h:
            keep.append(i)
    return np.array(keep, dtype=int)


def assignments(pools, h, rng):
    """Uniform unordered date sets within exact strata, conditional on no overlap.

    Enumerate short lists to avoid spurious Monte Carlo precision from reusing
    a handful of controls. The placebo summaries always use DRAWS random sets.
    """
    count = prod(comb(len(ids), k) for ids, k in pools)
    if count <= EXACT_LIMIT:
        groups = [combinations(ids.tolist(), k) for ids, k in pools]
        feasible = []
        for terms in product(*groups):
            dates = sorted(chain.from_iterable(terms))
            if all(b - a >= h for a, b in zip(dates, dates[1:])):
                feasible.append(dates)
        if not feasible:
            return None, None, "no_disjoint_match"
        exact = np.array(feasible, dtype=int)
        return exact[rng.integers(len(exact), size=DRAWS)], exact, ""
    # Ordered proposals with replacement, rejecting any duplicates or overlap,
    # give each valid set the same number of orderings within a stratum.
    draws = []
    accepted = 0
    for _ in range(PROPOSAL_LIMIT // DRAWS):
        proposed = np.column_stack([rng.choice(ids, size=(DRAWS, k)) for ids, k in pools])
        proposed.sort(axis=1)
        batch = proposed[(np.diff(proposed, axis=1) >= h).all(axis=1)]
        draws.append(batch)
        accepted += len(batch)
        if accepted >= DRAWS:
            return np.concatenate(draws)[:DRAWS], None, ""
    return None, None, "draw_limit"


def two_sided(obs, reference):
    """Conservative equal tails, counting ties and the observed statistic itself."""
    tail = min(np.count_nonzero(reference >= obs), np.count_nonzero(reference <= obs))
    return min(1., 2 * (1 + tail) / (1 + len(reference)))


def cell(dates, phase, live, y, event_dates, comparator, h, rng):
    """One index × FX quote × horizon × comparison. Missing estimates stay blank."""
    row = dict(n_calendar=len(event_dates), n_raw=0, obs_raw=np.nan, n_no_phase=0,
               n_overlap=0, n_unmatched=0, n=0, obs=np.nan, median=np.nan, positive=np.nan,
               placebo=np.nan, delta=np.nan, placebo_p05=np.nan, placebo_p95=np.nan,
               controls=0, min_controls=0, draws=0, unique_draws=0, exact_sets=np.nan,
               p=np.nan, matched_dates="")
    if not len(event_dates):
        return dict(row, reason="no_event")
    observed = live & np.isfinite(y)
    raw = np.flatnonzero(observed & dates.isin(event_dates))
    if not len(raw):
        return dict(row, reason="no_forward")
    with_phase = raw[phase[raw] != ""]
    cases = disjoint(with_phase, h)
    row.update(n_raw=len(raw), obs_raw=y[raw].mean(), n_no_phase=len(raw)-len(with_phase),
               n_overlap=len(with_phase)-len(cases))
    if not len(cases):
        return dict(row, reason="no_phase")
    candidates = observed & comparator & (phase != "")
    # Remove any return interval that overlaps a covered case, including cases
    # omitted later for missing phase, overlap, or insufficient controls.
    for i in raw:
        candidates[max(0, i - h + 1):i + h] = False
    month = dates.month.to_numpy()
    strata = {}
    for i in cases:
        strata.setdefault((month[i], phase[i]), []).append(i)
    matched, pools = [], []
    for (m, p), anchors in sorted(strata.items()):
        ids = np.flatnonzero(candidates & (month == m) & (phase == p))
        if len(ids) >= len(anchors):
            matched.extend(anchors)
            pools.append((ids, len(anchors)))
    row.update(n_unmatched=len(cases)-len(matched))
    if not matched:
        return dict(row, reason="no_match")
    row.update(controls=sum(len(ids) for ids, _ in pools),
               min_controls=min(len(ids) for ids, _ in pools))
    draws, exact, error = assignments(pools, h, rng)
    if error:
        return dict(row, n_unmatched=len(cases), reason=error)
    matched.sort()
    actual = y[matched]
    mean = actual.mean()
    placebo = y[draws].mean(axis=1)
    reference = placebo if exact is None else y[exact].mean(axis=1)
    lo, hi = np.quantile(placebo, [.05, .95])
    n = len(actual)
    return dict(row, n=n, obs=mean, median=np.median(actual), positive=(actual > 0).mean(),
                placebo=placebo.mean(), delta=mean-placebo.mean(), placebo_p05=lo, placebo_p95=hi,
                draws=len(draws), unique_draws=len(np.unique(draws, axis=0)),
                exact_sets=np.nan if exact is None else len(exact), p=two_sided(mean, reference),
                matched_dates="|".join(dates[matched].strftime("%Y-%m-%d")),
                reason="single_event" if n == 1 else "under_five" if n < 5 else "ok")


def rows(pair, equity, economy, scope, comparisons, prices, equity_dates, rank, stabs, joint):
    """The equity close and FX close must both exist on the actual reference date."""
    dates = prices.index
    phase = panel.phase(economy, dates)
    usd7 = regimes.asof(rank, dates, 3).to_numpy(dtype=float)
    live = dates.isin(equity_dates) & np.isfinite(usd7)
    all_dates = pd.DatetimeIndex(stabs.date[stabs.decline & stabs["rank"].notna()])
    joint_dates = pd.DatetimeIndex(joint.date)
    if not all_dates.isin(equity_dates).all() or not joint_dates.isin(all_dates).all():
        raise ValueError("Inconsistent equity support")
    if not np.array_equal(dates.isin(joint_dates), dates.isin(all_dates) & (usd7 > .8)):
        raise ValueError("Stale or misaligned USD7 state")
    for h in HORIZONS:
        y = forwards(prices, h)
        for comparison in comparisons:
            events = all_dates if comparison == ALL else joint_dates
            comparator = (dates.isin(all_dates) & (usd7 <= .8)
                          if comparison == INCREMENT else np.ones(len(dates), dtype=bool))
            rng = panel.rng("stabilisation", pair, equity, comparison, h)
            summary = cell(dates, phase, live, y, events, comparator, h, rng)
            yield dict(pair=pair, fx_economy=regimes.CURRENCIES[pair], equity=equity,
                       economy=economy, scope=scope, comparison=comparison, sessions=h, **summary)


def run():
    from freeze import verify
    verify()
    stabs = regimes.stabs()
    joint = frozen_joint(stabs, pd.read_csv(ROOT / "events/crowded.csv", parse_dates=["date", "known"]))
    rank = regimes.crowded("USD7", "lev")["rank"]
    markets, fx = panel.wide("markets"), panel.wide("fx")
    coverage = pd.read_csv(ROOT / "markets_coverage.csv")
    equities = coverage[coverage.kind.eq("equity")].set_index("instrument").economy.to_dict()
    records = []
    for pair, equity, scope, comparisons in grid(equities, set(joint.instrument)):
        records.extend(rows(pair, equity, equities[equity], scope, comparisons, fx[pair].dropna(),
                            markets[equity].dropna().index, rank, stabs[stabs.instrument.eq(equity)],
                            joint[joint.instrument.eq(equity)]))
    result = pd.DataFrame(records).sort_values(KEY)
    if result.duplicated(KEY).any() or not result.n.le(result.n_raw).all():
        raise ValueError("Duplicate or inconsistent event summaries")
    if not (result.n_raw == result.n + result.n_no_phase + result.n_overlap + result.n_unmatched).all():
        raise ValueError("Unexplained event attrition")
    if not ((result.n > 0) == result.p.notna()).all():
        raise ValueError("Unmatched p-value")
    if not (result.loc[result.n.gt(0), "draws"] == DRAWS).all():
        raise ValueError("Incomplete placebo draws")
    result.to_csv(CACHE / "stabilisation.csv", index=False, float_format="%.12g")
    print("DESCRIPTIVE", len(result), "stabilisation rows,", result.p.count(), "matched comparisons")


DEFINITIONS = """### FX following equity stabilisation with stretched USD positioning

- `joint` uses the frozen [crowded calendar](events/crowded.csv). Require the 10% equity calendar’s stabilisation close after a 21–42 observed-session decline from peak to trough inclusive of both length thresholds. Require the latest eligible leveraged-fund USD7 rank strictly above 80%, using the same release, expiry and missing-week checks as the FX regimes. Use the actual equity session date. Never move the date to obtain a quote.
- Compare every currency with SPX and its local index. For crosses use the base currency’s economy. DXY uses SPX once. Add the primary comparison for DXY with every other equity index and for each pair with every other index represented in the frozen crowded calendar. Keep each combination separate. For SPX and own local also show `all_stabilisations` (same decline and available USD7, any rank) and `joint_vs_unstretched` (joint cases versus eligible stabilisations at rank ≤80%). These sensitivities answer different questions.
- Require both the equity close and the same date’s 17:00 New York FX close or DXY exchange close. For h in 5, 10, 20 and 40 take 100 × log(close at t+h / close at t), in the quoted direction. A positive EURUSD change means dollar weakness. Use each quote’s next h observed sessions. Reject windows with any gap over seven calendar days or fewer than 80% of Monday–Friday dates observed including both endpoints. Use the same tests for controls.
- `n_calendar` counts input events for that index. `n_raw` and `obs_raw` describe all with an observed admissible forward window. Remove missing prior-day cycle labels, then keep the earliest non-overlapping windows (start excluded, end included). Match by month of year and exactly the same cycle label from `panel.phase` for the equity economy. Control dates require an equity close, an FX close and valid USD7 rank. Any rank is eligible except in the unstretched sensitivity. Exclude every control window sharing a return interval with any covered case. If a stratum has fewer control dates than cases remove the entire stratum. Never relax a match.
- Draw 1,000 equal-size control sets, preserving case counts in every matched stratum. The seed arguments to `panel.rng` are `stabilisation`, pair, equity, comparison and h. The pool in each stratum is sorted by date, strata by month then phase. Each set is uniform over feasible assignments, with distinct dates and no overlapping windows. Up to 10,000 candidate combinations, enumerate the disjoint assignments and sample those with replacement. Above that, propose dates independently with replacement in batches of 1,000 and accept the first 1,000 disjoint sets within 50,000 proposals. Failed matches have no estimate.
- `n`, `obs`, `median` and `positive` give the matched count, mean log percent, median log percent and positive fraction. `controls` counts date alternatives across retained strata before the disjoint-set test, `min_controls` the smallest such pool. `unique_draws` counts distinct control sets in the 1,000 draws. `placebo` is their mean return averaged over draws, `delta` the observed mean less placebo, and `placebo_p05` and `placebo_p95` the 5th and 95th percentiles of draw means. For the two-sided screening p use all feasible assignments when enumerated (`exact_sets`), otherwise the 1,000 draws. With m reference means and tail counts L ≤ observed mean and U ≥ observed mean, use min(1, 2 × (1 + min(L,U)) / (1 + m)). One or a handful of events describe individual episodes and cannot establish repeatability.
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definitions", action="store_true", help="Stage methods only, without reading outcomes")
    if parser.parse_args().definitions:
        (CACHE / "stabilisation_def.md").write_text(DEFINITIONS)
    else:
        run()
