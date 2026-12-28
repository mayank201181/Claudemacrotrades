"""Offline checks for the two lists and the walk-forward clock."""
from dataclasses import replace
from datetime import date
import math

import numpy as np
import pytest

from asiaflows import history as h, scan as s


def controlled(outcomes=None, *, total=200, up=None, size=1., side=1, horizon=2, asset="ix"):
    """Hand-set prior moves, counts and sizes. Use real entry and availability clocks."""
    outcomes = [1.] * 10 + [-1.] * 5 + [1.] * 11 + [-1.] * 4 if outcomes is None else outcomes
    days = np.arange(h.ordinal("2020-02-01"), h.ordinal("2020-02-01") + total + horizon + 1)
    flow = h.Flows(days, days.copy(), np.ones(len(days)), [])
    tape = h.Tape({h.iso(d): 100. for d in days}, "yield")
    study = h.Study(flow, 1, False, tape, tape, .2)
    i = np.arange(len(outcomes)) * horizon
    assert i[-1] < total
    study.size[:] = .5
    study.size[i] = 1.
    study.size[-1] = size
    study.amount[:] = side
    move = study.moves[asset][1 if horizon == 2 else 2]
    other = np.setdiff1d(np.arange(total), i)
    move.value[:total] = -1
    move.value[i] = outcomes
    needed = (total // 2 if up is None else up) - sum(v > 0 for v in outcomes)
    assert 0 <= needed <= len(other)
    move.value[other[:needed]] = 1
    return study


def look(study, *, asset="ix", horizon=2, **kwargs):
    return s.Look(study, asset, horizon, int(study.gate[-1]), **kwargs)


def latest(study, rule=s.Rule(), **kwargs):
    return next((r for r in look(study, **kwargs).flags(rule) if r.i == len(study.gate) - 1), None)


def test_boundaries_event_counts_floors_and_same_side():
    st = controlled(size=.9999999)
    assert latest(st) is None
    st.size[-1] = 3
    st.size[:58:2] = 3
    r = latest(st)
    assert (r.floor, r.n, r.hits, r.older, r.direction, r.tier) == (1, 30, 21, 10, 1, "main")
    st.size[58] = 2
    assert latest(st).floor == 2
    st.size[58] = 3
    assert latest(st).floor == 3
    st.size[-1] = 2.9999999
    assert latest(st).floor == 2
    st.amount[58] = -1
    r = latest(st)
    assert (r.floor, r.n, r.tier) == (1, 29, "thin")
    st.amount[-1] = -1
    assert latest(st) is None


def test_floor_is_not_chosen_by_results():
    st = controlled(([1.] * 8 + [-1.] * 7 + [1.] * 11) * 2, size=3)
    st.size[:30:2] = st.size[52:82:2] = 3  # 30 cases, 53%. The 1x sample would pass.
    assert latest(st) is None
    st.size[-1] = 1
    assert latest(st).hits == 38


def test_flat_stays_in_n_neither_direction_wins_and_normal_needs_120():
    obs = [1.] * 10 + [0.] * 5 + [1.] * 11 + [-1.] * 4
    r = latest(controlled(obs, total=120))
    assert r.n == 30 and r.hits == 21 and r.normal == .5
    assert latest(controlled(obs, total=119)) is None
    obs[0] = 0
    assert latest(controlled(obs)) is None
    assert latest(controlled([1.] * 7 + [0.] * 3, total=119)) is None
    assert latest(controlled([1.] * 9)) is None
    assert latest(controlled([1.] * 7 + [0.] * 3)).tier == "thin"
    assert latest(controlled([1.] * 7 + [0.] * 3, up=120)).tier == "thin"
    assert latest(controlled([1.] * 7 + [0.] * 3, up=121)) is None


@pytest.mark.parametrize("n,k,p", [(30, 21, .5), (30, 21, .59), (200, 154, .51),
                                    (1200, 840, .59), (30, 30, 0.), (30, 28, 1.)])
def test_one_sided_exact_binomial(n, k, p):
    if n < 1000:
        expected = sum(math.comb(n, j) * p**j * (1-p)**(n-j) for j in range(k, n+1))
    else:
        # Start from the all-successes term with Decimal to avoid float underflow.
        from decimal import Decimal
        prob = Decimal(str(p))
        expected = float(sum(Decimal(math.comb(n, j)) * prob**j * (1-prob)**(n-j) for j in range(k, n+1)))
    assert s.binomial(n, k, p) == pytest.approx(expected, rel=1e-10, abs=1e-60)


def test_binomial_and_halves_gates_and_thin_exemptions():
    assert latest(controlled(up=118)) is None  # +11 points, but tail above 5%
    assert latest(controlled([1.] * 8 + [-1.] * 7 + [1.] * 15)) is None
    assert latest(controlled([1.] * 15 + [1.] * 8 + [-1.] * 7)) is None
    at_sixty = [1.] * 9 + [-1.] * 6 + [1.] * 15
    assert latest(controlled(at_sixty, up=119)).older == 9
    assert latest(controlled(at_sixty, up=120)) is None  # strictly above normal
    r = latest(controlled(at_sixty + [-1.]))
    assert r.older == 9 and r.n == 31
    assert latest(controlled([-1.] * 3 + [1.] * 7)).tier == "thin"


@pytest.mark.parametrize("n", [10, 30])
def test_mean_strictly_positive_and_median_vs_usual(n):
    assert latest(controlled(([1.] * 7 + [-3.] * 3) * (n//10))) is None
    assert latest(controlled(([3.] * 7 + [-7.] * 3) * (n//10))) is None
    assert latest(controlled(([.1] * 7 + [-.01] * 3) * (n//10))) is None
    assert latest(controlled(([-1.] * 7 + [.1] * 3) * (n//10), up=100)).direction == -1


def test_availability_batch_and_missing_normal_windows():
    st = controlled(total=120)
    assert latest(st).n == 30
    st.moves["ix"][1].available[119:] += 1
    assert latest(st) is None
    st = controlled(total=120)
    st.amount[99] = np.nan
    assert latest(st) is None
    st = controlled(total=120)
    st.gate[99] = st.gate[100]
    assert latest(st) is None


def test_case_selection_against_an_independent_slow_loop():
    rng = np.random.default_rng(164)
    for length in (1, 4, 5, 13, 20, 60):
        for horizon in (2, 5):
            days = np.arange(h.ordinal("2020-01-01"), h.ordinal("2023-01-01"))
            tape = h.Tape({h.iso(i): float(i % 17) for i in days if i % 7 in (1, 2, 3, 4, 5)
                           and rng.random() > .08}, "yield")
            gate = days + (-days % 5)
            move = tape.after(gate, horizon)
            take = (rng.random(len(gate)) < .65) & np.isfinite(move.value)
            selected = s.separate(np.flatnonzero(take), length, move)
            for t in days[::57]:
                expected = []
                for i in range(len(days)):
                    if not take[i] or move.available[i] > t:
                        continue
                    if expected and (i - length < expected[-1] or move.start[i] < move.end[expected[-1]]):
                        continue
                    expected.append(i)
                assert selected[move.available[selected] <= t].tolist() == expected


def test_real_weekly_gates_holiday_late_release_and_fx_quote():
    # Saturdays through Golden Week. History delays the two reports to one release.
    days = np.arange(h.ordinal("2021-01-02"), h.ordinal("2026-06-01"), 7)
    gate = np.array([h.ordinal(h.published("mof", h.iso(i))) for i in days])
    assert (gate == h.ordinal("2026-05-14")).sum() == 2
    flow = h.Flows(days, gate, np.ones(len(days)), [])
    sessions = [i for i in range(days[0]-60, days[-1]+12)
                if date.fromordinal(i).weekday() < 5 and h.iso(i) != "2026-05-15"]
    fx = h.Tape({h.iso(i): math.exp(.001*j) for j, i in enumerate(sessions)}, "fx")
    st = h.Study(flow, 4, True, None, fx, .2)
    test = look(st, asset="fx", horizon=5)
    k = list(days).index(h.ordinal("2026-05-02"))
    move = st.moves["fx"][2]
    assert h.iso(fx.days[move.start[k]]) == "2026-05-18"
    assert test.values[k] == pytest.approx(.5)
    assert not test.events[k] and test.events[k+1]
    assert test.normal_n[-1] == len(set(gate[np.isfinite(st.amount) & (move.available <= gate[-1])]))
    flow.values[-3] = np.nan
    assert not look(h.Study(flow, 4, True, None, fx, .2), asset="fx").events[-1]


def test_no_lookahead_even_when_the_last_return_is_changed_or_removed():
    st = controlled()
    before = look(st).flags()
    assert before[-1].i == len(st.gate) - 1
    # Simulate future revisions to unknown outcomes, including their availability.
    later = st.moves["ix"][1].available > st.gate[-1]
    st.moves["ix"][1].value[later] = -1e5
    st.moves["ix"][1].available[later] += 100
    assert before == look(st).flags()


def test_rebuild_from_raw_flows_and_closes_preserves_every_issued_row():
    # Reports arrive one market session late. For buys, USD/local is flat
    # from the flow day to entry and rises only after that first close.
    days = np.array([i for i in range(h.ordinal("2019-01-01"), h.ordinal("2021-01-01"))
                     if date.fromordinal(i).weekday() < 5])
    amounts = np.where(np.arange(len(days)-1) % 5 == 0, 10., -1.)
    quotes = np.where(np.arange(len(days)) % 5 == 4, 102., 100.)
    t = days[401]

    def build(count):
        flow = h.Flows(days[:count], days[1:count+1], amounts[:count].copy(), [])
        tape = h.Tape({h.iso(d): v for d, v in zip(days[:count+1], quotes)}, "fx")
        return look(h.Study(flow, 1, False, None, tape, .2), asset="fx")

    then = build(401)
    before = then.flags()
    row = before[-1]
    assert row.i == 400 and row.tier == "main" and row.floor == 3
    assert row.direction == 1 and row.n == row.hits == 56
    assert then.entry[row.i] == 402 and not np.isfinite(then.values[row.i])
    amounts[401:] = np.nan
    amounts[402::2] = -5e6
    quotes[402:] = np.linspace(90., 50., len(quotes)-402)
    later = build(len(amounts))
    assert later.values[row.i] < 0
    assert [f for f in later.flags() if later.study.gate[f.i] <= t] == before
    assert s.public_row("kr_foreign_kospi", then, row, "KRW") == s.public_row(
        "kr_foreign_kospi", later, row, "KRW")


def test_episode_boundaries_ignore_list_direction_floor_and_missing_result():
    st = controlled()
    signal = latest(st)
    test = look(st)
    flags = [replace(signal, i=i, tier="thin" if i % 2 else "main", floor=1+i%3,
                     direction=1 if i%2 else -1) for i in range(100, 115)]
    test.values[100] = np.nan
    assert [r.i for r in test.first(flags)] == list(range(100, 115, 2))
    st.length = 5
    assert [r.i for r in look(st).first(flags)] == [100, 105, 110]


def test_frozen_prefix_including_a_flag_and_late_publication():
    st = controlled(up=80)
    st.moves["ix"][1].value[175] = 1
    st.size[175] = st.size[180] = st.size[190] = 1
    cut = st.gate[180]
    before = s.Look(st, "ix", 2, cut).flags()
    assert [r.i for r in before] == [175, 180]
    future = st.gate > cut
    st.amount[future] *= -50.
    st.gate[future] += 3
    st.size[future] = 4
    move = st.moves["ix"][1]
    move.value[move.available > cut] = -50
    assert [r for r in look(st).flags() if st.gate[r.i] <= cut] == before
    # Delay a win, leaving only nine cases even with enough normal observations.
    st = controlled([0.] * 3 + [1.] * 7)
    move = st.moves["ix"][1]
    st.size[18], st.size[198] = .5, 1
    move.value[198] = 1
    assert latest(st).n == 10
    move.available[198:] = st.gate[-1] + 1
    assert latest(st) is None


def test_paired_and_favorite_controls_are_frozen_and_missing_pairs_stay_missing():
    st = controlled([-1.] * 7 + [1.] * 3, up=115)
    st.size[175] = 1
    st.pair[175] = 20
    move = st.moves["ix"][1]
    move.value[175], move.value[20] = -2, 1
    test = look(st)
    r, = list(test.score("kr_foreign_kospi", [f for f in test.flags() if f.i == 175]))
    assert r.value == pytest.approx(2.)
    assert r.usual_hit is False and r.matched_hit is False
    st.pair[175] = -1
    missing, = list(test.score("kr_foreign_kospi", [f for f in test.flags() if f.i == 175]))
    assert missing.matched_hit is None
    st.pair[175] = 20
    move.available[20] = st.gate[175]
    late, = list(test.score("kr_foreign_kospi", [f for f in test.flags() if f.i == 175]))
    assert late.matched_hit is None


def test_block_shifts_align_dates_and_move_the_whole_sample():
    from asiaflows import scan_replay as replay
    dates = replay.EPOCH + np.arange(364 * 25)
    shift = replay.rotation(7, dates[-1])
    donor = shift(dates)
    assert sorted(donor.tolist()) == dates.tolist()
    assert np.all((dates - donor) % 91 == 0) and not np.any(dates == donor)
    assert np.array_equal(donor[::3], shift(dates[::3]))
    assert np.array_equal(donor[::5], replay.rotation(7, dates[-1])(dates[::5]))
    assert not np.array_equal(donor, replay.rotation(8, dates[-1])(dates))
    assert len(set(replay.GRID)) == 27
    st = controlled()
    # The donor tape is flat. Even the previously qualifying cases must be refit.
    assert latest(st) and not look(st, shifted=st.gate).flags()


def test_week_bootstrap_keeps_all_flows_in_a_week_together():
    from asiaflows import scan_replay as replay
    row = s.Result("main", "kr_foreign_kospi", h.ordinal("2026-12-14"), "5d", "Index",
                   5, 1, "Selling", .52, 1., True, False)
    group = [row, replace(row, known=row.known+6, flow="tw_foreign", value=-1.)]
    rows = group + [replace(r, known=r.known+7) for r in group]
    assert s.tally(rows)["weeks"] == 2
    bounds, = replay.intervals(rows, [[r.value for r in rows]])
    assert list(bounds) == [0., 0.]
    assert replay.intervals(group, [[1., -1.]]) == [None]
