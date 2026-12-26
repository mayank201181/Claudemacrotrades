"""Descriptive by-class and omission checks for D and E. No added tests.

Apply the same comparisons to the full set of equal-price-age indicators and
one- or two-family evidence splits, including null cells. No significance
cut, rankings, regime conditions or selection of a reporting threshold.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from build import Study
from durations import eff
from panel import FUTURES, H, SIDES, OUT, write


class Base:
    """Per-year sufficient statistics for recomputing the restricted baselines."""
    def __init__(self, x, h, s):
        self.x = x
        self.years = int(x["year"].min())
        self.arrays = {}
        m, b = x["market"].astype(int), x["bin"]
        y = x["year"] - self.years
        num_years = int(y.max())+1
        ok = np.isfinite(x["r"+str(h)])
        wins = (s*x["r"+str(h)] > 0).astype(float)
        for name, keys, width in (("all", m, len(x.meta)), ("match", m*9+b, len(x.meta)*9)):
            if name == "match":
                ok = ok & (b >= 0) & x["outside"]
            slots = y[ok]*width+keys[ok]
            size = num_years*width
            n = np.bincount(slots, minlength=size).reshape(num_years, width)
            t = np.bincount(slots, weights=wins[ok], minlength=size).reshape(num_years, width)
            self.arrays[name] = keys, n, t, n.sum(axis=0), t.sum(axis=0)

    def excluding(self, q, name, omit):
        keys, n, t, count, total = self.arrays[name]
        i, j = omit-self.years
        k = keys[q]
        observed = count[k]-n[i, k]-n[j, k]
        sums = total[k]-t[i, k]-t[j, k]
        ok = observed > 0
        if name == "match":
            ok &= self.x["bin"][q] >= 0
        return sums / np.where(ok, observed, np.nan)


def summarize(x, group, h, s, pair, pooled=None, restricted=None):
    row, src, first = dict(check=group), set(), []
    for label, q in zip(("a", "b"), pair):
        row["n_"+label] = len(q)
        if not len(q):
            continue
        y = x["r"+str(h)][q]*s
        bounce = (y > 0).astype(float)
        if restricted is None:
            ordinary = x.control(q, h, "all", "base", s)
            matched = x.control(q, h, "all", "match", s)
        else:
            base, omit = restricted
            ordinary = base.excluding(q, "all", omit)
            matched = base.excluding(q, "match", omit)
        months, effective = eff(x["month"][q])
        ok = np.isfinite(matched)
        props = dict(months=months, eff=effective, bounce=bounce.mean(), mean_turn_s=y.mean(),
                     own=ordinary.mean(), excess=(bounce-ordinary).mean(),
                     matched_n=ok.sum(), matched_excess=(bounce-matched)[ok].mean() if ok.any() else np.nan,
                     proxy_n=x[SIDES[s]+"_proxy"][q].sum())
        first.append(x["year"][q].min())
        src.update(set(x["segment"][q]))
        row.update({k+"_"+label: v for k, v in props.items()})
    row.update(start_year=min(first) if first else None, source="/".join(sorted(src)) or "no cases")
    if row["n_a"] and row["n_b"]:
        row["effect"] = row["excess_a"]-row["excess_b"]
        row["matched_gap"] = row["matched_excess_a"]-row["matched_excess_b"]
        if group.startswith("class_") and pooled is not None:
            ne = min(row["eff_a"], row["eff_b"])
            w = ne/(ne+24)
            row["partial_effect"] = w*row["effect"]+(1-w)*pooled
    return row


def report():
    x = Study()
    scopes = [("omit_crosses", ~x.population["FX_crosses"]),
              ("omit_futures", ~np.isin(x.labels, list(FUTURES)))]
    for name, mask in x.population.items():
        if name != "All":
            scopes.append(("class_"+name, mask))
        if name in x.classes:
            scopes.append(("omit_"+name, ~mask))
    rows = []
    for h in H:
        for s, side in SIDES.items():
            base = Base(x, h, s)
            for key, yes in x.cases.items():
                section, age, signal, arm, sign = key
                if section not in ("D_price", "E") or s != sign or arm != "with":
                    continue
                fields = dict(section=section, age=age, signal=signal, side=side, h=h)
                no = x.cases[section, age, signal, "without", s]
                pair = tuple(a[x.valid(a, h)] for a in (yes, no))
                first = summarize(x, "all", h, s, pair)
                rows.append({**fields, **first})
                for label, mask in scopes:
                    selected = [a[mask[x["market"][a]]] for a in pair]
                    obs = summarize(x, label, h, s, selected, first.get("effect"))
                    rows.append({**fields, **obs})
                if "effect" not in first:
                    continue
                contribution = np.zeros(100)
                for a, weight in zip(pair, (1, -1)):
                    indicator = (s*x["r"+str(h)][a] > 0).astype(float)
                    z = indicator-x.control(a, h, "all", "base", s)
                    np.add.at(contribution, x["year"][a]-base.years, z*weight/len(a))
                actual = np.unique(x["year"][np.concatenate(pair)])
                if len(actual) < 2:
                    continue
                omit = actual[np.argsort(-contribution[actual-base.years], kind="stable")[:2]]
                selected = [q[~np.isin(x["year"][q], omit)] for q in pair]
                obs = summarize(x, "omit_best_two", h, s, selected, restricted=(base, omit))
                rows.append({**fields, "excluded_years": " ".join(map(str, omit)), **obs})
    frame = pd.DataFrame(rows)
    write(frame, "scan_stress.csv.gz")
    existing = pd.read_csv(OUT/"tests.csv", low_memory=False)
    keys = ["section", "age", "signal", "side", "h"]
    want = existing[(existing.period == "all") & (existing.arm == "with")].set_index(keys)
    main = frame[frame.check == "all"].set_index(keys)
    assert len(main) == len(want)
    np.testing.assert_allclose(main.effect, want.loc[main.index, "base_excess_vs_without"], atol=2.e-7)
    print(len(main), "descriptive rows match tests.csv. No additional inference.")


if __name__ == "__main__":
    report()
