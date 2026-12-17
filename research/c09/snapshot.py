"""As-of conditions, using only US input clocks and states. No future path or horizon test."""
from __future__ import annotations

import numpy as np
import pandas as pd

from calendars import CUT, DAY, phase
from detail import definition, first_entries, release_windows
from panels_b import calculate_state, decisions, family, series, state_symbol
from signals import FIRST, WINDOWS
from evidence import load, save
from run_history import HERE, at_cut, read_histories
from release_evidence import cut_notes, rows as release_rows
from cut_coverage import explain


def iso(value):
    return value.date().isoformat() if pd.notna(value) else ""


def age_days(asof, value):
    return (asof - value).days if pd.notna(value) else np.nan


def monthly_stale(available, month_end, asof):
    return (pd.isna(available) or pd.isna(month_end)
            or (asof - available).days > 62 or (asof - month_end).days > 125)


def daily_stamp(symbol, trade, available, sessions, label):
    age = int((sessions > trade).sum()) if pd.notna(trade) else np.nan
    asof = sessions[-1]
    stale = pd.isna(trade) or trade < sessions[-2] or pd.isna(available) or available > asof
    data = {label + "_" + k: v for k, v in {
        "instrument": symbol, "date": iso(trade), "available": iso(available),
        "age_days": age_days(asof, trade), "age_sessions": age,
        "before_cut": bool(pd.notna(trade) and trade < asof), "stale": stale,
    }.items()}
    return data, stale


def state_input(d, sessions):
    asof = sessions[-1]
    kind = family(d.state)
    if kind == "all":
        return {}, False
    if kind in ("rv", "ma", "spx"):
        symbol = "SPX" if kind == "spx" else d.target.instrument
        last = series(symbol, d.start, asof).last_valid_index()
        return daily_stamp(symbol, last, last, sessions, "state")
    if kind == "slope":
        pair = (series("US10Y", d.start, asof) - series("US2Y", d.start, asof)).dropna()
        releases = np.maximum.accumulate(
            (pair.index + pd.to_timedelta(np.where(pair.index.year < 1990, 14, 1), unit="D")).values)
        j = np.searchsorted(releases, asof.to_datetime64(), side="right") - 1
        dt = pair.index[j] if j >= 0 else pd.NaT
        pub = pd.Timestamp(releases[j]) if j >= 0 else pd.NaT
        return daily_stamp("US10Y minus US2Y", dt, pub, sessions, "state")
    raise ValueError(f"Unmapped state on sealed list {d.state}")


def leg(signal, side, window, dates, number):
    ok, in_window, relevant, n = release_windows(signal, side, window, dates)
    asof = dates[-1]
    clock = signal.clock.loc[signal.clock.available <= asof]
    last = clock.iloc[-1] if len(clock) else None
    available = last.available if last is not None else pd.NaT
    month_end = last.month + pd.offsets.MonthEnd(0) if last is not None else pd.NaT
    turns = clock.loc[clock.direction != 0]
    recent = turns.iloc[-1] if len(turns) else None
    opposite = turns.loc[turns.direction == -side, "available"].max()
    latest_admitted = asof - WINDOWS[window][0] * DAY
    inside = turns.loc[(turns.direction == -side) & (turns.available <= latest_admitted), "available"].max()
    assigned = clock.loc[clock.available == relevant[-1]]
    assert len(assigned) == int(in_window[-1])
    stale = monthly_stale(available, month_end, asof)
    detail = {
        "series": signal.name, "signal_id": signal.id, "required_side": side,
        "reference_end": iso(month_end), "latest_assessment": iso(available),
        "reference_age_days": age_days(asof, month_end), "release_age_days": age_days(asof, available),
        "latest_quality_flag": bool(last.eligible) if last is not None else None,
        "latest_turn": iso(recent.available) if recent is not None else "",
        "latest_side": int(recent.direction) if recent is not None else 0,
        "reports": int(n[-1]), "in_window": bool(in_window[-1]), "qualifying_turn": iso(relevant[-1]),
        "qualifying_quality_flag": bool(assigned.iloc[0].eligible) if len(assigned) else None,
        "qualifying_age_days": age_days(asof, relevant[-1]),
        "opposite_since": iso(opposite) if in_window[-1] and opposite > relevant[-1] else "",
        "opposite_in_window": iso(inside) if in_window[-1] and inside > relevant[-1] else "",
        "stale": stale,
    }
    return ok, in_window, {f"leg{number}_{k}": v for k, v in detail.items()}, stale


def category(active, onset, unknown):
    if unknown:
        return "unknown"
    if not active[-1]:
        return "inactive"
    if onset[-1]:
        return "fresh"
    return "continuing" if active[-2] else "cooldown"


def historical_sample(status, challenged):
    # Continuations and early recurrences are descriptive, overlapping month counts.
    if status == "fresh":
        return dict(analogue="fresh episodes", analogue_n=challenged.n, analogue_hits=challenged.hits,
                    analogue_share=challenged.fresh_share, analogue_matched=challenged.fresh_matched,
                    analogue_lift_pp=challenged.lift_pp)
    if status in ("continuing", "cooldown"):
        return dict(analogue=status + " months", **{
            "analogue_" + k: challenged[status + "_" + k] for k in ("n", "hits", "share", "matched", "lift_pp")})
    return dict(analogue="")


def context(asof):
    """Read each backdrop separately. Unknown backdrops never invent a new split."""
    dates = pd.DatetimeIndex([asof])
    def state_in(names):
        for name in names:
            if calculate_state(name, "USA", dates, FIRST, asof)[0] == 1:
                return name
        return "unknown"
    return dict(spx_trend=state_in(("bull", "bear")),
                fed_phase=state_in(("hiking", "cutting", "pause")),
                vix_regime=state_in(("high_vix", "low_vix")),
                vix_date=iso(series("VIX", FIRST, asof).last_valid_index()))


def observe(row, challenged):
    d = definition(int(row.cell))
    assert d.target.economy == "USA" and d.target.mode == "forward"
    assert d.target.instrument == row.market and d.target.horizon == row.horizon_sessions
    sessions = series("SPX", d.start, CUT).index
    asof = sessions[-1]
    past = decisions(d.start, asof)
    assert asof == CUT and past[-1] < asof
    dates = past.append(pd.DatetimeIndex([asof]))
    current_phase = phase("USA", dates[-1:])[0]
    lo, hi, minimum = WINDOWS[d.window]
    details, problems, absent = {}, [], []
    triggers = np.ones(len(dates), dtype=bool)
    for i, (signal, side) in enumerate(d.legs, start=1):
        ok, flag, data, stale = leg(signal, side, d.window, dates, i)
        details.update(data)
        triggers &= ok & flag
        if stale:
            days = data[f"leg{i}_release_age_days"]
            problems.append(f"leg {i} stale by {days} days since assessment" if pd.notna(days)
                            else f"leg {i} no assessment")
        if not ok[-1]:
            problems.append(f"leg {i} too few assessments")
        elif not flag[-1]:
            absent.append(f"leg {i} turn absent")
    ticker = d.target.instrument
    target_stamp = series(ticker, d.start, asof).last_valid_index()
    target, stale = daily_stamp(ticker, target_stamp, target_stamp, sessions, "target")
    if stale:
        problems.append(f"target stale by {target['target_age_days']} days")
    st, st_stale = state_input(d, sessions)
    flag = calculate_state(d.state, state_symbol(d.state, ticker), dates, d.start, asof)
    if st_stale:
        problems.append(f"state input stale by {st['state_age_days']} days")
    if flag[-1] < 0:
        problems.append("state unobserved")
    elif flag[-1] == 0:
        absent.append("state absent")
    if not current_phase:
        problems.append("phase unobserved")

    active = triggers & (flag == 1)
    onset = first_entries(dates, active, d.spacing)
    status = category(active, onset, problems)
    previous = dates[:-1][onset[:-1]]
    last = previous[-1] if len(previous) else pd.NaT
    run = pd.NaT
    if status in ("continuing", "fresh", "cooldown"):
        gaps = np.flatnonzero(~active)
        run = dates[gaps[-1] + 1 if len(gaps) else 0]
    new = ("state switched on with releases already in the window"
           if triggers[-2] and flag[-2] == 0 else "new run after spacing requirement")
    reason = ", ".join(problems or absent) or {
        "fresh": new, "continuing": "also active at previous month-end",
        "cooldown": "new run too close to previous retained onset",
    }[status]
    reversal = any(value for k, value in details.items() if k.endswith("_opposite_since"))
    still_opposite = any(details[f"leg{i}_in_window"] and details[f"leg{i}_latest_side"] == -side
                         for i, (_, side) in enumerate(d.legs, start=1))
    assert not still_opposite or reversal
    return dict(as_of=iso(asof), partial_month=True, id=row.id, rank=row.rank, grade=row.grade,
                status=status, switched_on=bool(active[-1]) if not problems else None, reason=reason,
                market=row.market, direction=row.direction, horizon_sessions=row.horizon_sessions,
                condition=row.condition, later_opposite_turn=reversal, latest_turn_still_opposite=still_opposite,
                **historical_sample(status, challenged),
                **context(asof),
                cell=row.cell, prior_month_end=iso(past[-1]), prior_active=bool(active[-2]),
                prior_releases_met=bool(triggers[-2]), releases_met=bool(triggers[-1]),
                prior_state_met=bool(flag[-2]) if flag[-2] >= 0 else None,
                run_start=iso(run), previous_retained_onset=iso(last),
                spacing_days=d.spacing, days_from_previous_onset=age_days(asof, last),
                prior_day_phase=current_phase, state=d.state,
                state_met=bool(flag[-1]) if flag[-1] >= 0 and not st_stale else None,
                earliest_release=iso(asof - hi * DAY), latest_release=iso(asof - lo * DAY),
                min_assessments=minimum, **target, **st, **details)


def snapshot(odds, red):
    rows = [observe(r, red.loc[r.id]) for r in odds.itertuples(index=False)]
    # Only annotate the completed status. The historical sample may contain
    # overlapping months in the same run and cannot influence today's flag.
    histories = read_histories(HERE/"flag_history.csv.gz")
    assert set(histories) == {r["id"] for r in rows}
    releases = list(release_rows("release_evidence"))
    dated = pd.read_csv(HERE/"survey_history.csv.gz", dtype=str, keep_default_na=False)
    saved = dated[(dated.source == "saved_ALFRED") & (dated.cut_uses == "1")].set_index("id")
    assert saved.index.is_unique and set(saved.index) == {"Q01", "Q11", "Q13"}
    for r in rows:
        r["coverage_detail"] = explain(r)
        r.update(at_cut(r, histories[r["id"]]))
        r.update(cut_notes(releases, r))
        if r["id"] in saved.index:
            review = saved.loc[r["id"]]
            assert review.scheduled == r["leg1_qualifying_turn"]
            assert review.sealed_sign == str(r["leg1_required_side"])
            r["leg1_saved_report_sign"] = review.possible
        else:
            r["leg1_saved_report_sign"] = ""
    table = pd.DataFrame(rows)
    order = ["fresh", "continuing", "cooldown", "unknown", "inactive"]
    first = ("id rank grade as_of partial_month switched_on status market direction horizon_sessions "
             "condition reason coverage_detail later_opposite_turn latest_turn_still_opposite analogue analogue_n analogue_hits analogue_share "
             "analogue_matched analogue_lift_pp run_month_number analogue_runs analogue_runs_reaching_age "
             "analogue_prior_open analogue_current_run").split()
    notes = [k for k in table if k.endswith(("_release_status", "_release_method", "_saved_report_sign"))]
    table = table.reindex(columns=first + [k for k in table if k not in first+notes] + notes)
    return (table.assign(idx=table.status.map(order.index))
            .sort_values(["idx", "rank"]).drop(columns="idx").reset_index(drop=True))


if __name__ == "__main__":
    now = snapshot(load("odds_map"), load("redteam_b").set_index("id"))
    save(now, "odds_now")
    print(now.groupby("status").size().to_dict())
