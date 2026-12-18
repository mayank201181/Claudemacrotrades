"""The 20 C09 decisions. Only signed assessments, close flags and frozen samples enter here."""
from __future__ import annotations

import calendar
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta

DAY = timedelta(days=1)
CUT = date(2026, 12, 16)
FIRST_END = date(2026, 11, 30)
ORDER = ("fresh", "continuing", "cooldown", "unknown", "inactive")

# Keep empty columns even on a day with no active questions or no usable second legs.
STAMP = ["instrument", "date", "available", "age_days", "age_sessions", "before_cut", "stale"]
LEG = ["series", "signal_id", "required_side", "reference_end", "latest_assessment",
       "reference_age_days", "release_age_days", "latest_quality_flag", "latest_turn", "latest_side",
       "reports", "in_window", "qualifying_turn", "qualifying_quality_flag", "qualifying_age_days",
       "opposite_since", "opposite_in_window", "stale"]
COLUMNS = (["id", "rank", "grade", "as_of", "partial_month", "switched_on", "status", "market",
            "direction", "horizon_sessions", "condition", "reason", "coverage_detail",
            "later_opposite_turn", "latest_turn_still_opposite", "analogue", "analogue_n",
            "analogue_hits", "analogue_share", "analogue_matched", "analogue_lift_pp",
            "run_month_number", "analogue_runs", "analogue_runs_reaching_age", "analogue_prior_open",
            "analogue_current_run", "spx_trend", "fed_phase", "vix_regime", "vix_date", "cell",
            "prior_month_end", "prior_active", "prior_releases_met", "releases_met", "prior_state_met",
            "run_start", "previous_retained_onset", "spacing_days", "days_from_previous_onset",
            "prior_day_phase", "state", "state_met", "earliest_release", "latest_release",
            "min_assessments"]
           + [f"{name}_{k}" for name in ("target", "state") for k in STAMP]
           + [f"leg{num}_{k}" for num in (1, 2) for k in LEG]
           + ["leg1_release_status", "leg1_release_method", "leg1_saved_report_sign",
              "leg2_release_status", "leg2_release_method"])


@dataclass(frozen=True)
class Report:
    signal: str
    month: date
    available: date
    direction: int
    eligible: int
    status: str = ""
    method: str = ""
    saved_sign: str = ""

    def __post_init__(self):
        if (self.month.day != 1 or self.available.replace(day=1) <= self.month
                or self.direction not in (-1, 0, 1) or self.eligible not in (0, 1)
                or self.status not in ("", "archive", "calendar", "market", "unverified", "absent")
                or self.saved_sign not in ("", "-1", "0", "1")
                or (self.method and not self.method.replace("_", "").isalnum())):
            raise ValueError("Invalid release clock")


def age(day, stamp):
    return (day - stamp).days if stamp else None


def stamp(symbol, trade, available, day, sessions):
    trade = date.fromisoformat(trade) if trade else None
    stale = (not trade or trade < sessions[-2] or not available or available > day)
    return {"instrument": symbol, "date": trade, "available": available, "age_days": age(day, trade),
            "age_sessions": len(sessions) - bisect_right(sessions, trade) if trade else None,
            "before_cut": bool(trade and trade < day), "stale": stale}


def state(q, market):
    name = q["state"]
    if name == "all":
        return True, None
    if name == "slope_pos":
        return market[name], "US10Y minus US2Y"
    if name == "above_ma":
        return market[q["market"] + "_above_ma"], q["market"]
    if name == "bear":
        bull = market["bull"]
        return (not bull if bull is not None else None), "SPX"
    return market[name], "SPX"


def leg(tape, name, side, day, first, last):
    """Include neutral assessments in coverage. A later reversal never erases a turn."""
    seen = [r for r in tape if r.available <= day]
    window = [r for r in seen if first <= r.available <= last]
    latest = seen[-1] if seen else None
    ref = latest.month if latest else None
    if ref:
        ref = ref.replace(day=calendar.monthrange(ref.year, ref.month)[1])
    when = latest.available if latest else None
    turn = next((r for r in reversed(seen) if r.direction), None)
    hit = next((r for r in reversed(window) if r.direction == side), None)

    def reverse(before):
        return next((r.available for r in reversed(seen) if hit and hit.available < r.available <= before
                     and r.direction == -side), None)

    return {"series": name, "signal_id": tape[0].signal, "required_side": side, "reference_end": ref,
            "latest_assessment": when, "reference_age_days": age(day, ref), "release_age_days": age(day, when),
            "latest_quality_flag": bool(latest.eligible) if latest else None,
            "latest_turn": turn and turn.available, "latest_side": turn.direction if turn else 0,
            "reports": len(window), "in_window": bool(hit), "qualifying_turn": hit and hit.available,
            "qualifying_quality_flag": bool(hit.eligible) if hit else None,
            "qualifying_age_days": age(day, hit and hit.available), "opposite_since": reverse(day),
            "opposite_in_window": reverse(last), "stale": not latest or age(day, when) > 62 or age(day, ref) > 125,
            "release_status": (hit.status or "unverified") if hit else "no_turn",
            "release_method": hit.method if hit else "", "saved_report_sign": hit.saved_sign if hit else ""}


def coverage_detail(legs, minimum, day):
    # The reasons in the original coverage audit are specific to those dated gaps.
    for x in legs:
        name = x["series"]
        if x["stale"] and name in ("EMPLOYMENT_HISTORY_USA", "ORDERS_HISTORY_USA"):
            when, ref = x["latest_assessment"], x["reference_end"]
            if when:
                return (f"The subindex archive ends with {ref:%B %Y}, dated {when.day} {when:%B}. "
                        "Newer headline and prices data cannot fill the missing subindex.")
        if day == CUT and name in ("claims", "continuing") and x["reports"] == 4:
            return ("Fresh weekly releases exist. Missing September and October 2025 bases break the seven-month "
                    "growth history again in 2026. Only four assessments fit.")
        if day == CUT and name == "sahm" and x["reports"] == 6:
            return ("October 2025 is missing from the Sahm series. The seventh assessment, published 4 December, "
                    "is too recent for the 30-day minimum.")
    return " ".join(f"{x['series']} has {x['reports']} of {minimum} required assessments."
                    for x in legs if x["reports"] < minimum)


def analogue(sample, start, day):
    number = (day.year - start.year) * 12 + day.month - start.month + 1
    maxima = [int(n) for n in sample["max_ages"].split()]
    label = sample["status"]
    return dict(analogue="fresh episodes" if label == "fresh" else label + " months",
                **{"analogue_" + k: sample[k] for k in ("n", "hits", "share", "matched", "lift_pp")},
                run_month_number=number, analogue_runs=len(maxima),
                analogue_runs_reaching_age=sum(m >= number for m in maxima),
                analogue_prior_open=sample["prior_open"],
                analogue_current_run=sample["in_open_run"] if start <= FIRST_END else 0)


def observe(q, days, sessions, markets, tapes, samples, partial):
    lo, hi = int(q["from_days"]), int(q["to_days"])
    minimum, spacing = (5 if hi == 180 else 7), max(270, hi - lo)
    inputs = [(tapes[q["signal"]], q["series"], int(q["side"]))]
    if q["confirm"]:
        inputs.append((tapes[q["confirm"]], q["second"], int(q["side2"])))

    def assess(day):
        legs = [leg(t, name, side, day, day - hi * DAY, day - lo * DAY) for t, name, side in inputs]
        met = all(x["reports"] >= minimum and x["in_window"] for x in legs)
        flag, symbol = state(q, markets[day])
        return legs, met, flag, symbol

    # Start at the last sealed October decision. Only *completed* month-ends
    # advance the retained onset. Yesterday's provisional reading never does.
    onset = date.fromisoformat(q["retained_onset"])
    run = date.fromisoformat(q["open_run"]) if q["open_run"] else None
    for prior in days[:-1]:
        _, prior_met, prior_flag, _ = assess(prior)
        if not (prior_met and prior_flag):
            run = None
        elif not run:
            run = prior
            if (prior - onset).days > spacing:
                onset = prior

    day = days[-1]
    market = markets[day]
    legs, met, flag, symbol = assess(day)
    problems, absent = [], []
    details = {}
    for i, x in enumerate(legs, 1):
        if i == 2:
            x.pop("saved_report_sign")
        details.update({f"leg{i}_{k}": v for k, v in x.items()})
        if x["stale"]:
            n = x["release_age_days"]
            problems.append(f"leg {i} stale by {n} days since assessment" if n is not None
                            else f"leg {i} no assessment")
        if x["reports"] < minimum:
            problems.append(f"leg {i} too few assessments")
        elif not x["in_window"]:
            absent.append(f"leg {i} turn absent")

    def daily(label, instrument):
        slope = instrument == "US10Y minus US2Y"
        trade = market["slope_close" if slope else instrument]
        available = date.fromisoformat(trade) + (DAY if slope else 0 * DAY) if trade else None
        data = stamp(instrument, trade, available, day, sessions)
        details.update({label + "_" + k: v for k, v in data.items()})
        if data["stale"]:
            title = "state input" if label == "state" else label
            problems.append(f"{title} stale by {data['age_days']} days" if trade else f"{title} unobserved")
        return data["stale"]

    daily("target", q["market"])
    stale = symbol and daily("state", symbol)
    if flag is None:
        problems.append("state unobserved")
    elif not flag:
        absent.append("state absent")
    if not market["prior_day_phase"]:
        problems.append("phase unobserved")

    if problems:
        status, reason = "unknown", ", ".join(problems)
    elif absent:
        status, reason = "inactive", ", ".join(absent)
    elif run:
        status, reason = "continuing", "also active at previous month-end"
    elif (day - onset).days <= spacing:
        status, reason = "cooldown", "new run too close to previous retained onset"
    else:
        status = "fresh"
        reason = ("state switched on with releases already in the window" if prior_met and prior_flag is False
                  else "new run after spacing requirement")

    active = status in ORDER[:3]
    start = (run or day) if active else None
    if active:
        details.update(analogue(samples[q["id"], status], start, day))

    def context(key, high, low):
        val = market[key]
        return "unknown" if val is None else high if val else low

    return dict({k: q[k] for k in ("id", "rank", "grade", "cell", "market", "direction",
                                    "horizon_sessions", "condition", "state")},
                as_of=day, partial_month=partial, switched_on=None if problems else active,
                status=status, reason=reason,
                coverage_detail=coverage_detail(legs, minimum, day) if problems else "",
                later_opposite_turn=any(x["opposite_since"] for x in legs),
                latest_turn_still_opposite=any(x["in_window"] and x["latest_side"] == -x["required_side"]
                                               for x in legs),
                spx_trend=context("bull", "bull", "bear"), fed_phase=market["fed_phase"],
                vix_regime=context("vix_high", "high_vix", "low_vix"), vix_date=market["VIX"],
                prior_month_end=prior, prior_active=bool(run), prior_releases_met=prior_met,
                releases_met=met, prior_state_met=prior_flag, run_start=start,
                previous_retained_onset=onset, spacing_days=spacing, days_from_previous_onset=age(day, onset),
                prior_day_phase=market["prior_day_phase"], state_met=None if stale else flag,
                earliest_release=day - hi * DAY, latest_release=day - lo * DAY,
                min_assessments=minimum, **details)
