"""C08 Part 3 unit tests. All price paths, lead histories and event targets are synthetic."""
from itertools import combinations, product
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import confirmation as c


def candles(spread=np.nan, sign=1):
    dates = pd.bdate_range(c.END - pd.Timedelta(days=365), periods=52)
    x = np.arange(len(dates), dtype=float)
    x[41:44] = 37, 34, 28
    values = 100 + sign * x
    return pd.DataFrame(dict(close=values, high=values+spread, low=values-spread,
                             available=dates), index=dates)


@pytest.mark.parametrize("sign", [-1, 1])
def test_distinct_basis_and_no_lookahead(sign):
    x = candles(5, sign)
    d = x.index
    turns = c.price_turns(x)
    assert turns["MA5"][d[41]] == turns["M1_HL"][d[41]] == -sign
    assert turns["MA5"][d[44]] == sign
    assert turns["M2_HL"][d[42]] == 0
    assert turns["M2_HL"][d[43]] == -sign
    assert turns["M2_C"].empty
    proxy = c.price_turns(candles(np.nan, sign))
    assert proxy["M1_C"][d[41]] == proxy["M2_C"][d[42]] == -sign
    assert proxy["M2_C"][d[43]] == 0  # stable M2 is not a new fire
    broken = x.copy()
    broken.loc[d[36], "low"] = np.nan
    # The missing bar is in yesterday's window, outside today's. Use both close states.
    mixed = c.price_turns(broken)
    assert mixed["M2_C"][d[42]] == -sign and d[42] not in mixed["M2_HL"].index
    # Adding valid ranges tomorrow cannot alter past close-only actions.
    broken.loc[:d[42], ["high", "low"]] = np.nan
    before, after = c.price_turns(broken.iloc[:43]), c.price_turns(broken)
    for k in c.MKT_NAMES:
        pd.testing.assert_series_equal(before[k], after[k].loc[:d[42]])


def test_shift_reset_and_delayed_clocks():
    x = candles()
    d = x.index
    x["available"] += pd.Timedelta(days=3)
    shifted = c.price_turns(x)
    assert shifted["MA5"][d[41] + pd.Timedelta(days=3)] == -1
    sparse = pd.concat([x.iloc[:20], x.iloc[35:]])
    assert c.price_turns(sparse)["M1_C"].empty
    # Only the latest member of a batch is observable as a fresh quote.
    batch = c.action_clock(d, pd.DatetimeIndex([d[11]] * 12 + list(d[12:])), 6)
    assert batch[:11].isna().all() and batch[11] == d[11]
    # Late backfill arrives after newer quotes. No implicit earlier publication.
    rev = d.to_series().copy()
    rev.iloc[9] = d[13]
    clock = c.action_clock(d, rev, 6)
    assert clock[9:13].isna().all() and clock[13] == d[13]
    missing = d.to_series().copy()
    missing.iloc[9] = pd.NaT
    assert c.action_clock(d, missing, 6)[9:15].isna().all()
    assert c.action_clock(d, d + pd.Timedelta(days=8), 6).isna().all()
    with pytest.raises(ValueError):
        c.action_clock(d, d - pd.Timedelta(days=1), 6)


def test_tl1_new_changes_only():
    dates = candles().index
    states = [(1, 1, 1), (1, 1, -2), (1, 1, -2), (1, -1, -2),
              (-1, -1, 2), (0, -1, 1), (1, 1, 2)]
    doc = [dict(d=dates[i].date().isoformat(), p=p, s=s, m=m)
           for i, (p, s, m) in enumerate(states)]
    t = c.tl1(doc)
    assert t["TL1_P"].tolist() == [0, 0, 0, -1, 0, 1]
    assert t["TL1_S"].tolist() == [0, 0, -1, 0, 0, 1]
    assert t["TL1_M"].tolist() == [-1, 0, 0, 1, 0, 0]


def test_release_timing_and_vintages():
    day = np.array([1000])
    reports = {0: np.array([730, 760, 790, 820, 850, 880, 970]),
               1: np.array([730]), -1: np.array([970])}
    for s in (1, -1):
        ok, match = c.lead_match(day, reports, s)
        assert ok.item() and match.item()
    ok, match = c.lead_match(day + 1, reports, 1)
    assert not ok.item() and not match.item()
    assert not c.lead_match(day - 1, reports, -1)[1].item()
    ix = pd.date_range(end=c.END-pd.Timedelta(days=100), periods=8, freq="MS")
    raw = pd.DataFrame(dict(available=ix+pd.Timedelta(days=45),
                            eligible=[1, 0] + 6*[1], usable=True, direction=[0, 1] + 6*[-1]), index=ix)
    raw.loc[ix[-2], "available"] = raw["available"].iloc[-1]
    registry = c.releases(raw)
    assert len(registry[0]) == 6 and not registry[1].size
    raw.loc[ix[-1], "available"] = ix[0]
    with pytest.raises(ValueError):
        c.releases(raw)


def test_precision_coverage_censoring():
    times = np.array([0, 1, 62, 63, 64, 80, 90])
    known = np.array([0, 63, 155])
    flags = np.array([1, 1, 1, 1, 1, 1, 1], bool)
    prior = np.array([1, 1, 0, 1, 1, 1, 1], bool)
    phase = np.array(["A", "A", "A", "A", "", "A", "A"])
    aligned = np.array([1, 1, 1, 0, 1, 0, 0], bool)
    x = c.compare(times, flags, phase, known, prior, aligned, ("unit",))
    # Day zero is excluded as a same-day outcome. Day 63 is included from day zero.
    # Day 155 is outside all forecast windows. Two separate fires cover a single event.
    assert x["n_phase_gap"] == x["n_release_gap"] == x["n_events"] == 1
    assert x["n"] == 5 and x["n_hit"] == 2 and x["n_plus"] == x["n_plus_hit"] == 2
    assert x["precision_plus"] == x["hit_rate_plus"] == x["hit_rate"] == 1
    assert x["false_alarm"] == pytest.approx(.6)
    y = c.compare(times, flags, phase, known, prior, np.zeros_like(flags), ("other",))
    assert y["n_plus"] == y["hit_rate_plus"] == 0 and np.isnan(y["precision_plus"])
    assert np.isnan(y["p"])


def test_matched_placebo_against_exhaustive_date_subsets():
    dates = np.array([0, 4, 15, 50, 79, 155, 162, 211])
    known = np.array([10, 22, 60, 190])
    strata = np.repeat([0, 1], 4)
    mask = np.array([True, False, True, False, True, False, False, False])
    all_pairs = product(combinations(dates[:4], 2), combinations(dates[4:], 1))
    def stats(chosen):
        matrix = np.array([[d < k <= d + 63 for k in known] for d in chosen])
        return matrix.any(axis=1).sum(), matrix.any(axis=0).sum()
    values = np.asarray([stats(a + b) for a, b in all_pairs])
    a = c.placebo(dates, known, strata, mask, c.rng_for("unit"))
    b = c.placebo(dates, known, strata, mask, c.rng_for("unit"))
    assert a == b and a[3] == mask.sum()
    assert a[0] == pytest.approx(values[:, 0].mean() / mask.sum(), abs=.04)
    assert a[1] == pytest.approx(values[:, 1].mean() / len(known), abs=.04)
    assert a[2] == pytest.approx((values[:, 0] >= stats(dates[mask])[0]).mean(), abs=.06)
    fixed = c.placebo(dates, known, np.arange(len(dates)), mask, c.rng_for("singles"))
    assert fixed[2] == 1 and fixed[3] == 0


def test_quote_direction_and_ex_ante_proxy_priority():
    names = ("USDXXX", "QIX", "X2Y")
    tapes = dict.fromkeys(names)
    assert c.proxy_for("policy", "central", names, tapes) == "X2Y"
    assert c.proxy_for("macro", "IP", names, tapes) == "QIX"
    assert c.proxy_for("equity10", "ALT", names, tapes) == "ALT"
    assert c.proxy_for("fx", "FX", names, tapes) == "FX"
    assert c.proxy_for("policy", "central", names[:2] + ("AU2Y",), tapes | {"AU2Y": 1}) == "USDXXX"
    assert c.quote_sign("USDXXX") == -1 and c.quote_sign("XXXUSD") == c.quote_sign("DXY") == 1



def test_timing_inclusive_windows():
    centre = c.END - pd.Timedelta(days=100)
    times = centre + pd.to_timedelta([-64, -63, -2, -1, 0, 20, 63, 64, 74], unit="D")
    actions = pd.Series([1, 1, -1, 1, 1, 0, 1, 1, 1], index=times)
    got = c.timing_for(actions, 1, centre, centre+pd.Timedelta(days=10))
    assert got["pre_date_d"] == -1 and got["from_date_d"] == 0
    assert got["pre_known_d"] == -10 and got["from_known_d"] == 53
    assert got["n_pre_date"] == 2 and got["obs_pre_date"] == 3
    assert got["n_from_date"] == 2 and got["obs_from_date"] == 3
    assert got["all_date_d"] == "-63|-1|0|63"
    assert got["all_known_d"] == "-11|-10|53|54"
    gap = c.timing_for(c.empty(), 1, centre, centre)
    assert gap["n_pre_date"] == gap["obs_from_known"] == 0 and not gap["all_date_d"]


def support_only(begin, end):
    from panel import complete
    allowed = pd.Series(True, index=pd.date_range(begin, end))
    return SimpleNamespace(
        complete=complete,
        support=lambda eco, family, symbol, event, known: allowed if known else None,
        span=lambda eco, family, symbol, known: (begin, end) if known else None,
    ), allowed


def test_period_edges():
    cut = c.ERAS["2000-17"][1]
    group = dict(economy="XXX", family="fx", instrument="XXXUSD", event="peak")
    begin, end = cut - pd.Timedelta(days=365), cut + pd.Timedelta(days=365)
    p, _ = support_only(begin, end)
    dates = cut + pd.to_timedelta([-63, -62, 0, 1], unit="D")
    targets = cut + pd.to_timedelta([0, 1, 64], unit="D")
    events = pd.DataFrame(dict(date=targets, known=targets, eligible=[1, 1, 1]))
    desk = {k: c.empty() for k in c.MKT_NAMES}
    desk["MA5"] = pd.Series(-1, index=dates)
    reports = c.dayno(pd.date_range(begin, end, freq="MS"))
    leads = {"test": {0: reports, -1: reports}}
    phase = {"MA5": np.array(["up"] * len(dates))}
    rows = list(c.scores(p, group, events, "XXXUSD", -1, -1, desk, leads, phase))
    rows = [q for q in rows if q["desk"] == "MA5"]
    assert [q["period"] for q in rows] == list(c.ERAS)
    for q in rows:
        assert q["n_events"] == q["n"] == q["n_hit"] == q["n_plus_hit"] == 1
        assert q["p"] == 1


def test_pipeline_and_calendar_break(monkeypatch):
    x = candles(5)
    t = x.index[41]
    begin, end = t - pd.Timedelta(days=365), t + pd.Timedelta(days=365)
    p, allowed = support_only(begin, end)
    p.LOCAL = {"XXX": ("", "XXXEQ", "")}
    known = t + pd.to_timedelta([0, 30, 63], unit="D")
    events = pd.DataFrame(dict(date=known-pd.Timedelta(days=60), known=known, eligible=[1, 0, 1]))
    p.event_groups = lambda: [("XXX", "macro", "CLI_XXX", "peak", events)]
    months = pd.date_range(begin-pd.Timedelta(days=365), end, freq="MS")
    reports = pd.DataFrame(dict(available=months+pd.Timedelta(days=41),
                                eligible=True, usable=True, direction=-1), index=months)
    p.activities = lambda eco: [("CLI_XXX", reports), ("other", reports),
                                ("revised", reports.assign(eligible=False))]
    p.phase = lambda eco, days: np.array(["slow"] * len(days))
    p.activity_sign = lambda symbol, event: -1
    monkeypatch.setattr(c, "read_prices", lambda: {"XXXEQ": x})
    monkeypatch.setattr(c, "tl1_book", lambda: {})
    grid, ledger = c.run(p)
    again, again_ledger = c.run(p)
    pd.testing.assert_frame_equal(grid, again, check_exact=True)
    pd.testing.assert_frame_equal(ledger, again_ledger, check_exact=True)
    assert set(grid.status) == set(ledger.status) == {c.STUDY}
    assert not grid.series.eq("CLI_XXX").any()
    assert not grid.loc[grid.series.eq("revised"), "n"].sum()
    assert len(ledger) == len(events)*(len(c.TL_NAMES)+len(c.MKT_NAMES))
    assert not ledger.loc[ledger.desk.str.startswith("TL1"), "n_pre_known"].sum()
    assert grid.loc[grid.desk.eq("TL1"), "n"].eq(0).all()
    assert len(grid.loc[grid.p.notna()]) == 3
    row = grid.loc[grid.desk.eq("MA5") & grid.series.eq("other")].iloc[0]
    assert row.n_events == 2 and row.n_hit == row.n_plus_hit == 1
    assert row.hit_rate == row.hit_rate_plus == .5
    assert row.n_target_gap == 0
    # A single missing follow-up day excludes that fire from BOTH arms.
    allowed[t+pd.Timedelta(days=20)] = False
    grid2, ledger2 = c.run(p)
    pd.testing.assert_frame_equal(ledger, ledger2)
    ma = grid2[grid2.desk.eq("MA5") & grid2.period.eq("2018+")]
    assert ma.n_target_gap.tolist() == [1] and ma.n.sum() == ma.n_plus.sum() == 0
    # An absent vintage calendar is never silently treated as zero recognitions.
    allowed[:] = False
    grid3, _ = c.run(p)
    assert set(grid3.reason) == {"no_calendar", "TL1_short"} and not grid3.p.notna().any()



def test_malformed_events_fail_closed(monkeypatch):
    monkeypatch.setattr(c, "read_prices", lambda: {})
    monkeypatch.setattr(c, "tl1_book", lambda: {})
    p = SimpleNamespace(LOCAL={}, activity_sign=lambda symbol, event: -1)
    for eligibility in [np.nan, -1, 1.5]:
        bad = pd.DataFrame([dict(date=c.END, known=c.END, eligible=eligibility)])
        p.event_groups = lambda: [("XXX", "macro", "IP_XXX", "peak", bad)]
        with pytest.raises(ValueError, match="eligibility"):
            c.run(p)
    for bad_day in [pd.NaT, c.END - pd.Timedelta(days=1), c.END + pd.Timedelta(days=1)]:
        bad = pd.DataFrame([dict(date=c.END, known=bad_day)])
        p.event_groups = lambda: [("XXX", "macro", "IP_XXX", "peak", bad)]
        with pytest.raises(ValueError, match="recognition"):
            c.run(p)


def test_publication_clock_against_dated_replay():
    rng = c.rng_for("synthetic-clock")
    dates = pd.bdate_range(end=c.END - pd.Timedelta(days=15), periods=300)
    delays = rng.integers(0, 10, len(dates))
    published = pd.Series(dates+pd.to_timedelta(delays,unit="D"))
    published.iloc[[22, 120]] = pd.NaT
    for size in (6, 36):
        latest = c.action_clock(dates, published, size)
        expected = [pd.NaT] * len(dates)
        for today in sorted(published.dropna().unique()):
            seen = np.flatnonzero(published <= today)
            k = seen[-1]
            required = set(range(k-size+1, k+1))
            if pd.isna(expected[k]) and today <= dates[k]+pd.Timedelta(days=7):
                if required.issubset(seen):
                    expected[k] = today
        pd.testing.assert_index_equal(latest, pd.DatetimeIndex(expected))


def test_action_clock_whole_days_with_incomplete_windows():
    # Missing dates must not participate in float scaling. Check negative
    # Unix days, a delayed earlier print and the recovery of complete windows.
    dates = pd.date_range(end=c.END - pd.DateOffset(years=65), periods=18)
    issued = pd.Series(dates)
    issued.iloc[2] = dates[5]
    issued.iloc[10] = pd.NaT
    expected = pd.Series(dates)
    expected.iloc[:5] = pd.NaT
    expected.iloc[10:16] = pd.NaT
    with np.errstate(all="raise"):
        pd.testing.assert_index_equal(c.action_clock(dates, issued, 6), pd.DatetimeIndex(expected))
        absent = c.action_clock(dates, pd.Series(pd.NaT, index=range(len(dates))), 6)
    assert absent.isna().all() and len(absent) == len(dates)
