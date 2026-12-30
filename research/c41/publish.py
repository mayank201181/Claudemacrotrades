"""Publish the dated review, never a live quote or a recommendation."""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from config import (ASOF, CUTS, END, FOCUS, HERE, LABEL, NY, SIDES, csv, emit, read)
from intraday import endpoints, oanda, yahoo
from releases import effective, fed_calendar, next_calendar, next_meetings, positions, raw_calendar, zq
from tapes import Tape


def num(a):
    return None if pd.isna(a) else round(float(a), 8)


def ledger_table():
    return pd.read_csv(HERE / "tests.csv", low_memory=False).set_index("test", verify_integrity=True)


def release_card(tests, detail, side):
    release = detail["release"]
    tag = release + "_" + side
    test_id = f"USDJPY/{tag}/close/5/fade"
    r = tests.loc[test_id]
    t = tests.loc[f"USDJPY/{tag}/pre/5/touch"]
    u = tests.loc[f"USDJPY/{tag}/pre/10/touch"]
    w = tests.loc[f"USDJPY/{tag}/close/5/kept"]
    description = (f"retained {r.kept:.0%} of its first-day move" if r.kept <= 1 else
                   f"extended its first-day move to {r.kept:.0%} of the original size")
    message = (f"Over the next five sessions USDJPY {description} across {int(r.n)} dates "
               f"and revisited the pre-release level on {int(t.hits)} of {int(t.n)} measured paths.")
    if t.n == 0 or r.n == 0:
        message = "There are too few paired observations for both comparisons."
    return {**detail, "name": LABEL[release], "side": side, "market": "USDJPY",
            "gap_at_least": CUTS[release], "unit": "thousand jobs" if release == "NFP" else
            "index points" if release.startswith("ISM") else "percentage points m/m",
            "cases": int(r.n), "share_kept_5": num(r.kept), "matched_kept_5": num(r.base_kept),
            "reversal_5": num(r.rate), "matched_reversal_5": num(r.matched),
            "early_cases": int(r.early_n), "early_kept_5": num(r.early_kept),
            "late_cases": int(r.late_n), "late_kept_5": num(r.late_kept),
            "touch_cases_5": int(t.n), "touch_5": num(t.rate), "touch_hits_5": int(t.hits),
            "matched_touch_5": num(t.matched), "walk_5": num(t.walk),
            "touch_cases_10": int(u.n), "touch_10": num(u.rate), "median_day_if_touched_5": num(t.median_day),
            "grade": r.grade, "grade_test": test_id, "share_grade": w.grade, "touch_grade": t.grade,
            "q": num(r.q), "share_q": num(w.q), "touch_q": num(t.q), "sentence": message}


def c33_clock(days):
    """Recreate only the standalone first-hour direction on C33's calendar.

    An OANDA minute pair can establish the first-hour sign even when the
    daily data source differs. Such a pair never enters the C41 paths.
    """
    minute = pd.to_datetime(days.date + " " + days.time_utc, utc=True).astype("int64").to_numpy() // 60_000_000_000
    start, end = endpoints(oanda("USDJPY"), minute, 1)
    source = np.full(len(days), "OANDA_M1", dtype=object)
    for step in (5, 60):
        a, b = endpoints(yahoo("USDJPY", step), minute, step)
        replace = ~np.isfinite(start + end) & np.isfinite(a + b)
        start[replace], end[replace], source[replace] = a[replace], b[replace], "Yahoo_" + str(step)
    assert np.isfinite(start + end).all()
    return days[["date"]].assign(hour_sign=np.sign(end - start), hour_source=source)


def c33_comparison():
    # Rebuild the original direction on its paired calendar only. Its 2020-04-03
    # control failure is not propagated to the new event samples.
    data = pd.read_csv(HERE / "moves.csv.gz", usecols=["market", "date", "side", "h", "first_z", "after_z", "cost_z", "control_n"])
    calendar = read("c33", "events.csv")
    days = set(calendar.loc[calendar.kind == 4, "date"]) - {"2020-04-03"}
    weak = data[(data.market == "USDJPY") & (data.side == "NFP_below") & (data.h == 5)]
    cases = c33_clock(calendar[calendar.kind == 4]).merge(weak, on="date", how="left", validate="one_to_one")
    cases["c33_paired"] = cases.date.isin(days)
    cases["c41_paired"] = cases.control_n.gt(0)
    cases["gross_z"] = -np.sign(cases.first_z) * cases.after_z
    cases["net_z"] = cases.gross_z - cases.cost_z
    csv(cases, "audit/c33_dates.csv")
    actual = cases[cases.c33_paired & cases.after_z.notna()]
    ref = read("c33", "late.csv")
    rows = []
    for era in ("early", "late"):
        v = actual[(actual.date < "2019") == (era == "early")]
        r = ref[(ref.kind == 4) & (ref.market == "USDJPY") & (ref.period == era)].iloc[0]
        following = v.after_z < 0
        falling = v.first_z < 0
        reversed_day = v.after_z * v.first_z < 0
        gross = -np.sign(v.first_z) * v.after_z
        rows.append(dict(era=era, original_n=r.n, original_falls=round(r.n * r.late_hit), n=len(v),
                         fell_in_hour=(v.hour_sign < 0).sum(), fell_on_day=falling.sum(), fell_after_close=following.sum(),
                         both_fell=(falling & following).sum(), both_rose=((v.first_z > 0) & (v.after_z > 0)).sum(),
                         down_then_up=(falling & (v.after_z > 0)).sum(), up_then_down=((v.first_z > 0) & following).sum(),
                         reversed=reversed_day.sum(), kept=1-gross.sum()/v.first_z.abs().sum(),
                         gross_z=gross.mean(), cost_z=v.cost_z.mean(), net_z=(gross - v.cost_z).mean(),
                         dates="|".join(v.date), missing="|".join(sorted(d for d in days - set(actual.date)
                                                                          if (d < "2019") == (era == "early")))))
    return pd.DataFrame(rows)


def state_today():
    """As of the last complete session, no conditional forecast for a future print."""
    tape = Tape.load("USDJPY")
    dx = pd.Series(tape.increment, index=tape.data.index)
    vol = dx.pow(2).rolling(21).mean() ** .5
    median = vol.iloc[-253:-1].median()
    as_of = pd.DatetimeIndex([END])
    when = next_meetings(as_of, fed_calendar()).iloc[0]
    pos = positions(as_of).iloc[0]
    q = zq("ZQF27.CBT")
    rates = effective()
    # The next meeting is in January. A separate dated contract is available
    # now. This current proxy never fills a historical print or feeds a test.
    meet = when.meeting
    implied = (100 - q.iloc[-1] - rates.iloc[-1]) * 100 * meet.days_in_month / (meet.days_in_month - meet.day)
    recent = zq("ZQ=F").loc["2026-12-01":]
    joint = pd.concat([recent, zq("ZQZ26.CBT").rename("dated")], axis=1, join="inner").dropna()
    return {"cutoff": ASOF.isoformat(), "next_scheduled_fomc": str(meet.date()),
            "sessions": int(when.sessions_to_fed), "january_zq_date": str(q.index[-1].date()),
            "effr_through": str(rates.index[-1].date()), "rough_next_meeting_bp": num(implied),
            "pricing_limit": "Flat EFFR through the decision and only four post-decision calendar days. The estimate is sensitive to basis.",
            "dec_contract_overlap": len(joint), "dec_contract_equal_closes": int(np.isclose(joint.iloc[:, 0], joint.iloc[:, 1], atol=1e-5, rtol=0).sum()),
            "yen_cftc_asof": str(pos["cot_asof"]), "yen_cftc_release": str(pos.cot_release),
            "yen_position": "short" if pos.cot_yen_short == True else "long" if pos.cot_yen_long == True else "unknown",
            "usd_jpy_last_session": str(dx.index[-1].date()), "usd_jpy_21_session_direction": "up" if dx.iloc[-21:].sum() > 0 else "down",
            "vol_over_trailing_median": num(vol.iloc[-1] / median)}


def main():
    tests = ledger_table()
    _, tv = raw_calendar()
    calendar = next_calendar(tv)
    dates = pd.DatetimeIndex([pd.Timestamp(row["scheduled_utc"]).tz_convert(NY).date() for row in calendar])
    schedule = fed_calendar()
    upcoming = next_meetings(dates, schedule[schedule.known <= END])
    for detail, f in zip(calendar, upcoming.itertuples()):
        detail.update(next_scheduled_fomc=str(f.meeting.date()), us_sessions_to_fomc=int(f.sessions_to_fed),
                      fed_within_ten=bool(f.sessions_to_fed <= 10))
    cards = [release_card(tests, detail, side) for detail in calendar for side in ("above", "below")]
    emit(cards, "release_cards.json")
    pce = [release_card(tests, {"release": "PCE", "scheduled_utc": None}, side) for side in ("above", "below")]
    emit({"as_of": ASOF.isoformat(), "status": "Closed historical snapshot through the last pre-Christmas session",
          "current": state_today(), "window": ["2027-01-05", "2027-01-15"], "calendar": calendar,
          "scheduled_times": "Calendar edition of 26 December 2026. Survey forecasts are provisional and can change.",
          "not_in_window": {"note": "No core PCE in the specified dates. Historical comparison only.", "sides": pce},
          "grade_basis": "Grade of the USDJPY post-close reversal frequency on that side. The share and touch have separate grades.",
          "calendar_snapshot": "2026-12-26",
          "sources": ["audit/release_and_hour_sources.csv", "audit/market_receipts.csv",
                      "audit/cot_releases.csv", "audit/options_receipts.csv", "tests.csv"],
          "today_has_print": False}, "today.json")
    csv(c33_comparison(), "audit/c33_replication.csv")
    primary = tests.loc["USDJPY/new/close/5/fade"]
    headline = (f"Over five sessions after a US data surprise, USDJPY moved against its first day on {int(primary.hits)} of "
                f"{int(primary.n)} dates ({primary.rate:.1%} versus {primary.matched:.1%} on matched ordinary days). "
                f"By the fifth close it retained {primary.kept:.0%} of the initial move overall and {primary.late_kept:.0%} since 2019.")
    caveat = ("The original weak-payroll observation was selected after inspection. C33 dates are excluded here. "
              "Archived surveys begin in 2007 and most lack a verifiable pre-release capture.")
    reason = (f"The {100*primary.edge:+.1f} percentage point gap was consistent with chance "
              f"(shift p = {primary.p:.3f}, adjusted p = {primary.q:.3f}). "
              f"Since 2019 the gap was {100*primary.late_edge:+.1f} points.")
    emit(dict(topic="C41 | After a US data surprise", headline=headline, n=int(primary.n),
              base_rate=num(primary.matched), caveat=caveat, assets=["USDJPY"],
              as_of=str(END.date()), grade=primary.grade, why_rejected=None if primary.grade == "A" else reason),
         "codex_research.json")


if __name__ == "__main__":
    main()
