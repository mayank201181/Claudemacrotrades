"""Synthetic session, sign, coverage and uncertainty checks for C05 E3."""

import json
import math
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from scripts import freshness
from scripts.trendlabels import breadth as b

SEED = 20261215


@pytest.fixture(autouse=True)
def test_calendar(monkeypatch):
    # Synthetic symbols follow the generated FX calendar. Production instruments
    # retain the venue calendar used by the desk.
    actual = b.calendar_for
    monkeypatch.setattr(b, "calendar_for", lambda name: "FX" if name in set("ABCD") else actual(name))


def calendar(n=700):
    dates = [
        d for d in pd.bdate_range(pd.Timestamp(0), periods=n + 80) if freshness.is_session("FX", d.date())
    ]
    last = next(
        i for i in range(n, len(dates)) if dates[i].weekday() == 3 and (dates[i] - dates[i - 4]).days == 6
    )
    return pd.DatetimeIndex(dates[last - n + 1 : last + 1])


def stamp(dates, hour=17):
    return (
        dates[-1].tz_localize(ZoneInfo("America/New_York")).replace(hour=hour).tz_convert("UTC").isoformat()
    )


def path(dates, seed=SEED):
    x = np.random.default_rng(seed).standard_normal(len(dates)).cumsum()
    return pd.DataFrame({"close": np.exp(x / 100)}, index=dates)


def history(f, primary=1, short=1, mom=0):
    return [{"date": t.date(), "primary": primary, "short": short, "mom": mom} for t in f.index]


def run(frames, classes, dates, *, states=None, lag=None):
    if states is None:
        states = {s: history(f) for s, f in frames.items()}
    return b.build_breadth(
        frames, classes, stamp(dates), states=states, behind={s: 0 for s in frames} | (lag or {})
    )


def test_active_denominator_flat_and_missing_and_matched_change():
    dates = calendar(1350)
    frames = {"A": path(dates), "B": path(dates.delete(-6)), "C": path(dates)}
    states = {"A": history(frames["A"], -1), "B": history(frames["B"], 1, -1), "C": history(frames["C"], 0)}
    states["A"][-1]["primary"] = 1
    states["B"][-1]["primary"] = -1
    states["C"][-21]["primary"] = None
    row = run(frames, dict.fromkeys(frames, "equities"), dates, states=states)["breadth"]["equities"]
    assert row["n_members"] == row["n_fresh"] == 3 and not row["partial"]
    assert row["as_of"] == stamp(dates) and row["last_bar_date"] == dates[-1].date().isoformat()
    assert row["sessions_behind"] == 0 and row["prior_date"] == dates[-2].date().isoformat()
    assert (row["date_1w"], row["date_1m"]) == (dates[-6].date().isoformat(), dates[-21].date().isoformat())
    p, s = row["primary_up"], row["short_up"]
    assert p["share_pct"] == round(100 / 3, 2) and p["n"] == 3 and p["n_up"] == 1
    assert s["share_pct"] == round(200 / 3, 2) and s["n_up"] == 2
    assert p["n_1w"] == 2 and p["delta_1w_pp"] == 50  # B absent
    assert p["n_1m"] == 2 and p["delta_1m_pp"] == 0  # C unmeasured
    assert p["n5y"] == p["prior_n5y"] == 1260 - 2  # B and C missing at separate endpoints
    assert s["n5y"] == 1260 - 1
    assert p["prior_n"] == 3 and not p["prior_partial"]


def test_exact_tl1_turn_only_once_per_week_and_weekday_percentiles():
    dates = calendar(1350)
    frames = {s: path(dates) for s in "ABCD"}
    states = {s: history(f) for s, f in frames.items()}
    # Thursday read. A turned twice. B's state already existed on Friday.
    # C's move was with its trend. D turned against a falling short trend.
    states["A"][-4]["mom"] = states["A"][-2]["mom"] = -2
    for row in states["B"][-5:]:
        row["mom"] = -2
    states["C"][-1]["mom"] = 2
    states["D"][-1].update(short=-1, mom=2)
    row = run(frames, dict.fromkeys(frames, "rates"), dates, states=states)["breadth"]["rates"]
    m = row["turned_week"]
    assert m["n_turned"] == 2 and m["share_pct"] == 50
    assert m["n5y"] == sum(d.weekday() == dates[-1].weekday() for d in dates[-1261:-1])
    assert m["pct5y"] == 100 and m["prior_pct5y"] == 100
    assert m["delta_pctile_1d"] == 0


def test_point_in_time_ranks_and_weekday_warmup():
    dates = calendar(1350)
    frame = path(dates)
    states = history(frame, 1)
    states[-2]["primary"] = -1
    out = run({"A": frame}, {"A": "rates"}, dates, states={"A": states})
    p = out["breadth"]["rates"]["primary_up"]
    assert p["prior_pct5y"] == 0
    assert p["pct5y"] == p["delta_pctile_1d"] == round(100 * (1 + 0.5 * 1259) / 1260, 4)
    f = frame.tail(120)
    row = run({"A": f}, {"A": "equities"}, dates)["breadth"]["equities"]
    assert all(row[k]["pct5y"] is None and row[k]["prior_pct5y"] is None for k in b.METRICS)


def test_fixed_names_per_endpoint_and_prior_independent_of_today():
    dates = calendar()
    frames = {s: path(dates) for s in ("EURUSD", "USDJPY")}
    states = {s: history(f, 1 if s == "EURUSD" else -1) for s, f in frames.items()}

    def get(lag):
        return run(frames, dict.fromkeys(frames, "g10_fx"), dates, states=states, lag={"USDJPY": lag})[
            "breadth"
        ]["g10_fx"]["primary_up"]

    full, missing = get(0), get(1)
    assert missing["share_pct"] == 100 and full["share_pct"] == 50
    # The surviving member was also up historically. Adding a stale member
    # only to the history would manufacture an extreme percentile.
    assert missing["pct5y"] == full["pct5y"] == 50
    assert missing["n"] == 1 and missing["partial"] and not full["partial"]
    assert missing["prior_n"] == full["prior_n"] == 2
    assert missing["prior_pct5y"] == full["prior_pct5y"] == 50
    assert missing["delta_pctile_1d"] is None


@pytest.mark.parametrize("absent", [-5, -4, -2])
def test_week_incomplete_without_lead_in_or_any_expected_session(absent):
    dates = calendar()
    frames = {"EURUSD": path(dates.delete(absent)), "USDJPY": path(dates)}
    states = {s: history(f) for s, f in frames.items()}
    states["USDJPY"][-1]["mom"] = -2
    cls = run(frames, dict.fromkeys(frames, "g10_fx"), dates, states=states)["breadth"]["g10_fx"]
    turns = cls["turned_week"]
    assert cls["n_fresh"] == 2 and cls["partial"] and turns["partial"]
    assert turns["n_turned"] == turns["n"] == 1 and turns["share_pct"] == 100
    assert cls["short_up"]["n"] == 2 and not cls["short_up"]["partial"]


def test_scheduled_local_holiday_is_not_a_gap():
    days = pd.bdate_range(pd.Timestamp(0), periods=1200)
    sessions = [d for d in days if freshness.is_session("XNYS", d.date())]
    # A Friday-to-Tuesday transition with Monday closed on the exchange.
    cut = next(
        i
        for i in range(50, len(sessions))
        if sessions[i].weekday() == 1 and (sessions[i] - sessions[i - 1]).days == 4
    )
    dates = pd.DatetimeIndex(sessions[: cut + 1])
    f = path(dates)
    states = history(f)
    states[-1]["mom"] = -2
    row = run({"SPX": f}, {"SPX": "equities"}, dates, states={"SPX": states})["breadth"]["equities"]
    assert row["turned_week"]["n_turned"] == 1 and not row["partial"]


def test_warmup_missing_state_marks_class_partial():
    dates = calendar()
    f = path(dates[-35:])
    row = run({"EURUSD": f}, {"EURUSD": "g10_fx"}, dates, states={"EURUSD": history(f.tail(1), None)})[
        "breadth"
    ]["g10_fx"]
    assert row["n_fresh"] == 1 and row["partial"]
    assert row["primary_up"]["n"] == row["turned_week"]["n"] == 0
    assert row["primary_up"]["n5y"] == 0 and row["primary_up"]["share_pct"] is None


def test_tail_boundaries_do_not_round_into_false_events():
    n = next(n for n in range(252, 1261) if 94.995 < 100 * (95 * n // 100) / n < 95)
    below = 95 * n // 100
    x = pd.Series([0] * below + [2] * (n - below) + [1], index=calendar(n + 1))
    upper, _ = b._rank(x, n, False)
    lower, _ = b._rank(-x, n, False)
    assert round(upper, 2) == 95 and upper < 95
    assert round(lower, 2) == 5 and lower > 5


def test_exclusions_and_mixed_terminal_dates_do_not_mask_partial_coverage():
    dates = calendar()
    classes = {
        "A": "rates",
        "B": "rates",
        "C": "rates",
        "D": "rates",
        "TLT": "rates",
        "US5Y30Y": "rates",
        "EWZ": "equities",
        "GLD": "commodities",
        "MOVE": "equities",
        "X": "ratio",
        "DXY": "g10_fx",
    }
    frames = {s: path(dates) for s in classes if s != "D"}
    frames["C"] = frames["C"].iloc[:-1]
    out = run(frames, classes, dates, lag={"B": 1})
    row = out["breadth"]["rates"]
    assert row["n_members"] == 4 and row["n_fresh"] == row["primary_up"]["n"] == 1
    assert row["partial"] and row["short_up"]["prior_partial"]
    assert out["breadth"]["equities"]["n_members"] == out["breadth"]["commodities"]["n_members"] == 0
    assert out["breadth"]["g10_fx"]["n_members"] == 1
    assert out["strength"]["USD"]["n_pairs"] == 0


def test_entirely_stale_class_and_currency_do_not_report_changes():
    dates = calendar()
    f = path(dates[:-2])
    out = run({"EURUSD": f}, {"EURUSD": "g10_fx"}, dates, lag={"EURUSD": 2})
    row, usd = out["breadth"]["g10_fx"], out["strength"]["USD"]
    assert row["last_bar_date"] == usd["last_bar_date"] == dates[-3].date().isoformat()
    assert row["sessions_behind"] == usd["sessions_behind"] == 2
    assert row["n_fresh"] == 0 and row["partial"] and usd["partial"]
    for metric in b.METRICS:
        assert all(row[metric][k] is None for k in ("share_pct", "delta_1w_pp", "delta_1m_pp", "pct5y"))
    assert all(w["log_pct"] is w["z2y"] is None for w in usd["windows"].values())


def test_signed_log_composite_exact_prior_z_and_reciprocal_deduplication():
    dates = calendar()
    frames = {"EURUSD": path(dates), "USDJPY": path(dates, SEED + 1), "USDMXN": path(dates, SEED + 2)}
    frames["USDEUR"] = 1 / frames["EURUSD"]
    classes = dict.fromkeys(frames, "g10_fx") | {"USDMXN": "em_fx"}
    out = run(frames, classes, dates)["strength"]
    assert set(out) == {
        "USD",
        "EUR",
        "JPY",
        "GBP",
        "AUD",
        "NZD",
        "CAD",
        "CHF",
        "NOK",
        "SEK",
        "CNH",
        "KRW",
        "SGD",
        "INR",
    }
    assert out["USD"]["n_pairs"] == 3 and not out["USD"]["partial"]
    for h in (5, 20, 60):
        current = out["USD"]["windows"][str(h)]
        assert current["start"] == dates[-1 - h].date().isoformat()
        assert current["n"] == 3 and current["pairs"] == ["EURUSD", "USDJPY", "USDMXN"]
        samples = []
        for i in range(len(dates) - 505, len(dates)):
            components = [
                100 * sign * math.log(frames[s].close.iloc[i] / frames[s].close.iloc[i - h])
                for sign, s in [(-1, "EURUSD"), (1, "USDJPY"), (1, "USDMXN")]
            ]
            samples.append(sum(components) / 3)
        z = (samples[-1] - np.mean(samples[:-1])) / np.std(samples[:-1], ddof=1)
        assert current["log_pct"] == round(samples[-1], 6)
        assert current["z2y"] == round(z, 4) and current["n2y"] == 504
        assert current["stronger_pct"] == round(100 * sum(x > 0 for x in components) / 3, 2)
        assert out["EUR"]["windows"][str(h)]["log_pct"] == -round(components[0], 6)
        assert out["JPY"]["windows"][str(h)]["log_pct"] == -round(components[1], 6)


def test_missing_endpoints_never_stretch_lookback_or_mix_historical_peers():
    dates = calendar()
    eur = path(dates)
    jpy = path(dates.delete([-6, -101]), SEED + 1)
    both = run({"EURUSD": eur, "USDJPY": jpy}, {"EURUSD": "g10_fx", "USDJPY": "g10_fx"}, dates)
    eur_only = run({"EURUSD": eur}, {"EURUSD": "g10_fx"}, dates)
    usd = both["strength"]["USD"]
    assert usd["partial"] and usd["windows"]["5"] == eur_only["strength"]["USD"]["windows"]["5"]
    assert usd["windows"]["20"]["n"] == 2
    # Three of 504 past windows use one of the missing endpoints.
    assert usd["windows"]["20"]["n2y"] == 501
    assert both["strength"]["JPY"]["windows"]["5"]["log_pct"] is None
    assert both["breadth"]["g10_fx"]["primary_up"]["n_1w"] == 1


def test_no_forward_fill_zero_variance_or_recent_only_z():
    dates = calendar()
    flat = path(dates)
    flat["close"] = np.ones(len(dates))
    short = path(dates[-126:])
    missing = path(dates[:-1])
    out = run(
        {"EURUSD": flat, "USDKRW": short, "USDINR": missing},
        {"EURUSD": "g10_fx", "USDKRW": "asia_fx", "USDINR": "asia_fx"},
        dates,
    )
    assert out["strength"]["INR"]["sessions_behind"] == 1
    assert out["strength"]["INR"]["windows"]["5"]["n"] == 0
    assert out["strength"]["EUR"]["windows"]["60"]["log_pct"] == 0
    for s in ("EUR", "KRW"):
        assert all(w["z2y"] is None for w in out["strength"][s]["windows"].values())


def test_fx_calendar_and_cuts_across_daylight_savings():
    dates = calendar()
    for day in [dates[0], dates[len(dates) // 2]]:
        tape = path(pd.DatetimeIndex([day]))
        with pytest.raises(ValueError, match="Unfinished FX session"):
            b.build_breadth(
                {"EURUSD": tape},
                {"EURUSD": "g10_fx"},
                stamp(tape.index, 16),
                states={"EURUSD": history(tape)},
                behind={"EURUSD": 0},
            )
        fx = b._fx_days(pd.Timestamp(stamp(tape.index)).to_pydatetime())
        assert fx[-1] == day and all(freshness.is_session("FX", d.date()) for d in fx)


def test_empty_and_invalid_inputs_and_public_guard():
    dates = calendar()
    out = run({}, {}, dates)
    assert tuple(out["breadth"]) == b.CLASSES and len(out["strength"]) == 14
    for row in [*out["breadth"].values(), *out["strength"].values()]:
        assert row["last_bar_date"] is None and row["sessions_behind"] is None and row["partial"]
    f = path(dates)
    txt = json.dumps(run({"EURUSD": f}, {"EURUSD": "g10_fx"}, dates), allow_nan=False)
    for key in ("open", "high", "low", "close", "level", "history", "atr", "ma5"):
        assert f'"{key}":' not in txt
    with pytest.raises(ValueError, match="invalid session index"):
        run({"A": f.iloc[::-1]}, {"A": "equities"}, dates)
    with pytest.raises(ValueError, match="TL1 sessions"):
        run({"A": f}, {"A": "equities"}, dates, states={"A": history(f.iloc[:-1])})
    with pytest.raises(ValueError, match="invalid TL1 state"):
        run({"A": f}, {"A": "equities"}, dates, states={"A": history(f, short=0)})


def test_onshore_close_on_a_global_fx_closure_is_left_out():
    # USDTWD traded on 25 Dec 2026, a Taiwan session with no common FX session. It stopped the whole summary.
    dates = pd.DatetimeIndex(
        [d for d in pd.bdate_range(end="2026-12-24", periods=700) if freshness.is_session("FX", d.date())]
    )
    closed = [pd.Timestamp("2026-01-01"), pd.Timestamp("2026-12-25")]
    classes = {"USDTWD": "asia_fx", "USDSGD": "asia_fx"}
    plain = {s: path(dates, seed) for seed, s in enumerate(classes)}
    tape = plain["USDTWD"]
    extra = pd.concat([tape, pd.DataFrame({"close": 9.0}, index=closed)]).sort_index()
    clean, local = (
        b.build_breadth(
            {**plain, "USDTWD": f},
            classes,
            "2026-12-26T02:00:00+00:00",
            states={"USDTWD": history(f), "USDSGD": history(plain["USDSGD"])},
            behind=dict.fromkeys(classes, 0),
        )
        for f in (tape, extra)
    )
    assert clean == local
    assert local["breadth"]["asia_fx"]["last_bar_date"] == "2026-12-24"
    assert local["breadth"]["asia_fx"]["n_fresh"] == 2
