"""Review already emitted C09 tables only. No opening, scoring or new market path."""
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
TOL = 1e-10
KEY = ["id", "sample", "economy", "market", "decision"]


def check(a, b):
    np.testing.assert_allclose(a, b, atol=TOL, rtol=0, equal_nan=True)


def failure_reason(r):
    regime = f"SPX {r.trend}, Fed {r.fed}, VIX {r.vix}."
    path = ("gave back a favourable move" if r.favourable_extreme > 0
            else "never closed on the indicated side")
    terminal = "ended higher" if r.change > 0 else "ended lower" if r.change < 0 else "finished flat"
    return f"{regime} {r.market} {path} and {terminal}."


def check_episodes(e, misses):
    assert not e.duplicated(KEY).any()
    assert set(e.unit) == {"pct"}
    assert (e.hit == (e.sign*e.change > 0)).all()
    assert (e.first_favourable.notna() == e.favourable_extreme.gt(0)).all()
    assert (e.favourable_extreme + TOL >= np.maximum(0, e.sign*e.change)).all()
    assert (e.adverse_extreme - TOL <= np.minimum(0, e.sign*e.change)).all()
    assert e.loc[e.hit, "reason"].isna().all()
    failed = e.loc[~e.hit]
    assert failed.reason.eq([failure_reason(r) for r in failed.itertuples()]).all()
    pd.testing.assert_frame_equal(failed[misses.columns].sort_values(KEY).reset_index(drop=True),
                                  misses.sort_values(KEY).reset_index(drop=True))
    dates = e[["decision", "entry", "end", "turn_1", "turn_2", "first_favourable"]].apply(pd.to_datetime)
    assert (dates.entry - dates.decision).dt.days.between(1, 7).all()
    assert (dates.end > dates.entry).all()
    seen = dates.first_favourable.notna()
    assert (dates.first_favourable[seen] > dates.entry[seen]).all()
    assert (dates.first_favourable[seen] <= dates.end[seen]).all()
    assert e.sessions_to_first[seen].between(1, e.horizon[seen]).all()
    latest = dates[["turn_1", "turn_2"]].max(axis=1)
    check(e.age_days, (dates.decision-latest).dt.days)
    check(e.days_to_first, (dates.first_favourable-dates.decision).dt.days)
    check(e.release_to_first, (dates.first_favourable-latest).dt.days)
    check(e.time_block, (dates.decision-pd.Timestamp("1900-01-01")).dt.days//270)


def quartiles(values, movement=True):
    if not len(values):
        return np.full(3, np.nan)
    method = "averaged_inverted_cdf" if movement else "linear"
    return np.quantile(values, [.25, .50, .75], method=method)


def check_move(g, row):
    """Reconcile raw and failure quartiles and first favourable timing."""
    miss = g.loc[~g.hit]
    check(len(miss), row.n_false)
    check(len(miss)/len(g), row.false_share)
    for attr, values in (("move", g.change), ("false_move", miss.change),
                         ("decision_to_first_days", g.loc[g.hit, "days_to_first"]),
                         ("turn_to_first_days", g.loc[g.hit, "release_to_first"]),
                         ("turn_age_days", g.age_days)):
        observed = quartiles(values, attr.endswith("move"))
        reported = [row[attr+"_"+k] for k in ("p25", "median", "p75")]
        check(observed, reported)


def check_pools(e, pools, markets):
    """Verify reported country weights, common blocks and quotation signs."""
    assert not pools.duplicated(["id", "sample"]).any()
    assert not markets.duplicated(["id", "sample", "economy"]).any()
    assert pools.grade_sample.eq(pools["sample"] == "odd").all()
    assert pools["sign"].isin([-1, 1]).all()
    assert (pools.quote_sign == np.where(pools["sample"] == "JPY", -pools.sign, pools.sign)).all()
    assert markets.loc[markets["sample"] == "JPY", "market"].eq("USDJPY").all()
    assert markets.loc[markets["sample"] == "AUD", "market"].eq("AUDUSD").all()
    counts = ["n_events", "n_episodes", "hits", "n_base", "base_hits", "free", "multiyear", "expected"]
    groups = {(i, k): g for (i, k), g in e.groupby(["id", "sample"])}
    for r in pools.itertuples():
        g = groups.get((r.id, r.sample), e.iloc[:0])
        m = markets.loc[(markets.id == r.id) & (markets["sample"] == r.sample)]
        check(m[counts].sum().values, [getattr(r, name) for name in counts])
        check([len(g), len(m), m.n_episodes.gt(0).sum(), m.n_base.gt(0).sum()],
              [r.n_episodes, r.n_markets, r.n_markets_used, r.n_markets_covered])
        assert r.enough == (r.n_episodes >= 10 and r.multiyear >= 5 and r.n_time_blocks >= 5)
        assert r.positive_transfer == (r.enough and r.lift_pp > TOL)
        if not len(g):
            continue
        assert g.sign.eq(r.quote_sign).all() and g.horizon.eq(r.horizon).all()
        assert g.cell.eq(r.cell).all()
        joined = g.groupby(["economy", "market", "sign"]).agg(
            n_episodes=("hit", "size"), hits=("hit", "sum"), expected=("matched", "sum"))
        valid = m.loc[m.n_episodes > 0].set_index(["economy", "market", "sign"])
        assert len(valid) == len(joined)
        check(joined.values, valid.loc[joined.index, joined.columns].values)
        check(100*(valid.hits-valid.expected)/valid.n_episodes, valid.lift_pp)
        block = (g.hit.astype(float)-g.matched).groupby(g.time_block).agg(["size", "mean", "sum"])
        check([g.hit.sum(), (~g.hit).sum(), g.matched.sum(), g.decision.nunique(), len(block),
               block["size"].max()/len(g), (block["sum"] > TOL).sum(), (valid.lift_pp > TOL).sum()],
              [r.hits, r.n_false, r.expected, r.n_dates, r.n_time_blocks,
               r.biggest_block_share, r.positive_blocks, r.positive_markets])
        check([g.hit.mean(), g.matched.mean(), 100*(g.hit.mean()-g.matched.mean())],
              [r.hit_rate, r.matched, r.lift_pp])
        check([valid.lift_pp.mean(), valid.lift_pp.median(), block["mean"].mean()*100],
              [r.equal_country_lift_pp, r.median_country_lift_pp, r.equal_time_lift_pp])
        if len(block) > 1:
            keep = block.drop(block["sum"].idxmax())
            check(keep["sum"].sum()*100/keep["size"].sum(), r.drop_best_block_lift_pp)
        for field, v in (("raw", g.change), ("false", g.loc[~g.hit, "change"])):
            check(quartiles(v), [getattr(r, field+"_"+k) for k in ("p25", "median", "p75")])


def summarize(e, pools):
    """Summaries use the frozen grading sample only. Same-date counts are within question."""
    result = []
    for r in pools.loc[pools.grade_sample].itertuples():
        held = e[(e.id == r.id) & (e["sample"] == r.sample)]
        us = e[(e.id == r.id) & (e["sample"] == "discovery")]
        same = held.decision.isin(us.decision)
        errors = held[~held.hit]
        result.append(dict(id=r.id, original_market=r.market, direction=r.sign, sessions=r.horizon,
                           us_n=len(us), us_lift_pp=100*(us.hit.mean()-us.matched.mean()),
                           held_n=r.n_episodes, held_hits=r.hits, held_hit_rate=r.hit_rate,
                           held_matched=r.matched, lift_pp=r.lift_pp, sign_replicated=r.positive_transfer,
                           markets_used=r.n_markets_used, markets_positive=r.positive_markets,
                           equal_market_pp=r.equal_country_lift_pp, median_market_pp=r.median_country_lift_pp,
                           blocks=r.n_time_blocks, blocks_positive=r.positive_blocks,
                           equal_block_pp=r.equal_time_lift_pp, drop_best_block_pp=r.drop_best_block_lift_pp,
                           decision_dates=r.n_dates, shared_dates=held.loc[same, "decision"].nunique(),
                           shared_observations=same.sum(), shared_fraction=same.mean(),
                           failures=len(errors), gave_back=errors.first_favourable.notna().sum(),
                           failure_dates=errors.decision.nunique(),
                           most_failures_one_date=errors.decision.value_counts().max(),
                           median_miss_raw_pct=r.false_median))
    return pd.DataFrame(result)



def check_splits(episodes, splits, moves):
    for key, g in episodes.loc[episodes["sample"] == "discovery"].groupby("id"):
        check_move(g, moves.loc[key])
        flags = {"all": True, "same_state": True, "pre2000": g.end < "2000",
                 "2000_17": (g.decision >= "2000") & (g.end < "2018"),
                 "2018plus": g.decision >= "2018", "high_vix": g.vix == "high", "low_vix": g.vix == "low"}
        for label in ("bull", "bear"):
            flags[label] = g.trend == label
        for label in ("hiking", "cutting", "pause"):
            flags[label] = g.fed == label
        for r in splits.loc[splits.id == key].itertuples():
            h = g if r.sample in ("all", "same_state") else g.loc[flags[r.sample]]
            check([len(h), h.hit.sum()], [r.n_episodes, r.hits])
            if r.sample == "same_state":
                check(r.base, moves.at[key, "state_only"])
            if r.n_episodes:
                check(r.lift_pp, 100*(r.hits-r.expected)/r.n_episodes)


def original(untouched, cross, forward):
    pools = cross[cross["sample"] == "pooled"].set_index("lead")
    for lead, g in cross[cross["sample"] == "country"].groupby("lead"):
        row = pools.loc[lead]
        check([g.n_episodes.sum(), g.hits.sum(), (g.n_episodes*g.matched).sum()],
              [row.n_episodes, row.hits, row.n_episodes*row.matched])
    assert sorted(untouched.loc[untouched.label_test, "lead"]) == ["L2"]
    assert forward.n_alarms.eq(forward.n_alarm_hits+forward.n_false_alarms).all()
    check(forward.directional_delta_pp,
          100*(forward.matched_directional_share-forward.control_directional_share))
    return pools, untouched[untouched.label_test].iloc[0]


def report(table, pools, markets, episodes, failures, a3, cross, forward):
    summary, early = original(a3, cross, forward)
    odd = episodes[episodes["sample"] == "odd"]
    missed = odd[~odd.hit]
    q = table.set_index("id")
    x = pools[pools.grade_sample]
    us = pools[pools["sample"] == "discovery"]
    equity = x[x.market != "DXY"]
    currency = x[x.market == "DXY"]
    spot = pools[pools["sample"].isin(["AUD", "JPY"])]
    sd = pools[pools["sample"] == "early"]
    equal = cross.loc[(cross.lead == "L1") & (cross["sample"] == "country"), "lift_pp"].mean()
    thin = markets[(markets["sample"] == "odd") & (markets.id == "Q20") & (markets.n_episodes == 1)]
    assert set(thin.economy) == {"CHN", "VNM"}
    losses = missed[missed.id == "Q11"]
    date = losses.decision.value_counts().idxmax()
    assert not thin.hits.any()
    assert q.loc["Q20", "sign_replicated"] and q.loc["Q20", "equal_market_pp"] < 0
    shared = table.shared_observations.sum()
    lines = [
        "# C09 | What transferred to other markets?",
        "",
        f"**{x.positive_transfer.sum()} of {len(x)} questions kept a positive lift.** "
        f"The median fell from {us.lift_pp.median():+.1f} percentage points in US discovery to "
        f"{x.lift_pp.median():+.1f} abroad. The reported 90% block interval includes zero for "
        f"{(x.positive_transfer & x.lo90_pp.le(0)).sum()} of those positive results. "
        "Once the minimum sample requirements are met, the grade rewards the sign of the lift.",
        "",
        f"**Common dates dominate.** {shared:,} of {len(odd):,} country observations ({shared/len(odd):.1%}) share "
        f"the US onset date for the same question. For {table.shared_fraction.eq(1).sum()} questions "
        f"every date overlaps. The full set spans {odd.decision.nunique()} dates and "
        f"{odd.time_block.nunique()} common 270-day blocks. The early US panel supplies only "
        f"{sd.n_episodes.sum()} observations across {sd.n_episodes.gt(0).sum()} questions. "
        "None meets the transfer minimum.",
        "",
        "## Where the weighting matters",
        "",
        "The table shows selected stress cases. Rates are directional and lift is in percentage "
        "points. The last two columns give each country or each time block equal weight. "
        "[All 20 questions](redteam_transfer.csv) retain their original episode-weighted result.",
        "",
        "| ID | Country observations | Dates shared with US | Positive countries | Hit vs matched | Lift | Equal country | Equal block |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in ("Q01", "Q07", "Q09", "Q10", "Q11", "Q13", "Q17", "Q20"):
        r = q.loc[name]
        lines.append(f"| {name} | {r.held_n} | {r.shared_dates}/{r.decision_dates} | "
                     f"{r.markets_positive}/{r.markets_used} | {r.held_hit_rate:.1%} vs "
                     f"{r.held_matched:.1%} | {r.lift_pp:+.1f} | {r.equal_market_pp:+.1f} | "
                     f"{r.equal_block_pp:+.1f} |")
    lines += [
        "",
        f"* **Q20 reverses under both weightings.** Removing the highest contributing block leaves "
        f"{q.at['Q20','drop_best_block_pp']:+.2f} pp. Equal country weights give China and Vietnam "
        "one miss apiece and the same influence as Canada with 23 cases.",
        f"* **Q10's median country lift is {q.at['Q10','median_market_pp']:+.1f} pp.** "
        "The pooled edge rests on a minority of markets. "
        "Q07 has wider agreement but only ten dates. Q11 and Q17 retain large effects on the "
        "same US dates. That supports a shared market response, with little evidence on a new cycle.",
        "",
        "## What changes across markets",
        "",
        f"* Equity questions retained the sign in {equity.positive_transfer.sum()}/{len(equity)} "
        f"cases with median lift {equity.lift_pp.median():+.1f} pp. The national benchmarks change "
        "size and sector exposures. The foreign tests replace NDX and Russell with broad local indices.",
        f"* Currency questions retained the sign in {currency.positive_transfer.sum()}/{len(currency)} "
        f"cases with median lift {currency.lift_pp.median():+.2f} pp. These test each country's own "
        "nominal effective index. A DXY rise corresponds to domestic appreciation in this analogy. "
        "The supplementary tests use AUDUSD directly and reverse the direction for USDJPY. "
        f"Raw changes stay in quote terms. {(spot.lift_pp <= 0).sum()}/{len(spot)} spot lifts were nonpositive.",
        "",
        "## Failure and timing checks",
        "",
        f"Of {len(missed):,} held-market misses, {missed.first_favourable.notna().sum():,} had "
        "at least one favourable close before expiry. Q11 had no US misses but "
        f"{len(losses)} abroad, including {q.at['Q11','most_failures_one_date']} on the "
        f"{date} decision. Q15, Q16 and Q20 all retained positive lift despite missing more often "
        "than hitting. The first favourable date gives little assurance about the terminal direction.",
        "",
        f"All {len(failures):,} [failure lines](failures.csv) agree with the emitted regime, path "
        "and terminal sign, including flat finishes. The regime describes US conditions at the decision. "
        "It cannot identify a local catalyst. This check reconciles the published columns only.",
        "",
        "## Original three leads",
        "",
        f"* L1's {summary.at['L1','lift_pp']:+.1f} pp pooled result becomes {equal:+.1f} pp "
        "with equal country weights. The Taiwan PMI pair has five episodes. The other markets use business confidence. "
        "The two four-event US vintage checks cannot settle the disagreement.",
        f"* L2's foreign {summary.at['L2','lift_pp']:+.1f} pp does not replace its designated "
        f"early US test at {early.lift_pp:+.1f} pp using the one-year proxy. L3's monthly comparison "
        f"is negative in all four covered markets at {summary.at['L3','lift_pp']:+.1f} pp pooled. "
        "Germany uses the euro-area basket and Australian IP has quarterly coverage only.",
        f"* The forward share in the indicated direction beats its matched comparator in only "
        f"{forward.directional_delta_pp.gt(0).sum()}/{len(forward)} market and horizon comparisons. "
        "A missed calendar event and a wrong-way market move are distinct outcomes.",
        "",
    ]
    return "\n".join(lines)


def main():
    def read(name):
        return pd.read_csv(ROOT / (name+".csv"))

    episodes, failures = read("odds_episodes"), read("failures")
    pools, markets = read("odds_comparisons"), read("transfer_markets")
    check_episodes(episodes, failures)
    check_pools(episodes, pools, markets)
    check_splits(episodes, read("odds_splits"), read("odds_moves").set_index("id"))
    summary = summarize(episodes, pools)
    text = report(summary, pools, markets, episodes, failures, read("untouched"),
                  read("crosscountry"), read("forward"))
    summary.to_csv(ROOT / "redteam_transfer.csv", index=False, float_format="%.12g")
    (ROOT / "redteam_transfer.md").write_text(text)
    print("Reconciled", len(episodes), "observations and", len(failures), "misses")


if __name__ == "__main__":
    main()
