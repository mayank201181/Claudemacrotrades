"""Descriptive checks and transparent breakpoints for the frozen models.

These are not additional directions, tests or inputs to the grade. Read the
panel produced by run.py. All scenario calculations use already trained scales.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from lean_engine import KEY, prior, z

ROOT = Path(__file__).resolve().parents[1]
CACHE, TABLES = ROOT / ".cache", ROOT / "tables"


def save(df, name):
    df.to_csv(TABLES / f"{name}.csv", index=False, float_format="%.10g")


def report_live(panel, specs):
    """Survey range of silence, or input threshold if survey-independent."""
    rules = {(s["release"],r["name"]): r for s in specs for r in s["rules"]}
    records = []
    live = pd.read_csv(TABLES / "live_inputs.csv").set_index(["release", "series"])
    scored = panel[panel.actual.isna() & ~panel.model.str.endswith("_revised")]
    alts = pd.read_csv(TABLES/"calendar_checks.csv")
    for row in scored.itertuples():
        if (row.release,row.model) not in rules:
            continue
        rule = rules[row.release,row.model]
        kind = rule["kind"]
        width = row.rule_sd / 2
        floor, ceiling, threshold, centre = (np.nan,) * 4
        if kind in ("bridge", "level", "change", "direct", "delta"):
            unit = "benchmark in release units"
            centre = row.base + 4 * row.raw
            if kind == "direct" and pd.isna(row.base):
                # A prospective survey is still missing. Show only the limits
                # implied by the nowcast and its past survey-error threshold.
                centre = live.loc[(row.release,rule["inputs"][0]), "actual"]
            floor, ceiling = centre - 4 * width, centre + 4 * width
        elif kind in ("flag","surprise","value"):
            unit = "mean signed input z" if kind != "flag" else "festival indicator"
            centre, threshold = 4 * row.raw / row.sd, 4 * width / row.sd
            if pd.isna(row.base) and kind == "value":
                # A value rule's z score is independent of its benchmark.
                alt_row = scored[(scored.release==row.release) & (scored.model==row.model) &
                                 (scored.benchmark=="seasonal")].iloc[0]
                centre = 4 * alt_row.raw / alt_row.sd
        else:
            unit = "historical mean surprise"
            centre, threshold = row.raw, width
        other = alts[alts.release.eq(row.release) & alts.value.notna()].value.unique()
        candidates = [b for b in other if row.benchmark == "consensus" and not np.isclose(row.base,b)]
        alt = candidates[0] if len(candidates) == 1 else np.nan
        alt_raw = ((centre-alt)/4 if unit == "benchmark in release units" else row.raw)
        fired = bool(row.ready and pd.notna(alt) and abs(alt_raw)>width)
        records.append(dict(release=row.release,benchmark=row.benchmark,model=row.model,
            kind=kind,base=row.base,raw=row.raw,gate=width,active=row.lean,
            measure=unit,measure_now=centre,benchmark_below_for_up=floor,
            benchmark_above_for_down=ceiling,absolute_input_needed=threshold,
            alternate_forecast=alt,alternate_lean=np.sign(alt_raw) if fired else (0 if pd.notna(alt) and row.ready else np.nan)))
    save(pd.DataFrame(records),"breakpoints")


def chicago(panel, ledger):
    """Replay only the standardisation step. Audit when all six were usable."""
    records = []
    detail = []
    for release, name in [("us_chicago","late"),("us_dallas","level")]:
        q = panel[panel.release.eq(release) & panel.model.eq(name) &
                  panel.benchmark.eq("consensus")].sort_values("time_utc").set_index("period")
        raw = ledger[ledger.release.eq(release) & ledger.model.eq(name) &
                     ledger.benchmark.eq("consensus")]
        levels = raw.pivot(index="period",columns="series",values="actual").reindex(q.index)
        scores = levels.apply(z, window=60)
        y = q.actual
        mu, sigma = prior(y,"mean"), prior(y,"std")
        implied = mu + sigma * scores.mean(axis=1)
        good = q.ready
        np.testing.assert_allclose(((implied-q.base)/4)[good],q.raw[good],rtol=1e-7,atol=1e-9)
        columns = list(levels.columns)
        live = q.iloc[-1]
        # Attribution on the original decisions with every input present.
        # Hold scales, threshold, survey and sample fixed. No recutting
        # history, scoring new predictions or searching the omitted sets.
        complete = good & y.notna() & q.lean.ne(0) & scores.notna().all(axis=1)
        below = complete & q.lean.lt(0)
        for label in columns:
            history = levels[label].dropna() if pd.isna(levels[label].iloc[-1]) else levels[label].iloc[:-1].dropna()
            history = history.iloc[-60:]
            reduced = (mu + sigma*scores.drop(columns=label).mean(axis=1) - q.base)/4
            retain = q.lean*reduced > q.rule_sd/2
            unavailable = pd.isna(scores[label].iloc[-1])
            detail.append(dict(release=release,model=name,series=label,n=len(history),past_mean=history.mean(),
                past_sd=history.std(),current=levels[label].iloc[-1],input_z=scores[label].iloc[-1],
                target_mean=mu.iloc[-1],target_sd=sigma.iloc[-1],
                live_raw_without=np.nan if unavailable else reduced.iloc[-1],
                live_gate=live.rule_sd/2,complete_calls=int(complete.sum()),
                retained=int((complete&retain).sum()),complete_down=int(below.sum()),
                down_retained=int((below&retain).sum()),
                median_abs_raw_shift=(q.raw-reduced)[complete].abs().median(),
                lost_call_periods=" ".join(q.index[complete&~retain])))
        names = scores.apply(lambda r:"+".join(r.dropna().index),axis=1)
        names = names.loc[good & y.notna() & q.lean.ne(0)]
        now = "+".join(scores.iloc[-1].dropna().index)
        for k,h in q.loc[names.index].groupby(names):
            hit = h.lean*h.surprise > 0
            records.append(dict(release=release,model=name,components=k,as_now=k==now,
                n=len(h),hits=int(hit.sum()),down_n=int(h.lean.lt(0).sum()),
                down_hits=int((hit & h.lean.lt(0)).sum()),first=h.index.min(),last=h.index.max(),
                mae_base=h.surprise.abs().mean(),mae_adjusted=(h.surprise-h.correction).abs().mean(),
                dates=" ".join(h.index) if len(h)<=12 else ""))
        if release != "us_chicago":
            continue
        latest = scores.iloc[-1]
        assert pd.isna(latest.dallas)
        dallas = levels.dallas.dropna().tail(60)
        d_mu, d_sd = dallas.mean(), dallas.std()
        h = live.rule_sd*2
        survey2 = pd.read_csv(TABLES/"calendar_checks.csv").query("release=='us_chicago'").value.iloc[0]
        dallas_proxy = pd.read_csv(TABLES/"calendar.csv").query("release=='us_dallas'").consensus.iloc[0]
        scenarios = []
        for survey in (live.base, survey2):
            n = latest.count()+1
            neutral_z = n*(survey-h-mu.iloc[-1])/sigma.iloc[-1]-latest.sum()
            upside_z = n*(survey+h-mu.iloc[-1])/sigma.iloc[-1]-latest.sum()
            neutral = d_mu+neutral_z*d_sd if abs(neutral_z)<=3 else np.nan
            upside = d_mu+upside_z*d_sd if abs(upside_z)<=3 else np.nan
            for print_ in [np.nan,-20.,0.,dallas_proxy,20.,35.,40.,50.,60.]:
                if pd.isna(print_):
                    centre = implied.iloc[-1]
                else:
                    pulse = (latest.sum()+np.clip((print_-d_mu)/d_sd,-3,3))/n
                    centre = mu.iloc[-1]+pulse*sigma.iloc[-1]
                gap = (centre-survey)/4
                lean = np.sign(gap) if abs(gap)>live.rule_sd/2 else 0
                scenarios.append(dict(survey=survey,dallas_scenario=print_,
                    implied_unshrunk=centre,raw=gap,gate=live.rule_sd/2,
                    lean=lean,forecast=survey + (gap if lean else 0),
                    dallas_to_neutral=neutral,dallas_for_up=upside,
                    below_if_survey_gt=centre+h,above_if_survey_lt=centre-h))
        save(pd.DataFrame(scenarios),"chicago_scenarios")
    save(pd.DataFrame(records),"regional_coverage")
    save(pd.DataFrame(detail),"regional_inputs")


def history_checks(panel):
    """December/holiday patterns are descriptions, not new significance tests."""
    slots = []
    for release, label, name, season in [
        ("us_claims","last Saturday","week",0),
        ("cn_mfg","December","month",12),("cn_nonmfg","December","month",12)]:
        h = panel[panel.release.eq(release) & panel.model.eq(name) & panel.benchmark.eq("consensus")
                  & panel.season.eq(season) & panel.surprise.notna()]
        for r in h.itertuples():
            slots.append(dict(release=release,slot=label,period=r.period,time_utc=r.time_utc,
                surprise=r.surprise,ready=r.ready,lean=r.lean,year_end_window=r.holiday))
    save(pd.DataFrame(slots),"same_calendar")
    # Control comparisons on the exact dates each model chose. Repeat remains
    # silent where the previous period or its survey was missing.
    paired = []
    for (release, bench), h in panel.groupby(["release","benchmark"]):
        prev = h[h.model.eq("repeat")].set_index("period")
        for name,g in h.groupby("model"):
            if name in ("unbiased","repeat"):
                continue
            calls = g[g.lean.ne(0)&g.surprise.notna()].set_index("period")
            if not len(calls):
                continue
            rep = prev.loc[calls.index]
            paired.append(dict(release=release,benchmark=bench,model=name,n=len(calls),
                right=int((calls.surprise*calls.lean>0).sum()),
                always_up=int((calls.surprise>0).sum()),always_down=int((calls.surprise<0).sum()),
                ties=int((calls.surprise==0).sum()),repeat_n=int(rep.lean.ne(0).sum()),
                repeat_right=int((rep.lean*rep.surprise>0).sum()),
                mae_base=calls.surprise.abs().mean(),
                mae_adjusted=(calls.surprise-calls.correction).abs().mean(),
                mae_repeat=(rep.surprise-rep.correction).abs().mean()))
    save(pd.DataFrame(paired),"comparisons")
    # First-vs-later diagnostics use aggregate errors only.
    summaries = []
    for key, g in panel[panel.ready & panel.surprise.notna()].groupby(KEY):
        for tag, x in [("2010–18",g[g.year<=2018]),("2019–26",g[g.year>2018]),
                       ("year end",g[g.holiday]),("other",g[~g.holiday])]:
            take = x.lean.ne(0)
            summaries.append({**dict(zip(KEY,key)), "window":tag, "eligible":len(x),
                "called":int(take.sum()),"right":int((x.lean*x.surprise>0).sum()),
                "exact":int((x.surprise.eq(0)&take).sum()),
                "base_mae":x.surprise.abs().mean(),"new_mae":(x.surprise-x.correction).abs().mean()})
    save(pd.DataFrame(summaries),"calendar_splits")


def survey_check(panel):
    """Relabel frozen calls against a second archive. No refitting or new directions."""
    from inputs import EVENTS, _numeric
    from krin import get_investing
    inv = get_investing()
    inv["clock"] = pd.to_datetime(inv.DateTime, utc=True) + pd.Timedelta(hours=4)
    records = []
    models = panel[panel.benchmark.eq("consensus") & panel.ready & panel.lean.ne(0) &
                   panel.source.str.startswith("FF 708acbc") & panel.surprise.notna() &
                   ~panel.model.str.endswith("_revised")]
    models = models.copy()
    models.time_utc = pd.to_datetime(models.time_utc, utc=True)
    for key, g in models.groupby("release"):
        currency, _, _, title = EVENTS[key]
        other = inv[inv.Currency.eq(currency) & inv.Event.str.startswith(title, na=False)].copy()
        if key == "jp_ip":
            other = other[other.Time.eq("19:50")].copy()
        other["alt"] = _numeric(other.Forecast)
        other["print_alt"] = _numeric(other.Actual)
        paired = pd.merge_asof(g.sort_values("time_utc"),other[["clock","alt","print_alt"]].sort_values("clock"),
                               left_on="time_utc",right_on="clock",tolerance=pd.Timedelta(minutes=15),
                               direction="nearest")
        tol = .051 if key=="us_goods" else 1e-6
        paired = paired[(paired.actual-paired.print_alt).abs().le(tol) & paired.alt.notna()].copy()
        paired["alt_error"] = (paired.actual - paired.alt).round(9)
        for model, h in paired.groupby("model"):
            for label, z in [("all",h),("down",h[h.lean.lt(0)]),("up",h[h.lean.gt(0)])]:
                if not len(z):
                    continue
                right, right_alt = z.surprise*z.lean>0, z.alt_error*z.lean>0
                records.append(dict(release=key,model=model,side=label,n=len(z),
                    start=z.time_utc.min(),end=z.time_utc.max(),
                    median_abs_gap=(z.consensus-z.alt).abs().median(),
                    same_forecast=int(np.isclose(z.consensus,z.alt,atol=tol).sum()),
                    opposite_sign=int((z.surprise*z.alt_error<0).sum()),
                    tie_change=int((z.surprise.eq(0) != z.alt_error.eq(0)).sum()),
                    correct_ff=int(right.sum()),correct_investing=int(right_alt.sum()),
                    correct_both=int((right & right_alt).sum()),mae_ff=z.surprise.abs().mean(),
                    mae_ff_adjusted=(z.surprise-z.correction).abs().mean(),
                    mae_investing=z.alt_error.abs().mean(),
                    mae_investing_fixed_correction=(z.alt_error-z.correction).abs().mean()))
    save(pd.DataFrame(records),"survey_sensitivity")


def distribution(panel):
    """Show side-specific tails and release years behind each aggregate record."""
    by_year, detail = [], []
    d = panel[panel.ready & panel.surprise.notna() & panel.lean.ne(0)]
    for key, g in d.groupby(KEY):
        for yr,h in g.groupby('year'):
            by_year.append({**dict(zip(KEY,key)), "year":yr, "calls":len(h),
                    "right":int((h.surprise*h.lean>0).sum()),
                    "ties":int(h.surprise.eq(0).sum()),"down":int(h.lean.eq(-1).sum()),
                    "change_mae":(h.surprise-h.correction).abs().mean()-h.surprise.abs().mean()})
        for side, h in g.groupby('lean'):
            oriented = h.lean * h.surprise
            wins, losses = oriented[oriented>0], -oriented[oriented<0]
            detail.append({**dict(zip(KEY,key)), "side":side, "n":len(h),"hits":len(wins),
                    "wrong":len(losses), "ties":len(h)-len(losses)-len(wins),
                    "p_next":(1+len(wins))/(2+len(h)), "median_right_size":wins.median(),
                    "median_wrong_size":losses.median(),"mean_right_size":wins.mean(),
                    "mean_wrong_size":losses.mean(),"median_signed_surprise":oriented.median(),
                    "mean_signed_surprise":oriented.mean()})
    save(pd.DataFrame(by_year),"by_year")
    save(pd.DataFrame(detail),"directions")


def main():
    panel = pd.read_csv(CACHE/"panel.csv").query("run=='all'")
    ledger = pd.read_csv(CACHE/"ledger.csv")
    specs = json.loads((ROOT/"code/rules.json").read_text())
    report_live(panel,specs)
    chicago(panel,ledger)
    history_checks(panel)
    survey_check(panel)
    distribution(panel)


if __name__ == "__main__":
    main()
