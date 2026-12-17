"""Render a compact PM view and the full map from the signed-off CSVs only."""
from __future__ import annotations

from collections import Counter

import pandas as pd

from evidence import HERE, ERAS, REGIMES, load


def pct(x):
    return f"{100*x:.1f}%" if pd.notna(x) else "—"


def move(x):
    return f"{x:+.2f}%" if pd.notna(x) else "—"


def pts(x):
    return f"{x:+.1f}" if pd.notna(x) else "—"


def prob(x):
    return f"{x:.3g}" if pd.notna(x) else "—"


def count(h, n):
    return f"{int(h)}/{int(n)}" if n > 0 else "—"


def table(header, rows):
    def line(cells):
        return "| " + " | ".join(str(c).replace("|", "&#124;") for c in cells) + " |"
    result = [line(header), line(["---"] * len(header))]
    for row in rows:
        assert len(row) == len(header)
        result.append(line(row))
    return "\n".join(result)


def target(r):
    return f"{r['market']} {r['direction']} · {r['horizon_sessions']}"


def picture(r, stem="", matched=True):
    n = r[stem + "n_episodes"]
    if not n:
        return "—"
    h = r[stem + "hits"]
    out = f"{count(h,n)} · {pct(r[stem + 'hit_rate'])}"
    if matched:
        out += " vs " + pct(r[stem + "matched"])
    return out


def spread(r, stem, fmt):
    lo, mid, hi = [r[stem + "_" + k] for k in ("p25", "median", "p75")]
    if pd.isna(mid):
        return "—"
    return f"{fmt(mid)} ({fmt(lo)} to {fmt(hi)})"


def period_table(rows, splits, headings):
    return table(["ID", *headings], [[r["id"], *[picture(r, s + "_") for s in splits]] for r in rows])


def anchor(qid):
    return f"[{qid}](#{qid.lower()})"


def topline(data):
    # Keep the dated prose coupled to exact record identities.
    now, us, x = data["now"], data["by_id"], data["episodes"]
    current = now[now.status == "fresh"]
    assert current.id.tolist() == ["Q09"]
    today = current.iloc[0]
    r = us["Q09"]
    assert today.as_of == "2026-12-16" and today.grade == "B" and today.partial_month
    assert (today.leg1_qualifying_turn, today.leg1_opposite_since) == ("2026-08-18", "2026-11-18")
    assert today.prior_releases_met and not today.prior_state_met and today.leg1_reports == 7
    assert today.spx_trend == "bear" and today.fed_phase == "hiking" and today.vix_regime == "high_vix"
    similar = x[(x.id == "Q09") & (x["sample"] == "discovery") & (x.trend == "bear")
                & (x.fed == "hiking") & (x.vix == "high")]
    assert similar.decision.to_list() == ["2022-04-29"]
    assert r["n_episodes"] == 22 and r["hits"] == 17 and r["2018plus_n_episodes"] == 3
    assert today.leg1_release_method == "alfred_permits" and r["n_release_archive"] == 11
    controls = data["matching"].loc["Q09"]
    assert controls.variable == 20 and controls.whole_pool == 2
    assert round(controls.expected_case_overlap, 2) == 4.03
    history = data["timing"]
    clocks = history[(history.id == "Q09") & (history["sample"] == "discovery")]
    too_soon = clocks[clocks.recent_only]
    assert too_soon.decision.tolist() == ["1971-11-30", "1979-04-30"]
    assert not too_soon.quality_1.any() and not too_soon.unchanged.any()
    assert today.latest_turn_still_opposite and int(clocks.unchanged.sum()) == 10
    assert int(clocks.last_sign_opposite.sum()) == 9
    aging = data["calendar"].loc["Q09"]
    assert today.leg1_signal_id == 2378 and aging.leg1_reports_at_end == 8
    assert aging.leg1_turn_at_end == "2026-08-18" and aging.leg1_later_opposite_at_end == "2026-11-18"
    permits = pd.read_csv(HERE / "permit_assessments.csv").query("in_december_end == 1")
    assert permits.frozen.tolist() == [1, 0, 0, -1, 1, 0, 0, -1]
    assert permits.query("frozen != 0").scheduled.tolist() == [
        "2026-04-29", "2026-07-17", "2026-08-18", "2026-11-18"]
    assert permits.in_cut.sum() == today.leg1_reports
    assert (permits.loc[permits.frozen != 0, "frozen_lower_pp"] > 0).all()
    comparison = data["challenges"].loc["Q09"]
    entry = data["transitions"].loc[("Q09", 0)]
    existing = data["transitions"].loc[("Q09", 1)]
    assert (entry.cases, entry.free, entry.variable, entry.outside_dates) == (10, 3, 2, 2)
    assert (existing.cases, existing.variable) == (12, 11)
    return (
        "**Q09 was the only provisional new signal at the 16 December 2026 close.** It suggests a small, short-lived "
        "tilt towards a lower S&P 500. SPX crossed into a 10% drawdown with an earlier upturn in permits growth "
        f"still in the window. SPX fell over 21 sessions in 17/22 fresh episodes ({pct(r['hit_rate'])}) "
        f"against {pct(r['matched'])} matched or {pct(comparison.in_state_matched)} when the match also "
        f"requires the drawdown. The median move was {move(r['move_median'])}, "
        f"versus {move(r['matched_move_median'])} matched. Its five misses had a median {move(r['false_move_median'])}.",
        "**The drawdown triggered the flag.** Adding the prior month's drawdown status to the match leaves "
        f"{pts(comparison.same_transition_lift_pp)} pp of lift. Of that, "
        f"{pts(existing.same_transition_contribution_pp)} pp came from 12 cases already in drawdown. "
        "Seven of the ten entries like this one had no other matching year. The only two entries "
        "that moved the comparison both rely on August 1973. The Fed's historical tables leave the "
        "1981 turn uncertain and conflict with the 1990 turn. "
        "[How the lift breaks down](odds_map.md#entering-a-drawdown)",
        "Two [permits upturns](replication.md#the-permits-window-at-the-cut) qualify, on 29 April and "
        "18 August. Permits growth turned down on 17 July and again on 18 November. The latest reversal "
        "was 28 days old at the cut. None of the ten historical drawdown entries had a reversal "
        "confined to the last 30 days after its assigned upturn. "
        "[Publication dates](turn_attribution.csv)\n\nSince 2018 the lift was "
        f"{pts(r['2018plus_lift_pp'])} pp in just three cases. Across held markets it was "
        f"{pts(r['odd_lift_pp'])} pp on the same 22 dates and {pts(r['odd_equal_time_lift_pp'])} pp "
        "giving each time block equal weight. The search-adjusted p is 1.00.",
        "SPX was below its 200-session average, the Fed phase was hiking and VIX was high. Of the 22 cases, "
        "only 29 April 2022 had all three readings recorded together. "
        f"SPX ended {move(similar.change.iloc[0])} over that horizon. "
        "The [high-VIX lift](regime_q09.svg) came entirely from two Fed pauses. "
        "Only [five of the 22 cases](permit_history.svg) finished lower at all three horizons.",
        "**What would change the reading?** The November reversal reaches 30 days on 18 December. "
        "It leaves both upturns eligible on 31 December. A month-end drawdown smaller than 10% would "
        "switch Q09 off. Above the 200-session average, Q13 could point the other way. "
        "Its survey turn is present in the full history available at the cut and disappears when "
        "[each monthly report is saved separately](replication.md#what-changes-when-reports-are-saved-separately). "
        "Only a completed month-end matches the historical decisions. "
        "[Month-end conditions](odds_map.md#month-end-conditions)"
    )


def front(data):
    rows, now = data["rows"], data["now"].set_index("id")
    top = rows[:15]
    assert len(top) == 15 and {r["grade"] for r in top} == {"B"}
    cautions = {
        "Q02": "Direct AUD and yen lost lift. [Only 6/10 recent turns](replication.md#when-the-claims-turns-disappear) survive in the decision vintage.",
        "Q03": "Ten turns were absent on schedule. [Eight stayed absent through session 63](revision_path.svg), accounting for 16.0 pp of lift. Misses rose a median 9.57%.",
        "Q07": "Only ten held dates. [Both ISM legs](replication.md#how-much-of-the-ism-history-can-be-checked) have dated calendar support for 6/24 US cases.",
        "Q08": "The confidence history is revised and lagged.",
        "Q09": "Lift falls from 32.2 pp to 11.1 at 63 sessions and 4.0 at 126.",
        "Q10": "Only six of 14 held markets beat their base.",
        "Q11": "One extra day takes 13/13 to 8/12. The April 2022 Philly input first appears in the [January 2023 archive](replication.md#when-did-the-missing-turns-appear).",
        "Q12": "Eight misses rose a median 18.53%. The full sample averaged +0.14%.",
        "Q13": "Only 3/23 turns have dated ALFRED support. A 30-day delay cuts lift to 6.9 pp.",
        "Q14": "Eight onsets came from the state changing with no new qualifying turn.",
        "Q15": "Only 52% fell in the US and 49% abroad.",
        "Q16": "The US hit rate was even. Eleven misses rose a median 17.89%.",
        "Q17": "One extra day changes the result to 10/22.",
        "Q18": "24/28 cases were state changes with no new qualifying turn.",
        "Q19": "Only two US misses, down a median 9.54%.",
    }
    assert set(cautions) == {r["id"] for r in top}
    lines = [
        "# C09 | The first 15 conditions",
        *topline(data),
        "## Ranked by the locked discovery order within grade",
        "All 15 are **B**. Each had at least 10 pp of US lift and positive geographic transfer. "
        "None survived the search across 11,350,976 questions. Repeated and related flags share evidence.",
        "**The search favours equity downside.** A low base rate leaves more room for lift. In 1,000 shifted "
        "searches, [all 1,353 equity appearances in the top three](selection_mix.svg) pointed down. "
        "Give little weight to the number of bearish flags alone.",
        "**The size of a miss matters.** In Q12, Q15, Q16 and Q17 the index rose on average despite "
        "a negative median over 126 sessions. Two of the largest misses describe the same Nasdaq rally. "
        "[All five six-month equity distributions](equity_paths.svg)",
        "The outcome counts sessions from the first close after the decision. Growth means year over year. "
        "The [release checks](odds_map.md#could-the-desk-have-seen-the-turn) separate dated inputs "
        "from revised history. For Q09 the dated permits archive covers the current turn and 11/22 US cases. "
        "For the six repeats see [lift by current status](odds_now.svg) and the [as-of table](odds_now.csv). "
        "The table below always describes fresh US episodes. The held column is the change against "
        "the matched rate in other markets, in percentage points.",
        table(["Rank · ID", "Condition", "Market · sessions", "US hits vs matched", "Held pp", "At cut", "Main limitation"],
            [[f"{r['rank']} · [{r['id']}](odds_map.md#{r['id'].lower()})", r["condition"], target(r),
              picture(r), pts(r["odd_lift_pp"]), now.loc[r["id"], "status"], cautions[r["id"]]] for r in top]),
        "The S&P 500, Nasdaq-100, Russell 2000 and dollar index appear as SPX, NDX, RUT and DXY. "
        "The joint upside measures use completed 63-session windows. Q17 counts both markets exceeding "
        "their thresholds together. Q19 multiplies the two separate hit rates. The held equity test uses "
        "local indices. The currency test uses domestic effective exchange rates in appreciation-positive terms.",
        "[All 20 grades and regimes](odds_map.md) · [Dated misses and paths](failure_paths.csv) · "
        "[Held comparisons](holdout.csv) · [Original three questions](study.md) · [Timing challenge](redteam_b.md)",
    ]
    return "\n\n".join(lines) + "\n"


def at_cut(data):
    now = data["now"]
    active = now[now.status.isin(["fresh", "continuing", "cooldown"])]
    assert Counter(now.status) == dict(fresh=1, continuing=5, cooldown=1, unknown=7, inactive=6)
    benchmark = active.set_index("id").loc["Q12"]
    opposing = active.set_index("id").loc["Q18"]
    assert (opposing.leg1_qualifying_turn, opposing.leg1_opposite_since) == ("2025-10-07", "2025-11-07")
    assert data["calendar"].loc["Q18", "earliest"] == opposing.leg1_qualifying_turn
    pairs = data["pairs"]
    assert pairs.loc[("Q09", "Q18"), "cut_pair_dates"] == "2022-04-29"
    assert pairs.loc[("Q12", "Q16"), "cut_pair_same_window"] == 5
    assert pairs.loc[("Q01", "Q10"), "cut_pair_measured"] == 11
    assert pairs.loc[("Q09", "Q13"), "both_fresh_measured"] == 0
    assert pairs.loc[("Q09", "Q13"), "same_window"] == 23
    assert pairs.loc[("Q02", "Q05"), "same_fresh_window"] == 16
    assert pairs.loc[("Q05", "Q14"), "common_fresh_turns"] == 18
    assert (benchmark.analogue_n, benchmark.analogue_runs, benchmark.analogue_runs_reaching_age,
            benchmark.run_month_number, benchmark.analogue_current_run, benchmark.analogue_prior_open
            ) == (259, 23, 2, 28, 20, 244)
    rows = []
    for r in active.itertuples():
        dates = ", ".join(t for t in (r.leg1_opposite_since, r.leg2_opposite_since) if pd.notna(t)) or "—"
        if r.later_opposite_turn and not r.latest_turn_still_opposite:
            dates += " · since reversed"
        rows.append([anchor(r.id), r.grade, r.status, f"{r.market} {r.direction} · {r.horizon_sessions}",
                     f"{r.run_start} · {int(r.run_month_number)}", dates,
                     f"{count(r.analogue_hits, r.analogue_n)} · {pct(r.analogue_share)} "
                     f"vs {pct(r.analogue_matched)}", pts(r.analogue_lift_pp)])
    return [
        "## Flags at the cut",
        "![Seven switched on, six off and seven unknown. All six repeats had less lift than fresh episodes.](odds_now.svg)",
        "The December observation is provisional. One fresh onset, five continuations and a return before "
        "the minimum spacing elapsed. Six were off. Seven had insufficient coverage or stale releases. "
        "An opposite print is dated even if it arrived too recently to enter the window. "
        "All market and publication dates, quality flags and the inactive or unknown reasons appear in "
        "[odds_now.csv](odds_now.csv). DXY ends on 15 December, one US session behind.",
        table(["ID", "Grade", "Flag", "Market · sessions", "Start · month", "Later opposite print", "Like-for-like history", "Lift pp"], rows),
        "**How many distinct runs?** Month counts include the provisional December reading when dating "
        "a run. Q12 is in month 28. Its 259 earlier measured continuations came from 23 runs, including "
        "20 observations from the current run. Only two runs had any measured reading this late. "
        "At 244 of the 259 decisions, the previous continuation’s 126-session horizon was still open. "
        "Q10 is in month eight, a duration reached in 12 of 26 runs with measured continuations. "
        "These counts describe dependence. They leave the original frequencies unchanged. "
        "[Run counts](run_support.csv) · [Monthly dates and comparison pools](flag_history.csv.gz)",
        "**What changed since November?** All five continuing flags reuse their previous qualifying turns. "
        "Historically 2,646 of 3,327 continuing months reused the same turns while the previous active "
        "month’s outcome was still pending. Q16 restarted with a newer petroleum turn. "
        "[Compare each repeat with its previous active date](replication.md#what-changed-between-active-months).",
        "Of 486 US onsets, 81 had a later opposing turn inside the lookback. Another 44 already had "
        "one by the decision, too recent to enter the lookback. The last known turn still opposed at "
        "least one required leg in 112 cases. For Q09 this was 9/22. For Q10 at the cut an October "
        "reversal had itself reversed by 17 November. [Trace every decision](turn_attribution.csv).",
        "The grade belongs to the fresh condition. For continuations the counts are active months following "
        "another active month. Cooldown counts restarts too close to the previous retained onset. "
        "Both sets of months may overlap.",
        "### Which flags share the same evidence?",
        "**The seven active flags do not provide seven independent readings.** All seven appeared "
        "together in two earlier month-ends, 28 November 2008 and 29 April 2022. Neither had the "
        "same combination of fresh, continuing and early repeat signals. The dates come from the "
        "original monthly history through November 2026, without applying the extra freshness check "
        "used only at the cut. [All 190 pairs](question_overlap.csv)",
        "* **SPX.** A fresh Q09 and a continuing Q18 pointed in opposite directions over 21 sessions "
        "only once, in April 2022. That is also the lone case matching the three market regimes above. "
        "Q18 had +2.0 pp of lift across 25 continuing months. All 25 reused the preceding turn. Its [3m10y flattening]"
        "(replication.md#how-much-does-rounding-matter-for-the-curve) cleared the turn by one third of a basis "
        "point. The curve turned steeper a month later. On 31 December the original flattening will be "
        "450 days old, the last day it can qualify.\n"
        "* **NDX.** Five of Q16’s six early restarts shared the same 126-session window with a "
        "continuing Q12. Counting both would double count those moves.\n"
        "* **DXY.** Q10 and Q01 were both continuing on 11 dates. Their directions differ across "
        "21 and 63 sessions. They can both be right.",
        "The 486 measured US onsets span 318 dates and 442 distinct market windows. "
        "For example, 16 of Q05’s 27 onsets share a 21-session dollar window with Q02. "
        "Q05 and Q14 also draw on 18 of the same continuing-claims turns, despite forecasting "
        "different markets. These counts describe dependence only.",
    ]

def calendar_conditions(data):
    info = data["calendar"]
    possible = info.query("conditional_category == 'fresh'")
    assert list(possible.index) == ["Q09", "Q13", "Q04"]
    assert list(possible.state) == ["dd10", "bull", "above_ma"]
    assert list(possible.leg1_turn_at_end) == ["2026-08-18", "2026-11-07", "2026-07-07"]
    assert (info.release_side_asof == info.release_side_at_end).all()
    assert info.loc["Q10", "leg1_turn_at_end"] == "2026-11-17"
    assert set(info.query("conditional_category == 'unresolved'").index) == {
        "Q02", "Q05", "Q07", "Q11", "Q14", "Q15", "Q20"}
    return [
        "## Month-end conditions",
        "**Q09 and Q13 already meet the release and spacing requirements for 31 December.** "
        "The 30-day minimum excludes prints after 1 December. This table shows which 21-session "
        "conditions could be fresh, assuming the archived release dates hold. The market close, "
        "data freshness and prior-day phase still have to be observed.",
        table(["SPX at the 31 December close", "Drawdown at least 10%", "Drawdown below 10%"],
              [["At or below its 200-session mean", "Q09 down", "Neither"],
               ["Above its 200-session mean", "Q09 down and Q13 up", "Q13 up"]]),
        "The latest qualifying upturn in permits growth dates to 18 August. The downturn in the annual change in "
        "Philly Fed new orders dates to 7 November. **Q13 is sensitive to revisions.** The complete ALFRED histories "
        "on 7 November and 16 December show the downturn. Keeping the earliest captured value for each month "
        "moves a prior upturn, leaving three months between turns where four are required. "
        "[The sequence](replication.md#what-changes-when-reports-are-saved-separately) matters because "
        "Q13’s 22/23 history relies on a revised survey and an assumed publication lag. "
        "Q09 and Q13 were both active on 23 prior month-ends. They were never fresh together. "
        "No joint probability was tested. "
        "For the Russell 2000, Q04 (C) could be fresh if the index is above its own 200-session mean. "
        "Its 7 July Baa narrowing still fits the 180-day limit. Its geographic lift was negative.",
        "On the archived ledger, aging the prints alone changes no question’s release qualification. "
        "Q10's qualifying turn would move from 18 September to 17 November, still a continuation if "
        "the state holds. Q03, Q06, Q08 and Q17 lack a required turn. [All 20 release windows](month_end.csv)",
        "**Why seven readings are unknown.** Q02, Q05 and Q14 have recent weekly claims releases. "
        "September and October 2025 lack enough coverage for the annual comparisons. That leaves "
        "only four usable assessments. Without backfills, the next complete seven-month growth path "
        "can end no earlier than May 2027. Q07, Q11 and Q20 use survey subindices last dated 8 October. "
        "For Q15, the seventh assessment published on 4 December reaches the 30-day minimum on 3 January. "
        "These are coverage constraints. No later status is assumed. "
        "[Dates and missing periods](replication.md#the-seven-unknown-readings)",
    ]


def local_support(data):
    near = data["support"]
    ids = [r["id"] for r in data["rows"]]
    s = near.loc[ids]
    assert (s.distinct_filters == 1).sum() == 16
    q09 = data["members"].query("id == 'Q09'").set_index(["window", "horizon"])
    assert len(q09) == 12 and q09.positive.all()
    assert q09.calendar_sha256.nunique() == 4
    assert q09.loc["30-270"].hits.tolist() == [17, 10, 7]
    by_window = []
    for label, block in q09.groupby(level="window", sort=False):
        assert block.calendar_sha256.nunique() == 1
        by_window.append([label.replace("-", "–"), int(block.overlap_dates.iloc[0]),
                          *[f"{count(r.hits, r.n)} · {pts(r.lift_pp)}" for r in block.itertuples()]])
    return [
        "## How broad is the support?",
        f"Median US lift is {pts(s.selected_lift_pp.median())} pp on the selected definitions and "
        f"{pts(s.median_pp.median())} pp taking each question’s median across its other measurable definitions. "
        "Sixteen questions vary only the window and horizon. Q01, Q10, Q12 and Q13 also vary "
        "the transformation or turn rule. Even distinct definitions often share their onset dates. "
        "[All 23 neighbourhoods](neighbour_support.csv) · [Constituent discovery cells](neighbour_cells.csv)",
        "All 20 retain a majority when identical signed histories count once. Q10’s three-month change "
        "and the change in a three-month moving average give the same turns. Removing the duplicate "
        "of Q10 and counting each other clock definition once leaves 330/371 positive neighbours. "
        "[Repeated histories](sample_reuse.csv)",
        "**Q09’s eleven positive neighbours use just four date sets and one permits filter.** "
        "The 21-session result is the strongest in each window. On the same 22 dates, fewer than half "
        "the outcomes were down by 63 sessions, even though that share still beat the matched rate. "
        "Cells show downside hits / episodes and lift in pp. Shared counts measure overlap with the "
        "30–270 day sample.",
        table(["Lookback days", "Shared dates", "21 sessions", "63 sessions", "126 sessions"], by_window),
        "Of the 17 declines at 21 sessions, nine were gains at 63 and 11 were gains at 126. "
        "Only five of 22 ended below the starting close at all three dates. These are endpoints. "
        "They say nothing about an uninterrupted decline. The first 11 cases use revised data and "
        "an assumed publication lag. [Dated returns, signs and windows](permit_history.csv)",
        "![SPX history after Q09 with the trigger, latest permits turn and direction at each horizon](permit_history.svg)",
        "### How long did the direction hold?",
        "**All 20 questions had their highest lift at the chosen horizon.** Seventeen use exactly the "
        "same dates at 21, 63 and 126 sessions. A gap in DXY affects one Q07 episode and the cutoff "
        "affects one each in Q16 and Q20. Of 380 selected hits with complete endpoints, 216 were "
        "hits at all three closes, 103 at two closes and 61 only at the selected close. "
        "Each count is a question and date. The same move can enter multiple questions.",
        "In Q09, eight of the 17 initial SPX declines were gains at both later closes. "
        "In Q12, nine of the 14 Nasdaq declines at 126 sessions started with a gain at 21 sessions. "
        "**The base also moves.** In Q18 SPX rose in 23/28 at 21 sessions and 24/28 at 126. "
        "The matched share rose from 61.3% to 76.6%, reducing lift from 20.9 to 9.1 pp. "
        "[All 60 cell estimates](horizon_counts.csv) · [Dated endpoints](horizon_paths.csv)",
        "![Hits at three horizons and persistence of the selected hits](horizon_chart.svg)",
    ]


def transfer_overlap(data):
    tape = data["transfer_dates"]
    us = data["episodes"].query("id == 'Q09' and sample == 'discovery'").set_index("decision")
    date_count = tape.loc[~tape.within_spacing, "decision"].nunique()
    n = tape.held_n.sum()
    shared = tape.loc[tape.same_us_date, "held_n"].sum()
    same = tape.loc[tape.same_turns_us.notna(), "held_n"].sum()
    nearby = tape.loc[tape.within_spacing, "held_n"].sum()
    assert (n, shared, same, nearby, date_count) == (4338, 3213, 3780, 4011, 108)
    all_cases = tape.query("id == 'Q09'")
    assert len(all_cases) == 22 and all_cases.same_us_date.all()
    recent = all_cases.loc[all_cases.decision >= "2018-01-01"]
    assert recent.decision.tolist() == ["2020-02-28", "2022-04-29", "2023-05-31"]
    panel = []
    for d in recent.itertuples():
        r = us.loc[d.decision]
        panel.append([d.decision, f"{r.trend} · {r.fed} · {r.vix}", move(d.us_change_pct),
                      count(d.held_hits, d.held_n), f"{d.held_expected:.1f}",
                      pts(d.pooled_contribution_pp), pts(d.equal_block_contribution_pp)])
    return [
        "### How much timing evidence is new?",
        f"**Only {n-nearby:,} of {n:,} country observations fell outside the US episode windows.** "
        f"They cover {date_count} distinct dates. Of the rest, "
        f"{shared:,} shared the decision day, {same-shared:,} more used the same release or pair on another "
        f"day, and {nearby-same:,} used different releases within the spacing window. This comparison "
        "uses the nearest US onset of the same question in either direction and its original "
        "270, 305 or 360 day spacing. More distant observations can still share shocks.",
        "![The original US dates supply most of the pooled overseas lift for 14 of 16 grade B questions.](transfer_timing.svg)",
        "The ten missing Q03 hours turns account for +10.2 points of +13.8 abroad. Q09 has stronger dated "
        "support. Its 11 documented turns account for +12.5 of +12.7 points. All 22 dates coincide with the US, "
        "so this is mainly evidence of a shared market response. [Weights and dates](replication.md#where-the-geographic-lift-came-from)",
        "**Q09 has no new dates abroad.** These are all three US cases since 2018. The first accounts for "
        "5.4 pp of the full +12.7 pp held lift. The 2023 miss offset 3.7 pp. A 10% drawdown and an "
        "uptrend relative to the 200-session average can coexist, as they did in that miss.",
        table(["Decision", "SPX · Fed · VIX", "SPX 21 sessions", "Held markets down", "Expected down",
               "Pooled pp", "Equal block pp"], panel),
        "The US control for May 2023 uses a rising CLI. The March reading beat December's original "
        "print, but fell short of the revised December figure in the April edition available on the "
        "1 May study clock. At the December 2026 cut both comparisons give a rising CLI. "
        "[Phase evidence](phase_review.csv)",
        "Expected counts sum the original matched downside probabilities on each date. The last two "
        "columns give contributions to the full sample. The pooled calculation gives each country "
        "observation equal weight. The second gives each time block the same total weight. "
        "[Date contributions for all 20 questions](transfer_dates.csv)",
    ]


def release_table(data):
    rows = data["rows"]
    fields = ("archive", "calendar", "market", "unverified", "absent")
    entries = [[anchor(r["id"]), r["n_episodes"], *[r["n_release_"+k] for k in fields]] for r in rows]
    assert all(sum(x[2:]) == x[1] for x in entries)
    totals = [sum(x[i] for x in entries) for i in range(1, 7)]
    assert totals == [486, 156, 32, 48, 239, 11]
    return [
        "## Could the desk have seen the turn?",
        "**Eleven assignments disagree with a dated issue. Another 239 lack a complete check in the original release audit.** "
        "All 486 onsets remain in the reported odds. The check applies to the exact signal inputs, "
        "including both releases for a pair. It says nothing about the accuracy of the terminal market move.",
        "**Archive** requires support for every leg from dated issues or report captures. "
        "**Calendar** includes at least one leg supported only by a dated calendar. "
        "**Market** uses the joint history rebuilt through each issue date. "
        "**Unverified** includes lagged revisions, incomplete archives and missing dates. "
        "**Absent** means a required turn was missing from the scheduled vintage. "
        "It takes precedence over an unverified second leg.",
        table(["ID", "US onsets", "Archive", "Calendar", "Market", "Unverified", "Absent"],
              entries+[["Total", *totals]]),
        "**The claims history depends on retaining each week's first print.** The ten most recent "
        "Q02 assignments all reproduce that way. Rebuilding the full series as known on each decision "
        "date keeps six exact turns and one other turn in the allowed window. A "
        "[separate calendar check](replication.md#when-the-claims-turns-disappear) supports the "
        "February 2019 continuing-claims turn shared by Q05 and Q14. The table keeps both in the "
        "original unverified count.",
        "**Q15 is a special case.** Only two turns have direct indicator vintages. The "
        "[underlying unemployment releases](replication.md#could-the-sahm-input-have-been-calculated) "
        "reproduce all seven inputs for all 25 turns. The earlier 23 remain unverified as publications. "
        "For July 1998 the curve's availability is still uncertain.",
        "Q09's 18 August permit turn has dated support. Half of its historical assignments use the "
        "older revised series. For Q03, three of ten missing hours turns had a different qualifying "
        "turn in the window and seven had none. [Eight stayed missing through the end](revision_path.svg), "
        "accounting for 16.0 pp of the original lift. For Q11 a separate "
        "[survey calendar](replication.md#what-changes-when-reports-are-saved-separately) lacks any qualifying "
        "activity upturn for January 2008 or April 2022. ALFRED covers the latter. The turn [appears in January 2023](replication.md#when-did-the-missing-turns-appear). "
        "The additional calendar check leaves the evidence counts above unchanged. "
        "[Each input and source](release_evidence.csv) · [Survey vintages](survey_uses.csv) · "
        "[Manufacturing calendars](ism_timing.csv)",
    ]


def drawdown(data):
    rows = data["transitions"]
    totals = data["breakdown"].xs("all", level="pool")
    different_state = totals.neither_pp + totals.turn_only_pp
    assert set(different_state[different_state > totals.total_pp/2].index) == {
        "Q01", "Q02", "Q05", "Q09", "Q10", "Q11", "Q18"}
    assert round(totals.loc["Q03", "assigned_absent_pp"], 1) == 21.5
    assert round(different_state["Q09"], 1) == 21.2
    assert round(totals.loc["Q09", "no_turn_pp"], 1) == 5.3
    assert round(totals.loc["Q09", "continuing_pp"] + totals.loc["Q09", "cooldown_pp"], 1) == 5.7
    tight = data["breakdown"].loc["Q09", "same_transition"]
    assert round(tight.no_turn_pp, 1) == 10 and round(tight.continuing_pp, 1) == 10.3
    entries = rows.xs(0, level="prior_state")
    assert tuple(entries[["cases", "free", "variable", "both_outside_cases"]].sum()) == (178, 68, 36, 7)
    q = rows.loc["Q09"]
    assert set(q.index) == {0, 1}
    comparison = data["challenges"].loc["Q09"]
    cases = data["timing"].query("id == 'Q09' and sample == 'discovery' and prior_state_code == 0")
    assert len(cases) == 10 and cases.unchanged.all() and not cases.recent_only.any()
    existing = data["timing"].query("id == 'Q09' and sample == 'discovery' and prior_state_code == 1")
    assert len(existing) == 12 and existing.prior_covered.all() and not existing.prior_fit.any()
    breakdown = []
    for field, label, expected in (
        ("all", "Month and phase", comparison.lift_pp),
        ("same_state", "Also in drawdown", comparison.in_state_lift_pp),
        ("same_transition", "Also same prior drawdown status", comparison.same_transition_lift_pp),
    ):
        parts = q[field+"_contribution_pp"]
        assert abs(parts.sum() - expected) < 1e-8
        breakdown.append([label, pct(comparison.fresh_share - expected/100), pts(expected),
                          pts(parts.loc[0]), pts(parts.loc[1])])
    return [
        "**A change in state is hard to match.** In 178 of the 368 cases the required state had "
        "just switched on. In the same-switch comparison, 110 of these 178 had no date outside the "
        "selected cases. Another 32 had spare dates but only one outcome in the pool. Just 36 could "
        "change the matched hit count. Thin comparisons can force zero lift even if the effect is real. "
        "[Counts by question](transition_support.csv)",
        "### Entering a drawdown",
        "Q09's 17 declines in 22 episodes are fixed. The comparison changes as the match gets tighter. "
        "The last two columns contribute to the total in percentage points. Both use all 22 episodes "
        "as the denominator. The 12 existing drawdowns were fresh signals because the permits condition "
        "became eligible.",
        table(["Match", "Baseline", "Total pp", "10 entries", "12 existing drawdowns"], breakdown),
        "**How much came from comparing different conditions?** Of Q09’s original +32.2 pp, "
        "21.2 came from comparison dates outside a 10% drawdown. Another 5.3 came from drawdowns "
        "without the permits upturn and 5.7 from dates when the signal was already on. "
        "After matching both drawdown states, the +20.3 pp split between 10.0 against no upturn "
        "and 10.3 against continuing months. These contributions keep the full denominator. "
        "For seven of the 15 questions with a state filter, more than half the original lift came "
        "from dates outside that state. [All 20 questions](lift_breakdown.svg) · "
        "[Calculation](replication.md#what-was-different-on-the-comparison-dates)",
        "The ten entries have just two outside dates after matching the switch. The August 1981 and "
        "August 1990 declines share August 1973 as their sole alternative. All three use assumed "
        "publication dates. November 2000 and its November 1973 comparison both missed. Seven entries, "
        "including February 2020 and April 2022, match only themselves. "
        "[Date ledger and calculation](replication.md#which-dates-contributed-to-the-lift)",
        "Even the original month-and-phase match always includes the November 1971 miss and April 1973 hit. "
        "Both lack an alternative year. [Matched sets with at least 17 declines](replication.md#which-comparison-dates-were-still-open) "
        "reuse 4.01 of Q09's original 17 decline dates on average.",
        "**The two contributing entries also depend on revised data.** The Fed's staff tables leave the "
        "1981 turn unresolved. In 1990 those tables imply the smoothed growth rate fell again in December 1989, "
        "contradicting a November trough. They were internal at the time and cannot establish the public "
        "first print. In two other successful entries, May 1984 and October 1987, using the construction "
        "release calendar would put the assigned reports outside 270 days. The original dates and all "
        "22 observations remain in the estimates. [Vintage and timing checks](replication.md#how-reliable-were-the-permits-turns)",
    ]


def full(data):
    rows = data["rows"]
    failed = data["failures"]
    assert len(rows) == 20 and Counter(r["grade"] for r in rows) == dict(B=16, C=4)
    assert len(failed) == 105 and failed.first_favourable.notna().sum() == 89
    grades = (
        "**A** requires search p below 5% and positive transfer. **B** requires one of those with "
        "at least 10 pp of US lift. **C** requires neither, positive lift in all three usable eras and a "
        "strict majority of at least five measurable neighbours. **D** denotes a fragile reading and appears "
        "only from 15 pp of lift. Each transfer needs at least ten episodes, five multiyear alternatives "
        "and five common time blocks. Transfer credit depends on sign alone. "
        "The [protocol](definitions_v2.md) and [grid](grid.md) fixed the criteria before discovery."
    )
    lines = [
        "# C09 | Which conditions changed the odds?",
        *topline(data),
        "**16 B, four C, no A or D.** All 20 passed the three-era and neighbourhood checks. "
        "Sixteen transferred with positive lift to the sealed economies. None cleared the full search. "
        "The US median lift of +31.4 pp fell to +5.4 pp abroad and +0.2 pp across other active US months. "
        "These selected conditional frequencies would overstate the evidence if used as forecast probabilities.",
        "[First 15](leads_for_pm.md) · [Full CSV](odds_map.csv) · [Snapshot](odds_now.csv) · "
        "[Offline lookup](README.md#look-up-a-condition) · [Transfers](holdout.csv) · [All paths](odds_episodes.csv) · "
        "[Failures](#misses) · [Study](study.md)",
        *at_cut(data),
        *calendar_conditions(data),
        "## The 20 locked questions",
        grades,
        "Rank preserves the [discovery order](shortlist.csv) within grade. **US hits** count distinct "
        "fresh episodes. **On** counts covered active month-ends before pruning. **Base** uses the same "
        "observable market and horizon before requiring the condition. **Matched** reweights that pool "
        "to each episode's month and previous-day phase. The case itself stays in the pool. Lift is the "
        "conditional share less matched in percentage points. Each ID links to its dated misses.",
        table(["Rank · ID", "Grade", "Condition at month-end", "Outcome · sessions", "On", "Base", "US hits vs matched", "Lift pp"],
            [[f"{r['rank']} · {anchor(r['id'])}", r["grade"], r["condition"], target(r), int(r["n_events"]),
              pct(r["base"]), picture(r), pts(r["lift_pp"])] for r in rows]),
        "Growth means year over year. Hours use the difference in hours from a year earlier. "
        "The surveys refer to US manufacturing. Dates refer to confirmation prints, including the "
        "publication allowances. Q10 can trigger while annual growth remains positive. "
        "SPX, NDX, RUT and DXY denote the S&P 500, Nasdaq-100, Russell 2000 and dollar index. "
        "Trend includes the current close. High realised volatility uses the previous 252 observations "
        "as its reference. Q17 counts joint upside hits and Q19 multiplies separate hit rates on the same "
        "matured pairs. Both use a 5% SPX move and the other market's expanding, lagged, frequency-matched "
        "threshold. See [joint clocks](joint_inputs.py).",
        "**How independent is the base?** For Q09 the match preserves month and phase. Two of its 22 "
        "observations exhaust their comparison pools. The expected overlap is 4.03 of the original dates "
        "per matched set, including those two. Across all 20 questions, 472 of 486 observations are in "
        "pools where the number of hits can vary. [Date audit](matching.csv)",
        "US phases use the previous day's published information. For 251 onsets the source was the "
        "OECD leading indicator, 227 used IP growth and eight used the S&P. Of the 478 macro readings, "
        "55 reverse direction and six become flat when both observations come from a single edition. "
        "The frozen match retains the original print sequence. [Vintage comparison](replication.md#which-phase-set-the-match)",
        "The actual episodes satisfy a minimum gap. The random dates can bunch together. For Q09 only "
        "0.47% of all matched sets keep the 22 dates more than 270 days apart. For 17 questions the "
        "share is below 0.1%. This describes the comparison design. It gives no direction for the effect "
        "on the p-value. [Exact counts](spacing.csv) · [Method](replication.md#spacing-of-the-comparison-dates)",
        "## What the state already explains",
        "Of 368 fresh observations with a state filter, 149 came when the state changed with no new "
        "qualifying release. **State base** restricts all covered dates to the required state. **Same state** "
        "reweights these dates to the case month and phase. **Same switch** also matches the prior month's "
        "state. **Free** counts anchors with an alternative in that last comparison. These descriptive "
        "cuts leave the primary base and order unchanged.",
        table(["ID", "State base", "Same state matched", "Same state pp", "Same switch pp", "Free", "Continuing pp"],
            [[anchor(r["id"]), pct(r["state_base"]), pct(r["state_matched"]), pts(r["state_lift_pp"]),
              pts(r["same_transition_lift_pp"]), f"{int(r['same_transition_free'])}/{int(r['n_episodes'])}",
              pts(r["continuing_lift_pp"])] for r in rows if r["state"] != "all"]),
        *drawdown(data),
        "## Across eras and economies",
        "![US and geographic lift with 90% common-block ranges and equal-block estimates](odds_chart.svg)",
        "Each cell gives hits/episodes, the resulting rate and its own matched control. Era controls "
        "are rebuilt within each era, dropping any outcome that crosses the end. Missing evidence is shown "
        "as a dash. Thin groups can coincide with their own controls. [All denominators](odds_splits.csv) "
        "include the number of cases with a free multiyear alternative.",
        period_table(rows, ERAS, ["Before 2000", "2000–17", "2018 onward"]),
        "Even and odd refer to the [hash split](manifest_b.json). The even countries give context. The odd "
        "countries determine the transfer sign. Both carry the US signal to national benchmarks or "
        "appreciation-positive domestic effective exchange rates. Local markets differ from the US indices. "
        "A country comparison shares global shocks and sometimes the complete US calendar. "
        "Shared dates count exact overlap with the same US question. Blocks are common 270-day intervals.",
        table(["ID", "Even discovery", "Odd holdout", "Held pp", "Held 90% range, pp", "Positive markets",
               "Shared dates / dates", "Blocks", "Equal block pp"],
            [[anchor(r["id"]), picture(r, "even_"), picture(r, "odd_"), pts(r["odd_lift_pp"]),
              f"{pts(r['odd_lo90_pp'])} to {pts(r['odd_hi90_pp'])}", count(r["odd_positive_markets"], r["odd_n_markets_used"]),
              count(r["odd_shared_us_dates"], r["odd_n_dates"]), int(r["odd_n_time_blocks"]),
              pts(r["odd_equal_time_lift_pp"])] for r in rows]),
        "Percentile ranges use 2,000 common draws of centred block contributions. They exclude "
        "selection uncertainty. Seven of the sixteen positive intervals include zero. The 4,338 held "
        "observations occupy just 76 common blocks across all questions. Q20 flips sign under equal country "
        "or equal time weights. The early US comparison produced five cases in total. "
        "[National coverage](transfer_markets.csv) · [Pooled comparisons](odds_comparisons.csv) · "
        "[Concentration checks](redteam_transfer.md)",
        *transfer_overlap(data),
        "### Direct currency checks",
        "Each test carries the domestic appreciation direction to AUD and JPY. A DXY rise corresponds to "
        "AUDUSD up and USDJPY down in this comparison. A falling DXY reverses both. These diagnostics "
        "do not alter the grade. Ten of twelve lost lift.",
        table(["ID", "DXY direction", "AUDUSD", "AUD hits vs matched", "AUD pp", "USDJPY", "JPY hits vs matched", "JPY pp"],
              data["spot"]),
        "## US regimes",
        "![Lift by era and regime with the count of episodes that have a free match](regime_chart.svg)",
        "**Q09 hit more often in bear months, but added less to the odds.** Its 12 declines in 15 bear "
        "cases beat a 64.4% base by 15.6 pp. In bull months, five of seven beat a 37.9% base by 33.5 pp. "
        "The trend and drawdown measures can disagree. [Contributions by regime](replication.md#which-regimes-supplied-the-lift)",
        "**Read the small denominators first.** Four high-VIX splits have five or more cases with an "
        "alternative year. Only Q01 and Q18 have five where picking a different year could change the total. "
        "The chart counts cases with an alternative. The tables below count hits.",
        "**Two August comparisons account for Q09’s entire high-VIX lift.** Both were in Fed pauses. "
        "Both comparison months had the permits upturn but no 10% drawdown. "
        "April 2022, the only case matching all three current readings, had no alternative year in the "
        "high-VIX match. [See the five dates](regime_q09.svg)",
        "Each cell gives hits/episodes, the resulting rate and a control matched again within the regime. "
        "Bull means SPX above its 200-session average. Bear includes equality. High VIX is above the 80th "
        "percentile of the prior 252 closes. A drawdown can coexist with a bull reading. The policy and "
        "VIX histories start later than several of the return histories. Missing observations stay missing.",
        "Of 72 high-VIX onsets, **26 use backfilled history** from before the SPX-based index launched "
        "on 22 September 2003. Six low readings use a window spanning launch. On 30 September 2024 the "
        "FRED calendar gives high instead of low for Q12, Q15, Q16, Q19 and Q20. Using FRED on the original "
        "dates restores low. [Date-by-date checks](state_review.csv) · "
        "[Archive coverage](replication.md#checking-us-market-states-and-endpoints)",
        period_table(rows, ["bull", "bear", "high_vix", "low_vix"], ["SPX bull", "SPX bear", "High VIX", "Low VIX"]),
        period_table(rows, ["hiking", "cutting", "pause"], ["Fed hiking", "Fed cutting", "Fed pause"]),
        "## Typical moves, timing and cost of a miss",
        "Raw index changes run from the first strictly later close through the stated number of sessions. "
        "Direction is always the sign of the quoted index. Each range is the 25th to 75th percentile. "
        "A miss includes a flat close. Timing is in calendar days to the first close on the indicated side "
        "**among terminal hits**. The release date is the later qualifying confirmation for a pair. "
        "The delay from release includes the waiting window. There is no claim to date the market extreme.",
        table(["ID", "Outcome · sessions", "Median move (IQR)", "Matched median", "Mean", "Median hit",
               "Misses", "Median miss (IQR)"],
              [[anchor(r["id"]), target(r), spread(r, "move", move), move(r["matched_move_median"]),
                move(r["move_mean"]), move(r["hit_move_median"]),
                count(r["n_false"], r["n_episodes"]), spread(r, "false_move", move)] for r in rows]),
        "For Q11 the US miss cost is unobserved. The held sample has 19 misses. A one-day change "
        "to the publication clock cuts its US result from 13/13 to 8/12. "
        "The mean is the raw arithmetic average across fresh US episodes. Only the median control is "
        "shown. [Move details](odds_moves.csv) · [Path summaries](odds_map.csv)",
        "**Four of five six-month equity downside conditions had a positive average change.** "
        "For Q12, NDX fell a median 6.73% on 14 hits and rose 18.53% on eight misses. The declines "
        "contributed −7.56 percentage points and the rallies +7.70 to the average of +0.14%. "
        "The single rally after 31 July 1998 contributed +2.36 points. It also appears in Q15.",
        "**That shared miss depends on a late curve move.** The latest weekly issue by 31 July still showed "
        "a nonpositive spread. The 3 August issue confirms the positive 30 July close used here. Earlier "
        "daily publication is possible. For Q12, Q15 and Q20 only 19 of 64 onsets have dated support in "
        "these archives for both the current and previous curve observations at the respective decisions. "
        "[Timing evidence](replication.md#daily-curve-availability) · [All decision dates](slope_review.csv)",
        "![All 107 observations for the five 126-session equity questions. Only Q20 had a negative mean.](equity_paths.svg)",
        "**A correct endpoint can hide a move in the other direction.** Of 381 US hits, 295 had at least one "
        "close on the opposite side of the starting close. For Q09, 13 of the 17 declines had an interim "
        "gain. The median of the 17 peak gains was 0.96%, counting zero when SPX never rose above its "
        "starting close. In 15 of the 17 declines, SPX spent more than half the window below entry. "
        "In the five misses it closed below entry on 0, 7, 7, 1 and 0 of the 21 days in date order. "
        "The November 2000 case turned positive on the last day, 3 January 2001, when the Fed cut rates. "
        "[Five dated paths](#q09) · "
        "[Individual endpoints and extremes](odds_episodes.csv)",
        "**The terminal signs are easier to reproduce than the first favourable dates.** "
        "[Other public files](replication.md#how-much-do-the-paths-depend-on-the-price-source) "
        "give the same direction on all 486 US paths. Three Nasdaq dates differ. For Q12 in July 1989 "
        "the first decline came after 97 sessions in the study and one in FRED. The Q12 median across "
        "14 hits moves from 3.5 to 3 calendar days, the upper quartile from 14.75 to 5.",
        table(["ID", "Release age at decision", "Decision to first favourable", "Release to first favourable"],
            [[anchor(r["id"]), *[spread(r, k, lambda x: f"{x:g}") for k in
               ("turn_age_days", "decision_to_first_days", "turn_to_first_days")]] for r in rows]),
        *local_support(data),
        "## How strong is the evidence?",
        "The first p-value is the exact matched tail. BH q, stepdown and selection p use the entire "
        "11,350,976-cell family. The state permutation is a separate twelve-month block placebo. "
        "Neighbour counts exclude the question itself and require a measurable alternative. "
        "The final column gives the held matched tail. It conditions on country counts and can overstate "
        "precision when markets share dates. Use the common-block ranges above to read dispersion.",
        table(["ID", "Matched p", "BH q", "Stepdown p", "Selection p", "State p", "Neighbours positive", "Held p"],
              [[anchor(r["id"]), *[prob(r[k]) for k in ("placebo_p", "bh_q", "rw_p", "selection_p", "state_perm_p")],
                count(r["agree"], r["neighbours"]), prob(r["odd_placebo_p"])] for r in rows]),
        "**How demanding is the search?** With the observed counts and matched rates fixed, nine of "
        "20 questions could never clear it, even with all hits. Q11 would need 15 hits from 13 episodes. "
        "Two more, Q09 and Q20, would require more hits than their comparison pools contain in the "
        "relevant strata. This limits what a high selection p can tell us about a small effect. "
        "[Score limits](study.md#could-these-samples-clear-the-search-threshold)",
        "**Why counting bearish signals can mislead.** Equities took [1,353 of the 3,000 places](selection_mix.svg) "
        "across the shifted searches, all on the downside. Both signs had equal eligibility. Low downside base rates make "
        "large positive lifts easier to attain. All five equity upside questions on this map would fall "
        "short of the cutoff even with perfect hits at their original matched rates. "
        "[Direction and the scoring formula](replication.md#why-the-search-favours-equity-downside)",
        *release_table(data),
        "The evidence is especially sensitive to onset timing and release quality. Read the "
        "[clock, cycle and horizon checks](redteam_b.md) alongside the [replication record](replication.md).",
        "## Misses",
        "**89 of 105 US misses closed in the indicated direction at least once.** Only 15 did so for "
        "most of the window. Nine reversed on the final close. The tables give the best move from entry, "
        "number of favourable closes and last such close. A dated SPX change is the first different "
        "month-end trend. [Fed actions](fed_statements.csv) are announcement dates from February 1994. "
        "Both cover dates after entry through the end and establish sequence only. "
        "SPX is the comparison for DXY, NDX and RUT. DXY accompanies SPX. US2Y shows the yield direction. "
        "Comparisons use the same session count and omit end dates later than the miss or over seven days "
        "earlier. [All 3,920 misses](failure_paths.csv) include every held, even, early and spot case, "
        "with comparison dates. [All 8,906 paths](odds_episodes.csv) include the release and entry dates.",
        "**Market context is retrospective.** The 105 US rows span 99 distinct windows. The Fed links "
        "date each account by meeting month. They cover overlapping periods, sometimes beyond the final "
        "close, and often describe broader equity or dollar baskets. These accounts suggest explanations "
        "without identifying causes. None entered the tests or the grades. "
        "[Passage locators and hashes](failure_context.csv) · [Scope](replication.md#reading-the-fed-accounts)",
    ]
    for r in rows:
        q = r["id"]
        misses = failed[failed.id == q]
        assert len(misses) == r["n_false"]
        lines += [f"### {q}", f"**{target(r)} sessions** · {r['condition']}."]
        if len(misses):
            lines.append(table(["Decision", "End", "Regime and path", "Market context"],
                               [[x.decision, x.end, x.description,
                                 f"{x.context} [Fed · {x.archive_date[:7]}]({x.url})"]
                                for x in misses.itertuples()]))
        else:
            lines.append("No US misses observed. The cost of a miss is unknown.")
    return "\n\n".join(lines) + "\n"


def data_for_report():
    rows = load("odds_map").to_dict(orient="records")
    assert [r["rank"] for r in rows] == list(range(1, 21))
    by_id = {r["id"]: r for r in rows}
    failed = load("failure_paths").query("sample == 'discovery'")
    notes = load("failure_context")
    failed = failed.merge(notes, on=["id", "decision", "entry", "end", "market"], validate="one_to_one")
    assert len(failed) == len(notes) == 105
    spot = []
    comparison = load("odds_comparisons").set_index(["id", "sample"])
    for r in rows:
        if r["market"] == "DXY":
            cells = [anchor(r["id"]), r["direction"]]
            for role in ["AUD", "JPY"]:
                c = comparison.loc[r["id"], role]
                cells.extend(["up" if c.quote_sign == 1 else "down", picture(c), pts(c.lift_pp)])
            spot.append(cells)
    return dict(rows=rows, by_id=by_id, spot=spot, now=load("odds_now"),
                pairs=load("question_overlap").set_index(["first", "second"]),
                transitions=load("transition_support").set_index(["id", "prior_state"]),
                breakdown=load("lift_breakdown").set_index(["id", "pool"]),
                calendar=load("month_end").set_index("id"),
                transfer_dates=load("transfer_dates"), matching=load("matching").set_index("id"),
                support=load("neighbour_support").set_index("id"), members=load("neighbour_cells"),
                timing=load("turn_attribution"), challenges=load("redteam_b").set_index("id"),
                episodes=load("odds_episodes"), failures=failed)


if __name__ == "__main__":
    materials = data_for_report()
    (HERE / "leads_for_pm.md").write_text(front(materials))
    (HERE / "odds_map.md").write_text(full(materials))
