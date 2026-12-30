"""Offline tests for timing, sample construction, control leakage and randomisation."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from .acquire import consensus_close
from .cases import follow_counts, observe, sequence
from .design import (
    COST,
    DAYS,
    DRAWS,
    FIRST,
    FLOOR,
    PEERS,
    PRIMARY,
    SPLIT,
    N,
    fmt_date,
    shift_days,
    shifts,
)
from .inference import adjust, cluster_means, evaluate, grade, random_summary, tails
from .notices import blocked, companions, make_events, prepare, stamp, week_flags
from .today import inventory
from .windows import (
    Paths,
    assignments,
    band,
    controls,
    label_trend,
    normal,
    outcome,
    peer_roster,
    relative_scale,
    return_window,
    vol,
    weighted,
)


def mock_row(d, c="THB", series="repatriation", sign="weaker", family="conversion"):
    day = fmt_date(d)
    return {
        "news_date": day,
        "local_time": "",
        "ccy": c,
        "authority": "sample",
        "family": family,
        "series": series,
        "effective_date": day,
        "before": "a",
        "after": "b",
        "local_direction": sign,
        "size": "",
        "notice": "announced",
        "link": "https://example.org/",
        "terms": "sample restriction",
        "status": "active" if day >= "2026-06-27" else "historical",
        "notes": "",
    }


def demo():
    x = np.arange(N)
    markets = PEERS + ["CNY", "DXY"]
    vals = pd.DataFrame(
        {
            c: (i + 1) * x + 45 * np.sin((x + i) / (3 + 2 * i))
            for i, c in enumerate(markets)
        },
        index=DAYS,
    )
    rates = pd.DataFrame({"THB": np.where(x < 1600, 2.0, 3.0), "CNH": 4.0}, index=DAYS)
    return {
        "ny17": vals,
        "ecb": vals.drop(columns=["CNH"]),
        "fed": vals,
        "asof": vals,
        "age": vals * 0,
        "labels": pd.DataFrame("direct", index=DAYS, columns=markets),
        "rates": rates,
        "iv": pd.DataFrame({"CNH": 9 + np.sin(x / 25)}, index=DAYS),
    }


def test_holiday_and_weekend():
    d, a = stamp("2026-10-10", "", "INR")
    assert fmt_date(d) == "2026-10-12"
    assert fmt_date(a) == "2026-10-08"
    assert fmt_date(N - 1) == "2026-12-24"
    assert fmt_date(N) == "2026-12-28"
    assert pd.Timestamp("2017-01-02") not in DAYS
    assert pd.Timestamp("2016-12-26") not in DAYS


def test_clock_reaction_window_vs_guard():
    d, a = stamp("2026-11-03", "", "CNH")
    assert (fmt_date(d), fmt_date(a)) == ("2026-11-03", "2026-10-30")
    early, prior = stamp("2026-11-03", "01:00", "CNH")
    assert early == d - 1 and prior == a
    dated, pre = stamp("2026-11-03", "11:00", "CNH")
    assert dated == d and pre == d - 1
    assert stamp("2026-12-24", "19:40", "KRW") == (N - 1, N - 2)


def test_filter_and_collision():
    d = 1300
    a = mock_row(d)
    b = mock_row(d, series="limit", sign="stronger")
    x = prepare(
        pd.DataFrame(
            [
                a,
                b,
                mock_row(d + 2, sign="unclear"),
                dict(mock_row(d + 3), notes="Screen only."),
            ]
        )
    )
    assert x.screen.tolist() == ["opposite directions"] * 2 + [
        "unclear",
        "evidence only",
    ]
    banned = blocked(x, "THB")
    assert banned[d - 20 : d + 24].all() and not banned[d - 21] and not banned[d + 24]
    with pytest.raises(ValueError, match="Duplicate"):
        prepare(pd.DataFrame([a, a]))


def test_window_and_normal_are_strict():
    x = np.r_[0, np.arange(1, 22) * 20.0, 5000.0, np.repeat(5001.0, 70)]
    norm, floor = normal(x)
    assert norm[22] == pytest.approx(20 * 1.2533)
    assert np.isnan(norm[21]) and norm[-1] == FLOOR and floor[-1]
    assert return_window(x, 0)[22] == 4580.0
    assert return_window(x, 5)[22] == 1.0
    assert np.isnan(return_window(x, 60)[-1])
    x[10] = np.nan
    assert np.isnan(normal(x)[0][22])
    assert return_window(x, 5)[22] == 1.0


def test_volatility_excludes_news_day():
    moves = np.tile([-10.0, 10.0], 10)
    x = np.cumsum(np.r_[0, moves, 99999.0, 2 * moves])
    pre, post = vol(x)
    assert pre[21] == pytest.approx(moves.std(ddof=1) * np.sqrt(252) / 100)
    assert post[21] == pytest.approx(2 * pre[21])


def test_peers_frozen_and_normal_on_spread():
    a = np.arange(40, dtype=float)
    x = pd.DataFrame({"a": a * 10, "b": a * 20, "c": np.nan})
    x.loc[30, "b"] = np.nan
    people = peer_roster(x, 1)
    assert people[25].tolist() == [True, True, False]
    diff = weighted(return_window(x.to_numpy(), 5), people)
    assert np.isnan(diff[25]) and diff[24] == pytest.approx(75.0)
    norm, _ = relative_scale(50 * a, x, people)
    assert norm[25] == pytest.approx(35 * 1.2533)


def test_matching_excludes_future_rules():
    t = np.ones(1000)
    t[634:696] = -1.0
    b = np.zeros(1000, dtype=bool)
    b[699:740] = True
    dates = controls(t, b, start=20)[800]
    assert not b[dates].any() and (t[dates] == 1).all()
    assert dates[0] <= 800 - 64 and np.all(np.diff(dates) <= -21)
    assert dates[-1] >= 800 - 756


def test_calendar_date_is_one_observation():
    days = np.array([900, 900, 950])
    x = np.array([[1.0, 2.0], [5.0, 4.0], [7.0, 9.0]])
    v, b, i = cluster_means(x, days, np.ones_like(x, bool))
    assert i.tolist() == [0, 2] and b.all()
    assert v[:, 0].tolist() == [3.0, 7.0]
    pos = np.array([[900, SPLIT - 1], [900, SPLIT - 1], [950, SPLIT]])
    ((means, n), (_, e), (_, l)) = random_summary(
        x, days, pos, np.ones_like(x, bool), 20
    )
    assert n.tolist() == [2, 2] and e.tolist() == [2, 0] and l.tolist() == [0, 1]
    assert means.tolist() == [5.0, 6.0]


def test_fixed_offsets_and_missing_draws():
    s = shifts()
    assert len(s) == DRAWS + 1 and s[0] == 0 and np.all(s[1:] != 0)
    assert np.array_equal(s, shifts())
    shifted = shift_days(np.array([[N - 1], [FIRST]]), s[None, :])
    assert np.all((shifted[1] - shifted[0]) % (N - FIRST) == 1)
    assert tails(np.array([10.0, 11.0, 9.0, np.nan])) == (0.75, 0.75, 2)
    assert adjust([0.01, 0.04, 0.02, 1.0]) == pytest.approx([0.04, 0.16 / 3, 0.04, 1.0])


def test_categories():
    assert label_trend(50, -1) == "against" and label_trend(-50, -1) == "with"
    assert outcome(20, 20, 50, -1) == "turn"
    assert outcome(-19, 20, 50, -1) == "pause"
    assert outcome(-21, 20, 50, -1) == "carry"
    assert band(
        np.array([0, 100.0, 50.0, np.nan]), np.array([100.0, 0, 60.0, 1]), 10
    ).tolist() == [1, -1, 0, 9]


def test_quorum_rejects_two_links_and_outliers():
    def hour(s):
        if s in ("EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "USDSGD"):
            return pd.Series([1.0, 1.0], index=DAYS[:2])
        if s in ("EURIDR", "GBPIDR"):
            return pd.Series([100.0, 100.0], index=DAYS[:2])
        if s == "AUDIDR":
            return pd.Series([100.001, np.nan], index=DAYS[:2])
        return pd.Series([np.nan, np.nan], index=DAYS[:2])

    val = consensus_close("IDR", hour)
    assert len(val) == 1 and val.index[0] == DAYS[0] and val.iloc[0] == 100.0


def test_companion_date_not_a_live_feature():
    x = companions(
        pd.DataFrame(
            {"THB": [1.0, 1.0, 2.0]},
            index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
        )
    )
    y = week_flags(x, "THB", pd.Timestamp("2020-01-02"))
    assert y["week"] == "rate" and not y["prior_action"]
    assert week_flags(x, "THB", pd.Timestamp("2020-01-04"))["prior_action"]
    assert week_flags(x, "TWD", pd.Timestamp("2025-05-02"))["week"] == "spot"
    assert week_flags(x, "IDR", pd.Timestamp("2025-04-07"))["spot_dates"] == ""
    change = week_flags(x, "CNH", pd.Timestamp("2026-11-03"))
    assert (
        change["regime_dates"] == "2026-11-02"
        and change["week"] == "rate"
        and change["prior_action"]
    )
    assert week_flags(x, "KRW", pd.Timestamp("2026-12-24"))["week"] == "none_seen"
    assert (
        week_flags(x, "INR", pd.Timestamp("2026-10-10"))["rate_dates"] == "2026-10-07"
    )


def test_followup_inclusive_and_censored():
    x = prepare(
        pd.DataFrame(
            [
                mock_row(1300),
                mock_row(1360, sign="stronger"),
                mock_row(1421),
                mock_row(N - 1),
            ]
        )
    )
    ev = make_events(x, companions(demo()["rates"]))
    assert ev.stage.tolist() == ["first", "repeat", "first", "first"]
    assert ev.iloc[0].follow_tool_dir == "reverse" and ev.iloc[1].follow_tool == ""
    s = follow_counts(sequence(x, ev))
    overall = s[(s.family == "all") & (s.period == "all")].iloc[0]
    assert overall.n == 3 and overall.next_tool_pct == pytest.approx(100 / 3)


def test_pipeline_synthetic():
    a = demo()
    x = prepare(
        pd.DataFrame(
            [mock_row(i) for i in [1300, 1440, 1700, 3812, 4275, 4800, N - 1]]
            + [
                mock_row(1300, "CNH", "fx_deposit_rrr", "stronger", "cost"),
                mock_row(N - 27, "CNH", "fx_deposit_rrr", "stronger", "cost"),
            ]
        )
    )
    lookup = companions(a["rates"])
    events = make_events(x, lookup)
    paths = {
        (book, c, lag): Paths(a, x, book, c, lag)
        for book in ("ny17", "reference")
        for c in ("THB", "CNH", "CNY")
        if not (c == "CNH" and book == "reference")
        for lag in (1, 2)
    }
    e = assignments(events, "ny17")
    table = observe(paths, e, "ny17")
    t, thin = evaluate(
        "ny17", e, paths, lookup, table, offsets=np.array([0, 1, 300, 600])
    )
    f = grade(t)
    assert f.primary.sum() == 9 * len(PRIMARY)
    assert f.loc[f.test == "ny17.pool.all.usd_0", "n"].item() == 8
    assert not thin.empty and thin.n.between(3, 9).all()
    assert (
        table.loc[table.pair.eq("THB") & table.metric.eq("usd_5"), "cost_bp"]
        .eq(COST["THB"])
        .all()
    )
    assert (
        table.loc[table.pair.eq("CNY") & table.metric.eq("basket_5"), "peers"]
        .str.contains("CNH")
        .sum()
        == 0
    )
    snap = inventory(x, a, paths, events, lookup)
    dec = snap["active"][-1]["panels"][0]
    assert dec["completed_after_news"] == 0 and dec["from_news_signed_net_bp"] == 0.0
    assert dec["past"]["type_and_trend"]["n_dates"] == 6
    json.dumps(snap, allow_nan=False)


def test_no_future_roster_or_leakage():
    a = demo()
    x = prepare(pd.DataFrame([mock_row(1700)]))
    p = Paths(a, x, "ny17", "THB", 2)
    a["ny17"].loc[DAYS[1699] :, "THB"] += 10000.0
    a["ny17"].loc[DAYS[1700] :, "SGD"] = np.nan
    q = Paths(a, x, "ny17", "THB", 2)
    assert p.t60[1700] == q.t60[1700] and p.place[1700] == q.place[1700]
    assert p.basket(1700) == q.basket(1700) and "SGD" in q.basket(1700)
    assert np.isnan(q.measures["basket_5"].change[1700])
    assert np.array_equal(p.choices[1700], q.choices[1700])


def test_cross_at_first_volatility_mark_and_earlier_endpoint():
    tape = demo()
    raw = pd.DataFrame([mock_row(1300), mock_row(N - 27)])
    rules = prepare(raw)
    info = companions(tape["rates"])
    events = make_events(rules, info)
    tape["labels"].loc[DAYS[1300 - 21], "THB"] = "quorum"
    tape["ny17"].loc[DAYS[-1], "THB"] = np.nan
    paths = {
        ("ny17", "THB", lag): Paths(tape, rules, "ny17", "THB", lag) for lag in (1, 2)
    }
    rv = paths["ny17", "THB", 2].measures["rv_20"]
    assert rv.synthetic[1300] and not rv.synthetic[1301]
    snap = inventory(rules, tape, paths, events, info)["active"][0]["panels"][0]
    assert snap["completed_after_news"] == 26
    assert snap["from_news_close_usd_bp"] is None
    assert snap["past"]["elapsed"] == 26
    partial = snap["earlier_endpoint"]
    assert partial["sessions"] == 25
    assert partial["past_to_earlier_date"]["elapsed"] == 25
    assert partial["from_news_close_usd_bp"] is not None
