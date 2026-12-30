"""Date-level responses, matched days and common circular randomization.

Each Trial has at most one observation on a weekday. There is no cross-section
in the denominator of a sampling error or a significance test.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
from numba import njit
from scipy.stats import binomtest, rankdata

from .features import DAYS

N = len(DAYS)
ERA = (DAYS.year >= 2019).astype(int)
YEAR = DAYS.year.to_numpy()
QUARTER = DAYS.quarter.to_numpy()
DATE = DAYS.to_numpy()
OFFSETS = np.random.default_rng(20261227).choice(np.arange(1, N), 2000, replace=False)
PERIODS = (("", np.ones(N, bool)), ("pre_", ERA == 0), ("post_", ERA == 1))
CLASSES = ("energy", "FX", "rates", "equity", "metals", "volatility")

# Apply the existing 1e-12 comparison precision to quoted outcomes before
# midranking or comparing them to costs. Binary subtraction of quoted ticks
# can otherwise turn an exactly flat result into a win or a reversal.
PLACES = 12


@njit(cache=False)
def rotate(event, sign, score, shifts):
    result = np.empty(len(shifts))
    counts = np.zeros(len(shifts), np.int64)
    for i in range(len(shifts)):
        total = 0.
        for j in range(len(event)):
            slot = (event[j]+shifts[i]) % len(score)
            v = score[slot]
            if np.isfinite(v):
                total += v*sign[j]
                counts[i] += 1
        result[i] = total/np.sqrt(counts[i]) if counts[i] else np.nan
    return result, counts


def bh(p):
    values = np.asarray(p, dtype=float)
    if not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
        raise ValueError("Invalid probability")
    order = np.argsort(values, kind="stable")
    raw = values[order]*len(values)/np.arange(1, len(values)+1)
    out = np.empty(len(values))
    out[order] = np.minimum(1, np.minimum.accumulate(raw[::-1])[::-1])
    return out


def forward(v, h, mode):
    # A release uses its first close. A closing-price signal waits one more
    # close for entry. January includes the first change of the year.
    if h == 0:
        return v
    if mode == "calendar":
        return v.rolling(h).sum().shift(-(h-1))
    return v.rolling(h).sum().shift(-(h + int(mode == "next")))


def path(market, h, mode):
    if mode not in ("event", "next", "calendar") or (h == 0 and mode == "next"):
        raise ValueError("Unknown or premature entry")
    f = market.f
    a = f.index.to_series()
    initial = -1 if h == 0 or mode == "calendar" else int(mode == "next")
    width = max(1, h)
    entry, finish = a.shift(-initial), a.shift(-(initial+width))
    known = f.known.shift(-(initial+width))
    valid = ((finish-entry).dt.days <= 2*width+5) & finish.notna() & entry.notna()
    valid &= (finish.dt.year >= 2019) == (a.dt.year >= 2019)
    if initial >= 0:
        valid &= (entry.dt.year >= 2019) == (a.dt.year >= 2019)
    if market.asset == "physical":
        # The anchor is the last Friday before the full week being tested.
        entry = a
        finish = f.observed
        valid &= (known.dt.year >= 2019) == (a.dt.year >= 2019)
        valid &= (finish.dt.year >= 2019) == (a.dt.year >= 2019)
    if market.key.endswith("_10ET"):
        # Both endpoints fall on the release date. The underlying bar spans
        # 10:00 to 11:00 local New York time.
        entry = a
        valid = finish.notna()
    valid &= known.le("2026-12-26")

    y = forward(f.move, h, mode).where(valid).round(PLACES)
    if "charge" in f:
        cost = f.charge.shift(-initial) if initial >= 0 else f.charge
    else:
        switches = forward(f.switches, h, mode).fillna(0)
        cost = market.cost*(1+switches/max(1, len(market.legs)))
    ans = pd.DataFrame({"y": y, "entry": entry, "exit": finish, "cost": cost.round(PLACES),
                        "scale": f.normal, "day": f.move.round(PLACES), "day_z": f.z,
                        "prior_step": f.move.shift(), "known": known}, index=f.index)
    for leg in ("a", "b", "fx"):
        if leg in f:
            ans[leg] = forward(f[leg], h, mode).where(y.notna())
    if "members" in f:
        ans["members"] = f.members
    if "a" in ans:
        legs = [col for col in ("a", "b", "fx") if col in ans]
        both = ans.dropna(subset=["y"])
        if (both[legs].isna().any().any() or not np.allclose(both[legs].sum(axis=1), both.y,
                                                             rtol=1e-8, atol=1e-7)):
            raise ValueError(f"Inexact leg decomposition {market.key} {mode} {h}")
    # The matching bucket stops ahead of the anchor. No reaction in features.
    price_trend = f.move.shift().rolling(5).sum()
    trailing = f.normal.rolling(252, min_periods=63).median().shift()
    ans["bucket"] = (2*price_trend.gt(0).astype(int)+f.normal.gt(trailing).astype(int)).where(
        price_trend.notna() & trailing.notna(), 4)
    if market.asset == "physical":
        ans["bucket"] = 4  # calendar only, previous official week still unreported
        ans["prior_step"] = ans["scale"] = ans["day_z"] = np.nan
    return ans.reindex(DAYS)


def scores(y):
    z = np.full(len(y), np.nan)
    for _, mask in PERIODS[1:]:
        ok = mask & np.isfinite(y)
        n = int(ok.sum())
        if n:
            z[ok] = (rankdata(y[ok])-(n+1)/2)*np.sqrt(12.)/n
    return z


def med(x):
    return round(float(np.median(x)), PLACES) if len(x) else np.nan


def mean(x):
    return float(np.mean(x)) if len(x) else np.nan


def pct(x):
    return mean(x)*100


def matched(y, buckets, donor, eligible):
    """Retrospective control medians, excluding every anchor of the rule."""
    ctl = np.full(len(y), np.nan)
    ns = np.zeros(len(y), dtype=int)
    for b in np.unique(buckets[eligible]):
        a = donor & (buckets == b)
        hit = eligible[buckets[eligible] == b]
        ok = np.flatnonzero(a)
        ns[hit] = len(ok)
        if len(ok) >= 5:
            ctl[hit] = np.median(y[ok])
    return ctl, ns


def base(y, cost, group, side):
    """Average ordinary win probability for the observed mix of directions."""
    if not len(side) or not group.any():
        return np.nan
    up = mean(side > 0)
    return up*mean(y[group] > cost[group])+(1-up)*mean(-y[group] > cost[group])


def excess(y, cost, side, event, available):
    """Each event is compared with its own era's ordinary gross median."""
    if not len(event):
        return np.array([])
    refs = np.array([med(y[available & mask]) for _, mask in PERIODS[1:]])
    return (side*(y[event]-refs[ERA[event]])-cost[event]).round(PLACES)


def summarize(y, cost, hit, side, ctl, available, subset):
    j = hit[subset[hit]]
    active = side[subset[hit]]
    donor = available & subset
    gross = y[j]
    ok = np.isfinite(ctl[j])
    net = gross*active-cost[j]
    return dict(n=len(j), normal_n=int(donor.sum()), median=med(gross), average=mean(gross),
                normal=med(y[donor]), oriented=med(gross*active), cost=med(cost[j]), net=med(net),
                edge=med(excess(y, cost, active, j, donor)), hit_pct=pct(net > 0),
                base_pct=100*base(y, cost, donor, active), matched_n=int(ok.sum()),
                matched=med(ctl[j][ok]), matched_edge=med((net-active*ctl[j])[ok]))


def year_drops(y, cost, hit, side, available):
    if not len(hit):
        return dict(best_two="", drop_best_n=0, drop_best=np.nan, drop_crises_n=0, drop_crises=np.nan)
    totals = np.bincount(YEAR[hit]-2000, weights=y[hit]*side-cost[hit], minlength=27)
    best = sorted(np.unique(YEAR[hit]), key=lambda yr: (-totals[yr-2000], yr))[:2]
    out = dict(best_two=" ".join(map(str, best)))
    for field, years in [("drop_best", best), ("drop_crises", [2008, 2020])]:
        mask = ~np.isin(YEAR, years)
        selected = hit[mask[hit]]
        out[field+"_n"] = len(selected)
        out[field] = med(excess(y, cost, side[mask[hit]], selected, available & mask))
    return out


def grade(row):
    fdr = row["q"] <= .10 and row["stat"] > 0
    split = min(row["pre_n"], row["post_n"]) >= 10 and row["pre_edge"] > 0 and row["post_edge"] > 0
    matched_ok = row["matched_n"] >= max(10, .5*row["n"]) and row["matched_edge"] > 0
    count = int(fdr) + int(split) + int(matched_ok)
    if row["n"] < 10:
        label = "C"
    elif row["oriented"] < 0:
        label = "D"
    elif count == 3:
        label = "A"
    elif count == 2:
        label = "B"
    else:
        label = "C"
    return label, bool(fdr), bool(split), bool(matched_ok)


def num(x):
    return f"{x:+.4g}" if np.isfinite(x) else "unavailable"


def explain(row):
    n = row["n"]
    if n == 0:
        return ("The prespecified condition had a directional rationale.",
                "Zero complete dates met all timing and price requirements.",
                "No price evidence is available for this cell.")
    unit = row["unit"]
    good = (f"The median move in the expected direction was {num(row['oriented'])} {unit} "
            f"on {n} dates before costs.")
    if row["oriented"] <= 0:
        good = (f"The expected move cleared cost on {row['hit_pct']:.1f}% of dates. "
                f"Normal was {row['base_pct']:.1f}%.")
    if n < 10:
        stop = f"Only {n} dates. This is a description."
    elif row["grade"] == "D":
        stop = f"The median went the other way by {abs(row['oriented']):.4g} {unit} before costs."
    elif not row["split"]:
        stop = (f"After cost versus normal, early {num(row['pre_edge'])} on {row['pre_n']} dates "
                f"and late {num(row['post_edge'])} on {row['post_n']}.")
    elif not row["beat_match"]:
        stop = f"Matched excess was {num(row['matched_edge'])} {unit} on {row['matched_n']} dates."
    else:
        stop = f"Adjusted chance level q was {row['q']:.3f}."
    clues = [("Matched excess", row["matched_edge"]), ("Excess through 2018", row["pre_edge"]),
             ("Excess since 2019", row["post_edge"]), ("Excess without the two best years", row["drop_best"])]
    support = next((f"{name} was {num(v)} {unit}." for name, v in clues if v > 0),
                   "No positive matched or period excess remains.")
    return good, stop, support


@dataclass
class Window:
    frame: pd.DataFrame
    y: np.ndarray
    cost: np.ndarray
    valid: np.ndarray
    bucket: np.ndarray
    score: np.ndarray


class Book:
    def __init__(self, markets):
        self.m = markets
        self.rows, self.cases, self.thin, self.legs = [], [], [], []
        self.maxima = np.zeros(len(OFFSETS))
        self.exceeds = np.zeros(len(OFFSETS), dtype=int)
        self.null = np.zeros(len(OFFSETS), dtype=int)
        self.names = set()

    @lru_cache(maxsize=256)
    def window(self, key, h, mode):
        f = path(self.m[key], h, mode)
        y, cost = f.y.to_numpy(), f.cost.to_numpy()
        valid = np.isfinite(y) & np.isfinite(cost)
        bucket = (ERA*32 + QUARTER*6 + f.bucket.fillna(4).to_numpy(int))
        return Window(f, y, cost, valid, bucket, scores(np.where(valid, y, np.nan)))

    def test(self, family, rule, key, h, event, direction=1, *, mode="event", classes=("energy",),
             donors=None, comparison="other dates"):
        """event indexed on eligible anchor dates. Optional side overrides direction."""
        m = self.m[key]
        win = self.window(key, h, mode)
        y, cost, ok = win.y, win.cost, win.valid
        idx = DAYS.get_indexer(event.index)
        if (idx < 0).any() or not event.index.is_unique:
            raise ValueError(f"Ambiguous or out of bounds {rule}")
        side = event["side"].to_numpy(float) if "side" in event else np.full(len(event), direction)
        if not np.isin(side, [-1, 1]).all():
            raise ValueError(f"Invalid direction in {rule}")
        if mode == "next" and "fact" in event and len(idx):
            facts = pd.to_datetime(event.fact).to_numpy()
            if (facts > DATE[idx]).any() or (facts >= win.frame.entry.to_numpy()[idx]).any():
                raise ValueError("Premature price entry "+rule)
        if key == "TTF_NG":
            classes = (*classes, "FX")
        code = f"{family}/{rule}/{key}/{mode}/{h}"
        if code in self.names:
            raise ValueError(code)
        self.names.add(code)
        uid = len(self.rows)+1
        donor = ok.copy()
        if donors is not None:
            donor &= DAYS.isin(donors)
        donor[idx] = False
        valid = ok[idx]
        anchors = len(idx)
        hit, side = idx[valid], side[valid]
        ctl, ns = matched(y, win.bucket, donor, hit)
        row = dict(id=uid, family=family, signal=rule, target=key, horizon=h, start=mode,
                   direction="variable" if "side" in event else ("up" if direction > 0 else "down"),
                   classes=" ".join(sorted(set(classes) | ({m.asset} if m.asset in CLASSES else set()))),
                   unit=m.unit, rt=m.cost, comparison=comparison, anchors=anchors,
                   normal_first=pd.Timestamp(DATE[ok].min()) if ok.any() else pd.NaT,
                   normal_last=pd.Timestamp(DATE[ok].max()) if ok.any() else pd.NaT,
                   first=pd.Timestamp(DATE[hit.min()]) if len(hit) else pd.NaT,
                   last=pd.Timestamp(DATE[hit.max()]) if len(hit) else pd.NaT)
        for prefix, subset in PERIODS:
            values = summarize(y, cost, hit, side, ctl, ok, subset)
            row.update({prefix+k: v for k, v in values.items()})
        row.update(year_drops(y, cost, hit, side, ok))
        row["ordinary_n"] = int(donor.sum())
        row["ordinary_median"] = med(y[donor])
        # Rotate all signal dates for which a base observation is possible,
        # even if a particular future path was truncated at the boundary.
        act = event["side"].to_numpy(float) if "side" in event else np.full(len(event), direction)
        stat = np.sum(win.score[hit]*side)/np.sqrt(len(hit)) if len(hit) else np.nan
        null, n_draw = rotate(idx, act, win.score, OFFSETS)
        bad = ~np.isfinite(null)
        exceed = bad | (np.abs(null) >= abs(stat)-1e-12)
        self.maxima = np.fmax(self.maxima, np.abs(null))
        self.null += bad
        self.exceeds += exceed if len(hit) else 1
        row.update(stat=stat, p=(1+int(exceed.sum()))/2001 if len(hit) else 1.,
                   shift_empty=int(bad.sum()), shift_median_n=med(n_draw))
        self.rows.append(row)
        if not len(hit):
            return
        x = win.frame.iloc[hit].copy()
        x.insert(0, "id", uid)
        x["target"] = key
        x["h"] = h
        x["z"] = event.z.to_numpy()[valid]
        x["side"] = side
        x["net"] = side*y[hit]-cost[hit]
        x["control"], x["donors"] = ctl[hit], ns[hit]
        x["rank_score"] = side*win.score[hit]
        x["excess"] = excess(y, cost, side, hit, ok)
        for field in ("obs", "vintage", "fact", "condition", "prior", "state_n"):
            if field in event:
                x[field] = event[field].to_numpy()[valid]
        x["response_z"] = x.y/x.scale
        x["unit"] = m.unit
        for prefix, cut in PERIODS:
            select = cut[hit]
            n = int(select.sum())
            if 3 <= n <= 9 and m.asset != "pool":
                subset = x.iloc[select].copy()
                p0 = row[prefix+"base_pct"]/100
                p = binomtest(int((subset.net > 0).sum()), n, min(1., max(0., p0))).pvalue
                subset["sample"] = {"": "all", "pre_": "through 2018", "post_": "2019–26"}[prefix]
                subset["n"], subset["p_sign"], subset["p_shift_all"] = n, p, row["p"]
                subset["signal"] = rule
                subset["family"] = family
                self.thin.append(subset)
            if n and "a" in x:
                cell = x.iloc[select]
                total = dict(id=uid, family=family, signal=rule, target=key, h=h, sample=prefix or "all",
                             n=n, mean=cell.y.mean(), cost=cell.cost.mean(), unit=m.unit)
                for leg, (name, charge) in zip(("a", "b", "fx"), m.legs.items()):
                    total.update({leg: name, leg+"_effect": cell[leg].mean(), leg+"_rt": charge})
                self.legs.append(total)
        self.cases.append(x)

    def finish(self):
        df = pd.DataFrame(self.rows)
        df["q"] = bh(df.p)
        df["p_max"] = [(1+np.sum(self.maxima >= abs(v)-1e-12))/2001 if np.isfinite(v) else 1.
                       for v in df.stat]
        df["p_max"] = np.maximum(df.p, df.p_max)
        grades = np.array([grade(r) for r in df.to_dict("records")], dtype=object)
        for i, k in enumerate(("grade", "fdr", "split", "beat_match")):
            df[k] = grades[:, i].tolist()
        text = [explain(row) if row["grade"] in ("C", "D") else ("", "", "")
                for row in df.to_dict("records")]
        df[["looked_good", "broke", "support"]] = pd.DataFrame(text)
        cuts = []
        for group in CLASSES:
            keep = ~df.classes.str.split().map(lambda q: group in q)
            q = bh(df.loc[keep, "p"])
            df.loc[keep, "q_without_"+group] = q
            cuts.append(dict(removed=group, retained=int(keep.sum()), passed=int((q <= .10).sum()),
                             min_q=np.min(q) if len(q) else np.nan))
        placebo = pd.DataFrame({"draw": np.arange(1, len(OFFSETS)+1), "weekday_shift": OFFSETS,
                                "tests": len(df), "at_least_as_extreme": self.exceeds,
                                "empty": self.null, "max_abs_stat": self.maxima})
        cases = pd.concat(self.cases).reset_index()
        thin = pd.concat(self.thin).reset_index() if self.thin else pd.DataFrame(columns=["id", "date", "n"])
        thin = thin.merge(df[["id", "q", "grade"]], on="id", how="left", validate="m:1")
        return df, cases, thin, pd.DataFrame(self.legs), pd.DataFrame(cuts), placebo
