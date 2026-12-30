"""Run all panels and price tests. Everything selected in design.py is included."""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd

from design import (BREAK, CLASS, COST, COST_REFS, HORIZONS, ITEM, MARKETS, OWN, PERIODS,
                    QUIET, ROOT, SCHEDULE, SIGNALS, STRETCH, TIMED, WORK, save, tagged)
from implied import iv_data, price_summary, absolute_tests, paired_strip
from luck import (DATES, N, YEAR, YEARS, chance, complete, describe, matched,
                  prob, rotations, restricted)


def code_days(dates):
    ix = DATES.get_indexer(dates)
    if (ix < 0).any():
        raise ValueError("Date not on study grid")
    return ix


class Study:
    def __init__(self):
        self.rows = []
        self.thin = []
        self.support = []
        self.insurance = []
        self.conditional = []

    def small(self, meta, part, active, stats, target):
        h, den = meta["horizon"], meta["denominator"]
        names = [("zplus" if den == 21 else "zlong") + str(j) for j in range(1, h + 1)]
        years = part.year.to_numpy()
        is_gap = meta["metric"] == "net_gap"
        z = part[f"hit{h}" + ("_250" if den == 250 else "")].to_numpy()
        for period, prefix in zip(PERIODS, ("", "early_", "late_")):
            k = stats[prefix + "n"]
            if k < 3 or k > 9:
                continue
            use = (years < BREAK if period == "early" else years >= BREAK if period == "late"
                   else np.ones(len(part), bool))
            mask = use & active
            base = z[use].mean() if (use & ~active).any() else np.nan
            p = chance(z[mask], base)
            for ix in np.flatnonzero(mask):
                row = part.iloc[ix]
                self.thin.append(dict(**meta, period=period, n=k, date=row.date, end=row[f"end{h}"],
                                      signed_path_z=" / ".join(f"{row[n]:+.3f}" for n in names),
                                      big=int(z[ix]), hits=int(z[mask].sum()), normal=base,
                                      chance_two_sided_iid=p, p_timing_all=stats["p_annual"],
                                      net_bp=target[ix] if is_gap else np.nan,
                                      round_trip_bp=COST[row.market] if is_gap else np.nan,
                                      premium_cost_bp=.10 * row[f"premium{h}"] if is_gap else np.nan,
                                      cost_reference=(COST_REFS.get(CLASS[row.market], COST_REFS["other"])
                                                      if is_gap else ""),
                                      status="thin, descriptive only"))

    def evaluate(self, cohort, event, h, *, den=21, metric="odds", index="", pool=True):
        tag = tagged(event, h)
        if tag not in cohort:
            return
        target = f"net{h}" if metric == "net_gap" else f"hit{h}" + ("_250" if den == 250 else "")
        eligible = cohort[tag].notna() & cohort[target].notna()
        columns = ["market", "class", "date", "year", "dow", "match_bin", "roll", tag, target,
                   f"ny{h}", f"exact{h}", f"roll{h}", f"end{h}", f"hit{h}"]
        if index:
            columns += ["iv_match", f"premium{h}"]
        columns.extend([("zplus" if den == 21 else "zlong") + str(j) for j in range(1, h + 1)])
        part = cohort.loc[eligible, list(dict.fromkeys(columns))]
        if not len(part):
            return
        d = code_days(part.date)
        yr = YEAR[d]
        mc, names = pd.factorize(part.market, sort=False)
        classes = part["class"].to_numpy()
        mkt = part.market.to_numpy()
        on = part[tag].to_numpy() == 1
        y = part[target].to_numpy(dtype=float)
        ny = part[f"ny{h}"].to_numpy(dtype=bool)
        same = part[f"exact{h}"].to_numpy(dtype=bool)
        linked = (part[f"roll{h}"].to_numpy() == 0) & (part["roll"].to_numpy() == 0)
        match = ((mc * len(YEARS) + yr) * 5 + part.dow.to_numpy()) * 4 + part.match_bin.to_numpy()
        if index:
            match = match * 4 + part.iv_match.to_numpy()
        # If a schedule has isolated positives but no continuous comparator
        # in this market, keep a support receipt and withhold the contrast.
        usable = np.bincount(mc, ~on, minlength=len(names)) > 0
        has_event = np.bincount(mc, on, minlength=len(names)) > 0
        ok = (usable & has_event)[mc]
        w = np.bincount(d[on & ok], minlength=N)
        base = dict(metric=metric, item=7 if index else ITEM[event], event=event,
                    horizon=h, denominator=den, index=index)
        total = None
        for i, market in enumerate(names):
            loc = np.flatnonzero(mc == i)
            active = on[loc]
            meta = dict(**base, market=market)
            self.support.append(dict(**meta, available=len(loc), n=active.sum(),
                                     controls=len(loc) - active.sum(), usable=bool(usable[i] & has_event[i])))
            if not usable[i] or not has_event[i]:
                if has_event[i]:
                    counts = dict(n=active.sum(), early_n=(active & (yr[loc] < BREAK-YEARS[0])).sum(),
                                  late_n=(active & (yr[loc] >= BREAK-YEARS[0])).sum(), p_annual=np.nan)
                    self.small(meta, part.iloc[loc], active, counts, y[loc])
                continue
            ix = d[loc]
            weights = np.ones((1 + int(pool), int(active.sum())))
            if pool:
                weights[1] = 1. / w[ix[active]]
            null = rotations(ix, yr[loc], y[loc], active, weights)
            stats = describe(ix, np.zeros_like(ix), y[loc], active, match[loc] - match[loc].min(),
                             classes[loc], ny[loc], same[loc], linked[loc], False)
            stats.update(prob(null[0]))
            if abs(stats["global_shift0"] - stats["lift"]) > 1e-8:
                raise ValueError("Single-market rotation off zero")
            self.rows.append(dict(**meta, **stats))
            if any(3 <= stats[k] <= 9 for k in ("n", "early_n", "late_n")):
                self.small(meta, part.iloc[loc], active, stats, y[loc])
            if pool:
                total = null[1].copy() if total is None else total + null[1]
        if total is not None:
            stats = describe(d[ok], mc[ok], y[ok], on[ok], match[ok], classes[ok],
                             ny[ok], same[ok], linked[ok], True)
            stats.update(prob(total))
            if abs(stats["global_shift0"] - stats["lift"]) > 1e-8:
                raise ValueError("Pooled calendar weighting inconsistent")
            self.rows.append(dict(**base, market="ALL", **stats))

    def implied(self, data, market, index):
        later = index == "VIX1D"
        phase = "post-close only" if later else "strict"
        for h in HORIZONS:
            if f"net{h}" not in data:
                continue
            if not later:
                for tag in ("iv_high", "iv_rich"):
                    self.evaluate(data, tag, h, index=index, pool=False)
            for tag in ("all",) + SIGNALS:
                key = tagged(tag, h)
                if tag != "all" and key not in data:
                    continue
                valid = data[f"net{h}"].notna()
                if tag != "all":
                    valid &= data[key] == 1
                if not valid.any():
                    continue
                cells = price_summary(data[valid], market, index, tag, h, phase)
                self.insurance.extend(cells)
                if later or tag == "all":
                    available = data[f"net{h}"].notna()
                    if tag != "all":
                        available &= data[key].notna()
                    a = data[available]
                    active = valid.loc[a.index].to_numpy()
                    yr = a.year.to_numpy()
                    counts = dict(n=active.sum(), early_n=(active & (yr < BREAK)).sum(),
                                  late_n=(active & (yr >= BREAK)).sum(), p_annual=np.nan)
                    meta = dict(metric="net_gap", item=7, event=tag, horizon=h, denominator=21,
                                index=index, market=market)
                    self.small(meta, a, active, counts, a[f"net{h}"].to_numpy())
                    continue
                self.evaluate(data, tag, h, metric="net_gap", index=index, pool=False)
                # Does the flag still raise hit rates conditional on the same
                # year, weekday, realised state and implied-volatility third?
                available = data[key].notna() & data[f"hit{h}"].notna()
                a = data[available]
                s = a[key].to_numpy() == 1
                y = a[f"hit{h}"].to_numpy()
                group = (((a.year - 2000) * 5 + a.dow) * 4 + a.match_bin) * 4 + a.iv_match
                ref = matched(y, group.to_numpy(), s)
                use = np.isfinite(ref)
                for period in PERIODS:
                    which = a.year.to_numpy()[s]
                    sub = (which < BREAK if period == "early" else which >= BREAK
                           if period == "late" else np.ones(len(which), bool))
                    good = sub & use
                    if not good.any():
                        continue
                    self.conditional.append(dict(market=market, index=index, event=tag, horizon=h,
                        period=period, exposed=int(sub.sum()), paired=int(good.sum()),
                        raised=y[s][good].mean(), controls=ref[good].mean(),
                        lift=(y[s][good] - ref[good]).mean()))

    def export(self):
        all_tests = complete(self.rows).sort_values(["item", "metric", "event", "horizon",
                                                       "denominator", "market", "index"])
        gap = all_tests.metric == "net_gap"
        all_tests["round_trip_bp"] = np.where(gap, all_tests.market.map(COST), np.nan)
        all_tests["extra_cost_share"] = np.where(gap, .1, np.nan)
        all_tests["cost_reference"] = np.where(gap, all_tests.market.map(
            lambda m: COST_REFS.get(CLASS.get(m), COST_REFS["other"])), "")
        save(all_tests, "tests.csv", location=ROOT)
        save(pd.DataFrame(self.support), "support.csv")
        save(pd.DataFrame(self.thin), "thin.csv", location=ROOT)
        save(absolute_tests(pd.DataFrame(self.insurance)), "implied.csv")
        save(pd.DataFrame(self.conditional), "matched_iv.csv")
        return all_tests


def benchmarks(panel):
    """Additional timing and denominator comparisons. No grade or optimisation."""
    rows = []
    def compare(frame, name, tag, h, signal, *, label=None):
        target = f"hit{h}" if label is None else label
        use = np.isfinite(signal) & frame[target].notna().to_numpy()
        if not use.any():
            return
        d = code_days(frame.date[use])
        y, on = frame[target].to_numpy()[use], signal[use] == 1
        m, names = pd.factorize(frame.market[use])
        # Exclude markets with no non-event date in this comparison.
        usable = (np.bincount(m, ~on, minlength=len(names)) > 0)[m]
        late = frame.year.to_numpy()[use] >= BREAK
        for period in PERIODS:
            cuts = usable & (~late if period == "early" else late if period == "late" else True)
            if not (on & cuts).any():
                continue
            from luck import datemean
            ix = on & cuts
            raised = datemean(d[ix], y[ix])
            diff = restricted(d, m, y, on, cuts)
            rows.append(dict(check=name, event=tag, horizon=h, period=period,
                             n=len(np.unique(d[ix])), cases=int(ix.sum()),
                             normal=raised-diff, raised=raised, lift=diff))

    for h in HORIZONS:
        if h > 1:
            for f in TIMED:
                compare(panel, "event_next_session", f, h, panel[f + "_1"].to_numpy())
        for f in QUIET + OWN + STRETCH:
            use = panel[f"hit{h}_250"].notna().to_numpy()
            signal = np.where(use, panel[f], np.nan)
            compare(panel, "common_21", f, h, signal)
            compare(panel, "common_250", f, h, signal, label=f"hit{h}_250")
        compare(panel, "closing_ranges", "inside_week", h, panel.inside_close.to_numpy())
        for f in ("cot_low", "cot_high", "cot_tail"):
            compare(panel, "other_releases", f, h, np.where(panel.cot_release == 1, panel[f], np.nan))
            compare(panel, "documented_releases", f, h, np.where(panel.cot_observed == 1, panel[f], np.nan))
        # Same eligible country dates, no simultaneous local and US event.
        own, us = panel[f"own_event_{h}"], panel[f"us_event_{h}"]
        comparable = own.notna() & us.notna() & ((own + us) <= 1)
        compare(panel, "country_only", "own_event", h, np.where(comparable, own, np.nan))
        compare(panel, "US_only", "us_event", h, np.where(comparable, us, np.nan))
        if h >= 3:
            for f in SCHEDULE:
                # Earliest known event in sessions 2-3 or 4-5, never
                # inferred by looking at a later published calendar.
                before = panel[f"{f}_{1 if h == 3 else 3}"]
                compare(panel, "later_in_window", f, h,
                        np.where(before == 0, panel[f"{f}_{h}"], np.nan))
        for f in SCHEDULE:
            strict = f"verified_{f}_{h}"
            if strict in panel:
                # Count only windows with an explicitly dated appointment.
                # The same archive coverage defines the everyday base.
                compare(panel, "explicit_appointments", f, h, panel[strict].to_numpy())
            for c in ("FX", "rates", "equity", "commodity", "vol"):
                a = panel[panel["class"] == c]
                compare(a, c, f, h, a[f"{f}_{h}"].to_numpy())
    if (WORK / "archive.pkl").is_file():
        past = pd.read_pickle(WORK / "archive.pkl")
        fields = [f for f in past if f not in ["market", "date"]]
        base = panel[["market", "date", "year"] + [f"hit{h}" for h in HORIZONS]]
        aligned = base.merge(past, on=["market", "date"], how="left", validate="1:1")
        for key in fields:
            f, h = key.rsplit("_", 1)
            compare(aligned, "hindsight_only", f, int(h), aligned[key].to_numpy())
    save(pd.DataFrame(rows), "sensitivity.csv")


def own_against_us(panel):
    """Head-to-head, mutually exclusive arms. Pool against the same markets."""
    from luck import datemean, by_market_mean, day_means, hac
    rows = []
    for h in HORIZONS:
        tag = tagged("own_vs_us", h)
        frame = panel[["date", "year", "market", tag, f"hit{h}"]].dropna()
        for period in PERIODS:
            t = frame[frame.year < BREAK] if period == "early" else (
                frame[frame.year >= BREAK] if period == "late" else frame)
            codes, names = pd.factorize(t.market)
            on = t[tag].to_numpy() == 1
            y = t[f"hit{h}"].to_numpy()
            d = code_days(t.date)
            both = (np.bincount(codes, on) > 0) & (np.bincount(codes, ~on) > 0)
            us = by_market_mean(codes[~on], y[~on])
            for i, name in enumerate([*names, "ALL"]):
                keep = codes == i if name != "ALL" else both[codes]
                o, u = on & keep, ~on & keep
                if not o.any() or not u.any():
                    continue
                ref = us[codes[o]]
                diff = day_means(d[o], y[o] - ref)
                rows.append(dict(market=name, horizon=h, period=period,
                                 markets=len(np.unique(codes[o])),
                                 own_n=len(np.unique(d[o])), us_n=len(np.unique(d[u])),
                                 own=datemean(d[o], y[o]), us_raw=datemean(d[u], y[u]),
                                 us_same_mix=datemean(d[o], ref), difference=np.nanmean(diff),
                                 hac_conditional_on_base=hac(diff)))
    save(pd.DataFrame(rows), "own_vs_us.csv")


def announcement_dates(panel):
    """One vote per actual scheduled news date, even across clocks and weekends."""
    news = pd.read_pickle(WORK / "announcements.pkl")
    source = panel.set_index(["market", "date"])
    news = news.set_index(["market", "date"]).reindex(source.index)
    summary = []
    for key in news:
        event, n = key.removeprefix("announcement_").rsplit("_", 1)
        h = int(n)
        s = source[tagged(event, h)]
        assert s.eq(1).equals(news[key].notna())
        sample = pd.DataFrame({"news_date": news[key], "on": s, "y": source[f"hit{h}"],
                               "year": source.year, "end": source[f"end{h}"]})
        a = sample.dropna(subset=["on", "y"])
        ok = a.groupby(level=0).on.agg(["min", "max"])
        useful = ok.index[(ok["min"] == 0) & (ok["max"] == 1)]
        a = a[a.index.get_level_values(0).isin(useful)]
        for period in PERIODS:
            b = a[a.year < BREAK] if period == "early" else a[a.year >= BREAK] if period == "late" else a
            if b.empty:
                continue
            b = b.assign(base=b.groupby(level=0).y.transform("mean"))
            c = b[b.on == 1]
            if not len(c):
                continue
            for on in ["news_date", "end"]:
                dates = c.groupby(on)[["y", "base"]].mean()
                summary.append(dict(event=event, horizon=h, period=period, cluster=on,
                                    n=len(dates), cases=len(c), normal=dates.base.mean(),
                                    raised=dates.y.mean(), lift=(dates.y-dates.base).mean()))
    save(pd.DataFrame(summary), "announcement_dates.csv")


def run(panel):
    test = Study()
    start = time.monotonic()
    for h in HORIZONS:
        for f in SIGNALS + ("own_vs_us",):
            test.evaluate(panel, f, h)
            if f in QUIET:
                test.evaluate(panel, f, h, den=250)
        print("odds", h, "elapsed", int(time.monotonic()-start), flush=True)
    iv, _ = iv_data(panel)
    paired_strip(iv)
    for (m, index), df in iv.items():
        test.implied(df, m, index)
        print("implied", m, index, int(time.monotonic()-start), flush=True)
    results = test.export()
    benchmarks(panel)
    own_against_us(panel)
    announcement_dates(panel)
    print("family", len(results), "elapsed", int(time.monotonic() - start), flush=True)


if __name__ == "__main__":
    run(pd.read_pickle(WORK / "panel.pkl"))
