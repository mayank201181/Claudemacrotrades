"""Movers history arithmetic and publication, using generated prices only."""
from datetime import date
import math

import numpy as np
import pytest

from seasonality import core, moves, moves_history as history


def walk(n=510, *, seed=15, unit="price", asset="FX", holes=False):
    rng = np.random.default_rng(seed)
    days = np.arange("2020-01-02", "2026-12-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    if holes:
        days = np.delete(days, rng.choice(700, 73, replace=False))
    closes = np.cumsum(rng.normal(0, 0.01, n)) + (0 if unit == "%" else 10)
    return core.Series(dict(id="X", asset_class=asset, unit=unit), days[:n], closes)


@pytest.mark.parametrize("asset,unit,loose,calendar", [
    ("FX", "price", False, "FX"), ("Rates", "%", False, "XSIF"),
    ("Vol", "vol_pt", False, "XNYS"), ("Rates", "bp", True, "USD"),
])
def test_vector_equals_live_measure_on_last_and_200_earlier_cuts(asset, unit, loose, calendar):
    s = walk(unit=unit, asset=asset, holes=True)
    d, windows, _ = history.measure_all(s, calendar, loose)
    assert np.array_equal(d, s.d)
    rng = np.random.default_rng(22)
    for j in [s.n - 1, *rng.choice(s.n - 1, 200, replace=False)]:
        cut = core.Series(s.meta, s.d[:j + 1], s.c[:j + 1])
        for h, pair in moves.measure(cut, calendar, loose).items():
            expected = pair or (None, None)
            for x, y in zip((windows[h].move[j], windows[h].sigma[j]), expected):
                assert np.isnan(x) if y is None else x == pytest.approx(y, abs=1e-12, rel=1e-12)


def test_no_lookahead_and_no_shock_in_its_own_usual_day():
    s = walk(asset="Rates", unit="bp")
    s.c[:] = np.arange(s.n)
    _, before, _ = history.measure_all(s)
    s.c[201:] += 100
    _, after, _ = history.measure_all(s)
    for h in moves.HORIZONS:
        np.testing.assert_equal(before[h].sigma[:201], after[h].sigma[:201])
        np.testing.assert_equal(before[h].base[:201], after[h].base[:201])
        assert after[h].sigma[201] == pytest.approx(after[h].move[201] / (moves.TO_SD * h))
        assert after[h].sigma[200+h] == pytest.approx((100 + h) / (moves.TO_SD * h))
        if h > 1:
            # A change strictly inside the measurement cannot change its endpoints or its base.
            s.c[201] += 1000
            _, inside, _ = history.measure_all(s)
            assert inside[h].sigma[200+h] == after[h].sigma[200+h]
            s.c[201] -= 1000


@pytest.mark.parametrize("loose", [False, True])
def test_actual_sessions_scale_each_window_and_missing_ends_use_a_slot(loose):
    s = walk(asset="Rates", unit="bp")
    # Ten missing sessions in the last 21 leave too few one-day ends.
    s.c[:] = np.arange(s.n)
    thin = core.Series(s.meta, np.delete(s.d, np.arange(481, 501, 2)), np.delete(s.c, np.arange(481, 501, 2)))
    _, windows, _ = history.measure_all(thin, loose=loose)
    assert np.isnan(windows[1].base[np.where(thin.d == s.d[501])[0][0]])

    # The last five observations span six sessions on the regular tape.
    # On the loose tape a missing start pushes the measured window to six.
    missing = [440, 471, 504 if loose else 507]
    kept = np.delete(np.arange(s.n), missing)
    thin = core.Series(s.meta, s.d[kept], s.c[kept])
    _, readings, _ = history.measure_all(thin, loose=loose)
    w = readings[5]
    at = w.start[-1]
    assert kept[at] == 503 and w.length[-1] == 6
    magnitudes = []
    for j, day in enumerate(kept):
        if 503 - 63 < day <= 503:
            i = np.searchsorted(kept, day - 5, side="right") - 1 if loose else j - 5
            span = day - kept[i]
            magnitudes.append(span * math.sqrt(5 / span))
    assert len(magnitudes) == 62 and max(magnitudes) > 5
    base = sum(magnitudes) / len(magnitudes)
    assert w.base[at] == pytest.approx(base)
    assert moves.measure(thin, loose=loose)[5] == pytest.approx((6, 6 * math.sqrt(5/6) / (moves.TO_SD * base)))


def test_a_rejected_close_costs_only_the_base_moves_that_start_or_end_on_it():
    s = walk(asset="Rates", unit="bp")
    s.c[:] = np.arange(s.n)
    bad = [150, 160, 170, 180, 190, 200]
    s.c[bad] += 800
    for present in (True, False):
        tape = s if present else core.Series(s.meta, np.delete(s.d, bad), np.delete(s.c, bad))
        excluded = {str(s.d[i]) for i in bad}
        d, readings, _ = history.measure_all(tape, excluded=excluded)
        at = d.searchsorted(s.d[215])
        # Six scattered disputes used to void nearly every 10 and 20 session window and blank sigma.
        # A close History withdrew leaves some windows one session long, scaled back by a square root.
        near = None if present else .05
        assert readings[10].base[at] == pytest.approx(10, rel=near)
        if present:             # two withdrawn closes inside 20 sessions make that window too long
            assert readings[20].base[at] == pytest.approx(20)
        end = int(d.searchsorted(s.d[225]))
        cut = core.Series(tape.meta, d[:end + 1], tape.c[:end + 1])
        assert moves.measure(cut, excluded=excluded)[10] == pytest.approx((10, 1 / moves.TO_SD), rel=near)


def test_edges_ties_minimum_and_greedy_overlap():
    edges = [-10, -5, -4.999, -4, -3, -2, -1, -.99, -.01, 0, .99, 1, 2, 3, 4, 4.999, 5, 10, np.nan]
    assert list(history.bands(edges)) == [0, 0, 1, 1, 2, 3, 4, 5, 5, 6, 6, 7, 8, 9, 10, 10, 11, 11, -1]
    past = [1, -2, 2, -5, -9] * 24
    assert history.percentile(past, -2) == 40
    assert history.percentile(past[:-1] + [np.nan], 10) is None
    assert history.percentile(past, 10) == 100
    assert history.separate(np.arange(100) - 5, np.array([10, 12, 15, 17, 20])) == 3


def test_size_rounding_tiny_ticks_and_symmetric_inclusive_edges():
    for factor in (.001, .1, 1, 100):
        for target, rounded in [(1, 1), (1.5, 1), (1.51, 2), (2.25, 2), (2.3, 2.5),
                                (3.75, 2.5), (3.76, 5), (7.5, 5), (7.51, 10)]:
            assert history.round_step(target * factor) == pytest.approx(rounded * factor)
    assert history.round_step(.000001) == .001
    assert history.round_step(.0015, .0024) == .0025
    assert history.round_step(.02, .03125) == .05
    for step in (.0025, .2, 5):
        x = np.arange(-6, 7) * step
        assert list(history.size_bands(x, step)) == [0, 0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 11]
    assert list(history.size_bands([-.6, -.59999, -.00001, 0, .59999, .6, np.nan], .2)) == [2, 3, 5, 6, 8, 9, -1]


def test_tick_in_the_move_unit_and_ten_calendar_year_anchor_before_today():
    s = walk(120, asset="Rates", unit="%")
    s.c[:] = np.arange(s.n) * .01
    assert history._tick(s, "bp", date(2020, 6, 30)) == pytest.approx(1)
    s.meta["tick_size"] = .001
    assert history._tick(s, "bp", date(2020, 6, 30)) == pytest.approx(.1)
    assert history._tick(s, "%", date(2020, 6, 30)) == pytest.approx(.1 / s.c[-2])
    days = np.array(["2015-12-31", "2016-01-01", "2025-12-31", "2026-01-02", "2026-12-30"], "datetime64[D]")
    move = np.array([999, -1., .5, -100., 5000.])
    # A short history uses the available windows. Neither a decade-old outlier
    # nor a new shock in the current year changes this year's round step.
    for last in (date(2026, 1, 2), date(2026, 12, 31)):
        assert history.size_step(days, move, last) == .2
    assert history.size_step(days, move, date(2027, 1, 1)) == 1000
    assert history.size_step(days[-2:], move[-2:], date(2026, 12, 30)) == 20


def with_tape(s, *, unit=None, calendar="", loose=False, excluded=(), held=(), rolls=(), own=None):
    from seasonality.moves_sources import Line

    own = own or s
    captured = {}
    row = moves.row("X", "FX", "Market X", own, calendar, own.d[-1].astype(object),
                    loose=loose, captured=captured)
    if unit:
        assert row["unit"] == unit
    line = Line(s, calendar, loose, set(excluded), set(held), set(rolls), ["History closes."], "X")
    doc, rank = history.detail(row, line, captured[id(row)], averages={})
    return row, doc, rank


def test_both_tables_count_all_moves_and_their_correct_event_dates_and_bases():
    s = walk(n=810, asset="Rates", unit="bp")
    s.c[450:] += .4
    row, doc, _ = with_tape(s)
    days, windows, _ = history.measure_all(s)
    for k, (h, w) in enumerate(windows.items()):
        block = doc["h"][k]
        assert block["usual"] == pytest.approx(w.base[-h-1], abs=5e-7)
        assert block["sizeBand"] == history.size_bands(w.move[-1], block["step"])
        assert doc["band"][k] == history.bands(w.sigma[-1])
        for look, table in zip(history.LOOKBACKS, block["tables"]):
            start = str(core.shift_year(days[-1].astype(object), look)) if look else str(days[0])
            ends = np.arange(max(h, days.searchsorted(np.datetime64(start))), len(days)-1)
            events = [e for e in block["events"] if start <= e[0] < row["last"]]
            assert len({e[0] for e in events}) == len(events)
            assert sum(r[0] for r in table["b"] if r) + table["u"] == table["a"][0] == len(ends)
            assert sum(r[0] for r in table["s"] if r) == len(ends)
            for key, column in (("b", 2), ("s", 9)):
                for band in (0, 1, 2, 9, 10, 11):
                    assert sum(e[column] == band for e in events) == (table[key][band] or [0])[0]
            bases = w.base[ends-h]
            lo, hi, peak = table["span"]
            assert lo == pytest.approx(np.nanmin(bases), abs=5e-7)
            assert hi == pytest.approx(np.nanmax(bases), abs=5e-7)
            assert peak == str(days[ends[np.nanargmax(bases)]])[:7]


def test_median_sigma_is_the_median_of_individually_scaled_next_moves():
    s = walk(n=500, asset="Rates", unit="bp")
    # Changing volatility makes dividing the two medians give the wrong result.
    s.c[:] = np.cumsum(np.random.default_rng(71).normal(.4, 1, s.n) * np.repeat([1, 8, 2, 30, 4], 100))
    _, doc, _ = with_tape(s)
    table = doc["h"][3]["tables"][-1]  # 10d events. Follow-through uses 1d, 2d or 5d bases.
    events = np.arange(10, s.n - 1)
    initial = s.c[events] - s.c[events-10]
    for k, (n, slots, minimum) in enumerate(((1, 21, 15), (2, 21, 15), (5, 63, 45))):
        changes = s.c[n:] - s.c[:-n]
        ratios = []
        for j in events:
            prior = np.abs(changes[max(0, j-n-slots+1):j-n+1])
            ratios.append(changes[j] / (math.sqrt(math.pi / 2) * prior.mean())
                          if len(prior) >= minimum and j < len(changes) else np.nan)
        def expect(line, mask):
            eligible = np.asarray(ratios)[mask]
            eligible = eligible[np.isfinite(eligible)]
            if not len(eligible):
                assert not line or line[5 + 5*k:7 + 5*k] == [None, 0]
            else:
                assert line[5 + 5*k:7 + 5*k] == [round(float(np.median(eligible)), 3), len(eligible)]
        expect(table["a"], np.ones(len(events), dtype=bool))
        expect(table["s"][6], (initial >= 0) & (initial < doc["h"][3]["step"]))
        # Independently compute the 10d band using only windows ending before the event.
        scale = np.array([np.mean(np.abs(initial[max(0, j-10-10-63+1):j-10-10+1])) if j >= 64 else np.nan
                          for j in events])
        expect(table["b"][6], (initial >= 0) & (initial < math.sqrt(math.pi / 2) * scale))


def test_calendar_lookbacks_include_the_cut_exclude_today_and_show_first_close():
    # Thursday, 29 Feb 2024: the 1Y start is Tuesday, 28 Feb 2023.
    days = np.arange("2021-11-02", "2024-03-01", dtype="datetime64[D]")
    d = days[np.is_busday(days)]
    s = core.Series(dict(id="X", asset_class="Rates", unit="bp"), d, np.cumsum(np.sin(np.arange(len(d)))))
    row, doc, rank = with_tape(s)
    assert doc["first"] == rank["first"] == "2021-11-02"
    assert doc["asof"] == rank["last"] == "2024-02-29"
    assert rank["move"] == row["move"]
    for k, h in enumerate(moves.HORIZONS):
        tables = doc["h"][k]["tables"]
        assert tables[0]["a"][0] == np.count_nonzero(d[:-1] >= np.datetime64("2023-02-28"))
        assert tables[1]["a"][0] == np.count_nonzero(d[:-1] >= np.datetime64("2022-02-28"))
        assert tables[2] == tables[3] == tables[4] == tables[5]
        assert tables[5]["a"][0] == len(d) - h - 1
        assert len(tables[5]["q"]) == len(history.GRID)
        assert tables[5]["q"] == sorted(tables[5]["q"])
        prior = s.c[h:-1] - s.c[:-h-1]
        current = s.c[-1] - s.c[-1-h]
        assert rank["p"][k][-1] == int(100 * np.mean(np.abs(prior) < abs(current)))
        assert sum(r[0] for r in tables[-1]["b"] if r) + moves.MIN_BASE[moves.BASE[h]] + h - 1 == len(prior)
        assert all(e[0] < row["last"] for e in doc["h"][k]["events"])


def test_120_windows_do_not_include_today_or_require_a_usual_day():
    s = walk(n=122, unit="bp", asset="Rates")
    s.c[:] = 0
    s.c[-1] = 25
    _, doc, rank = with_tape(s)
    assert rank["p"][0][-1] == 100 and rank["p"][1][-1] is None
    assert doc["band"] == [None] * 7
    assert not any(doc["h"][0]["tables"][-1]["b"])
    assert doc["h"][0]["tables"][-1]["u"] == 120
    assert doc["h"][0]["tables"][-1]["a"][0] == 120
    assert doc["h"][1]["tables"][-1]["q"] == []


def test_next_session_medians_counts_and_flat_is_neither_direction():
    s = walk(n=150, asset="Rates", unit="bp")
    s.c[:] = np.arange(s.n)
    _, doc, _ = with_tape(s)
    table = doc["h"][0]["tables"][-1]
    assert table["a"] == [148, 148, 1, 148, 148, .798, 134, 2, 147, 147, .798, 132, 5, 144, 144, .798, 96]
    assert table["b"][6] == [133, 133, 1, 133, 133, .798, 133, 2, 132, 132, .798, 132, 5, 129, 129, .798, 96]
    s.c[-1] = s.c[-2]
    _, doc, _ = with_tape(s)
    assert doc["h"][0]["tables"][-1]["a"][3:5] == [148, 147]  # a completed flat day
    s.c[-2:] = s.c[-3]
    _, doc, _ = with_tape(s)
    assert doc["h"][0]["tables"][-1]["a"][3:5] == [148, 146]
    # Off the right edge: whole past windows count, only unfinished next columns are empty.
    s.c[-2:] = (200, 201)
    _, doc, _ = with_tape(s)
    event = doc["h"][0]["events"][-1]
    assert event[0:3] == [str(s.d[-2]), str(s.d[-3]), 11]
    assert event[5:8] == [1, None, None]


def test_forward_uses_exact_sessions_and_never_a_later_print():
    s = walk(n=220, asset="Rates", unit="bp")
    thinned = core.Series(s.meta, np.delete(s.d, 180), np.delete(s.c, 180))
    for loose in (False, True):
        d, _, fwd = history.measure_all(thinned, loose=loose)
        assert d[179] == s.d[179] and d[180] == s.d[181]
        assert np.isnan(fwd[1][179]) and np.isnan(fwd[2][178]) and np.isnan(fwd[5][175])
        assert fwd[2][179] == pytest.approx(s.move(179, 181))
        assert fwd[5][179] == pytest.approx(s.move(179, 184))


@pytest.mark.parametrize("loose", [False, True])
def test_10_percent_roll_excluded_from_every_window_base_and_follow_through(loose):
    s = walk(n=265)
    # No genuine move on the changeover. The first real close after it is up 1%.
    s.c[110] = s.c[109]
    s.c[111] = s.c[110] * 1.01
    rolled = core.Series(s.meta, s.d, s.c * np.where(np.arange(s.n) >= 110, 1.1, 1))
    days = np.delete(s.d, 110)
    clean = core.Series(s.meta, s.d[:-1], np.delete(s.c, 110))
    d, win, next_ = history.measure_all(rolled, loose=loose, rolls=[str(s.d[110])])
    _, control, after = history.measure_all(clean, loose=loose)
    np.testing.assert_equal(d, days)
    assert win[1].move[110] == pytest.approx(1)
    for h in moves.HORIZONS:
        np.testing.assert_allclose(win[h].move, control[h].move, atol=1e-11)
        # Real moves survive the adjusted seam. Base windows that straddle
        # the change of contract are unavailable until they roll out.
        use = (np.arange(len(d)) < 110 + h) | (np.arange(len(d)) >= 110 + 2*h + moves.BASE[h])
        np.testing.assert_allclose(win[h].sigma[use], control[h].sigma[use], atol=1e-10)
        if h == 1:
            np.testing.assert_allclose(win[h].sigma, control[h].sigma, atol=1e-10)
        if h == 5:
            ends = [j for j in range(58, 121) if not 110 <= j <= 113]
            expected = np.mean(np.abs(control[h].move[ends]))
            assert win[h].base[120] == pytest.approx(expected)
    for h in history.NEXT:
        np.testing.assert_allclose(next_[h], after[h], atol=1e-11)
    _, doc, _ = with_tape(rolled, rolls=[str(s.d[110])], loose=loose)
    assert doc["left"]["roll"] == 1
    assert all(e[0] != str(s.d[110]) and e[1] != str(s.d[110]) for block in doc["h"] for e in block["events"])


def test_absent_roll_quote_is_a_barrier_and_not_an_invented_price():
    s = walk()
    x = core.Series(s.meta, np.delete(s.d, 110), np.delete(s.c, 110))
    _, win, fwd = history.measure_all(x, rolls={str(s.d[110])})
    assert np.isnan(win[5].move[111]) and np.isnan(fwd[5][108])
    assert np.isfinite(win[5].move[115])


def test_bad_closes_never_form_endpoints_forward_samples_or_the_usual_day():
    s = walk(asset="Rates", unit="bp")
    s.c[:] = np.arange(s.n)
    s.c[112] = 50_000
    s.c[207] = -50_000
    bad = {str(s.d[112]), str(s.d[207])}
    _, win, forward = history.measure_all(s, excluded=bad)
    for j in (112, 207):
        for h in moves.HORIZONS:
            assert np.isnan(win[h].move[j]) and np.isnan(win[h].move[j+h])
        for h in history.NEXT:
            assert np.isnan(forward[h][j]) and np.isnan(forward[h][j-h])
        assert win[1].sigma[j+2] == pytest.approx(1 / moves.TO_SD)
    _, doc, _ = with_tape(s, excluded=[str(s.d[112])], held=[str(s.d[207])])
    assert doc["left"] == dict(doubt=1, quarantine=1, roll=0, price=0)
    assert doc["h"][0]["tables"][-1]["a"][0] == s.n - 2 - 4
    # A steady trend can itself be >3 sigma over 20 sessions. The bad prints cannot appear.
    assert not doc["h"][0]["events"]
    for h, block in zip(moves.HORIZONS, doc["h"]):
        for e in block["events"]:
            assert not bad.intersection(e[:2])
            assert e[3] in (h, None)
    _, doc, ranks = with_tape(s, excluded={str(s.d[-2])})
    assert ranks["p"][0] == [None] * 6 and doc["band"][0] is None
    assert ranks["p"][1][-1] is not None
    _, doc, ranks = with_tape(s, held={str(s.d[-1])})
    assert all(p is None for row in ranks["p"] for p in row) and not any(doc["band"])


def test_nonpositive_history_does_not_change_a_current_price_row_to_points():
    s = walk(n=400)
    s.c[64:66] = [-1, 0]
    old = core.Series(s.meta, s.d, s.c)
    assert old.label == "pts"
    own = core.Series(s.meta, s.d[-150:], s.c[-150:])
    assert own.label == "%"
    _, win, forward = history.measure_all(old, unit=own.label)
    assert np.isnan(win[1].move[64:67]).all() and np.isnan(forward[1][63:66]).all()
    assert win[1].move[67] == pytest.approx(100 * (s.c[67] / s.c[66] - 1))
    _, doc, rank = with_tape(old, own=own)
    assert doc["left"]["price"] == 2 and doc["unit"] == "%"
    assert doc["h"][0]["tables"][-1]["a"][0] == s.n - 2 - 3
    assert rank["p"][0][-1] is not None
    # A signed yield and volatility points use differences, including at zero.
    for kind in ("bp", "pts"):
        _, win, _ = history.measure_all(old, unit=kind)
        assert win[1].move[65] == 1


def test_peg_has_no_sigma_until_a_majority_of_prior_steps_moved():
    s = walk()
    s.c[:] = 7.8
    s.c[300:] += .001 * np.arange(1, s.n - 299)
    _, windows, _ = history.measure_all(s)
    assert np.isnan(windows[1].sigma[310]) and np.isfinite(windows[1].sigma[311])
    for h, half in [(2, 10), (5, 31), (10, 31), (20, 63)]:
        assert np.isnan(windows[h].sigma[299 + half + h])
        assert np.isfinite(windows[h].sigma[300 + half + h])


@pytest.mark.parametrize("sign,amount,flag", [(1, 9, 1), (-1, 9, 1), (1, 8, 0), (-1, 7, 0)])
def test_check_print_marks_and_retains_reversals(sign, amount, flag):
    s = walk(n=200, asset="Rates", unit="bp")
    s.c[:] = 400 + np.arange(s.n) % 2
    s.c[80] = s.c[79] + 10 * sign
    s.c[81] = s.c[80] - amount * sign
    _, doc, _ = with_tape(s)
    event = next(e for e in doc["h"][0]["events"] if e[0] == str(s.d[80]))
    assert event[8] == flag and event[3] == sign * 10 and event[5] == -amount * sign
    assert event[2] == (11 if sign == 1 else 0)


@pytest.mark.parametrize("next_close,flag", [(101.8, 1), (102, 0), (102.2, 0)])
def test_percent_reversal_is_measured_against_the_original_base(next_close, flag):
    s = walk(n=200)
    s.c[:] = 100 + np.arange(s.n) % 2
    s.c[81:83] = (110, next_close)  # 8.2 back on 10, but only 7.45% of the new price
    _, doc, _ = with_tape(s)
    assert next(e[8] for e in doc["h"][0]["events"] if e[0] == str(s.d[81])) == flag


def test_current_move_and_historical_events_use_the_unrounded_reading():
    s = walk(n=350, asset="Rates", unit="bp")
    s.c[:] = np.arange(s.n) % 2
    s.c[-1] = s.c[-2] + 1.0004
    row, _, rank = with_tape(s)
    assert row["move"][0] == 1 and rank["p"][0][-1] == 100
    s.c[120] = s.c[119] + 2.9999 * moves.TO_SD
    s.c[-1] = s.c[-2] + 2.9999 * moves.TO_SD
    row, doc, _ = with_tape(s)
    assert row["sigma"][0] == 3 and doc["band"][0] == 8
    # A size event can be below the sigma cutoff, even when sigma prints as 3.00.
    assert str(s.d[120]) not in {ev[0] for ev in doc["h"][0]["events"] if ev[2] >= 9}
    s.c[120] = s.c[119] + 3.0001 * moves.TO_SD
    _, doc, _ = with_tape(s)
    event = next(ev for ev in doc["h"][0]["events"] if ev[0] == str(s.d[120]))
    assert event[2] == 9 and event[4] == 3


def test_roll_with_a_withheld_switch_quote_cannot_create_a_bridge():
    s = walk(n=230)
    s.c[140:] *= 1.10
    d, win, fwd = history.measure_all(s, rolls=[str(s.d[140])], excluded=[str(s.d[140])])
    assert s.d[140] not in d
    assert np.isnan(win[1].move[140]) and np.isnan(fwd[1][139])
    assert np.isnan(win[5].move[143]) and np.isnan(fwd[5][138])
    assert win[1].move[141] == pytest.approx(s.move(141, 142))
    assert fwd[2][140] == pytest.approx(s.move(141, 143))


# Scanner. Set the signal and outcome columns directly for exact boundary tests, then run
# the full pipeline on known closes below. Every fourth date is a possible 1d event.
def _events(changes, direction=1, extra=0):
    end = 4 * (len(changes) + 1)
    tape = history.measurements(walk(end + 1 + extra))
    past = np.arange(4, end, 4)
    for w in tape.windows.values():
        w.sigma[:] = np.nan
    tape.windows[1].sigma[np.r_[past, end]] = 2
    tape.forward[2][:-2] = np.resize([-1, 1, -1, 0], len(tape.days) - 2)
    tape.forward[2][past] = changes
    tape.forward[2] *= direction
    tape.windows[2].base[:] = 1
    return tape, past


def _today(tape, **kwargs):
    return [c for c in history.scan(tape, 2, **kwargs) if c.i == len(tape.days) - 1 and c.h == 1]


@pytest.mark.parametrize("direction", [-1, 1])
def test_scanner_exact_70_percent_flats_scale_at_event_and_sign(direction):
    changes = [1]*10 + [-1]*4 + [0] + [1]*11 + [-1]*3 + [-3]
    tape, past = _events(changes, direction)
    # A different scale at every event, with the largest loss at the very end.
    scales = np.arange(1, 31)
    tape.windows[2].base[past] = scales
    tape.forward[2][past] *= scales
    tape.windows[1].sigma[2] = -5  # opposite sign, even though its window comes first
    card, = _today(tape)
    assert (card.tier, card.floor, card.direction) == ("main", 2, direction)
    assert (card.n, card.hits, card.older, card.recent) == (30, 21, 10, 11)
    assert card.normal == (31 + 21) / 123  # all complete two-day moves, including flats
    assert card.worst_i == past[-1]
    assert np.array([card.median, card.mean, card.gain, card.loss, card.worst]) * moves.TO_SD == pytest.approx(
        [1, 11/30, 1, -10/8, -3])
    tape.windows[1].sigma[-1] = 1.99999
    assert not _today(tape)


def test_scanner_floor_changes_only_on_the_thirtieth_separate_large_case():
    tape, past = _events([1]*40)
    z = tape.windows[1].sigma
    z[-1] = 3
    z[past[:29]] = 3
    z[past[1] + 1] = 3  # 30 past readings, only 29 separate
    z[past[29]] = 2.99999
    fallback, = _today(tape)
    assert (fallback.floor, fallback.n) == (2, 40)
    z[past[29]] = 3
    large, = _today(tape)
    assert (large.floor, large.n) == (3, 30)
    # A failed 3σ test cannot fall back just because the 2σ pool would have passed.
    tape.forward[2][past[:30:3]] = -1
    assert not _today(tape)
    z[-1] = 2.99999
    low, = _today(tape)
    assert (low.floor, low.n, low.hits) == (2, 40, 30)


def test_scanner_rate_gates_and_one_sided_exact_tail():
    rule = history.Rule()
    # 21/30 at 53.5% normal is just outside 5%. Both halves pass.
    for wins in range(530, 541):
        tail = sum(math.comb(30, j) * wins**j * (1000-wins)**(30-j) for j in range(21, 31))
        assert history._passes(30, 21, wins, 1000, 10, rule) == (20 * tail <= 1000**30)
    assert history._passes(100, 70, 600, 1000, 35, rule)
    assert not history._passes(100, 70, 601, 1000, 35, rule)
    for older in (18, 28):  # exactly 60% in one half must still strictly beat normal
        assert history._passes(60, 46, 599, 1000, older, rule)
        assert not history._passes(60, 46, 600, 1000, older, rule)


def test_scanner_odd_halves_thin_boundaries_and_simple_control():
    tape, _ = _events([1]*9 + [-1]*7 + [1]*13 + [-1]*2)
    card, = _today(tape)
    assert (card.n, card.older, card.recent) == (31, 9, 13)  # 9/15, not 9/16
    tape, _ = _events([1]*13 + [-1]*2 + [1]*9 + [-1]*7)
    assert not _today(tape)  # recent 9/16
    assert _today(tape, rule=history.Rule(simple=True))
    for changes in ([1]*9, [1]*6 + [0]*4, [1]*5 + [-1]*5):
        assert not _today(_events(changes)[0])
    for changes in ([-1]*3 + [1]*7, [-1]*8 + [1]*21):
        thin, = _today(_events(changes)[0])
        assert thin.tier == "thin" and thin.n == len(changes)  # older half below 60%
    assert history._passes(10, 7, 60, 100, 2, history.Rule())
    assert not history._passes(10, 7, 61, 100, 2, history.Rule())
    assert not history._passes(30, 21, 60, 100, 10, history.Rule())  # binomial gate returns


@pytest.mark.parametrize("n", [10, 30])
def test_scanner_size_gates_keep_unscaled_cases_in_counts(n):
    tape, past = _events([.25]*n)
    card, = _today(tape)
    assert card.median * moves.TO_SD == pytest.approx(.25)
    tape.forward[2][past] = .24999
    assert not _today(tape)
    tape.windows[2].base[past] = 1 / moves.TO_SD
    tape.forward[2][past] = [1]*(n-1) + [1-n]  # positive median with exactly zero mean
    assert not _today(tape)
    tape.windows[2].base[past[-1]] = np.nan
    card, = _today(tape)
    assert (card.n, card.hits, card.mean, card.loss) == (n, n-1, 1, None)
    tape.windows[2].base[past] = np.nan
    assert not _today(tape)


def test_scanner_completed_by_today_is_in_but_pending_never_enters():
    tape, past = _events([1]*30, extra=10)
    t = past[-1] + 4
    z = tape.windows[1].sigma
    z[t-1] = 3  # eligible start exactly at the preceding follow-through end

    def issued():
        return [c for c in history.scan(tape, 2) if c.i == t]

    before, = issued()
    assert before.n == 30
    tape.forward[2][t-1:] = -100
    z[t+1:] = 8
    assert issued() == [before]
    # Move the last earlier case so it finishes right at t.
    z[t-4], z[t-2] = np.nan, 2
    tape.forward[2][t-2] = 1
    now, = issued()
    assert now.n == now.hits == 30 and now.normal == (31 + 30 + 1) / 123


def test_scanner_thin_chance_resamples_both_directions_and_tests_sizes_even_on_empty_day():
    tape, _ = _events([1, -1]*5)
    tape.forward[2][:-2] = np.resize([1, -1, 1, -1, -1, 1, -1, 1], len(tape.days) - 2)
    tape.forward[2][0] = np.nan  # equal numbers of +1 and -1
    chance = []
    assert not _today(tape, chance=chance)
    exact = 2 * sum(math.comb(10, i) for i in range(7, 11)) / 2**10
    assert chance == pytest.approx([exact], abs=.03)
    tape.forward[2] *= .01  # the median cannot qualify
    chance = []
    assert not _today(tape, chance=chance) and chance == [0.]


def test_scanner_separate_cases_match_independent_rescans_at_each_cut():
    rng = np.random.default_rng(42)
    s = walk(600, holes=True)
    for loose in (False, True):
        tape = history.measurements(s, loose=loose, excluded={str(s.d[387])})
        for h, w in tape.windows.items():
            events = np.flatnonzero(np.isfinite(w.move) & (rng.random(s.n) < .4))
            for k in (1, 2, 5):
                valid, end = np.isfinite(tape.forward[k]), tape.targets[k]
                taken = history.separate_cases(w.start, events, end, valid)
                for t in range(20, s.n, 21):
                    expected = []
                    for i in events[events < t]:
                        if not valid[i] or tape.clock[i] + k > tape.clock[t]:
                            continue
                        if not expected or tape.clock[w.start[i]] >= tape.clock[expected[-1]] + k:
                            expected.append(i)
                    assert taken[end[taken] <= t].tolist() == expected, (loose, h, k, t)


def test_scanner_grid_uses_its_own_minimum_and_never_falls_below_its_floor():
    tape, past = _events([1]*6 + [-1]*4 + [1]*7 + [-1]*3)
    z = tape.windows[1].sigma
    z[past], z[-1] = 2.5, 3
    card, = _today(tape, rule=history.Rule(2.5, 20, 65))
    assert (card.floor, card.tier, card.hits) == (2.5, "main", 13)
    assert not _today(tape, rule=history.Rule(3, 20, 65))
    assert not _today(tape, rule=history.Rule(2.5, 20, 70))
    z[past] = 3
    assert _today(tape, rule=history.Rule(2.5, 20, 65))[0].floor == 3
    thin, = _today(tape, rule=history.Rule(2.5, 30, 65))
    assert (thin.floor, thin.tier) == (2.5, "thin")


def _spikes(extra=0):
    # At the 31st spike each preceding spike gained 12 bp and then gave back
    # 12, 11 and 12 bp over one, two and five sessions respectively.
    n = 31 * 80 + 1 + extra
    d = np.busday_offset(np.datetime64("2000-01-03"), np.arange(n))
    c = np.resize([100., 101., 102., 101.], n)
    c[80::80] = 113.
    return core.Series(dict(asset_class="Rates", unit="bp"), d, c)


@pytest.mark.parametrize("k", [1, 2, 5])
def test_scanner_live_scale_and_all_cards_unchanged_by_future_closes(k):
    past, extended = _spikes(), _spikes(extra=23)
    tape = history.measurements(past)
    assert tape.windows[1].sigma[-1] == moves.measure(past)[1][1] == 12 / moves.TO_SD
    before = list(history.scan(tape, k))
    card, = [c for c in before if c.h == 1 and c.i == past.n-1]
    assert (card.tier, card.n, card.hits, card.direction, card.floor) == ("main", 30, 30, -1, 3)
    for shock in (0, 2000):
        extended.c[past.n:] += shock
        later = history.measurements(extended)
        assert [c for c in history.scan(later, k) if c.i < past.n] == before
        a, b = (history.Outcomes.at_close(x, k) for x in (tape, later))
        for field in ("total", "up", "down"):
            np.testing.assert_equal(getattr(a, field), getattr(b, field)[:past.n])


def test_scanner_future_price_switch_cannot_push_an_earlier_event_below_2_sigma():
    series = _spikes(extra=23)
    t = series.n - 24
    # Just above 2σ. Back-adjusting all earlier prices with a future quote
    # moved this reading one rounding step below 2 and erased its card.
    series.c[t], series.c[t+10] = 103.5055750694736, 100.02
    meta = dict(asset_class="Commodities", unit="price")
    before = history.measurements(core.Series(meta, series.d[:t+1], series.c[:t+1]))
    later = history.measurements(core.Series(meta, series.d, series.c), rolls={str(series.d[t+10])})
    assert _today(before) and before.windows[1].sigma[t] >= 2
    assert [c for c in history.scan(later, 2) if c.i <= t] == list(history.scan(before, 2))


def test_scanner_episode_resets_at_a_gap_or_change_of_list():
    s = _spikes(extra=5)
    s.c[-6:] = 113
    t = s.n - 6

    def run(series, h):
        return [(c.tier, c.age) for c in history.scan(history.measurements(series), 2) if c.h == h and c.i >= t]

    assert run(s, 5) == [("main", j) for j in range(1, 6)]
    assert run(s, 20) == [("thin", 1), ("thin", 2)] + [("main", j) for j in range(1, 5)]
    gap = core.Series(s.meta, np.delete(s.d, t+2), np.delete(s.c, t+2))
    assert run(gap, 5) == [("main", j) for j in (1, 2, 1, 2, 3)]


def test_scanner_missing_disputed_quarantined_and_switched_closes():
    s = _spikes()
    s.meta["quarantine"] = [dict(date=str(s.d[80]), action="quarantine")]
    missing = core.Series(s.meta, np.delete(s.d, 82), np.delete(s.c, 82))
    for tape in (history.measurements(missing), history.measurements(s, excluded=moves.quarantined(s.meta)),
                 history.measurements(s, excluded={str(s.d[79])}), history.measurements(s, excluded={str(s.d[82])})):
        card, = _today(tape)
        assert (card.tier, card.n, card.hits, card.floor) == ("thin", 29, 29, 2)
    assert not _today(history.measurements(s, excluded={str(s.d[-1])}))
    # The exchange's delivery change is not a 31st comparison case.
    s.c[120:] += 50
    s.c[120] = s.c[119] + 50
    assert _today(history.measurements(s))[0].n == 31
    card, = _today(history.measurements(s, rolls={str(s.d[120])}))
    assert card.n == card.hits == 30


def test_adjusted_flat_on_two_contract_bases_is_neither_up_nor_down():
    days = np.busday_offset("2024-01-02", np.arange(6))
    series = core.Series({"unit": "price"}, days, [100., 101., 98., 98., 98., 98.])
    tape = history.measurements(series, rolls={str(days[2])})
    assert tape.forward[2][1] == 0
    outcomes = history.Outcomes.at_close(tape, 2)
    assert outcomes.total[-1] == 3 and outcomes.up[-1] == 1 and outcomes.down[-1] == 0
