"""One registered family. Calendar labels rotate together, never individual markets."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

from config import BREAK, CLASS, CLASSES, DAYS, DRAWS, ERAS, SEED, csv
from tapes import GRID, grid_indices, nonzero

MID = int(DAYS.searchsorted(BREAK))
SIZE = len(DAYS)
NAN = float("nan")


def rotations():
    """Pair independent offsets inside each era. Row zero is the actual calendar."""
    rng = np.random.default_rng(SEED)
    return np.vstack([np.zeros(2, dtype=int), np.column_stack(
        [rng.integers(21, n - 20, DRAWS) for n in (MID, SIZE - MID)])])


def rotate(index, offsets):
    # Event times stay fixed in New York wall time, including through DST.
    d = index % SIZE
    late = (d >= MID).astype(int)
    origin = late * MID
    length = np.where(late, SIZE - MID, MID)
    return (((d - origin + offsets[:, late]) % length) + origin + (index // SIZE) * SIZE).astype("int32")


def bh(prob):
    """Benjamini-Hochberg, retaining empty registered cells at p=1."""
    p = np.asarray(prob, dtype=float)
    seq = np.argsort(p)
    out = np.empty(len(seq))
    out[seq] = np.minimum.accumulate((p[seq] * len(seq) / np.arange(1, len(seq) + 1))[::-1])[::-1]
    return out.clip(0., 1.)


def tail(draws, two):
    """The plus-one correction counts missing placebo draws against discovery."""
    y = np.abs(draws) if two else draws
    sims = y[1:]
    valid = np.isfinite(sims)
    if not np.isfinite(y[0]):
        return 1., int(valid.sum())
    return (1 + np.sum(~valid | (sims >= y[0] - 1e-12))) / len(y), int(valid.sum())


def measures(v, mode="fade"):
    """Score an actual first move, not the ex ante direction of a surprise."""
    f, a = v["first"].to_numpy(), v["after"].to_numpy()
    s = np.sign(f)
    usable = np.isfinite(a + f) & (f != 0) & (v.controls.to_numpy() > 0)
    g, m = -s * a, -s * v.base_after.to_numpy()
    base = np.where(f > 0, v.base_down, v.base_up)
    out = dict(event=(g > 0).astype(float), base=base, gross=g, base_gross=m,
               distance=np.abs(f), base_distance=np.abs(v.base_first), first=f, after=a,
               cost=v.cost, base_cost=v.base_cost, controls=v.controls,
               full=(g >= np.abs(f)).astype(float), big=(np.abs(f) >= 2).astype(float),
               unit_kept=1 - g / nonzero(np.abs(f)))
    if "hour_close" in v:
        out["remain"] = s * (v.hour_close + a)
        out["base_remain"] = s * (v.base_hour_close + v.base_after)
        out["unit_kept"] = out["remain"] / nonzero(np.abs(f))
        out["full"] = (out["remain"] <= 0).astype(float)
    if mode == "touch":
        out.update(event=v.touch, base=v.base_touch)
        for x in ("touch_day", "walk", "base_walk", "run_low", "run_high",
                  "minute_touch", "minute_day", "minute_low", "minute_high"):
            if x in v:
                out[x] = v[x]
    if mode == "news":
        # Never condition on the day moving with the surprise.
        out.update(up=v.base_up, down=v.base_down, base_after=v.base_after)
    return pd.DataFrame(out).where(pd.Series(usable), axis=0)


def with_news(x, direction):
    t = x.copy()
    t["gross"] = -direction * t["after"]
    t["base_gross"] = -direction * t["base_after"]
    t["event"] = np.where(t["event"].notna(), (t.gross > 0).astype(float), np.nan)
    t["base"] = np.where(direction > 0, t.down, t.up)
    # Retention still refers to the actual day. Do not label a signed
    # surprise score the share of an observed first move.
    t[["unit_kept", "full"]] = np.nan
    return t


def date_pool(frames):
    """Equal weight per calendar date after averaging the valid markets on it."""
    stats = pd.concat(frames, axis=0)
    return stats.groupby(level=0, sort=True).mean().reindex(np.arange(len(GRID)))


def mean(a):
    valid = np.isfinite(a)
    return a[valid].mean() if valid.any() else NAN


def median(a):
    valid = np.isfinite(a)
    return np.median(a[valid]) if valid.any() else NAN


def frac(a, b):
    return a / b if b and np.isfinite(b) else NAN


def summarize(data, use, measure, detail=True):
    """All means and retained shares on the very same paired dates."""
    a = {k: v[use] for k, v in data.items()}
    n = int(use.sum())
    ev = mean(a["event"])
    base = mean(a["base"])
    gross, bg = mean(a["gross"]), mean(a["base_gross"])
    kept = 1 - frac(gross, mean(a["distance"])) if measure != "news" else NAN
    bk = 1 - frac(bg, mean(a["base_distance"])) if measure != "news" else NAN
    if "remain" in a:
        kept = frac(mean(a["remain"]), mean(a["distance"]))
        bk = frac(mean(a["base_remain"]), mean(a["base_distance"]))
    if measure == "kept":
        raw, ctl = 1 - kept, 1 - bk
    elif measure == "walk":
        raw, ctl = ev, mean(a["walk"])
    else:
        raw, ctl = ev, base
    s = dict(n=n, value=raw, compare=ctl, excess=raw-ctl, kept=kept, base_kept=bk,
             rate=ev, matched=base, fee_z=mean(a["cost"]), gross_z=gross, net_z=gross-mean(a["cost"]),
             matched_gross_z=bg, matched_fee_z=mean(a["base_cost"]), matched_net_z=bg-mean(a["base_cost"]))
    if not detail:
        return s
    s.update(hits=a["event"].sum(), first_abs_z=mean(a["distance"]), median_kept=median(a["unit_kept"]),
             full_retrace=mean(a["full"]), big_n=a["big"].sum(), matched_abs_z=mean(a["base_distance"]),
             matched_net_2cost_z=bg-2*mean(a["base_cost"]), net_2cost_z=gross-2*mean(a["cost"]),
             median_gross_z=median(a["gross"]), median_net_z=median(a["gross"] - a["cost"]),
             median_fee_z=median(a["cost"]), average_controls=mean(a["controls"]))
    if "walk" in a:
        s.update(walk=mean(a["walk"]), matched_walk=mean(a["base_walk"]), median_day=median(a["touch_day"]),
                 run_low_z=median(a["run_low"]), run_high_z=median(a["run_high"]),
                 hit_run_low_z=median(a["run_low"][a["event"] > 0]),
                 hit_run_high_z=median(a["run_high"][a["event"] > 0]))
        if "minute_touch" in a:
            m = np.isfinite(a["minute_touch"])
            s.update(m1_n=int(m.sum()), m1_hits=np.nansum(a["minute_touch"]), m1_day=median(a["minute_day"]),
                     m1_low_z=median(a["minute_low"]), m1_high_z=median(a["minute_high"]),
                     m1_hit_low_z=median(a["minute_low"][a["minute_touch"] > 0]),
                     m1_hit_high_z=median(a["minute_high"][a["minute_touch"] > 0]),
                     m1_daily_hits=a["event"][m].sum())
    return s


def sample_stats(a, mask, kind):
    """Vectorized paired effect for real row and every placebo row."""
    if kind == "kept":
        def ratio(n, d):
            return np.where(mask, n, 0.).sum(axis=1) / nonzero(np.where(mask, d, 0.).sum(axis=1))
        return ratio(a["gross"], a["distance"]) - ratio(a["base_gross"], a["base_distance"])
    return np.where(mask, a["delta"], 0.).sum(axis=1) / nonzero(mask.sum(axis=1))


def test_arrays(x, index, kind, direction):
    if kind == "kept":
        return {c: x[c][index] for c in ("gross", "base_gross", "distance", "base_distance")}
    if kind == "news":
        y = x["after"][index]
        return {"delta": (y * direction < 0).astype(float)
                - np.where(direction > 0, x["down"][index], x["up"][index])}
    base = "walk" if kind == "walk" else "base"
    return {"delta": (x["event"] - x[base])[index]}


def grade(q, samples, contrast=False, kind="fade"):
    pooled, e, l = (samples[k] for k in ERAS)
    sufficient = all(s["n"] >= 10 and (not contrast or s["ref_n"] >= 10) for s in (e, l))
    side = np.sign(e["edge"]) if contrast else 1
    cut = q <= .1
    def absolute(s):
        if contrast:
            return s["edge"] * side
        if kind in ("touch", "walk"):
            return s["rate"] - s["walk"]
        if kind == "kept":
            return 1 - s["kept"]
        return s["rate"] - .5
    holds = sufficient and min(absolute(e), absolute(l)) > 0
    matched = pooled["edge"] * side > 0 and pooled["n"] >= 10
    if kind == "walk":
        matched = pooled["rate"] > pooled["matched"] and pooled["n"] >= 10
    if contrast:
        matched = matched and pooled["ref_n"] >= 10
    checks = int(cut) + int(holds) + int(matched)
    reversed_ = sufficient and absolute(e) > 0 and absolute(l) < 0
    letter = "A" if checks == 3 else "B" if checks == 2 else "D" if reversed_ else "C"
    if pooled["n"] < 10 or (contrast and pooled["ref_n"] < 10):
        letter = "C"
    return dict(grade=letter, pass_cut=bool(cut), holds_both=bool(holds), beats_matches=bool(matched))


def explain(row, e, l):
    """Show the best evidence, the failing number and what survives for each cell."""
    metric = row["metric"]
    contrast = row["contrast"]
    def available(s):
        return s["n"] and (not contrast or s["ref_n"])
    def fact(s, when):
        if not available(s):
            counts = str(s['n']) + (f" and {s['ref_n']}" if contrast else "")
            return f"{when} there was no usable comparison ({counts} dates)."
        if contrast:
            return (f"{when} reversal gaps were {s['excess']*100:+.1f} points in the state "
                    f"and {s['ref_excess']*100:+.1f} outside it.")
        if metric == "kept":
            return f"{when} {s['kept']:.1%} remained against {s['base_kept']:.1%} on ordinary days."
        if metric in ("touch", "walk"):
            return (f"{when} {s['rate']:.1%} touched against {s['matched']:.1%} on ordinary days "
                    f"and {s['walk']:.1%} for the walk.")
        verb = "moved against the news" if metric == "news" else "reversed"
        return f"{when} {s['rate']:.1%} {verb} against {s['matched']:.1%} on ordinary days."
    if not available(row):
        return ("The comparison was specified in advance.", fact(row, "In total"),
                "No directional conclusion survives the data gap.")
    early, late = fact(e, "Through 2018"), fact(l, "From 2019")
    if not available(e):
        early = fact(row, "In total")
    if not available(l):
        late = "No later sample can check this." if not contrast else fact(l, "From 2019")
    smallest = min(row["n"], row["ref_n"]) if contrast else row["n"]
    if row["grade"] == "D":
        if contrast:
            broken = f"The state difference changed from {100*e['edge']:+.1f} to {100*l['edge']:+.1f} points."
        elif metric == "kept":
            broken = f"Later retention reached {l['kept']:.1%}, above the 100% no-change mark."
        elif metric in ("touch", "walk"):
            broken = f"Later touches fell {100*(l['walk']-l['rate']):.1f} points below the walk."
        else:
            broken = f"The later frequency fell to {l['rate']:.1%}, below half."
    elif smallest < 10:
        broken = f"Only {smallest} dates support this comparison. The shift p-value is {row['p']:.3f}."
    elif not row["pass_cut"]:
        broken = f"The shift p-value is {row['p']:.3f} and the adjusted value is {row['q']:.3f}, above 0.10."
    elif not row["holds_both"]:
        broken = f"The two periods did not confirm it on {e['n']} and {l['n']} dates."
    elif not row["beats_matches"]:
        broken = f"The matched difference was {row['edge']*100:+.1f} percentage points."
    else:
        broken = f"All three checks passed with adjusted p of {row['q']:.3f}."
    # Put the more favourable of the two descriptive observations first.
    # This changes text only. State interactions keep their early orientation.
    if not contrast and available(l) and (not available(e) or l["edge"] > e["edge"]):
        early, late = late, early
    if not contrast and row["edge"] <= 0 and (not available(e) or e["edge"] <= 0) and (not available(l) or l["edge"] <= 0):
        late = "No period beats the comparison. " + late
    return early, broken, late


@dataclass
class Set:
    frame: pd.DataFrame
    matrix: np.ndarray

    @classmethod
    def build(cls, frame, shifts):
        if frame.date.duplicated().any():
            raise ValueError("A date counted twice within one test")
        return cls(frame, rotate(grid_indices(frame), shifts))

    def subset(self, keep):
        mask = np.asarray(keep, dtype=bool)
        return Set(self.frame.loc[mask], self.matrix[:, mask])


def prefix(values, label):
    return {label + k: v for k, v in values.items()}


class Family:
    def __init__(self, shifts):
        self.shifts = shifts
        self.rows, self.weak, self.sensitivity, self.groups = [], [], [], {}
        self.registered = set()

    def test(self, market, group, h, kind, stats, sample, *, flag=None, comparison=False, basis="close"):
        """flag may be a fixed event attribute or a matrix recomputed on shifted dates."""
        key = f"{market}/{group}/{basis}/{h}/{kind}"
        if key in self.registered:
            raise ValueError("Duplicate test " + key)
        self.registered.add(key)
        x = {col: stats[col].to_numpy() for col in stats}
        matrix = sample.matrix
        actual = matrix[0]
        y = sample.frame.date.dt.year.to_numpy()
        direction = np.sign(sample.frame.gap.to_numpy())
        keep = np.isfinite(x["event"][matrix])
        if flag is None:
            yes = keep
        else:
            yes = keep & (flag == 1)
        no = keep & (flag == 0) if comparison else None
        arr = test_arrays(x, matrix, kind, direction)
        observed = stats.iloc[actual]
        if kind == "news":
            observed = with_news(observed, direction)
        values = {k: observed[k].to_numpy() for k in observed}
        desc = dict(test=key, market=market, group=group, basis=basis, h=h, metric=kind, contrast=comparison)
        by_era = {}
        for era, select in (("all", y > 0), ("early", y < 2019), ("late", y >= 2019)):
            mask = yes & select
            s = summarize(values, mask[0], kind)
            alt = sample_stats(arr, mask, kind)
            edge = s["excess"]
            arms = [("event", mask, alt, s)]
            if comparison:
                ref = no & select
                r = summarize(values, ref[0], kind)
                other = sample_stats(arr, ref, kind)
                s.update(prefix(r, "ref_"))
                arms.append(("reference", ref, other, r))
                alt = alt - other
                edge -= r["excess"]
            if not np.isclose(edge, alt[0], equal_nan=True):
                raise ArithmeticError(f"Inconsistent simulated statistic {key} {edge} {alt[0]}")
            p, draws = tail(alt, comparison)
            s.update(edge=edge, p=p, valid_shifts=draws)
            by_era[era] = s
            if market in CLASS:
                for arm, m, scores, info in arms:
                    if 3 <= info["n"] <= 9:
                        arm_p, valid = tail(scores, False)
                        for j in np.flatnonzero(m[0]):
                            entry = dict(**desc, era=era, arm=arm, n=info["n"], date=sample.frame.date.iloc[j].date(),
                                         p_arm=arm_p, valid_shifts=valid, p_test=p, interpretation="thin, never proof")
                            for field in ("first", "after", "gross", "cost", "base", "event", "walk", "touch_day", "run_low", "run_high"):
                                if field in values:
                                    entry[field + ("_z" if field in ("first", "after", "gross", "cost", "run_low", "run_high") else "")] = values[field][j]
                            entry["net_z"] = values["gross"][j] - values["cost"][j]
                            entry["cost_source"] = "markets.csv#" + market
                            entry["kept"] = values["unit_kept"][j]
                            self.weak.append(entry)
        self.groups[key] = by_era
        self.deletions(desc, y, values, yes[0], no[0] if comparison else None, by_era)
        self.rows.append({**desc, **by_era["all"], **prefix(by_era["early"], "early_"),
                          **prefix(by_era["late"], "late_")})

    def deletions(self, desc, year, v, flag, ref, groups):
        kind, contrast = desc["metric"], desc["contrast"]
        # For influence ranking allocate each pooled paired difference to its own year.
        def influence(on, s):
            if kind == "kept":
                return np.where(on, v["gross"] / nonzero(v["distance"][on].sum())
                                - v["base_gross"] / nonzero(v["base_distance"][on].sum()), 0.)
            base = "walk" if kind == "walk" else "base"
            return np.where(on, v["event"] - v[base], 0.) / max(1, s["n"])
        for era in ERAS:
            selected = year > 0 if era == "all" else (year < 2019 if era == "early" else year >= 2019)
            a = flag & selected
            scores = influence(a, groups[era])
            if contrast:
                b = ref & selected
                scores = (scores - influence(b, {"n": int(b.sum())})) * np.sign(groups["early"]["edge"])
            years = np.unique(year[a | b] if contrast else year[a])
            total = np.array([scores[year == z].sum() for z in years])
            best = years[np.argsort(-total, kind="stable")[:2]]
            for method, drop in (("best_two", best), ("crises", [2008, 2020])):
                keep = ~np.isin(year, drop)
                s = summarize(v, a & keep, kind, detail=False)
                edge = s["excess"]
                if contrast:
                    r = summarize(v, b & keep, kind, detail=False)
                    edge -= r["excess"]
                    s.update(prefix(r, "ref_"))
                self.sensitivity.append(dict(test=desc["test"], era=era, method=method, cost_source="markets.csv#" + desc["market"],
                                             years="|".join(map(str, drop)), **s, edge=edge))

    def finish(self):
        tests = pd.DataFrame(self.rows)
        for era in ("", "early_", "late_"):
            tests[era + "q"] = bh(tests[era + "p"])
        # Leave out every test using the deleted market class. Reconstruct
        # the date-level index from the remaining classes in place of ALL.
        pooled = tests.market.eq("ALL")
        for name in CLASSES:
            mask = (tests.market.map(CLASS) != name) & ~pooled
            p = tests.loc[mask, "p"].copy()
            keys = tests.loc[pooled, "test"].str.replace("^ALL/", f"ex_{name}/", regex=True)
            adjusted = self.class_drops.set_index("test").p.reindex(keys).to_numpy()
            tests.loc[mask, "q_without_" + name] = bh(np.r_[p, adjusted])[:len(p)]
            tests.loc[pooled, "q_without_" + name] = bh(np.r_[p, adjusted])[len(p):]
        tests["cost_source"] = "markets.csv#" + tests.market
        grades, text = [], []
        for row in tests.to_dict("records"):
            by = self.groups[row["test"]]
            result = grade(row["q"], by, row["contrast"], row["metric"])
            grades.append(result)
            text.append(explain(row | result, by["early"], by["late"]))
        tests = pd.concat([tests, pd.DataFrame(grades),
                           pd.DataFrame(text, columns=["looked_good", "broke_it", "still_supports"])], axis=1)
        leading = ["test", "grade", "market", "group", "basis", "h", "metric", "contrast", "n", "hits", "rate",
                   "matched", "kept", "base_kept", "edge", "p", "q", "pass_cut", "holds_both", "beats_matches"]
        tests = tests[leading + [k for k in tests if k not in leading]]
        csv(tests, "tests.csv")
        csv(pd.DataFrame(self.weak), "thin.csv")
        csv(pd.DataFrame(self.sensitivity), "robustness.csv.gz")
        csv(self.class_drops.assign(cost_source="markets.csv#surviving_markets"), "asset_drops.csv")
        return tests
