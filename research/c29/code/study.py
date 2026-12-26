"""Fixed test catalogue. A cell is a type, market, measured date and price lens.

Issuer records are the audit unit. Date clusters alone determine test weights.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ledger import ASSETS
from panel import Panel, WINDOWS, KEYS, CORE, SHEET, iso, OUT
from scaling import BINS, LABELS, bins
from randomization import average, statistics, correct, mean, slope, SPLIT

BASE = ["asset_class", "lens", "kind", "market", "unsigned", "anchor"]
ID = ["asset_class", "lens", "scope", "flow", "market", "condition", "measure", "window"]
PRIMARY = ["usd", "peer", "local"]
MIN = 10


def grouped_average(x, labels, ng):
    """Equal-weight means of the rows attached to each label."""
    a = x[:, None] if x.ndim == 1 else x
    result = average(np.ascontiguousarray(a, dtype=float), labels, ng)
    return result[:, 0] if x.ndim == 1 else result


def collapse(x, index):
    return grouped_average(x, index, int(index.max() + 1))


def latest(x, index, n):
    result = np.full(n, -1000000, dtype="i4")
    np.maximum.at(result, index, x)
    return result


def earliest(x, index, n):
    result = np.full(n, 1000000, dtype="i4")
    np.minimum.at(result, index, x)
    return result


def cell_input(book, w):
    r = np.flatnonzero(book.dates_valid(w))
    d = book.meta.iloc[r].reset_index(drop=True)
    d["anchor"] = book.anchor[r]
    d["sgn"] = book.sign[r, w]
    d["unit"] = "price bp"
    d.loc[d.asset_class == "bond", "unit"] = "rally bp"
    d["entry"] = book.a[r, w]
    d["exit"] = book.b[r, w]
    d["size"] = book.sz[r, w]
    d["rows"] = 1
    return d, r


class Cells:
    def __init__(self, book, w, d, r, sized=False):
        if sized:
            mask = (d["size"] > 0).values
            d = d.loc[mask].reset_index(drop=True)
            r = r[mask]
        self.w = w
        self.key = KEYS[w]
        self.sized = sized
        self.empty = d.empty
        if self.empty:
            return
        # With multiple lines on the same date sum verified same-side amounts.
        # Never sum exposures across asset classes or cash-flow stages.
        ix = (
            d.groupby(BASE + (["sgn"] if sized else []), sort=False, observed=True)
            .ngroup()
            .to_numpy("i8")
        )
        first = ~pd.Series(ix).duplicated().values
        self.d = d.loc[first].copy().reset_index(drop=True)
        self.d["rows"] = np.bincount(ix)
        n = len(self.d)
        if sized:
            self.d["size"] = np.bincount(ix, weights=d["size"])
            self.d["bucket"] = bins(self.d["size"])
        self.bp = collapse(book.bp[r, w], ix)
        self.z = collapse(book.z[r, w], ix)
        self.cost = collapse(book.fee[r, w], ix)
        self.cost_z = collapse(book.fee[r, w] / book.norm[r, w], ix)
        self.entry = earliest(d.entry.values, ix, n)
        self.exit = latest(d.exit.values, ix, n)
        self.cal = self.d.anchor.to_numpy()
        self.assets = self.d.asset_class.to_numpy()
        self.signs = collapse(d.sgn.to_numpy(float), ix)
        self.nrows = self.d.rows.to_numpy()
        self.ids = self.d.event_id.to_numpy()
        self.sizes = self.d["size"].to_numpy()
        self.market = pd.factorize(self.d.asset_class + "/" + self.d.market)[0]
        self.paths = None
        if w == 0:
            self.path_exit = latest(book.b[r, KEYS.index("post10")], ix, n)
            self.paths = collapse(book.path[r], ix)
            self.path_z = collapse(book.path[r] / book.norm[r, w, None], ix)

    def select(self, ix):
        """Market averages then date averages, including when multiple types coincide."""
        group = self.cal[ix].astype(np.int64) * 100000 + self.market[ix]
        assert self.market.max() < 100000
        uniq, ii = np.unique(group, return_inverse=True)
        dates, jj = np.unique(uniq // 100000, return_inverse=True)

        def agg(a):
            arr = a[ix]
            if len(uniq) != len(ix):
                arr = collapse(arr, ii)
            else:
                arr = arr[np.argsort(ii)]
            return collapse(arr, jj) if len(dates) != len(uniq) else arr

        return dates, agg, jj[ii]


def split_groups(d, ix, cols):
    if not len(ix):
        return
    data = d.iloc[ix]
    for k, j in data.groupby(cols, sort=False, observed=True).indices.items():
        yield (k if isinstance(k, tuple) else (k,)), ix[j]


@dataclass(frozen=True)
class Group:
    asset_class: str
    lens: str
    scope: str
    flow: str
    market: str = "*"
    condition: str = "all"
    magnitude: bool = False
    standardized: bool = False


def catalogue(c):
    """All keys are attributes of the dates, read before testing any outcome."""
    frame = c.d
    use = np.arange(len(frame))
    for (a, lens, mag), ix in split_groups(frame, use, ["asset_class", "lens", "unsigned"]):
        if c.sized and (mag or c.key not in CORE):
            continue
        if not c.sized:
            yield Group(a, lens, "class", "all", magnitude=mag, standardized=True), ix
            if a == "fx" and not mag:
                for (k,), j in split_groups(frame, ix, ["family"]):
                    yield Group(a, lens, "family", k), j
                for (k,), j in split_groups(frame, ix, ["ccy"]):
                    yield Group(a, lens, "currency", "all", k), j
            for (kind,), j in split_groups(frame, ix, ["kind"]):
                yield Group(a, lens, "type", kind, magnitude=mag), j
                if kind in ("hedge_month", "hedge_quarter"):
                    for (k,), s in split_groups(frame, j, ["sgn"]):
                        yield (
                            Group(
                                a, lens, "state", kind, condition="equity_up" if k > 0 else "equity_down"
                            ),
                            s,
                        )
                for (m,), s in split_groups(frame, j, ["market"]):
                    if len(s) >= 3:
                        yield Group(a, lens, "market", kind, m, magnitude=mag), s
        else:
            yield Group(a, lens, "curve", "all", standardized=True), ix
            for (bucket,), j in split_groups(frame, ix, ["bucket"]):
                yield Group(a, lens, "bucket", "all", condition=LABELS[bucket], standardized=True), j
            for (kind,), j in split_groups(frame, ix, ["kind"]):
                for (k,), s in split_groups(frame, j, ["bucket"]):
                    yield Group(a, lens, "bucket", kind, condition=LABELS[k]), s
                for lo, label in zip(BINS, ["≥0.1%", "≥1%", "≥10%", "≥100%"]):
                    s = j[c.sizes[j] >= lo]
                    if len(s) >= 3:
                        yield Group(a, lens, "threshold", kind, condition=label), s
    # One vote per market per date. No mixture of the two FX lenses.
    for mask, tag in [(frame.primary, "primary"), (frame.available, "reference_mix")]:
        x = np.flatnonzero(mask & ~frame.unsigned)
        if c.sized:
            if c.key not in CORE:
                continue
            yield Group("all", tag, "curve", "all", standardized=True), x
            for (bucket,), j in split_groups(frame, x, ["bucket"]):
                yield Group("all", tag, "bucket", "all", condition=LABELS[bucket], standardized=True), j
        else:
            yield Group("all", tag, "pool", "all", standardized=True), x


def time_shape(c, ix, g):
    if (
        c.paths is None
        or g.magnitude
        or g.scope not in ("type", "family", "market", "state", "pool", "bucket")
    ):
        return None
    values = c.path_z if g.standardized else c.paths
    complete = ix[np.isfinite(values[ix, -1])]
    if len(complete) < 3:
        return None
    dates, agg, t = c.select(complete)
    if len(dates) < 3:
        return None
    points = agg(values)
    enter = earliest(c.entry[complete], t, len(dates))
    finish = latest(c.path_exit[complete], t, len(dates))
    result = {}
    for prefix, sel in [
        ("", np.ones(len(points), dtype=bool)),
        ("fit_", (dates < SPLIT) & (finish < SPLIT)),
        ("hold_", (dates >= SPLIT) & (enter >= SPLIT)),
    ]:
        vals = points[sel]
        result[prefix + "n"] = len(vals)
        if len(vals):
            avg = vals.mean(axis=0)
            result.update({prefix + f"t{j - 11:+d}": m for j, m in enumerate(avg)})
            if len(vals) >= 3:
                result.update({prefix + k: v for k, v in describe_path(avg).items()})
    return result


def describe_path(avg):
    """First peak and first half crossing. The preceding trough can be later than that crossing."""
    assert len(avg) == 22
    top = int(np.argmax(avg))
    positive = avg[top] > 0
    origin = np.flatnonzero(avg[: top + 1] == np.min(avg[: top + 1]))[-1]
    half = next((j for j in range(top + 1) if avg[j] >= avg[top] / 2), 0)
    return dict(
        first_positive_step=origin - 10 if positive else np.nan,
        half_day=half - 11 if positive else np.nan,
        peak_day=top - 11 if positive else np.nan,
        peak=avg[top],
        through_minus1=avg[10],
        through_day=avg[11],
        after_10=avg[-1] - avg[11],
        over_early="yes"
        if positive and top < 11 and avg[-1] <= avg[11]
        else "no"
        if positive
        else "no positive peak",
    )


def class_checks(c, g, ix, stats):
    out = {}
    for a in ASSETS:
        k = f"ex_{a}"
        if g.asset_class != "all":
            out[k] = np.nan if a == g.asset_class else stats["net"]
            out["n_" + k] = 0 if a == g.asset_class else stats["n"]
        else:
            rem = ix[c.assets[ix] != a]
            if len(rem):
                cal, agg, _ = c.select(rem)
                fee_multiple = 2 if c.key == "early_less_late" else 1
                out[k] = mean(agg(c.z[:, 0] - fee_multiple * c.cost_z))
                if g.scope == "curve":
                    out["slope_" + k] = slope(agg(np.log10(c.sizes)), agg(c.z[:, 0]))
                out["n_" + k] = len(cal)
            else:
                out[k] = np.nan
                out["n_" + k] = 0
    return out


def evaluate(c, g, ix, thin, paths):
    if len(ix) < 3:
        return None
    cal, agg, t = c.select(ix)
    n = len(cal)
    if n < 3:
        return None
    fee = agg(c.cost_z if g.standardized else c.cost)
    raw = agg(c.z if g.standardized else c.bp)
    start = earliest(c.entry[ix], t, n)
    end = latest(c.exit[ix], t, n)
    unit = "z" if g.standardized else "rally bp" if g.asset_class == "bond" else "price bp"
    symbol = (
        "magnitude" if g.magnitude else "early minus late" if c.key == "early_less_late" else "direction"
    )
    header = dict(
        asset_class=g.asset_class,
        lens=g.lens,
        scope=g.scope,
        flow=g.flow,
        market=g.market,
        condition=g.condition,
        measure=symbol,
        window=c.key,
        unit=unit,
    )
    if c.key == "early_less_late":
        fee = fee * 2
    sz = np.log10(c.sizes[ix]) if c.sized else None
    if c.sized:
        # Aggregate logs in the same order as the dependent variable.
        x = np.zeros(len(c.d))
        x[ix] = sz
        sz = agg(x)
    stats = statistics(cal, raw, fee, start, end, sz if g.scope == "curve" else None, not g.magnitude)
    stats.update(class_checks(c, g, ix, stats))
    stats["source_rows"] = int(c.nrows[ix].sum())
    stats["market_days"] = len(ix)
    stats["median_multiple"] = np.median(10**sz) if c.sized else np.nan
    z = agg(c.z[:, 0])
    stats["mean_z"] = mean(z)
    fit = (cal < SPLIT) & (end < SPLIT)
    hold = (cal >= SPLIT) & (start >= SPLIT)
    stats["fit_mean_z"] = mean(z[fit])
    stats["hold_mean_z"] = mean(z[hold])
    stats["cost_z"] = mean(agg(c.cost_z)) * (2 if c.key == "early_less_late" else 1)
    if g.scope == "market":
        cohorts = [
            ("all", "", np.ones(len(cal), dtype=bool)),
            ("through 2018", "fit_", fit),
            ("since 2019", "hold_", hold),
        ]
        # A thin whole history is listed once. Also retain thin split-period
        # results for a market with ten or more dates across its full history.
        for period, prefix, take in cohorts[:1] if n < 10 else cohorts[1:]:
            count_dates = stats[prefix + "n"]
            if not 3 <= count_dates <= 9:
                continue
            sg = agg(c.signs)
            count = np.bincount(t, weights=c.nrows[ix])
            for j in np.flatnonzero(take):
                thin.append(
                    header
                    | dict(
                        period=period,
                        date=str(iso(cal[j])),
                        entry=str(iso(start[j])),
                        exit=str(iso(end[j])),
                        n=count_dates,
                        source_rows=int(count[j]),
                        first_event_id=c.ids[ix[t == j][0]],
                        expected_sign=sg[j],
                        gross=raw[j, 0],
                        cost=fee[j],
                        net=raw[j, 0] - fee[j],
                        z=z[j],
                        matched_mean=stats[prefix + "matched"],
                        chance_p=stats[prefix + "p"],
                        sign_chance_p=stats[prefix + "hit_p"],
                        warning="3–9 date clusters. Descriptive only.",
                    )
                )
    if c.w == 0:
        timing = time_shape(c, ix, g)
        if timing:
            paths.append(header | timing)
    return header | stats


def number(x):
    if not np.isfinite(x):
        return "unavailable"
    return f"{x:+.4g}"


def explain(r):
    """Short, numeric review of each failure. Never infer mechanism from a price path."""
    if r.grade in ("A", "B"):
        return "", "", ""
    if r.measure == "magnitude":
        return (
            f"Absolute move {r.gross:.3g} {r.unit}.",
            f"No signed prediction. Matched absolute move {number(r.matched)}.",
            f"{r.n} dates inform the volatility comparison only.",
        )
    merits = [
        (v, k)
        for v, k in [
            (r.fit_net, "early net"),
            (r.hold_net, "later net"),
            (r.gross, "gross"),
            (r.ex_best2, "net outside the best two years"),
        ]
        if np.isfinite(v) and v > 0
    ]
    if merits:
        v, k = max(merits)
        seen = f"{k.capitalize()} {number(v)} {r.unit}."
    else:
        seen = f"The proposed sign occurred on {r.hit:.1%} of dates."
    if r.n < MIN:
        broken = f"Only {r.n} date clusters. Need {MIN}."
    elif r.measure == "early minus late":
        broken = f"Timing contrast {number(r.gross)}. No independent directional payoff."
    elif r.gross < 0:
        broken = f"Gross {number(r.gross)} {r.unit} against the proposed sign."
    elif r.net <= 0:
        broken = f"The cost of {r.cost:.3g} {r.unit} leaves {number(r.net)}."
    elif r.fit_n < MIN or r.hold_n < MIN:
        broken = f"Early and later counts {r.fit_n} and {r.hold_n}. Need {MIN} in each."
    elif r.fit_net <= 0 or r.hold_net <= 0:
        broken = f"Net {number(r.fit_net)} early and {number(r.hold_net)} later."
    elif not r.passes:
        broken = f"Adjusted probability {number(r.q)} against a 10% cut."
    else:
        broken = f"Net {number(r.net)} versus matched {number(r.matched)}."
    if np.isfinite(r.matched) and r.gross > r.matched:
        support = f"Gross beat the shifted dates by {r.gross - r.matched:.3g} {r.unit}."
    elif r.ex_2008_2020 > 0:
        support = f"Net outside 2008 and 2020 was {number(r.ex_2008_2020)}."
    elif r.hit > 0.5:
        support = f"The sign held on {r.hit:.1%} of dates."
    elif r.hold_net > 0:
        support = f"Later net was {number(r.hold_net)} over {r.hold_n} dates."
    elif r.fit_net > 0:
        support = f"Early net was {number(r.fit_net)} over {r.fit_n} dates."
    else:
        support = f"No residual directional support. Worst net {number(r.worst_net)}."
    return seen, broken, support


def grade(t):
    t["passes"] = t.q.le(0.10) & t.gross.gt(t.matched)
    t["holds"] = t.fit_n.ge(MIN) & t.hold_n.ge(MIN) & t.fit_net.gt(0) & t.hold_net.gt(0)
    t["beats"] = t.net.gt(t.matched) & t.net.gt(0)
    score = t[["passes", "holds", "beats"]].sum(axis=1)
    # Keep the mechanical grades separate from confirmatory eligibility.
    t["grade"] = np.select(
        [t.n.lt(MIN) | t.measure.ne("direction"), t.gross.lt(0), score.eq(3), score.eq(2)],
        ["C", "D", "A", "B"],
        default="C",
    )
    t["primary_test"] = (
        t.lens.isin(PRIMARY + ["primary"]) & t.window.isin(CORE) & t.measure.eq("direction")
    )
    t["inference"] = np.select(
        [
            t.n.lt(MIN),
            t.measure.eq("magnitude"),
            t.lens.isin(["reference", "ref_peer", "reference_mix"]),
            ~t.primary_test,
        ],
        ["thin", "magnitude only", "other fixing", "diagnostic"],
        default="primary",
    )
    t[["appeal", "break_point", "residual"]] = [explain(r) for r in t.itertuples()]
    return t


def choose(t):
    # Training periods alone set the window. Prefer shorter windows then
    # earlier catalogue order if two training scores coincide.
    eligible = t.measure.eq("direction") & t.window.isin(CORE) & t.fit_n.ge(MIN) & t.fit_matched.notna()
    t["fit_score"] = np.nan
    length = t.window.map({k: b - a for k, (a, b) in WINDOWS.items()})
    t.loc[eligible, "fit_score"] = ((t.fit_net - t.fit_matched) / np.sqrt(length))[eligible]
    sortkeys = [k for k in ID if k != "window"]
    options = t[eligible].assign(_h=length, _seq=t.window.map({k: j for j, k in enumerate(KEYS)}))
    chosen = options.sort_values(
        ["fit_score", "_h", "_seq"], ascending=[False, True, True]
    ).drop_duplicates(sortkeys)
    t["fit_choice"] = t.index.isin(chosen.index)
    return t


def run(book):
    rows, thin, paths = [], [], []
    for w, key in enumerate(KEYS):
        print("running", key, flush=True)
        d, r = cell_input(book, w)
        for sized in [False, True] if key in CORE else [False]:
            c = Cells(book, w, d, r, sized)
            if c.empty:
                continue
            for group, ix in catalogue(c):
                record = evaluate(c, group, ix, thin, paths)
                if record:
                    rows.append(record)
            del c
    t = pd.DataFrame(rows)
    assert not t.duplicated(ID).any()
    count = correct(t)
    grade(choose(t))
    t = t.sort_values(ID).reset_index(drop=True)
    t.to_parquet(SHEET / "tests.parquet", index=False)
    t.to_csv(OUT / "tests.csv", index=False, float_format="%.8g")
    s = pd.DataFrame(thin)
    if len(s):
        adj = []
        for period, prefix in [("all", ""), ("through 2018", "fit_"), ("since 2019", "hold_")]:
            fields = {prefix + k: k for k in ["q", "hit_q"]}
            adj.append(t[ID + list(fields)].rename(columns=fields).assign(period=period))
        s = s.merge(pd.concat(adj), on=ID + ["period"], how="left", validate="many_to_one").sort_values(
            ID + ["date"]
        )
    s.to_csv(OUT / "thin.csv", index=False, float_format="%.8g")
    timing = pd.DataFrame(paths).drop(columns="window").sort_values(ID[:-1])
    timing.to_csv(OUT / "timing.csv", index=False, float_format="%.7g")
    timing.to_parquet(SHEET / "timing.parquet", index=False)
    print("Joint family", count, "valid probabilities in", len(t), "test rows", flush=True)
    return t


if __name__ == "__main__":
    run(Panel.open())
