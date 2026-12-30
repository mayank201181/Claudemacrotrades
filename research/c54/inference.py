"""Paired comparisons, shared calendar randomisation, date clusters and grading."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .cases import metric_info
from .design import (
    CURRENCIES,
    DAYS,
    FAMILY,
    FDR,
    GROUPS,
    NARROW,
    OBS,
    PERIODS,
    PRIMARY,
    SPLIT,
    shift_days,
    shifts,
)


def adjust(p):
    """Benjamini-Hochberg adjusted p-values, with absent cells receiving one."""
    x = np.nan_to_num(np.asarray(p, float), nan=1.0)
    order = x.argsort(kind="stable")
    raw = x[order] * len(x) / np.arange(1, len(x) + 1)
    q = np.empty_like(x)
    q[order] = np.minimum.accumulate(raw[::-1])[::-1].clip(0, 1)
    return q


def tails(means):
    """Both tails shown for thin cases. Only the upper tail enters the decision."""
    if not np.isfinite(means[0]):
        return 1.0, 1.0, int(np.isfinite(means[1:]).sum())
    real = means[0]
    sims = means[1:]
    known = np.isfinite(sims)
    # Empty cells count against significance. Include the observed statistic in each tail.
    high = (1 + ((~known) | (sims >= real - 1e-10)).sum()) / len(means)
    low = (1 + ((~known) | (sims <= real + 1e-10)).sum()) / len(means)
    return high, low, int(known.sum())


def mean_masked(x, valid, axis=0):
    n = valid.sum(axis=axis)
    total = np.sum(x, where=valid, axis=axis)
    return np.divide(
        total, n, out=np.full_like(total, np.nan, dtype=float), where=n > 0
    ), n


def cluster_means(x, days, mask):
    """Days sorted by original reaction close. A common circular offset preserves ties."""
    mask = np.isfinite(x) & mask
    if len(days) < 2 or (np.diff(days) > 0).all():
        return x, mask, np.arange(len(days))
    first = np.flatnonzero(np.r_[True, days[1:] != days[:-1]])
    n = np.add.reduceat(mask, first, axis=0)
    total = np.add.reduceat(np.where(mask, x, 0.0), first, axis=0)
    return total / np.maximum(n, 1), n > 0, first


def random_summary(x, days, positions, mask, h):
    values, valid, first = cluster_means(x, days, mask)
    when = positions[first]
    early = when + h < SPLIT
    late = when >= SPLIT
    return tuple(mean_masked(values, ok) for ok in (valid, valid & early, valid & late))


def week_masks(lookup, events, pos):
    """Re-evaluate rate and spot conditions in the shifted *local* calendar week."""
    num = DAYS.values.astype("datetime64[D]").astype(int)
    dates = num[pos] - events.news_to_session_days.to_numpy()[:, None]
    monday = dates - (dates + 3) % 7
    rate = np.zeros(pos.shape, bool)
    spot = np.zeros_like(rate)
    known = np.zeros_like(rate)
    recent = np.zeros_like(rate)

    def day(t):
        return int(t.to_datetime64().astype("datetime64[D]").astype(int))

    for c, index in events.groupby("ccy").groups.items():
        entry = lookup[c]
        m = monday[index]
        news = dates[index]
        for kind, a in [("rate", rate), ("spot", spot)]:
            first = {day(k): day(min(v)) for k, v in entry["flags"][kind].items() if v}
            if not first:
                continue
            low = min(first)
            time = np.full(max(first) - low + 2, 10**8)
            for k, v in first.items():
                time[k - low] = v
            matched = time[np.clip(m - low, -1, len(time) - 1)]
            a[index] = matched < 10**8
            recent[index] |= matched < news
        known[index] = (
            (news >= day(entry["start"])) & (news <= day(entry["stop"]) + 6)
        ) | rate[index]
    return rate, spot, known, recent


def contains(series, value):
    return series.map(lambda s: value in s.split("|")).to_numpy()[:, None]


@dataclass
class Cell:
    universe: str
    group: str
    indices: np.ndarray
    mask: np.ndarray


class Grid:
    """Evaluation matrices by event and draw. Column zero is the observed calendar."""

    def __init__(self, book, events, paths, lookup, offsets):
        self.book, self.events, self.paths = book, events, paths
        self.days = events.day.to_numpy(dtype=int)
        self.pos = shift_days(self.days[:, None], offsets[None, :])
        self.side = events.sign.to_numpy(dtype=int)[:, None]
        self.block = events.groupby(["pair", "lag"]).groups
        signed = self.get(lambda p: p.t60) * self.side
        dxy = self.get(lambda p: p.dollar)
        place = self.get(lambda p: p.place)
        rate, spot, known, prior = week_masks(lookup, events, self.pos)
        first = events.stage.eq("first").to_numpy()[:, None]
        a = signed < 0
        m = {
            "all": np.ones(first.shape, bool),
            "with": signed > 0,
            "against": a,
            "dollar_up": dxy > 0,
            "dollar_down": dxy < 0,
            "near_high": place == 1,
            "near_low": place == -1,
            "interior": place == 0,
            "first": first,
            "repeat": ~first,
            "rate_week": rate,
            "spot_week": spot,
            "rate_and_spot": rate & spot,
            "no_companion_seen": known & ~rate & ~spot,
            "prior_action": prior,
            "no_prior_action_seen": known & ~prior,
            "against_first": a & first,
            "against_repeat": a & ~first,
            "against_extreme": a & (np.abs(place) == 1),
            "against_interior": a & (place == 0),
            "against_dollar_up": a & (dxy > 0),
            "against_dollar_down": a & (dxy < 0),
        }
        for f in FAMILY:
            m[f] = contains(events.families, f.removeprefix("type_"))
            for s in ("with", "against"):
                m[f + "_" + s] = m[f] & m[s]
        for kind in (
            "positions",
            "exporter",
            "other_limits",
            "pension_swap",
            "pension_hedge",
        ):
            m[kind] = contains(events.channels, kind)
        m["hour_known"] = events.hour_known.to_numpy()[:, None]
        m["deferred"] = events.deferred.to_numpy()[:, None]
        m["immediate_or_undated"] = ~m["deferred"]
        m["non_retroactive"] = ~events.retroactive.to_numpy()[:, None]
        m["stronger_local"] = self.side < 0
        m["weaker_local"] = self.side > 0
        m["reserves"] = contains(events.tools, "fx_deposit_rrr") | contains(
            events.tools, "fx_forward_reserve"
        )
        m["oil_window"] = contains(events.tools, "oil_window")
        # Strip out general portfolio, financing and investment-eligibility reforms.
        core = (
            m["positions"]
            | m["exporter"]
            | m["pension_hedge"]
            | m["type_window"]
            | m["reserves"]
        )
        for tool in (
            "ferr_user",
            "ferr_dealer",
            "inflow_urr",
            "bank_fx_lcr",
            "fx_liability_levy",
            "fx_liquidity_floor",
            "cnh_liquidity_rrr",
            "fx_purchase",
            "fx_purchase_docs",
            "nr_accounts",
            "glc_repatriation",
            "state_repatriation_order",
            "portfolio_dndf",
            "partner_dndf",
        ):
            core |= contains(events.tools, tool)
        m["core"] = core
        m["core_against"] = core & a
        m["core_with"] = core & (signed > 0)
        m["other_limits_against"] = m["other_limits"] & a
        for f in NARROW:
            for s in ("with", "against"):
                m[f + "_" + s] = m[f] & m[s]
        if set(m) != set(GROUPS):
            raise ValueError("Fixed test family changed")
        self.masks = m
        if not np.array_equal(
            rate[:, 0], events.week.isin(["rate", "both"]).to_numpy()
        ):
            raise ValueError("Observed week does not reproduce")
        if not np.array_equal(
            spot[:, 0], events.week.isin(["spot", "both"]).to_numpy()
        ):
            raise ValueError("Observed spot week does not reproduce")

    def get(self, fn):
        values = np.full(self.pos.shape, np.nan)
        for (c, lag), index in self.block.items():
            x = fn(self.paths[self.book, c, lag])
            if x is not None:
                values[index] = x[self.pos[index]]
        return values

    def payoff(self, metric):
        def raw(p):
            return p.measures[metric].change if metric in p.measures else None

        if metric_info(metric)[2]:
            return self.get(raw)
        return self.get(raw) * self.side - self.get(lambda p: p.measures[metric].cost)

    def cells(self, metric):
        # Broad pool contains one RMB target only. CNY always has its own comparator row.
        for universe in ["pool", *sorted(self.events.pair.unique())]:
            if metric == "iv_20" and (universe != "CNH" or self.book != "ny17"):
                continue
            eligible = (
                self.events.pool
                if universe == "pool"
                else self.events.pair.eq(universe)
            ).to_numpy()
            for group in GROUPS:
                mask = self.masks[group]
                ii = np.flatnonzero(eligible & mask[:, 0])
                if not len(ii) and not (universe == "pool" and group in PRIMARY):
                    continue
                # Dynamic states must be evaluated on *all* the original cases at each shift.
                chosen = np.flatnonzero(eligible) if mask.shape[1] > 1 else ii
                yield Cell(universe, group, chosen, mask[chosen])


def finite_mean(a):
    b = np.asarray(a, float)
    b = b[np.isfinite(b)]
    return float(b.mean()) if len(b) else np.nan


def by_date(x, days):
    if not len(days):
        return np.array([]), np.array([], int)
    first = np.flatnonzero(np.r_[True, days[1:] != days[:-1]])
    good = np.isfinite(x)
    sums = np.add.reduceat(np.where(good, x, 0.0), first)
    cnt = np.add.reduceat(good, first)
    return np.divide(sums, cnt, out=np.full(len(cnt), np.nan), where=cnt > 0), days[
        first
    ]


def stress(net, days, pairs, direct):
    date_net, unique = by_date(net, days)
    years = DAYS.year.to_numpy()[unique]
    ys, ix = np.unique(years, return_inverse=True)
    chosen = ys[np.argsort(-np.bincount(ix, weights=date_net), kind="stable")[:2]]
    drop = ~np.isin(years, chosen)
    excrisis = ~np.isin(years, [2008, 2020])
    out = {
        "best_years": "|".join(map(str, chosen)),
        "ex_best2_n": int(drop.sum()),
        "ex_best2_net": finite_mean(date_net[drop]),
        "ex_08_20_n": int(excrisis.sum()),
        "ex_08_20_net": finite_mean(date_net[excrisis]),
        "ex_fx_n": 0,
        "ex_fx_net": np.nan,
    }
    for c in [*CURRENCIES, "CNY", "cross"]:
        keep = (pairs != c) if c != "cross" else direct
        clean, _ = by_date(net[keep], days[keep])
        out["ex_" + c + "_n"] = len(clean)
        out["ex_" + c + "_net"] = finite_mean(clean)
    return out


def describe(arr, idx, days, vol):
    def get(col):
        return by_date(arr[col][idx], days)[0]

    def average(x):
        return finite_mean(by_date(x, days)[0])

    gross, net, matched, excess = (
        get("gross"),
        get("net"),
        get("control_net"),
        get("excess"),
    )
    n = len(net)
    result = arr["result"][idx]
    row = {
        "n": n,
        "legs": len(idx),
        "gross": finite_mean(gross),
        "cost_bp": finite_mean(get("cost_bp")),
        "net": finite_mean(net),
        "median_net": float(np.median(net)) if n else np.nan,
        "positive_net_pct": 100 * finite_mean(net > 0),
        "matched_n": int(np.isfinite(excess).sum()),
        "control_net": finite_mean(matched),
        "control_positive_pct": 100 * finite_mean(matched[np.isfinite(matched)] > 0),
        "paired_positive_pct": 100
        * finite_mean(get("paired_net")[np.isfinite(matched)] > 0),
        "paired_net": finite_mean(get("paired_net")),
        "excess": finite_mean(excess),
    }
    if not vol:
        row.update(
            z=finite_mean(get("z")),
            net_z=finite_mean(get("net_z")),
            class_n=len(np.unique(days[result != ""])),
            normal_n=int(np.isfinite(get("z")).sum()),
            big_day_pct=100 * finite_mean(get("big")),
            paired_turn_n=int(np.isfinite(get("paired_turn_pct")).sum()),
            paired_z_n=int(np.isfinite(get("excess_z")).sum()),
            paired_net_z=finite_mean(get("paired_net_z")),
            control_net_z=average(
                np.where(
                    np.isfinite(arr["excess_z"][idx]), arr["control_net_z"][idx], np.nan
                )
            ),
            excess_z=finite_mean(get("excess_z")),
            control_turn_pct=finite_mean(get("control_turn_pct")),
            paired_turn_pct=finite_mean(get("paired_turn_pct")),
        )
        for kind in ("turn", "pause", "carry"):
            row[kind + "_pct"] = 100 * average(
                np.where(result == "", np.nan, (result == kind).astype(float))
            )
    else:
        row.update(
            pre_vol=finite_mean(get("pre_vol")), post_vol=finite_mean(get("post_vol"))
        )
    return row


def thin_rows(table, idx, key, period, n, upper, lower, valid):
    for i in idx:
        x = table.iloc[i]
        yield {
            "test": key,
            "period": period,
            "n": n,
            "session": x.session,
            "news_date": x.news_date,
            "start": x.start,
            "end": x.end,
            "pair": x.pair,
            "book": x.book,
            "metric": x.metric,
            "unit": x.unit,
            "sign": x.sign,
            "rule_ids": x.rule_ids,
            "raw_bp": x.raw_bp,
            "gross": x.gross,
            "cost_bp": x.cost_bp,
            "net": x.net,
            "z": x.z,
            "net_z": x.net_z,
            "normal_bp": x.normal_bp,
            "big": x.big,
            "pre_vol": x.pre_vol,
            "post_vol": x.post_vol,
            "control_n": x.control_n,
            "control_cost_bp": x.control_cost_bp,
            "control_net": x.control_net,
            "control_z_n": x.control_z_n,
            "control_net_z": x.control_net_z,
            "excess_z": x.excess_z,
            "excess": x.excess,
            "result": x.result,
            "p_ge": upper,
            "p_le": lower,
            "valid_shifts": valid,
            "warning": "Thin. Descriptive only.",
        }


def evaluate(book, events, paths, lookup, cases, offsets=None):
    """One time grid and one family for all horizons and conditions."""
    offsets = shifts() if offsets is None else offsets
    grid = Grid(book, events, paths, lookup, offsets)
    rows, thin = [], []
    labels = [""] * len(events)
    for group, m in grid.masks.items():
        for i in np.flatnonzero(m[:, 0]):
            labels[i] += ("|" if labels[i] else "") + group
    cases["groups"] = cases.event_no.map(dict(enumerate(labels)))
    for metric in OBS:
        part = cases.loc[cases.metric.eq(metric)]
        if part.empty:
            continue
        _, h, vol = metric_info(metric)
        table = part.set_index("event_no").reindex(np.arange(len(events)))
        arr = {c: table[c].to_numpy() for c in table}
        x = grid.payoff(metric)
        np.testing.assert_allclose(arr["net"], x[:, 0], equal_nan=True, atol=1e-10)
        for cell in grid.cells(metric):
            universe, group, ii, m = cell.universe, cell.group, cell.indices, cell.mask
            selected = ii[m[:, 0] & np.isfinite(x[ii, 0])]
            primary = (
                book == "ny17"
                and universe == "pool"
                and group in PRIMARY
                and metric != "iv_20"
            )
            if not len(selected) and not primary:
                continue
            key = f"{book}.{universe}.{group}.{metric}"
            summary = random_summary(x[ii], grid.days[ii], grid.pos[ii], m, h)
            row = {
                "test": key,
                "book": book,
                "universe": universe,
                "group": group,
                "metric": metric,
                "primary": int(primary),
                "unit": "vol pts" if vol else "bp",
                "draws": len(offsets) - 1,
            }
            for period, (means, counts) in zip(PERIODS, summary):
                pick = (
                    selected
                    if period == "all"
                    else selected[arr["period"][selected] == period]
                )
                upper, lower, valid = tails(means)
                view = describe(arr, pick, grid.days[pick], vol)
                if view["n"] != counts[0] or not np.isclose(
                    view["net"], means[0], equal_nan=True, atol=1e-9
                ):
                    raise ValueError("Calendar mismatch: " + key + " " + period)
                null = means[1:]
                view.update(
                    p_ge=upper,
                    p_le=lower,
                    valid_shifts=valid,
                    mean_placebo=finite_mean(null),
                    median_shift_n=np.median(counts[1:]),
                )
                prefix = "" if period == "all" else period + "_"
                row.update({prefix + k: v for k, v in view.items()})
                if universe != "pool" and 3 <= len(pick) <= 9:
                    thin.extend(
                        thin_rows(
                            table, pick, key, period, len(pick), upper, lower, valid
                        )
                    )
            row.update(
                stress(
                    arr["net"][selected],
                    grid.days[selected],
                    arr["pair"][selected],
                    arr["direct_ok"][selected] == 1,
                )
            )
            rows.append(row)
        print(book, metric, "tests", len(rows), flush=True)
    return pd.DataFrame(rows), pd.DataFrame(thin)


def grade_text(r):
    """A concrete diagnostic even when a test has very few price observations."""
    unit = r.unit
    if not r.n:
        return (
            "The notice identifies a direction.",
            "No usable event dates (0).",
            "The sign is documented. The price response is unknown.",
        )

    def number(v):
        return f"{v:+.1f} {unit}" if np.isfinite(v) else "unobserved"

    headline = "lower volatility" if unit == "vol pts" else "the intended move"
    if r.net > 0:
        appeal = f"The mean favours {headline} by {number(r.net)}."
    elif r.early_net > 0:
        appeal = f"Through 2018 the mean was {number(r.early_net)}."
    elif r.late_net > 0:
        appeal = f"Since 2019 the mean was {number(r.late_net)}."
    elif r.gross > 0:
        appeal = f"Before costs the move was {number(r.gross)}."
    elif r.positive_net_pct > 0:
        appeal = f"{r.positive_net_pct:.0f}% of dates favoured {headline}."
    else:
        appeal = f"The stated mechanism suggested {headline}."
    problems = []
    if r.gross < 0:
        problems.append(
            f"the raw response went the other way by {abs(r.gross):.1f} {unit}"
        )
    if not r.passes:
        problems.append(f"adjusted p was {r.q_used:.3f}")
    if not r.holds:
        if min(r.early_n, r.late_n) < 3:
            problems.append(
                f"the two periods had {int(r.early_n)} and {int(r.late_n)} dates"
            )
        else:
            problems.append(
                f"period means were {number(r.early_net)} and {number(r.late_net)}"
            )
    if not r.beats:
        problems.append(
            f"only {int(r.matched_n)} matched dates"
            if r.matched_n < 3
            else f"excess over controls was {number(r.excess)}"
        )
    broken = (
        (". ".join(s[0].upper() + s[1:] for s in problems) + ".") if problems else ""
    )
    if r.ex_best2_net > 0 and r.ex_best2_n >= 3:
        case = f"Dropping the best two years leaves {number(r.ex_best2_net)}."
    elif r.excess > 0:
        case = f"It beat paired controls by {number(r.excess)} on {int(r.matched_n)} dates."
    elif r.ex_08_20_net > 0 and r.ex_08_20_n >= 3:
        case = f"Outside 2008 and 2020 the mean was {number(r.ex_08_20_net)}."
    elif r.median_net > 0:
        case = f"The median was {number(r.median_net)}."
    elif r.positive_net_pct > 0:
        case = f"Some dates still worked ({r.positive_net_pct:.0f}%)."
    else:
        case = f"No positive date survived in {int(r.n)} observations."
    return appeal, broken, case


def grade(t, check_size=True):
    t = t.copy()
    primary = t.primary.eq(1)
    if check_size and primary.sum() != len(PRIMARY) * 9:
        raise ValueError("Primary family incomplete")
    t["q_primary"] = np.nan
    t.loc[primary, "q_primary"] = adjust(t.loc[primary, "p_ge"])
    # Descriptive guard for claims of a reversal. Never changes the grade or evidence rule.
    t["p_two_sided"] = (2 * t[["p_le", "p_ge"]].min(axis=1)).clip(upper=1)
    t["q_two_sided"] = np.nan
    t.loc[primary, "q_two_sided"] = adjust(t.loc[primary, "p_two_sided"])
    # Nine FX/RV outcomes x (10 NY + 9 reference universes), plus CNH IV.
    family_size = len(GROUPS) * (9 * 19 + 1)
    if len(t) > family_size or t.test.duplicated().any():
        raise ValueError("Extra or duplicate hypotheses")
    t["q_all"] = adjust(np.r_[t.p_ge.to_numpy(), np.ones(family_size - len(t))])[
        : len(t)
    ]
    t["q_used"] = t.q_primary.fillna(t.q_all)
    t["passes"] = t.q_used.le(FDR) & t.net.gt(0)
    t["holds"] = t.early_net.gt(0) & t.late_net.gt(0) & t.early_n.ge(3) & t.late_n.ge(3)
    t["beats"] = t.excess.gt(0) & t.matched_n.ge(3)
    count = t[["passes", "holds", "beats"]].sum(axis=1)
    t["grade"] = np.select(
        [t.gross.lt(0), count == 3, count == 2], ["D", "A", "B"], default="C"
    )
    t["small_sample"] = t.n.lt(10)
    t["decision"] = np.select(
        [t.n.eq(0), t.small_sample, ~primary],
        ["no data", "description only", "secondary"],
        default="primary",
    )
    diagnostics = [
        grade_text(r) if r.grade in ("C", "D") else ("", "", "") for r in t.itertuples()
    ]
    t[["what_looked_good", "what_broke_it", "what_still_speaks_for_it"]] = diagnostics
    return t.sort_values(
        ["primary", "book", "universe", "group", "metric"],
        ascending=[False, True, True, True, True],
        kind="stable",
    ).reset_index(drop=True)
