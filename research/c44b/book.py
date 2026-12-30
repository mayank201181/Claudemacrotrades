"""All primary questions share one testing family. Subsets are diagnostics."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

from comparisons import (DRAWS, ERAS, OFFSETS, attach, bh, explain, grade,
                         matched_rows, median, periods, rare, results, rotation)
from windows import episodes, events

FUELS = {"gas": ("NG", "TTF"), "crude": ("WTI", "BRENT"), "products": ("RB", "HO")}
PEERS = ("TTF", "WTI", "BRENT", "RB", "HO")
FAMILY = ("T1_90_F4", "T1_C44_F4", "T1_90_F6",
          "T2_fall", "T2_rise", "T2_fall5", "T2_rise5",
          "T3_entry", "T3_Jan", "T3_Feb", "T3_Mar",
          "T3_Jan_own", "T3_Feb_own", "T3_Mar_own",
          "T4_first", *("T7_"+k for k in PEERS), "T7_pool")
META = ("obs", "known", "contract", "z", "entry", "held", "exit", "planned",
        "reason", "days_seen", "gross", "cost", "net", "near_effect", "far_effect",
        "control", "control_cost", "difference", "after", "like_for_like",
        "donors", "donor_years", "imbalance", "max_distance", "expiry", "exit_cap", "episode")


@dataclass
class Study:
    label: str
    asset: str
    target: str
    side: str
    horizon: int
    unit: str
    base: float
    f: pd.DataFrame
    dates: pd.DatetimeIndex
    members: list
    rows: dict
    draws: dict

    @property
    def active(self):
        return self.f.loc[self.dates]

    @property
    def done(self):
        return self.active.dropna(subset=["gross"])


def measure(label, key, target, side, h, unit, base, f, dates, members):
    rows, draws = {}, {}
    rp, rd = rotation(members, "gross")
    mp, md = rotation(members, "difference")
    for sample, sub in periods(f):
        a = sub[sub.index.isin(dates)]
        row = dict(id=label, asset=key, target=target, trigger=side, h=h, unit=unit,
                   base_cost=base, sample=sample, **results(sub, a), **rp[sample],
                   **{"match_"+k: v for k, v in mp[sample].items()})
        # A pool's matched observations only include members with five controls.
        if row["rotated_n"] != row["n"] or row["match_rotated_n"] != row["matched_n"]:
            raise ValueError(f"Rotated sample differs from observed: {label}/{sample}")
        rows[sample] = row
    draws["raw"], draws["paired"] = rd["all"], md["all"]
    return Study(label, key, target, side, h, unit, base, f, dates, members, rows, draws)


def pooled(parts):
    """Each date has unit weight irrespective of how many markets fired."""
    all_days, event_days = [], []
    for c in parts:
        z = c.f[["gross", "cost", "net", "control", "control_cost", "difference",
                 "after", "like_for_like", "imbalance", "control_net"]]/c.base
        z.loc[z.gross.isna()] = np.nan
        z[["era", "planned", "donor_years"]] = c.f[["era", "planned", "donor_years"]]
        all_days.append(z)
        event_days.append(z.reindex(c.dates))
    daily = pd.concat(all_days).groupby(level=0).mean()
    a = pd.concat(event_days).groupby(level=0).mean()
    # Keep a separate all-market baseline. Do not replace its ordinary observations
    # by just the contracts that fired that day.
    return daily, a


def pool_study(parts):
    daily, a = pooled(parts)
    members = [(c.f, c.dates) for c in parts]
    rp, rd = rotation(members, "gross")
    mp, md = rotation(members, "difference")
    rows = {}
    for p, f in periods(daily):
        v = a[a.index.isin(f.index)]
        rows[p] = dict(id="T7_pool", asset="peers", target="five markets, one vote per date",
                       trigger="fall", h=20, unit="base round trips", base_cost=1., sample=p,
                       **results(f, v), **rp[p], **{"match_"+k: z for k, z in mp[p].items()})
        if rows[p]["n"] != rp[p]["rotated_n"] or rows[p]["matched_n"] != mp[p]["rotated_n"]:
            raise ValueError("Ambiguous clustered date")
    return Study("T7_pool", "peers", "five markets", "fall", 20, "base round trips",
                 1., a, a.index, members, rows, {"raw": rd["all"], "paired": md["all"]})


def best_years(group):
    return list(group.dropna(subset=["net"]).groupby(lambda d: d.year).net.sum()
                .sort_values(ascending=False, kind="stable").index[:2])


def without(c, years):
    f = c.f[~c.f.index.year.isin(years)].copy()
    dates = c.dates.intersection(f.index)
    return attach(f, candidates=dates)[0], dates


def drops(c, peers):
    """Drop by anchor year, remove those years from controls and recalculate."""
    for sample, original in periods(c.f):
        active = original[original.index.isin(c.dates)]
        for label, years in [("best_two", best_years(active)), ("2008_and_2020", [2008, 2020]),
                             ("2008", [2008]), ("2020", [2020])]:
            if c.asset == "peers":
                parts = []
                for other in peers:
                    rem, d = without(other, years)
                    parts.append(Study(other.label, other.asset, other.target, "fall", 20, other.unit,
                                       other.base, rem, d, [], {}, {}))
                normal, hits = pooled(parts)
                normal = normal[normal.era.isin(original.era.unique())]
                hits = hits[hits.index.isin(normal.index)]
            else:
                rem, d = without(c, years)
                normal = rem[rem.index.isin(original.index)]
                hits = normal[normal.index.isin(d)]
            yield (dict(id=c.label, sample=sample, sensitivity=label, year=" ".join(map(str, years)),
                        unit=c.unit, **results(normal, hits)), normal, hits)


def adjust(studies):
    # Both the location and conditional residual are counted as distinct claims.
    q = bh([c.rows["all"][k] for c in studies for k in ("p", "match_p")])
    return {c.label: tuple(q[2*i:2*i+2]) for i, c in enumerate(studies)}


class Book:
    def __init__(self):
        self.cases = {}
        self.donors, self.thin, self.scenarios, self.checks = [], [], [], []
        self.frames, self._cache = {}, {}

    def primary(self, label, w, target, side="fall", subset=None, first=False):
        if label != FAMILY[len(self.cases)]:
            raise ValueError(f"Out-of-order test {label}")
        if subset is not None:
            w = w.subset(subset)
        if id(w) not in self._cache:
            self._cache[id(w)] = (w, *attach(w.f))
        _, f, picks = self._cache[id(w)]
        active = f.index[events(f, side)]
        if first:
            done = f.loc[active].dropna(subset=["gross"])
            group = episodes(done)
            active = group.index[~group.duplicated()]
        c = measure(label, w.key, target, side, w.horizon, w.unit, w.base, f, active, [(f, active)])
        self.cases[label] = c
        self.frames[label] = w
        self.donors.extend(matched_rows(label, "quiet", f, picks, active))
        for period, normal in periods(f):
            a = normal[normal.index.isin(active)]
            self.thin.extend(rare(label, period, normal, a, c.rows[period]["p"], c.unit))
        return c

    def matched_checks(self, c):
        """No new significance claims. Keep every definition and failure."""
        for choice in ("quiet", "no_fall", "no_rise", "remaining", "past", "unique_years",
                       "within_support", "broad_"+c.side):
            if choice in ("within_support", "quiet"):
                f = c.f
            else:
                f, picks = attach(c.f, choice, candidates=c.dates)
                self.donors.extend(matched_rows(c.label, choice, f, picks, c.dates))
            for sample, normal in periods(f):
                a = normal[normal.index.isin(c.dates)]
                if choice == "within_support":
                    a = a[a.max_distance <= np.maximum(.05, .2*a.prior)]
                self.checks.append(dict(id=c.label, variant=choice, sample=sample, unit=c.unit,
                                        **results(normal, a)))
                if choice == "within_support":
                    self.thin.extend(rare(c.label, sample, normal, a, np.nan, c.unit, choice))
                elif choice != "quiet":
                    matched = a.dropna(subset=["control"])
                    if len(matched) != len(a.dropna(subset=["gross"])):
                        self.thin.extend(rare(c.label, sample, normal, matched, np.nan, c.unit, choice))

    def diagnostic(self, c, name, members, exclude=(), sample_filter=None):
        dates = pd.DatetimeIndex(members)
        f = c.f
        if exclude:
            f, keep = without(c, exclude)
            dates = dates.intersection(keep)
        if sample_filter is not None:
            f = f[f.index.isin(sample_filter)]
            dates = dates.intersection(f.index)
        for period, normal in periods(f):
            a = normal[normal.index.isin(dates)]
            self.scenarios.append(dict(id=c.label, sample=period, sensitivity=name, unit=c.unit,
                                       year=" ".join(map(str, exclude)), **results(normal, a)))
            self.thin.extend(rare(c.label, period, normal, a, np.nan, c.unit, name))

    def pool(self):
        if list(self.cases) != list(FAMILY[:-1]):
            raise ValueError("Missing primary")
        self.cases["T7_pool"] = pool_study([self.cases["T7_"+k] for k in PEERS])

    def finish(self):
        studies = list(self.cases.values())
        peers = [self.cases["T7_"+k] for k in PEERS]
        if tuple(self.cases) != FAMILY:
            raise ValueError("Candidate list changed")
        shifts = {f"shift_{k}": v for k, v in OFFSETS.items()}
        for c in studies:
            for name, (v, counts) in c.draws.items():
                shifts[c.label+"_"+name] = v
                shifts[c.label+"_"+name+"_n"] = counts
        shifts["max_abs_stat"] = np.max([np.abs(v) for c in studies for v, n in c.draws.values()], axis=0)
        full = adjust(studies)
        tests, splits, cases = [], [], []
        for c in studies:
            a = c.rows["all"]
            a["q"], a["match_q"] = full[c.label]
            for field in ("", "match_"):
                v = a[field+"stat"]
                a[field+"max_p"] = ((1+(shifts["max_abs_stat"] >= abs(v)-1e-12).sum()) /
                                    (DRAWS+1) if np.isfinite(v) else 1.)
            early, late = [c.rows.get(k, {}) for k in ERAS.values()]
            a.update(grade(a, early, late))
            a.update(explain(a, early, late))
            tests.append(a)
            splits.extend([s for s in (early, late) if s])
            if c.asset != "peers":
                frame = c.active[[k for k in META if k in c.f]].copy()
                frame.insert(0, "id", c.label)
                frame.insert(1, "unit", c.unit)
                cases.append(frame.reset_index())
            for row, base, active in drops(c, peers):
                self.scenarios.append(row)
                if c.asset != "peers":
                    self.thin.extend(rare(c.label, row["sample"], base, active, np.nan,
                                          c.unit, row["sensitivity"]))
        omissions = []
        for tag, gone in [("energy", tuple(sum(FUELS.values(), ()))), *FUELS.items(),
                          *((k, (k,)) for k in ("NG", *PEERS))]:
            keep = [c for c in studies if c.asset not in (*gone, "peers")]
            sub = [c for c in peers if c.asset not in gone]
            if sub:
                keep.append(pool_study(sub))
            if not keep:
                omissions.append(dict(omit=tag, family_n=0, note="No market left"))
                continue
            adjusted = adjust(keep)
            for c in keep:
                a = c.rows["all"]
                omissions.append(dict(omit=tag, family_n=2*len(keep), id=c.label, unit=c.unit,
                                      n=a["n"], median=a["gross"], cost=a["cost"], edge=a["edge"],
                                      after=a["after"], p=a["p"], q=adjusted[c.label][0],
                                      match_p=a["match_p"], match_q=adjusted[c.label][1]))
        return dict(tests=pd.DataFrame(tests), by_period=pd.DataFrame(splits),
                    cases=pd.concat(cases, ignore_index=True), donors=pd.DataFrame(self.donors),
                    thin=pd.DataFrame(self.thin), robustness=pd.DataFrame(self.scenarios),
                    matching=pd.DataFrame(self.checks), shifts=pd.DataFrame(shifts),
                    class_cut=pd.DataFrame(omissions))
