"""Yearly expanding logistic forecasts. No parameter search or holdout calibration."""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.sparse import csr_matrix, hstack
from scipy.stats import norm

from design import (BLOCKS, BREAK, CLASS, CLASSES, COST, COST_REFS, END, HORIZONS, LAST, MARKETS,
                    NAMES, PERIODS, ROOT, SIGNALS, TIMED, WORK, era, save, tagged)
from luck import DATES, N, day_means, fdr, hac

FIRST_TEST_YEAR = 2005
BINS = np.array([0., .03, .05, .075, .10, .15, .20, .25, .30, .35, .40, .5, .65, 1.])
RIDGE = 1.
NUMERIC = ["short_ratio", "slow_ratio", "abs_z", "rv_rank"]
HUMAN = {
    "short_ratio": "5-day vs 21-day movement", "slow_ratio": "21-day vs 250-day movement",
    "abs_z": "last move relative to normal", "rv_rank": "realised-vol rank",
    "big1": "big day at the last close", "big3": "big day in the last three sessions",
    "big5": "big day in the last five sessions", "rv_high": "top-decile realised vol",
    "rv_low": "one-year low in realised vol", "extreme52": "52-week closing extreme",
    "tight_range": "bottom-decile range", "inside_week": "inside week",
    "z21_move": "stretched 21-day move", "us_event": "US announcement",
    "own_event": "domestic announcement", "payrolls": "US payrolls",
    "local_cb": "local central bank", "us_cpi": "US CPI", "fed": "Fed meeting",
    "post_holiday": "first session back after a long holiday", "option_month": "monthly expiry",
    "eia_gas": "EIA gas storage", "option_quarter": "quarterly expiry",
    "us_rates_big": "large US yield move", "cot_high": "high CFTC net",
    "cot_low": "low CFTC net", "cot_tail": "CFTC tail", "lpr": "loan prime rate",
    "golden_cn": "China Golden Week", "golden_jp": "Japan Golden Week",
    "year_end": "year-end", "quarter_end": "quarter-end", "month_end": "month-end",
    "auction10": "10-year refunding", "auction30": "30-year refunding",
    "local_cpi": "domestic CPI", "futures_roll": "futures roll",
    "us10y_big": "large US 10-year move", "us2y_big": "large US 2-year move",
    "msci": "MSCI rebalance", "ecb": "ECB", "boj": "BoJ",
    "boe": "BoE", "rba": "RBA", "opec": "OPEC", "sox_big": "large SOX move",
    "brent_big": "large Brent move", "copper_big": "large copper move",
    "cnh_big": "large CNH move", "pre_roll": "session before the roll",
}


def labels(frame):
    return np.asarray([MARKETS.index(m) for m in frame.market], dtype=np.int16)


def grid_days(frame):
    day = DATES.get_indexer(frame.date)
    if (day < 0).any():
        raise ValueError("Out of calendar")
    return day


def design(frame, h, implied=False):
    """The same nested features at all horizons. Missing tags give no evidence."""
    n = len(frame)
    market = labels(frame)
    cols = ["intercept"] + ["market." + m for m in MARKETS]
    matrices = [csr_matrix(np.ones((n, 1))),
                csr_matrix((np.ones(n), (np.arange(n), market)), shape=(n, len(MARKETS)))]
    stages = {}

    def add(names, values):
        cols.extend(names)
        matrices.append(csr_matrix(np.nan_to_num(np.column_stack(values), nan=0.).astype(float)))

    if implied:
        add(["iv_relative", "iv_percentile", "iv_high", "iv_rich"],
            [np.log(frame.iv_ratio.clip(.05, 20)), frame.iv_rank - .5,
             frame.iv_high, frame.iv_rich])
        stages["iv"] = len(cols)
    for number, (name, features) in enumerate(zip(NAMES, BLOCKS)):
        if number == 0:
            add(NUMERIC, [frame.short_ratio, frame.slow_ratio, frame.abs_z, frame.rv_rank - .5])
        add(list(features), [frame[tagged(f, h)] for f in features])
        if name == "schedule":
            for asset in ("rates", "FX", "equity", "commodity"):
                home = (frame["class"] == asset).astype(float)
                add([f + "." + asset for f in ("payrolls", "us_cpi", "fed")],
                    [home * frame[tagged(f, h)] for f in ("payrolls", "us_cpi", "fed")])
            add(["opec.oil", "eia_gas.USgas"], [
                frame.market.isin(["WTI", "BRENT"]) * frame[tagged("opec", h)],
                (frame.market == "NATGAS") * frame[tagged("eia_gas", h)]])
        stages[name] = len(cols)
    X = hstack(matrices, format="csr")
    if len(set(cols)) != X.shape[1] or not np.isfinite(X.data).all():
        raise ValueError("Invalid feature matrix")
    return X, cols, stages


def calendar_weights(days):
    n = np.bincount(days)
    return 1. / n[days]


def fit(x, y, weights, warm=None):
    if warm is None:
        warm = np.zeros(x.shape[1])
        p = np.average(y, weights=weights)
        warm[0] = np.log(p / (1 - p))
    def objective(coef):
        u = x @ coef
        loss = weights @ (np.logaddexp(0., u) - y * u) + RIDGE / 2 * (coef[1:] @ coef[1:])
        gradient = np.asarray(x.T @ (weights * (expit(u) - y))).ravel()
        gradient[1:] += RIDGE * coef[1:]
        return loss, gradient
    sol = minimize(objective, warm, jac=True, method="L-BFGS-B",
                   options={"ftol": 1e-11, "gtol": 1e-6, "maxiter": 250, "maxcor": 20})
    if not sol.success or not np.isfinite(sol.x).all():
        raise ArithmeticError(sol.message)
    return sol.x, sol.nit


def prior(y, codes):
    """Same-market normal with twenty pseudo-observations at the pooled frequency."""
    n = np.bincount(codes, minlength=len(MARKETS))
    positives = np.bincount(codes, y, minlength=len(MARKETS))
    return (positives + 20 * y.mean()) / (n + 20)


def walk(frame, h, implied=False):
    frame = frame.reset_index(drop=True)
    x, names, steps = design(frame, h, implied)
    days = grid_days(frame)
    m = labels(frame)
    y = frame[f"hit{h}"].to_numpy(float)
    resolved = frame[f"resolved{h}"].to_numpy()
    year = frame.year.to_numpy()
    result = frame[["date", "year", "market", "class", f"hit{h}", f"first{h}",
                    f"sum{h}", f"end{h}", f"resolved{h}", "holiday_flag", f"exact{h}",
                    f"ny{h}", "state_date"]].rename(
        columns={f"hit{h}": "actual", f"first{h}": "first_z", f"sum{h}": "sum_bp",
                 f"end{h}": "end", f"resolved{h}": "resolved", f"exact{h}": "aligned", f"ny{h}": "ny17"})
    for col in ["normal", *steps]:
        result[col] = np.nan
    fit_log, coefs, last = [], [], {}
    warm = {}
    for yr in range(FIRST_TEST_YEAR, END.year + 1):
        cutoff = np.datetime64(f"{yr}-01-01")
        train = (year < yr) & np.isfinite(y) & (resolved < cutoff)
        test = year == yr
        if train.sum() < 500 or not test.any():
            continue
        if np.max(resolved[train]) >= cutoff:
            raise AssertionError("Unresolved outcome in fit")
        weights = calendar_weights(days[train])
        targets = y[train]
        prior_by_market = prior(targets, m[train])
        result.loc[test, "normal"] = prior_by_market[m[test]]
        train_x, test_x = x[train], x[test]
        for block, end in steps.items():
            coeff, iters = fit(train_x[:, :end], targets, weights, warm.get(block))
            warm[block] = coeff
            result.loc[test, block] = expit(test_x[:, :end] @ coeff)
            fit_log.append(dict(year=yr, block=block, h=h, sample="iv" if implied else "all",
                                n_train=int(train.sum()), dates_train=int(round(weights.sum())),
                                last_label_known=str(np.max(resolved[train])),
                                n_predicted=int(test.sum()), parameters=end, iterations=iters))
            if yr == END.year and block == "neighbours" and not implied and h == 5:
                for i, market in enumerate(MARKETS):
                    own = m[train] == i
                    ids = np.flatnonzero(m == i)
                    if not len(ids) or not test[ids[-1]]:
                        continue
                    mean = np.asarray(train_x[own].mean(axis=0)).ravel() if own.any() else np.zeros(end)
                    now = x[ids[-1]].toarray().ravel()
                    delta = coeff * (now - mean)
                    combined = defaultdict(float)
                    inputs = {}
                    latest = frame.iloc[ids[-1]]
                    for j in range(1 + len(MARKETS), end):
                        feature = names[j].partition(".")[0]
                        if pd.isna(latest.get(tagged(feature, h))):
                            continue
                        combined[feature] += delta[j]
                        inputs.setdefault(feature, float(now[j]))
                    order = sorted(combined, key=lambda k: -abs(combined[k]))
                    last[market] = [(k, float(combined[k]), inputs[k]) for k in order[:4]]
            if block == "neighbours":
                coefs.extend(dict(h=h, sample="iv" if implied else "all", year=yr, name=key, beta=b)
                             for key, b in zip(names, coeff))
    return result, ["normal", *steps], fit_log, coefs, last


def brier(predictions, blocks, sample, h):
    rows, bins, yearly, stress = [], [], [], []
    p = predictions.dropna(subset=["actual"] + blocks).copy()
    if p.empty:
        return rows, bins, yearly, stress
    last = None
    for block in blocks:
        for period in PERIODS:
            t = p[era(p, period)]
            if not len(t):
                continue
            d = grid_days(t)
            prob = t[block].to_numpy()
            actual = t.actual.to_numpy()
            score = (prob - actual) ** 2
            loss = day_means(d, score)
            previous = day_means(d, (t[last].to_numpy() - actual) ** 2) if last else loss
            delta = previous - loss
            baseline = day_means(d, (t.normal.to_numpy() - actual) ** 2)
            key = dict(sample=sample, horizon=h, block=block, previous=last or "", period=period)
            rows.append(dict(**key, observations=len(t), dates=np.isfinite(loss).sum(),
                             brier=np.nanmean(loss), gain_vs_previous=np.nanmean(delta),
                             gain_se=hac(delta), skill_vs_normal=1 - np.nanmean(loss)/np.nanmean(baseline),
                             predicted=np.average(prob, weights=calendar_weights(d)),
                             actual=np.average(actual, weights=calendar_weights(d))))
            ix = np.searchsorted(BINS, prob, "right") - 1
            weights = calendar_weights(d)
            for j in range(len(BINS) - 1):
                use = ix == j
                if not use.any():
                    continue
                bins.append(dict(**key, lo=BINS[j], hi=BINS[j + 1], observations=use.sum(),
                                 dates=len(np.unique(d[use])), mass=weights[use].sum(),
                                 predicted=np.average(prob[use], weights=weights[use]),
                                 actual=np.average(actual[use], weights=weights[use]),
                                 previous_prediction=np.average(t[last].to_numpy()[use], weights=weights[use])
                                 if last else np.nan))
            if period != "all":
                continue
            scores = {}
            for yr in np.unique(t.year):
                use = DATES.year == yr
                scores[yr] = np.nansum(delta[use])
                yearly.append(dict(**key, year=yr, n=int(np.isfinite(loss[use]).sum()),
                                   brier=np.nanmean(loss[use]), gain=np.nanmean(delta[use])))
            best = sorted(scores, key=lambda k: -scores[k])[:2]
            scope = {"best_two": ~t.year.isin(best), "crises": ~t.year.isin([2008, 2020]),
                     "calendar_exact": t.aligned, "regular": ~t.holiday_flag,
                     "holiday": t.holiday_flag, "ny17": t.ny17,
                     "same_day_prices": t.date.eq(t.state_date) & t.ny17}
            scope.update({"no_" + c: t["class"] != c for c in CLASSES})
            for s, keep in scope.items():
                mask = keep.to_numpy()
                if not mask.any():
                    continue
                b = np.average(score[mask], weights=calendar_weights(d[mask]))
                a = np.average((t[last or block].to_numpy()[mask] - actual[mask]) ** 2,
                               weights=calendar_weights(d[mask]))
                stress.append(dict(**key, check=s, dropped_years="/".join(map(str, best))
                                   if s == "best_two" else "", observations=mask.sum(),
                                   dates=len(np.unique(d[mask])), brier=b, gain=a-b))
        last = block
    return rows, bins, yearly, stress


def sign_tests(p, h):
    """Compare raised-odds days with the same markets' unconditional sign mix."""
    p = p.dropna(subset=["normal", "neighbours", "actual"]).copy()
    p["raised"] = p.neighbours >= np.maximum(1.25 * p.normal, p.normal + .01)
    p["sign"] = np.where((p["class"] == "FX") & p.market.str.startswith("USD"), -1., 1.)
    rows = []
    for outcome in ["first_big", "window"]:
        a = p[p.first_z.notna()].copy() if outcome == "first_big" else p.copy()
        change = a.sign * (a.first_z if outcome == "first_big" else a.sum_bp)
        a["up"] = .5 + .5 * np.sign(change)
        for period in PERIODS:
            t = a[era(a, period)].copy()
            if not len(t):
                continue
            t["drift"] = t.groupby("market").up.transform("mean")
            groups = [("ALL", t)] + list(t.groupby("class")) + list(t.groupby("market"))
            for name, group in groups:
                on = group[group.raised]
                if on.empty:
                    continue
                d = grid_days(on)
                z = day_means(d, on.up.to_numpy())
                test = day_means(d, (on.up - on.drift).to_numpy())
                n = int(np.isfinite(z).sum())
                se, sd = hac(z), hac(test)
                # Do not count pooled markets as independent bets or mix units.
                payoff = (name in MARKETS and outcome == "window")
                gross = (on.sign * on.sum_bp).mean() if payoff else np.nan
                cost = COST[name] if payoff else np.nan
                rows.append(dict(horizon=h, period=period, outcome=outcome, market=name,
                                 n=n, cases=len(on), up=np.nanmean(z), normal_up=np.nanmean(z-test),
                                 excess=np.nanmean(test), hac_se=sd,
                                 p_vs_half=2*norm.sf(abs(np.nanmean(z) - .5) / se)
                                 if n >= 30 and se > 0 else 1.,
                                 p_vs_normal=2*norm.sf(abs(np.nanmean(test)) / sd)
                                 if n >= 30 and sd > 0 else 1.,
                                 gross_up_bp=gross, round_trip_bp=cost,
                                 cost_reference=COST_REFS.get(CLASS.get(name), COST_REFS["other"])
                                 if payoff else "",
                                 net_up_bp=gross-cost, net_down_bp=-gross-cost,
                                 double_cost_up_bp=gross-2*cost, double_cost_down_bp=-gross-2*cost,
                                 unit=("yield bp" if CLASS.get(name) == "rates" else "bp of price")
                                 if payoff else ""))
    return rows


def explain(contributions):
    reasons = []
    for key, value, x in contributions[:2]:
        k = key.partition(".")[0]
        name = HUMAN.get(k, k.replace("_", " "))
        if key not in NUMERIC:
            name = ("no " if not x else "") + name
        impact = "raises" if value > 0 else "lowers"
        reasons.append(f"{name} {impact} the estimate")
    return ". ".join(s[0].upper() + s[1:] for s in reasons) + "." if reasons else "Market baseline only."


def today(panel, predictions, drivers):
    from sessions import sessions, venue
    rows = []
    for name in MARKETS:
        a = panel[panel.market == name]
        if not len(a):
            rows.append(dict(market=name, probability=None, normal=None, reason="Missing tape",
                             holiday_thinned=None))
            continue
        t = a.iloc[-1]
        last = predictions[predictions.market == name].iloc[-1]
        assert last.date == t.date and t.cut_utc <= LAST
        history = a[a.hit5.notna() & (a.resolved5 <= t.cut_utc)]
        cal = sessions(venue(name, t.country, t.zone))
        upcoming = cal[cal > t.date][:5]
        active = [f for f in SIGNALS if t.get(tagged(f, 5)) == 1]
        missing = [f for f in SIGNALS if pd.isna(t.get(tagged(f, 5)))]
        stale = int(((cal > t.date) & (cal <= END)).sum())
        contrib = drivers.get(name, [])
        rows.append(dict(market=name, asset_class=CLASS[name], close=t.date.date().isoformat(),
                         close_utc=t.cut_utc.isoformat() + "Z", last_price_state=str(t.state_date.date()),
                         stale_by_sessions=stale, stale_by_calendar_days=int((END-t.date).days),
                         basis=(("17:00 NY" if t.ny17 else "last active quote by 17:00 NY")
                                if CLASS[name] == "FX" else f"{t.clock} {t.zone}"),
                         last_quote_age_hours=float(t.age_hours),
                         last_price_known_utc=t.state_known.isoformat() + "Z",
                         exact_ny17=bool(t.ny17) if CLASS[name] == "FX" else None,
                         target_sessions=upcoming.strftime("%Y-%m-%d").tolist(),
                         holiday_thinned=bool(t.holiday_flag), probability=float(last.neighbours),
                         normal=float(history.hit5.mean()), normal_n=len(history),
                         reason=explain(contrib), active=active, unavailable_or_inapplicable=missing,
                         log_odds_vs_market_training_mean=[dict(feature=k, delta=round(v, 6))
                                                          for k, v, _ in contrib]))
    rows.sort(key=lambda row: -(row["probability"] or -1))
    content = dict(as_of="2026-12-24", horizon_sessions=5, model_year=2026,
                   units="probability from zero to one", normal="resolved same-market entries by the stated cut",
                   note="Stale rows are historical forecasts at their own close. They were not refreshed on 24 Dec.",
                   reason_basis="Two largest log-odds contributions versus own training averages. Unavailable signals omitted.",
                   markets=rows)
    (ROOT / "today.json").write_text(json.dumps(content, indent=2, allow_nan=False) + "\n")


def run_horizon(h):
    p = pd.read_pickle(WORK / "panel.pkl")
    monthly = pd.read_pickle(WORK / "monthly.pkl")
    a = p.join(monthly.drop(columns=["date", "market"]), how="inner")
    a = a[a.iv_ratio.notna()]
    data = defaultdict(list)
    for sample, frame in [("all", p), ("covered", a), ("iv", a)]:
        result, blocks, log, params, reasons = walk(frame, h, sample == "iv")
        for r in log + params:
            r["sample"] = sample
        data["fits"].extend(log)
        data["coefficients"].extend(params)
        for name, values in zip(["brier", "calibration", "model_years", "model_stress"],
                                brier(result, blocks, sample, h)):
            data[name].extend(values)
        if sample == "all":
            data["direction"].extend(sign_tests(result, h))
            if h == 5:
                today(p, result, reasons)
        if sample == "covered":
            no_iv = result
        if sample == "iv":
            keys = ["date", "market", "actual", "normal"]
            pd.testing.assert_frame_equal(no_iv[keys], result[keys])
            for period in PERIODS:
                use = era(result, period) & result.actual.notna() & result.neighbours.notna()
                d = grid_days(result[use])
                for block in NAMES:
                    base = (no_iv.loc[use, block] - no_iv.loc[use, "actual"])**2
                    loss = (result.loc[use, block] - result.loc[use, "actual"])**2
                    diff = day_means(d, (base-loss).to_numpy())
                    data["iv_increment"].append(dict(
                        horizon=h, period=period, block=block, dates=np.isfinite(diff).sum(),
                        observations=len(base), without_iv=np.nanmean(day_means(d, base.to_numpy())),
                        with_iv=np.nanmean(day_means(d, loss.to_numpy())),
                        gain_from_iv=np.nanmean(diff), hac_se=hac(diff)))
        result.to_pickle(WORK / f"forecast_{sample}_{h}.pkl")
        print("forecast", h, sample, flush=True)
    for name, values in data.items():
        pd.DataFrame(values).to_pickle(WORK / f"{name}_{h}.pkl")


def merge():
    for key in ["fits", "coefficients", "brier", "calibration", "model_years", "model_stress", "direction", "iv_increment"]:
        table = pd.concat([pd.read_pickle(WORK / f"{key}_{h}.pkl") for h in HORIZONS], ignore_index=True)
        if key == "direction":
            q = fdr(np.r_[table.p_vs_normal, table.p_vs_half])
            table["q_vs_normal"], table["q_vs_half"] = np.split(q, 2)
        save(table, key + ".csv")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "merge":
        run_horizon(int(sys.argv[1]))
    else:
        merge()
