"""Generated History bar audits. No source downloads or stored quotations."""
from datetime import date, timedelta
from copy import deepcopy

import pytest

from history.accuracy import Book
from history import accuracy_bars as checks
from scripts.freshness import is_session


def sessions(n):
    first = date(2026, 1, 5)
    return [str(day) for i in range(2*n + 2)
            if is_session("FX", day := first + timedelta(days=i))][:n]


def build(values, *, days=None, key="TEST", meta=None, fields=None, other=None, full=True, **spec):
    labels = days if days is not None else sessions(len(values))
    spec = dict(dict(id=key, asset_class="FX", unit="price", calendar="FX",
                     feed="duka", second_feed="nyhour"), **spec)
    item = dict(dict(first=labels[0], last=labels[-1], rows=len(labels)), **(meta or {}))
    data = dict(id=key, d=labels, c=values, rolls=[], **{k: [None]*len(values) for k in "ohl"})
    data.update(fields or {})
    return Book({key: spec}, {key: item}, {key: data}, full=full, secondary={key: other or {}})


def run(values, **options):
    book = build(values, **options)
    before = deepcopy(book.data)
    checks.run(book)
    assert before == book.data
    return next(iter(book.results().values()))


@pytest.mark.parametrize("field,value,reason", [
    ("o", None, "partial_candle"), ("o", 20, "candle_bounds"),
    ("l", 14, "candle_bounds"), ("l", -1, "nonpositive"),
    ("h", float("inf"), "partial_candle"), ("c", None, "invalid_close"),
    ("c", 0, "candle_bounds"), ("c", True, "invalid_close"),
])
def test_candle_and_finite_fields(field, value, reason):
    data = dict(o=[10], h=[13], l=[9], c=[11])
    data[field] = [value]
    result = run(data.pop("c"), fields=data)["integrity"]
    assert result["reason"] == reason and result["failures"] == 1
    assert run([1])["integrity"]["status"] == "pass"


def test_invalid_shape_order_and_duplicate_dates():
    assert run([1], fields={"o": []})["integrity"]["reason"] == "column_lengths"
    assert run([1], days=["2026-02-31"])["integrity"]["reason"] == "invalid_date"
    a, b, c = sessions(3)
    assert run([1, 1], days=[a, a])["integrity"]["reason"] == "duplicate_date"
    assert run([1, 1, 1], days=[a, c, b])["integrity"]["reason"] == "unordered_date"
    assert run([1, 1], meta={"expected": a})["integrity"]["reason"] == "future_date"


@pytest.mark.parametrize("asset,unit,key,allowed", [
    ("Rates", "%", "YT", True), ("Rates", "bp", "SPREAD", True),
    ("FX", "pips", "FWD", True), ("Commodities", "price", "WTI", True),
    ("Commodities", "price", "WTI_SPOT", True), ("Commodities", "price", "GOLD", False),
    ("Rates", "price", "BOND", False), ("FX", "price", "SPOT", False),
    ("Equities", "price", "SHARE", False), ("Vol", "%", "IV", False),
])
def test_nonpositive_rules(asset, unit, key, allowed):
    result = run([-1, 0, 1], asset_class=asset, unit=unit, key=key)["integrity"]
    assert result["failures"] == (0 if allowed else 2)


def test_two_directions_of_unit_step():
    result = run([1, 100, 1])["integrity"]
    assert result["reason"] == "unit_step" and result["failures"] == 2


def test_holidays_and_weekends_on_actual_calendar():
    days = ["2026-11-25", "2026-11-26", "2026-11-27", "2026-11-28"]
    result = run([1]*4, days=days, calendar="XNYS", asset_class="Equities")
    assert result["calendar"]["failures"] == 2
    assert result["calendar"]["reason"] == "off_calendar"
    assert result["gaps"]["status"] == "pass"
    native = run([1]*4, days=days)
    assert native["calendar"]["failures"] == 1


def test_historical_fx_cut_calendar_and_native_source_boundary():
    # Fed Thanksgiving closure on a valid FX date. No secondary comparison
    # or jump across the noon to New York transition.
    days = ["2026-11-25", "2026-11-26", "2026-11-27", "2026-11-30"]
    other = dict.fromkeys(days, 2)
    result = run([1, 1, 2, 2], days=days, other=other, meta={
        "prefix": "Fed H.10 · noon NY", "primary_first": days[2], "splice": days[3]})
    assert result["calendar"]["failures"] == 1
    assert result["secondary"]["n"] == 2 and result["secondary"]["status"] == "pass"
    assert result["jumps"]["n"] == 1
    # TARGET and Fed calendars are different on this date.
    result = run([1, 1, 2, 2], days=days, other=other,
                 meta={"prefix": "ECB reference fixing", "prefix_last": days[1]})
    assert result["calendar"]["status"] == "pass" and result["secondary"]["n"] == 2


@pytest.mark.parametrize("asset,unit,base,delta,reported", [
    ("Rates", "bp", -1, 2, "bp"), ("Rates", "%", -1, .02, "bp"),
    ("Rates", "price", 100, .25, "%"), ("FX", "price", 100, .10, "%"),
    ("Vol", "%", 100, .25, "%"), ("Commodities", "price", 100, .25, "%"),
    ("Equities", "price", 100, .25, "%"),
])
def test_secondary_tolerances_and_units(asset, unit, base, delta, reported):
    a, b, c = sessions(3)
    result = run([base]*3, other={a: base+delta, c: base+2*delta}, asset_class=asset,
                 unit=unit, accuracy_reference=True)["secondary"]
    assert result["n"] == 2 and result["failures"] == 1 and result["date"] == c
    assert result["unit"] == reported
    assert result["worst"] == pytest.approx(-4 if reported == "bp" else -2*delta)


@pytest.mark.parametrize("feed,second", [
    ("nyhour", "h10"), ("duka", "ecbfx"), ("nyhour", "latam"),
    ("curve", "swea"), ("curve", "curve"), ("swap_curve", ""),
    ("forward_prints", ""), ("other", "unknown"),
])
def test_different_cuts_inputs_and_unverified_identity_are_not_checks(feed, second):
    result = run([100, 125], other=dict.fromkeys(sessions(2), 100),
                 feed=feed, second_feed=second, second="Comparison")
    assert result["secondary"]["status"] == "skip"
    assert result["jumps"]["reason"] == "unconfirmed_move"


def test_jump_confirmation_requires_two_actual_same_date_endpoints():
    a, b = sessions(2)
    ok = run([100, 110], other={a: 100, b: 110})["jumps"]
    assert ok["confirmed"] == 1 and ok["status"] == "pass" and ok["n"] == 1
    for refs in ({a: 100}, {b: 110}, {}):
        assert run([100, 110], other=refs)["jumps"]["reason"] == "unconfirmed_move"
    assert run([100, 110], other={a: 100, b: 100})["jumps"]["reason"] == "primary_only_jump"
    assert run([100, 110], other={a: 100, b: 90})["jumps"]["reason"] == "move_disagreement"
    roll = run([100, 110], fields={"rolls": [b]})["jumps"]
    assert roll["rolls"] == 1 and roll["failures"] == 0


def test_mad_is_prior_only_and_daily_can_use_unscored_history():
    closes = [100 + (i % 3) / 100 for i in range(80)] + [102]
    for full in (False, True):
        result = run(closes, full=full)["jumps"]
        assert result["failures"] == 1 and result["reason"] == "unconfirmed_move"
        assert result["n"] == (80 if full else 20)
    assert run(closes[:15] + [102])["jumps"]["status"] == "pass"


def test_yield_moves_use_signed_bp_and_not_percentage_returns_at_zero():
    result = run([-.01, 0, .01, -.6], asset_class="Rates", unit="%")["jumps"]
    assert result["failures"] == 1 and result["unit"] == "bp"
    assert result["worst"] == pytest.approx(-61)


def test_count_all_gap_runs_list_material_only_and_recount_in_daily_mode():
    days = sessions(45)
    labels = days[:3] + days[4:7] + days[16:]
    for full in (True, False):
        book = build([1]*len(labels), days=labels, meta={"gaps": 2}, full=full)
        checks.run(book)
        assert book.gap_counts["TEST"] == 2
        assert book.gap_list["TEST"] == [[days[7], days[15], 9]]
        assert book.results()["TEST"]["coverage"]["status"] == "pass"
        assert book.results()["TEST"]["gaps"]["failures"] == int(full)
        assert book.results(recent=True)["TEST"]["gaps"]["status"] == "pass"
    assert run([1]*len(labels), days=labels, meta={"gaps": 1})["coverage"]["reason"] == "gap_count"
    assert run([1], meta={"rows": 3})["coverage"]["reason"] == "row_count"
    assert run([1], meta={"first": days[3]})["coverage"]["reason"] == "coverage_dates"


def test_sparse_print_market_does_not_impute_sessions_or_daily_moves():
    days = sessions(45)[::10]
    book = build([i+1 for i in range(len(days))], days=days, meta={"cadence": "print"})
    checks.run(book)
    assert book.gap_counts["TEST"] == 0 and not book.gap_list["TEST"]
    assert book.results()["TEST"]["gaps"]["reason"] == "print_driven"
    assert book.results()["TEST"]["jumps"]["status"] == "skip"


def test_exchange_working_saturday_and_local_holiday_rules():
    # MNB opened for its replacement banking session. FX was closed.
    days = ["2026-01-09", "2026-01-10", "2026-01-12"]
    result = run([1]*3, days=days, calendar="HUF", asset_class="Rates", unit="bp",
                 source="DTCC public CFTC Part 43")
    assert result["calendar"]["status"] == "pass"
    assert result["gaps"]["reason"] == "print_driven"
    assert run([1]*3, days=days)["calendar"]["failures"] == 1
    assert run([1], days=["2026-06-02"], calendar="FX+MYR")["calendar"]["reason"] == "off_calendar"


def test_unavailable_calendar_skips_session_metrics_only():
    for calendar in ("UNKNOWN", None):
        result = run([1, 2], calendar=calendar)
        assert result["integrity"]["status"] == "pass"
        assert result["jumps"]["status"] == "skip"
        for code in ("calendar", "gaps"):
            assert result[code]["reason"] == "calendar_unavailable"


def test_forward_points_can_have_signed_levels_but_not_negative_spots():
    result = run([-10, 10, -95], unit="pips", feed="forward_prints", second_feed="",
                 fields={"spot": [None, 1, -1]})
    assert result["integrity"]["reason"] == "invalid_spot"
    assert result["integrity"]["failures"] == 1
    assert result["jumps"]["unit"] == "pips" and result["jumps"]["worst"] == -105
    assert result["secondary"]["reason"] == "no_reference"
    assert run([1], fields={"spot": []})["integrity"]["reason"] == "column_lengths"


def test_material_gap_is_strictly_longer_than_calendar_closure():
    days = sessions(37)
    # Longest scheduled FX closure in 2026 lasts three calendar days.
    labels = days[:25] + days[28:30] + days[34:]
    book = build([1]*len(labels), days=labels, full=False)
    checks.run(book)
    assert book.gap_counts["TEST"] == 2
    assert book.gap_list["TEST"] == [[days[30], days[33], 4]]
    result = book.results(recent=True)["TEST"]["gaps"]
    assert result["date"] == days[34] and result["worst"] == 4


def test_same_day_historical_returns_are_not_compared_with_the_later_native_cut():
    days = sessions(4)
    result = run([100, 110, 111, 111], days=days, other=dict.fromkeys(days, 111),
                 meta={"prefix": "Fed H.10 · noon NY", "primary_first": days[2]})
    assert result["jumps"]["reason"] == "unconfirmed_move"
    assert result["secondary"]["n"] == 2


def test_contaminated_high_is_visible_even_when_both_close_checks_pass():
    days = sessions(2)
    result = run([100, 100], days=days, other=dict.fromkeys(days, 100),
                 fields={"o": [100, 100], "l": [99, 99], "h": [101, 1000]})
    assert all(result[k]["status"] == "pass" for k in ("integrity", "jumps", "secondary"))
    span = result["intraday_range"]
    assert span["n"] == 2 and span["failures"] == 1 and span["date"] == days[1]
    assert span["reason"] == "extreme_range" and span["unit"] == "%"
    assert span["worst"] == pytest.approx(901)


@pytest.mark.parametrize("asset,unit,band", [
    ("FX", "price", 10), ("Commodities", "price", 30), ("Vol", "%", 30),
    ("Rates", "price", 30), ("Equities", "price", 30),
])
def test_range_threshold_and_one_sided_low(asset, unit, band):
    result = run([100, 100], asset_class=asset, unit=unit, fields={
        "o": [100, 100], "h": [100, 100], "l": [100-band, 99-band]})
    span = result["intraday_range"]
    assert span["n"] == 2 and span["failures"] == 1 and span["worst"] == pytest.approx(band + 1)


def test_intraday_range_excludes_rolls_close_only_rows_and_non_native_candles():
    days = sessions(4)
    candles = {"o": [100], "h": [200], "l": [99]}
    result = run([100]*4, days=days, meta={"prefix": "ECB reference fixing", "primary_first": days[1]},
                 fields={"o": [100, None, 100, 100], "h": [200, None, 200, 101],
                         "l": [99, None, 99, 99], "rolls": [days[2]]})
    assert result["intraday_range"]["n"] == 1 and result["intraday_range"]["status"] == "pass"
    for options in (dict(), dict(fields=candles, feed="cross"), dict(fields=candles, bar_type="close"),
                    dict(fields={**candles, "rolls": [days[0]]}), dict(fields={**candles, "l": [-1]})):
        assert run([100], **options)["intraday_range"]["status"] == "skip"


def test_range_skips_signed_rates_but_accepts_signed_energy_and_ignores_zero_open():
    fields = dict(o=[-10, 0], h=[1, 1], l=[-10, -10])
    for asset, unit in (("Rates", "bp"), ("Rates", "%"), ("FX", "pips")):
        result = run([-9, -1], fields=fields, asset_class=asset, unit=unit)
        assert result["intraday_range"]["status"] == "skip"
    result = run([-9, -1], fields=fields, asset_class="Commodities", key="WTI")
    assert result["integrity"]["status"] == "pass"
    assert result["intraday_range"]["n"] == 1
    assert result["intraday_range"]["worst"] == pytest.approx(110)
