"""C31 event study. One row per predeclared comparison, all phases visible."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .inference import NA, cluster, mean, median, up, stress
from .prices import BOUNDARY, YEAR, GRID, LABEL, Forward, HORIZONS, date_label
from .markets.instruments import SHARED
from .observations import JP, KR
from .match import screens


@dataclass
class Basket:
    """Equal class weights within a date, equal market weights within a class."""
    name: str
    path: Forward
    costs: np.ndarray
    kind: str = "basket"
    unit: str = "z"

    @property
    def cost(self):
        return NA

    def future(self, h):
        return self.path


def average(x, threshold=1):
    x = np.asarray(x)
    n = np.isfinite(x).sum(axis=0)
    return np.divide(np.nansum(x, axis=0), n, where=n >= threshold,
                     out=np.full(x.shape[1], np.nan))


def baskets(panel, h):
    """All leave-one-class-out portfolios use exactly the same method as the full one."""
    names = sorted(set(panel[s].kind for s in SHARED))
    observed, cost, last, first = {}, {}, {}, {}
    for kind in names:
        members = [panel[s] for s in SHARED if panel[s].kind == kind]
        stats, fees, entry, finish = [], [], [], []
        for t in members:
            x = t.future(h)
            valid = np.isfinite(x.obs) & np.isfinite(x.scale)
            stats.append(np.where(valid, x.obs/x.scale, np.nan))
            fees.append(np.where(valid, t.cost/x.scale, np.nan))
            entry.append(np.where(valid, x.entry, len(GRID)))
            finish.append(np.where(valid, x.exit, -1))
        need = int(np.ceil(.50 * len(members)))
        observed[kind] = average(stats, need)
        cost[kind] = average(fees, need)
        first[kind] = np.min(entry, axis=0)
        last[kind] = np.max(finish, axis=0)
    out = []
    for drop in [None, *names]:
        incl = [v for v in names if drop != v]
        x = average([observed[k] for k in incl], len(incl))
        fees = average([cost[k] for k in incl], len(incl))
        end = np.max([last[k] for k in incl], axis=0)
        start = np.min([first[k] for k in incl], axis=0)
        fwd = Forward(x, start, end, np.zeros(x.shape, bool), np.ones_like(x))
        out.append(Basket("all_classes" if drop is None else "except_"+drop, fwd, fees))
    return out


def cross_rate_alias(tape):
    if tape.name == "USDJPY":
        return "JPY (invert for USDJPY)"
    if tape.kind == "FX":
        return "local currency vs USD"
    return "higher"


def period_summary(gate, actual, ordinary, where, tag):
    x, y = actual[where], ordinary[where]
    return {tag+"_n": len(x), tag+"_mean": mean(x), tag+"_normal": mean(y),
            tag+"_excess": mean(x-y), tag+"_median": median(x), tag+"_normal_median": median(y),
            tag+"_up": up(x), tag+"_normal_up": up(y)}


def exposures(d, screen, tape, h):
    """Anchor after information. Do not move an unmatched signal to a different control."""
    path = tape.future(h)
    event = np.flatnonzero(screen.mask)
    eligible = np.isfinite(path.obs[d.gate[event]])
    # A 2018 event needing a 2019 outcome is censored, even in the pooled test.
    eligible &= ((d.gate[event] >= BOUNDARY) == (path.exit[d.gate[event]] >= BOUNDARY))
    raw = event[eligible]
    match = screen.control[raw]
    own, other = d.gate[raw], d.gate[match.clip(min=0)]
    valid = (match >= 0) & np.isfinite(path.obs[other]) & (path.exit[other] < own)
    if path.published is not None:
        valid &= path.published[other] < own
    return event, raw, raw[valid], match[valid]


def audit_rows(d, screen, tape, h, code, idx, match, probability, sample, readings):
    """Every underlying print of every thin date, including batched releases."""
    path = tape.future(h)
    for i, j in zip(idx, match):
        gate = d.gate[i]
        has = j >= 0
        when = d.gate[j] if has else -1
        a = path.obs[gate]
        b = path.obs[when] if has else NA
        yield dict(test_id=code, sample=sample, line=d.key, window=d.w, family=screen.family,
                   screen=screen.name, side=screen.direction, market=tape.name, h=h, unit=tape.unit,
                   date=LABEL[d.date[i]], gate=LABEL[gate], entry=date_label(path.entry[gate]),
                   exit=date_label(path.exit[gate]), flow_usdm=d.amount[i], pct=d.rank[i],
                   z=d.reference[i], before=readings.previous[i] if readings else NA,
                   during=readings.value[i] if readings else NA, after=a,
                   match=date_label(d.date[j]) if has else "", match_z=d.reference[j] if has else NA,
                   normal=b, gap=a-b, cost=tape.cost, p=probability)


def evaluate(d, s, t, h, null, number, thin):
    """Date-weighted case and reference paths. Thin rows retain prints within dates."""
    code = f"T{number:05d}"
    path = t.future(h)
    event, raw, i, j = exposures(d, s, t, h)
    a, b = d.gate[i], d.gate[j]
    ux, vx = path.obs[a], path.obs[b]
    calendar, x, y = cluster(a, ux, vx)
    known, all_x = cluster(d.gate[raw], path.obs[d.gate[raw]])
    n, raw_n = len(calendar), len(known)
    gap = x-y
    test = mean(gap)
    price = d.backward(t) if t.kind != "basket" else None
    p, draws = null.paired(path.obs, a, b, test)
    cost = mean(t.costs[a]) if t.kind == "basket" else t.cost
    m = d.reference
    if n > 0 and np.nanmax(np.abs(m[i]-m[j])) > .5000001:
        raise AssertionError("caliper violated")
    unique_wins = np.unique(d.gate[event])
    key = dict(test_id=code, family=s.family, line=d.key, frequency=d.line.freq,
               window=d.w, screen=s.name, side=s.direction, threshold=s.threshold,
               reference=d.line.reference if not d.members else "mean_index_z",
               market=t.name, asset_class=t.kind, positive=cross_rate_alias(t), h=h, unit=t.unit)
    row = dict(**key, signals=len(unique_wins), raw_n=raw_n, raw_mean=mean(all_x),
               raw_median=median(all_x), raw_up=up(all_x), n=n,
               first=date_label(calendar[0]) if n else "", last=date_label(calendar[-1]) if n else "",
               reports=len(a), controls=len(np.unique(b)),
               flow_usdm=median(d.amount[i]), normal_usdm=median(d.amount[j]),
               z=mean(m[i]), normal_z=mean(m[j]), mae_z=mean(np.abs(m[i]-m[j])),
               before=NA, during=NA, before_n=0, during_n=0, big_n=0, normal_before=NA,
               normal_during=NA, raw_before=NA, raw_during=NA, same_day_z=NA,
               mean=mean(x), median=median(x), up=up(x), normal=mean(y), normal_median=median(y),
               normal_up=up(y), excess=test, median_difference=median(gap),
               cost=cost, gap_less_cost=abs(test)-cost, gross_less_cost=abs(mean(x))-cost,
               strict_n=0, strict_excess=NA, p=p, draws=draws)
    if price:
        _, bef, dur, bz, cb, cd = cluster(a, price.previous[i], price.value[i], price.day_z[i],
                                           price.previous[j], price.value[j])
        _, ab, ad = cluster(d.gate[raw], price.previous[raw], price.value[raw])
        strict = path.fresh[a] & path.fresh[b]
        if s.family == "divergence":
            fx = d.extra["fx"][0]
            strict &= fx.strict[i] & fx.strict[j]
        kg, sx = cluster(a[strict], (ux-vx)[strict])
        row.update(before=median(bef), during=median(dur), same_day_z=mean(bz),
                   before_n=int(np.isfinite(bef).sum()), during_n=int(np.isfinite(dur).sum()),
                   big_n=int((np.abs(bz) >= 2).sum()), normal_before=median(cb),
                   normal_during=median(cd), raw_before=median(ab), raw_during=median(ad),
                   strict_n=len(kg), strict_excess=mean(sx))
        if t.kind == "FX":
            strict_path = np.where(path.fresh, path.obs, np.nan)
            row["strict_p"], row["strict_draws"] = null.paired(
                strict_path, a[strict], b[strict], mean(sx))
    # No new test is selected from these mechanical checks. Keep first releases only
    # when forward price intervals overlap and show stricter double matching.
    end = -1
    disjoint = []
    for k in range(len(a)):
        if path.entry[a[k]] > end:
            disjoint.append(a[k])
            end = path.exit[a[k]]
    sel = np.isin(calendar, disjoint)
    row.update(nonoverlap_n=int(sel.sum()), nonoverlap_excess=mean(gap[sel]),
               dual_n=0, dual_excess=NA, dual_mae=NA)
    if price and s.family in ("tail", "monthly", "divergence"):
        if s.family == "divergence":
            double = s.control
            mark = d.extra["fx"][0].score
        else:
            cache = "double_"+t.name
            mark = price.score
            if cache not in d.extra:
                idx = np.maximum(0, t.d.searchsorted(d.date, side="right")-1)
                released = t.available[idx] <= d.gate
                d.extra[cache] = d.match(np.isfinite(d.rank) & released, second=mark,
                                         ordinary=d.ordinary & released)
            double = d.extra[cache]
        other = double[raw]
        orig = d.gate[raw]
        alt = d.gate[other.clip(min=0)]
        good = (other >= 0) & np.isfinite(path.obs[alt]) & (path.exit[alt] < orig)
        if path.published is not None:
            good &= path.published[alt] < orig
        ud, dx = cluster(orig[good], (path.obs[orig]-path.obs[alt])[good])
        row.update(dual_n=len(ud), dual_excess=mean(dx),
                   dual_mae=mean(np.abs(mark[raw[good]]-mark[other[good]])))
    row.update(period_summary(calendar, x, y, calendar < BOUNDARY, "pre"))
    row.update(period_summary(calendar, x, y, calendar >= BOUNDARY, "late"))
    row.update(stress(YEAR[calendar], gap))
    if t.kind != "basket":
        # Include the already-scored strict FX subset as its own dated audit sample.
        if t.kind == "FX" and 3 <= row["strict_n"] <= 9:
            thin.extend(audit_rows(d, s, t, h, code, i[strict], j[strict],
                                   row["strict_p"], "strict", price))
        if 3 <= n <= 9:
            thin.extend(audit_rows(d, s, t, h, code, i, j, p, "matched", price))
        if 3 <= raw_n <= 9 and raw_n != n:
            raw_p = null.paired(path.obs, d.gate[raw], None, mean(all_x))[0]
            thin.extend(audit_rows(d, s, t, h, code, raw, np.full(len(raw), -1), raw_p,
                                   "unpaired", price))
        if n >= 3:
            for prefix, take in (("pre", a < BOUNDARY), ("late", a >= BOUNDARY)):
                if 3 <= row[prefix+"_n"] <= 9 and row[prefix+"_n"] != n:
                    pooled_p = null.paired(path.obs, a[take], b[take], row[prefix+"_excess"])[0]
                    thin.extend(audit_rows(d,s,t,h,code,i[take],j[take],pooled_p,prefix,price))
    return row


def all_events(designs, panel, null):
    results, thin = [], []
    basket = {h: baskets(panel, h) for h in HORIZONS}
    for d in designs.values():
        count = len(results)
        for s in screens(d, panel, designs):
            members = d.line.targets if not d.members else tuple(dict.fromkeys([
                *SHARED, *(k for line in d.members for k in designs[line,1].line.home)
            ]))
            for h in HORIZONS:
                tests = [panel[k] for k in members]
                if d.members:
                    tests.extend(basket[h])
                for t in tests:
                    results.append(evaluate(d, s, t, h, null, len(results)+1, thin))
        print(f"{d.key} {d.w} · {len(results)-count} comparisons, {len(results)} total", flush=True)
    return results, thin
