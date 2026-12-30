"""Derived tables only. Price history never leaves the external cache."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .curves import FUELS, RULES, SPREADS, WINTER, MWH
from .features import DAYS
from .inputs import C29, C32, C33, END
from .inference import PERIODS
from .study import MACRO, FLOW_MAP

STAMP = "2026-12-27"
FACT_UNITS = {
    "crude": "kbbl", "gulf": "kbbl", "cushing": "kbbl", "gasoline": "kbbl",
    "distillate": "kbbl", "gas": "Bcf", "eu": "percentage points of capacity",
    "singapore": "kbbl fuel oil", "hdd": "HDD", "eu_noaa": "HDD", "eu_hdd": "HDD",
    "forecast": "HDD", "eu_forecast": "HDD", "vlcc": "USD million per cargo",
    "aframax": "Worldscale", "freight": "BDTI points", "lng_freight": "USD/day TCE",
    "gas_exports": "Bcf/day", "crude_exports": "kbbl/day", "feedgas": "Bcf/day", "vessels": "Bcf/week",
}


def table(df, dest, *, digits=9):
    dest = Path(dest)
    if not len(df.columns):
        raise ValueError(f"Missing output columns {dest}")
    opt = {"method": "gzip", "mtime": 0, "compresslevel": 6} if dest.suffix == ".gz" else None
    df.to_csv(dest, index=False, date_format="%Y-%m-%d", float_format=f"%.{digits}g",
              lineterminator="\n", compression=opt)


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (float, np.floating)):
        return round(float(value), 8) if np.isfinite(value) else None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return str(pd.Timestamp(value).date())
    if isinstance(value, np.generic):
        return value.item()
    return value


def dump(value, dest):
    dest.write_text(json.dumps(clean(value), ensure_ascii=False, allow_nan=False, indent=2)+"\n")


def coverage(panel, work, out):
    q = work/"markets"
    markets = pd.read_csv(q/"markets.csv")
    rolls = [pd.read_csv(q/"roll_days.csv")]
    more, series, frequencies = [], [], []
    for k, m in panel.items():
        if m.asset != "energy" or k.endswith("_10ET"):
            continue
        f = m.f.loc["2000":].copy()
        flag = f.roll.fillna(False)
        use = f.close.notna()
        x = f.loc[use]
        good = x.dropna(subset=["open", "high", "low"]) if "open" in x else x.iloc[:0]
        jan, jul = ("19:30", "18:30")
        if k == "TTF_NG":
            jan, jul = "22:00", "21:00"
        if k.startswith("ICE"):
            jan, jul = "", ""
        paid = f.move.notna()
        ix = x.index
        more.append(dict(market=k, requested=k in ("WTI", "BRENT", "NG", "TTF"),
                         role="panel" if k in FUELS else "alternate venue" if k.startswith("ICE") else "spread",
                         asset=m.asset, unit=m.unit, cost=m.cost, floor=m.floor, source=m.source,
                         clock=m.clock, cost_basis="C32 and pysystemtrade, assumed",
                         availability="Completed session, GLBX bins deferred one weekday",
                         jan_utc=jan, jul_utc=jul, expected=str(END.date()),
                         stale_days=(END-ix.max()).days if len(ix) else None, first=ix.min(), last=ix.max(),
                         n=len(x), ohlc=len(good), first_ohlc=good.index.min(), last_ohlc=good.index.max(),
                         last_public=x.known.max(), rolls=flag.sum(), missing_steps=(~paid & use).sum()))
        changes = f.loc[flag, ["segment", "contract", "move"]]
        rolls.append(pd.DataFrame(dict(market=k, date=changes.index, rule=changes.segment.to_numpy(),
                                       incoming=changes.contract.to_numpy(),
                                       treatment=np.where(changes.move.isna(), "omitted", "same contract bridge"))))
        limited = f.normal.eq(m.floor)
        series.append(pd.DataFrame(dict(date=f.index, market=k, known=f.known, z=f.z, big=f.z.abs().ge(2).astype(int),
                                        floor_bound=limited.astype(int))).dropna(subset=["z"]))
        for label, mask in (("through 2018", f.index.year < 2019), ("2019-26", f.index.year >= 2019)):
            frequencies.append(dict(market=k, period=label, n=int(use[mask].sum()),
                                    valid_z=int(f.z[mask].count()), big=int(f.z[mask].abs().ge(2).sum()),
                                    floor_bound=int((limited[mask] & f.z[mask].notna()).sum())))
    all_markets = pd.concat([markets, pd.DataFrame(more)], ignore_index=True)
    for season in ("jan", "jul"):
        stamp = all_markets[season+"_utc"].replace("", np.nan)
        all_markets[season+"_order"] = stamp.rank(method="dense").astype("Int64")
    table(all_markets, out/"markets.csv")
    table(pd.concat(rolls, ignore_index=True), out/"roll_days.csv")
    table(pd.concat([pd.read_csv(q/"normal_counts.csv"), pd.DataFrame(frequencies)]), out/"normal_counts.csv")
    table(pd.concat([pd.read_csv(q/"market_z.csv.gz"), *series], ignore_index=True), out/"market_z.csv.gz")
    for path, name in ((q/"fx_check.csv", "fx_check.csv"), (q/"overlap.csv", "market_checks.csv"),
                       (work/"position/dates.csv", "position_clock.csv"),
                       (work/"energy/checks.csv", "contract_checks.csv")):
        table(pd.read_csv(path), out/name)
    files = []
    for folder in ("energy", "position", "physical", "external", "markets"):
        meta = pd.read_csv(work/folder/"receipts.csv", dtype=str)
        meta = meta.rename(columns={"file": "key", "utc": "fetched_utc", "size": "bytes"})
        meta["scope"] = folder
        files.append(meta)
    table(pd.concat(files, ignore_index=True), out/"receipts.csv.gz")
    return all_markets


def vintage(study, out):
    keep = ("known", "released", "vintage", "source", "change_source", "survey", "co", "z", "poll_z",
            "pre_rank", "rank5", "peers", "years", "pct", "published_utc")
    rows, trail = [], []
    facts = {**study.inv, **study.flow, **study.wx, "gulf": study.raw["gulf"], "runs": study.raw["runs"]}
    for k, f in facts.items():
        release = f[[v for v in keep if v in f]].copy()
        for c in ("released", "published_utc"):
            if c in release:
                release[c] = release[c].astype(str).replace("NaT", "")
        release.insert(0, "observation", release.index)
        release.insert(0, "field", k)
        trail.append(release)
        for label, mask in (("through 2018", f.known.dt.year < 2019), ("2019–26", f.known.dt.year >= 2019)):
            x = f.loc[mask]
            row = dict(field=k, period=label, n=len(x), first=x.index.min(), last=x.index.max(),
                       known_through=x.known.max(), first_issue=x.vintage.str.startswith("first").sum(),
                       gie_snapshot=x.vintage.str.startswith("GIE earliest").sum(),
                       revised=x.vintage.str.contains("revised", case=False).sum())
            for field in ("z", "poll_z", "forecast", "rank5", "pct"):
                row[field+"_n"] = x[field].count() if field in x else None
            rows.append(row)
    table(pd.DataFrame(rows), out/"coverage.csv")
    table(pd.concat(trail, ignore_index=True), out/"facts.csv.gz")
    table(study.news, out/"news.csv")
    table(pd.DataFrame(study.kinks), out/"kink.csv")
    table(pd.DataFrame(study.january), out/"january.csv")


def retention(study, out):
    supply = pd.concat(study.supply).reset_index().rename(columns={"anchor": "date"})
    supply["held"] = supply.retained.gt(0).where(supply.cleared)
    table(supply, out/"shock_paths.csv")
    paired = []
    for (key, tag, h), g in supply.groupby(["target", "shock", "h"]):
        if key in ("BRENT", "WTI"):
            continue
        oil = "BRENT" if key.startswith("BRENT") else "WTI"
        outright = supply.loc[(supply.target == oil) & (supply.shock == tag) & (supply.h == h)]
        p = g.merge(outright, on=["date", "event"], suffixes=("", "_oil"), validate="1:1")
        # Compare like dates. Both initial moves must clear their own hurdle.
        p = p[p.cleared & p.cleared_oil]
        for label, dates in PERIODS:
            a = p[p.date.isin(DAYS[dates])]
            paired.append(dict(target=key, oil=oil, shock=tag, h=h, period=label or "all", n=len(a),
                               unit="USD/bbl", first=a.date.min(), last=a.date.max(),
                               held=int(a.held.sum()), oil_held=int(a.held_oil.sum()),
                               fraction=a.retained.median(), oil_fraction=a.retained_oil.median(),
                               median_cost=a.rt.median(), oil_cost=a.rt_oil.median()))
    table(pd.DataFrame(paired), out/"paired_shocks.csv")
    give = pd.concat(study.giveback).reset_index().rename(columns={"anchor": "date"})
    table(give, out/"weather_paths.csv")
    rows = []
    for (key, source, h), f in give.groupby(["target", "source", "h"]):
        for label, dates in PERIODS:
            x = f[f.date.isin(DAYS[dates])]
            for size, mask in (("all", x.prior_hdd.notna()), ("large", x.prior_z.abs().ge(2)),
                               ("small", x.prior_z.abs().lt(2))):
                a = x[mask]
                rows.append(dict(target=key, source=source, h=h, period=label or "all", size=size,
                                 n=len(a), first=a.date.min(), last=a.date.max(),
                                 median_back=a.fraction_back.median(), all_back=int(a.fraction_back.ge(1).sum()),
                                 median_cost=a.rt.median(), unit=study.m[key].unit))
    table(pd.DataFrame(rows), out/"giveback.csv")


def regimes(study, tests, cases, out):
    table(pd.DataFrame(study.regimes).sort_values("date"), out/"regime_dates.csv")
    series = []
    for r in tests[(tests.family == "macro") & tests.signal.str.endswith("_all") &
                   tests.target.isin(["US2", "BE5", "BE10"]) & tests.horizon.eq(0)].itertuples():
        z = cases.loc[cases.id.eq(r.id), ["date", "y", "cost", "known", "z"]].sort_values("date")
        z["median_bp"] = z.y.rolling(20).median()
        z["first"] = z.date.shift(19)
        z["positive"] = z.y.gt(0).rolling(20).sum()
        z["median_cost_bp"] = z.cost.rolling(20).median()
        sign = np.sign(z.median_bp).replace(0, np.nan).ffill()
        z["flip"] = sign.ne(sign.shift()) & sign.notna() & sign.shift().notna()
        z["fuel"], z["target"] = r.signal.split("_")[0], r.target
        series.append(z.dropna(subset=["median_bp"]))
    table(pd.concat(series, ignore_index=True), out/"rolling_regime.csv")


def _report(x):
    if x.empty:
        return None
    r = x.iloc[0]
    return dict(test=int(r.id), first=r["first"], last=r["last"], n=r.n,
                move=r["median"], normal=r.normal, normal_n=r.normal_n, matched=r.matched,
                normal_first=r.normal_first, normal_last=r.normal_last, matched_n=r.matched_n,
                cost=r.cost, net_excess=r.edge, grade=r.grade, p=r.p, q=r.q,
                early=dict(n=r.pre_n, move=r.pre_median, normal=r.pre_normal, cost=r.pre_cost),
                late=dict(n=r.post_n, move=r.post_median, normal=r.post_normal, cost=r.post_cost))


def _fmt(y):
    return f"{y:+.3g}" if pd.notna(y) else "unavailable"


def states(study, tests, out):
    items = []
    for k in SPREADS:
        m = study.m[k]
        f = m.f.loc[m.f.close.notna() & m.f.known.le(END)]
        if f.empty:
            items.append(dict(spread=k, unit=m.unit, as_of=STAMP, last=None, current=None, grade="C",
                              sentence="No paired mark passed the delivery and source checks."))
            continue
        d, latest = f.index[-1], f.iloc[-1]
        seasonal = study.percentiles[k].loc[d]
        rank = seasonal.rank5
        condition = (None if pd.isna(rank) else "high" if rank >= .80 else "low" if rank <= .20 else "mid")
        row = tests[(tests.family == "analog") & tests.target.eq(k) & tests.signal.eq(condition)]
        five, twenty = (_report(row[row.horizon == h]) for h in (5, 20))
        current = d == END
        if not current:
            note = f"The last verified mark was on {d:%d %b %Y}, so there is no current comparison."
        elif not twenty or not twenty["n"]:
            note = "The five-year seasonal history is too short for a completed 20-session comparison."
        else:
            note = (f"After {twenty['n']} similar dates the median 20-session change was "
                    f"{_fmt(twenty['move'])} versus {_fmt(twenty['normal'])} {m.unit} normally.")
        items.append(dict(spread=k, unit=m.unit, as_of=STAMP, mark_date=d, known=latest.known,
                          current=latest.close if current else None, last_mark=latest.close,
                          status="current" if current else f"stale by {(END-d).days} days",
                          contract=latest.contract, source=latest.segment, one_day_z=latest.z,
                          season_date=d, percentile=rank*100, seasonal_n=seasonal.peers,
                          seasonal_years=seasonal.years, state=condition, comparison_date=d,
                          history_cutoff=END, s5=five, s20=twenty,
                          grade=twenty["grade"] if current and twenty else "C", sentence=note))
    dump(dict(as_of=STAMP, last_expected=END, definition=(
        "Ranks use the previous five years within 15 calendar days of the date. Low is the bottom fifth, high the top fifth. "
        "Each state waits 20 sessions before a repeat. Changes are gross from the next close. "
        "The grade uses the 20-session comparison for a return toward the seasonal median. "
        "Null current means an older mark only. All history ends at the stated cutoff. "
        "First and last are completed signal dates. Early ends in 2018 and late starts in 2019. "
        "All percentiles and comparisons refer to mark_date. Counts, normal, costs and grades use history_cutoff."),
        spreads=items), out/"energy_state.json")
    return items


def today(study, original, out, items, tests):
    marks = []
    for k, f in original.items():
        if f.attrs["role"] == "range audit only":
            continue
        x = f.iloc[-1]
        end = pd.Timestamp(f.attrs["expected"])
        marks.append(dict(market=k, as_of=f.index[-1], known=x.known, unit=f.attrs["unit"],
                          stale_days=max(0, (end-f.index[-1]).days), clock=f.attrs["clock"],
                          z=x.move/max(f.attrs["floor"], 1.2533*f.move.iloc[:-1].dropna().tail(21).abs().mean())
                          if len(f.move.iloc[:-1].dropna()) >= 21 else None))
    for k in FUELS:
        m = study.m[k]
        f = m.f.dropna(subset=["close"])
        x = f.iloc[-1]
        marks.append(dict(market=k, as_of=f.index[-1], known=x.known, unit=m.unit,
                          stale_days=(END-f.index[-1]).days, clock=m.clock, z=x.z, contract=x.contract))
    facts = []
    for key, f in {**study.inv, **study.wx, **study.flow}.items():
        x = f.loc[f.known.le(END)]
        if x.empty:
            continue
        r = x.iloc[-1]
        entry = dict(fact=key, observation=x.index[-1], known=r.known, vintage=r.vintage, unit=FACT_UNITS[key],
                     days_from_available=(END-r.known).days)
        for field in ("z", "poll_z", "pre_rank", "rank5", "pct", "gap", "error", "poll_error", "swing"):
            if field in x:
                entry[field] = r[field]
        facts.append(entry)
    cot = []
    for key, f in study.pos.items():
        r = f.iloc[-1]
        cot.append(dict(market=key, observed=r.report, published_ny=str(r.published),
                        method=r.timing, net_pct_of_oi=100*r.net, percentile=100*r.pct, reports=len(f),
                        category="Investment funds" if key == "ENDEX_TTF" else "Managed money",
                        publication_age_days=(END-r.known).days, stale=(END-r.known).days > 14))
    dump(dict(as_of=STAMP, market_cut=END, reference="Completed sessions only, no live marks.",
              energy_state="energy_state.json", spread_count=len(items),
              conventions="Rank5, pre_rank and pct are fractions. Managed money percentile is out of 100. "
                          "Positive inventory z means tighter. GIE reactions wait an extra weekday.",
              current_count=sum(q["current"] is not None for q in items),
              markets=marks, physical_inputs=facts, managed_money=cot,
              primary_tests=len(tests), grade_counts=tests.grade.value_counts().to_dict()), out/"today.json")


def deliver(study, results, marks, work, out):
    out.mkdir(exist_ok=True, parents=True)
    tests, cases, thin, legs, drops, null = results
    for frame, name in [(tests, "tests.csv"), (cases, "cases.csv.gz"), (thin, "thin.csv"),
                        (legs, "legs.csv.gz"), (drops, "class_cut.csv"), (null, "shifts.csv")]:
        table(frame, out/name)
    coverage(study.m, work, out)
    vintage(study, out)
    retention(study, out)
    regimes(study, tests, cases, out)
    items = states(study, tests, out)
    today(study, marks, out, items, tests)
