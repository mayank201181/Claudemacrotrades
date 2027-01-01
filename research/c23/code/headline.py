"""Day k distributions. Normal and non-zone controls reproduce the entry mix."""
from __future__ import annotations

import numpy as np
import pandas as pd

from build import Study
from durations import eff
from panel import SIDES, YEARS, K, H, write


def dist(r, w, suffix):
    """Signed toward a bounce. Aggregate worst 10% with fractional edge weight."""
    order = np.argsort(r)
    z = r[order]
    mass = w[order]
    cum = np.cumsum(mass)
    total = cum[-1]

    def pick(p):
        j = min(np.searchsorted(cum, p), len(z)-1)
        if j < len(z)-1 and abs(cum[j]-p) < 1e-11*total:
            return .5*(z[j]+z[j+1])
        return z[j]

    result = {"median"+suffix: pick(.5*total),
              "mean"+suffix: (z @ mass)/total,
              "p10"+suffix: pick(.1*total),
              "worst"+suffix: z[0],
              "worst_tenth_mean"+suffix: (z @ np.diff(np.minimum(np.r_[0., cum], total*.1)))/(.1*total)}
    for label, sel in (("bounce", z > 0), ("continue", z < 0)):
        values, wt = z[sel], mass[sel]
        middle = np.nan
        if len(wt):
            cdf = np.cumsum(wt)
            j = np.searchsorted(cdf, wt.sum()*.5)
            middle = values[j]
            if j+1 < len(wt) and abs(cdf[j]-wt.sum()*.5) < 1e-11*wt.sum():
                middle = (middle+values[j+1])*.5
        result[label+"_median"+suffix] = middle
        result[label+"_mean"+suffix] = (values @ wt)/wt.sum() if len(wt) else np.nan
    return result


def shape(x, q, s, h, w=None, controls=False):
    """A weighted distribution of outcomes, including zero moves and non-hits."""
    if not len(q):
        return dict(n=0)
    if w is None:
        w = np.ones(len(q))
    ma = x["market"][q]
    unit = x.units[ma]
    units = unit[0] if np.all(unit == unit[0]) else "mixed"
    r = s*x["r"+str(h)][q]
    hit = x["hit"][q]*s
    mass = w.sum()

    def avg(v):
        return w @ v / mass

    month, ne = eff(x["month"][q], w)
    row = dict(n=len(q), effective_n=ne, months=month, weight=mass, unit=units,
               first_case_year=x["year"][q].min(), markets=len(np.unique(ma)),
               up=avg(s*r > 0), down=avg(s*r < 0), flat=avg(r == 0),
               bounce=avg(r > 0), continuation=avg(r < 0),
               bounce_first=avg((hit > 0) & (hit <= h)),
               continue_first=avg((hit < 0) & (-hit <= h)),
               neither=avg((hit == 0) | (abs(hit) > h)), **dist(r, w, "_s"))
    if units != "mixed":
        native = s*x["native"+str(h)][q]
        row.update(dist(native, w, "_native"))
    if not controls:
        row["proxy_n"] = x[SIDES[s]+"_proxy"][q].sum()
        row["mean_closes_outside"] = avg(x[SIDES[s]+"_outside"][q])
    if h in (5, 10):
        row["past_entry"] = avg(x[SIDES[s]+"_past_entry"+str(h)][q])
        if not controls:
            for field in ("new", "end", "confirmed"):
                values = x[SIDES[s]+"_"+field+str(h)][q]
                ok = np.isfinite(values)
                row[field+"_n"] = ok.sum()
                row[field] = np.average(values[ok], weights=w[ok]) if ok.any() else np.nan
    return row


def month_weights(month, group=None):
    """One vote per calendar month. In a mixed panel only dollar legs collapse."""
    if group is None:
        group = np.ones(len(month), bool)
    w = np.ones(len(month))
    if group.any():
        counts = np.bincount(month[group])
        w[group] = 1/counts[month[group]]
    return w


def pool(x, q, h, era, s, source):
    """Distribute a case's weight uniformly over its eligible comparator days."""
    sel = x.valid(q, h, era)
    if source == "match":
        sel &= x["outside"][q] & (x["bin"][q] >= 0)
    population = q[sel]
    bins = (x["market"][population].astype(int)*9+x["bin"][population]
            if source == "match" else x["market"][population])
    count = np.bincount(bins, minlength=len(x.meta)*9)

    def distribute(events, weights=None):
        key = x["market"][events].astype(int)
        if source == "match":
            bucket = x["bin"][events]
            key = np.where(bucket >= 0, key*9+bucket, -1)
        keep = (key >= 0) & (count[key] > 0)
        cases = np.bincount(key[keep], weights=weights[keep] if weights is not None else None,
                            minlength=len(count))
        w = (cases / np.maximum(count, 1))[bins]
        use = w > 0
        return population[use], w[use], keep
    return distribute


def market_months(x, q, s, h, era, population, k):
    """List every day-45 currency month so the desk count can be reweighted."""
    for month in np.unique(x["month"][q]):
        a = q[x["month"][q] == month]
        moves = s*x["r"+str(h)][a]
        yield dict(population=population, side=SIDES[s], k=k, period=era, h=h,
                   month=f"{month//12:04d}-{month%12+1:02d}", n=len(a),
                   proxy_n=x[SIDES[s]+"_proxy"][a].sum(), bounce=(moves > 0).mean(),
                   median_turn_s=np.median(moves), mean_turn_s=moves.mean(),
                   normal=x.control(a, h, era, "base", s).mean(),
                   matches=np.nanmean(x.control(a, h, era, "match", s))
                   if np.isfinite(x.control(a, h, era, "match", s)).any() else np.nan,
                   market_dates=" ".join(m+"@"+d for m, d in zip(x.labels[x["market"][a]], x.date(a))))


def distributions(x):
    rows, fx_months = [], []
    # Partition along asset class for native units, plus currency-only subsets.
    ids = np.arange(len(x["market"]), dtype=np.int32)
    for group in x.population:
        q = ids[x.in_scope(ids, group)]
        for era in YEARS:
            for h in H:
                # Full comparators for pooled and per-class horizons.
                controls = {name: pool(x, q, h, era, 1, name) for name in ("base", "match")}
                for s in SIDES:
                    for k in K:
                        events = x.cases["B", str(k), "reached", "once", s]
                        events = events[x.valid(events, h, era) & x.in_scope(events, group)]
                        days = x.cases["B_days", str(k), "reached", "daily", s]
                        days = days[x.valid(days, h, era) & x.in_scope(days, group)]
                        spec = dict(period=era, population=group, side=SIDES[s], k=k, h=h)

                        def collect(name, idx, w=None, is_control=False, **more):
                            rows.append(dict(**spec, sample=name, **more, **shape(x, idx, s, h, w, is_control)))

                        collect("stays", events)
                        collect("all_in_zone_days", days)
                        for name, distribute in controls.items():
                            a, w, ok = distribute(events)
                            collect(name, a, w, True, covered=ok.sum())
                            if name == "match" and not ok.all():
                                collect("matched_stays", events[ok])
                        if group in ("FX_pairs", "USD_pairs", "FX_crosses"):
                            w = month_weights(x["month"][events])
                            collect("one_per_month", events, w)
                            for name, distf in controls.items():
                                comp, wt, ok = distf(events, w)
                                collect("month_"+name, comp, wt, True, covered=ok.sum())
                            if group == "FX_pairs":
                                chosen = x.in_scope(events, "USD_pairs")
                                ww = month_weights(x["month"][events], chosen)
                                collect("one_per_USD_month", events, ww)
                            if k == 45 and h in (2, 5, 10) and era == "all":
                                fx_months.extend(market_months(x, events, s, h, era, group, k))
        print("Distributions", group, flush=True)
    write(pd.DataFrame(rows), "bounce.csv.gz")
    write(pd.DataFrame(fx_months), "currency_months.csv.gz")


def per_market(x):
    """Every instrument on both margins, without throwing out sparse cells."""
    rows = []
    for s in SIDES:
        for k in K:
            a = x.cases["B", str(k), "reached", "once", s]
            for mid, market in enumerate(x.labels):
                candidates = a[x["market"][a] == mid]
                for era in YEARS[:2]:
                    for h in H:
                        q = candidates[x.valid(candidates, h, era)]
                        record = dict(market=market, side=SIDES[s], k=k, period=era, h=h, **shape(x, q, s, h))
                        for kind in ("base", "match"):
                            cb = x.control(q, h, era, kind, s)
                            ok = np.isfinite(cb)
                            record[kind+"_n"] = ok.sum()
                            record[kind] = cb[ok].mean() if ok.any() else np.nan
                        rows.append(record)
    write(pd.DataFrame(rows), "market_bounce.csv.gz")


if __name__ == "__main__":
    study = Study()
    per_market(study)
    distributions(study)
