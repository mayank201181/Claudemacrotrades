"""Generated curves over the live identifier registry. No IO or real quotations."""

from datetime import date, timedelta

import pytest

from history import accuracy_rates, extensions
from history.accuracy import Book


@pytest.fixture(scope="module")
def registry():
    return {s["id"]: s for s in extensions.universe() if s["asset_class"] == "Rates"}


def _day(i):
    return (date(2000, 1, 1) + timedelta(days=i)).isoformat()


def _run(registry, values, *, full=True, overrides=None):
    """Inputs are synthetic bp. Encode each as a desk shard in its native unit."""
    specs, meta, data = {}, {}, {}
    for key, observed in values.items():
        if isinstance(observed, list):
            observed = dict(enumerate(observed))
        row = {**registry.get(key, {}), **(overrides or {}).get(key, {})}
        assert row["id"] == key and row["unit"] in ("bp", "%")
        stamps = [_day(i) for i in sorted(observed)]
        scale = 100 if row["unit"] == "%" else 1
        specs[key] = row
        meta[key] = dict(row, rows=len(stamps), first=stamps[0], last=stamps[-1], status="ok")
        data[key] = dict(id=key, d=stamps, c=[observed[i] / scale for i in sorted(observed)],
                         rolls=[], **{col: [None] * len(stamps) for col in "ohl"})
    book = Book(specs, meta, data, full=full)
    accuracy_rates.run(book)
    return book.results()


@pytest.mark.parametrize(("key", "long", "short"), [
    ("US2Y10Y", "US10Y", "US2Y"), ("US5Y30Y", "US30Y", "US5Y"),
    ("US2Y30Y", "US30Y", "US2Y"), ("DIFF_EUR", "US2Y", "EU2Y"),
    ("DIFF_JPY", "US2Y", "JP2Y"),
])
def test_stored_spreads_use_actual_official_legs_and_units(registry, key, long, short):
    legs = {f"CRV_{long[:2]}_GOV_{long[2:]}": [1, 1, 1],
            f"CRV_{short[:2]}_GOV_{short[2:]}": [-1, -1, -1],
            key: [2, 2.01, -2]}
    audit = _run(registry, legs)[key]["rate_identity"]
    assert audit["unit"] == "bp" and audit["n"] == 3 and audit["failures"] == 1
    assert audit["date"] == _day(2) and abs(audit["worst"]) == pytest.approx(4)


def test_no_leg_carry_and_no_date_interpolation(registry):
    values = {"US2Y10Y": [0, 0], "CRV_US_GOV_2Y": [0, 0], "CRV_US_GOV_10Y": {0: 0, 2: 100}}
    checks = _run(registry, values)["US2Y10Y"]
    assert checks["rate_inputs"]["date"] == _day(1)
    assert checks["rate_inputs"]["reason"] == "missing_leg"
    result = checks["rate_identity"]
    assert result["status"] == "pass" and result["n"] == 1
    values["CRV_US_GOV_2Y"] = {1: 0}
    assert _run(registry, values)["US2Y10Y"]["rate_identity"]["status"] == "skip"


def test_precoverage_and_postcoverage_do_not_masquerade_as_missing_legs(registry):
    values = {"US2Y10Y": [1, 1, 1], "CRV_US_GOV_2Y": [0, 0, 0], "CRV_US_GOV_10Y": {1: 1}}
    inputs = _run(registry, values)["US2Y10Y"]["rate_inputs"]
    assert inputs["status"] == "pass" and inputs["n"] == 1
    values["CRV_US_GOV_10Y"] = {3: 1}
    inputs = _run(registry, values)["US2Y10Y"]["rate_inputs"]
    assert inputs["status"] == "skip" and inputs["reason"] == "outside_coverage"


def test_nonfinite_leg_cannot_validate_spread(registry):
    values = {"US2Y10Y": [0] * 3, "CRV_US_GOV_2Y": [0, float("nan"), 0], "CRV_US_GOV_10Y": [0] * 3}
    result = _run(registry, values)["US2Y10Y"]
    assert result["rate_inputs"]["date"] == _day(1)
    assert result["rate_identity"]["n"] == 2


def test_three_leg_fly_uses_the_belly_twice(registry):
    key = "DRV_US_GOV_2S5S10S"
    role = {key: dict(registry["US2Y10Y"], id=key, sub_class="Curve spread")}
    values = {"CRV_US_GOV_2Y": [2] * 2, "CRV_US_GOV_5Y": [5] * 2,
              "CRV_US_GOV_10Y": [10] * 2, key: [-2, 2]}
    audit = _run(registry, values, overrides=role)[key]["rate_identity"]
    assert audit["n"] == 2 and audit["failures"] == 1 and audit["date"] == _day(1)


def test_us_real_plus_breakeven_requires_matched_definitions(registry):
    target = "CRV_US_GOV_10Y"
    values = {target: [0, 0], "DFII10": [-1, -1], "T10YIE": [1, 2]}
    assert _run(registry, values)["T10YIE"]["rate_identity"]["failures"] == 1
    changed = {target: {"source": "Other publisher"}}
    result = _run(registry, values, overrides=changed)["T10YIE"]["rate_identity"]
    assert result["status"] == "skip" and result["reason"] == "unmatched_definition"


def test_benchmark_bp_vs_percentage_without_confusing_zero_rates(registry):
    # US10Y is retired into the official node on newer registries.
    legacy = {k: dict(registry["EU10Y"], id=k, source="Cash bond") for k in ("US10Y", "UK10Y")}
    values = {"US10Y": [15, -16], "CRV_US_GOV_10Y": [0, 0], "UK10Y": [100], "CRV_UK_GOV_10Y": [0]}
    result = _run(registry, values, overrides=legacy)
    assert result["US10Y"]["benchmark_curve"]["failures"] == 1
    assert result["UK10Y"]["benchmark_curve"]["reason"] == "fitted_zero_vs_bond"
    exact = _run(registry, {"EU10Y": [1], "CRV_EU_GOV_10Y": [0]})
    assert exact["EU10Y"]["benchmark_curve"]["status"] == "fail"


def test_middle_holes_including_two_neighbors_and_start_dates(registry):
    values = {"CRV_US_GOV_1Y": [0]*4, "CRV_US_GOV_2Y": {1: 0, 3: 0},
              "CRV_US_GOV_3Y": {0: 0, 1: 0, 3: 0}, "CRV_US_GOV_5Y": [0]*4}
    result = _run(registry, values)
    for key in ("CRV_US_GOV_2Y", "CRV_US_GOV_3Y"):
        gap = result[key]["curve_gap"]
        assert gap["date"] == _day(2) and gap["failures"] == 1 and gap["unit"] == "count"
        assert result[key]["curve_kink"]["n"] == 2
    assert result["CRV_US_GOV_2Y"]["curve_gap"]["n"] == 3


def test_signed_kink_beyond_both_sides_only(registry):
    center = "CRV_US_GOV_5Y"
    values = {"CRV_US_GOV_2Y": [-100, 0, 0, 0],
              center: [0, 60, 61, -70], "CRV_US_GOV_10Y": [100, 10, 10, 10]}
    audit = _run(registry, values)[center]["curve_kink"]
    assert audit["n"] == 4 and audit["failures"] == 2
    assert audit["date"] == _day(3) and abs(audit["worst"]) == pytest.approx(70)


def test_swap_window_uses_only_prior_overlapping_dates_even_in_append(registry):
    target = "USD5YSOFR"
    values = {target: [0]*60 + [30, 31], "CRV_US_GOV_5Y": [0]*62}
    check = _run(registry, values, full=False)[target]["swap_spread"]
    assert check["n"] == 2 and check["failures"] == 1 and check["date"] == _day(61)
    values["CRV_US_GOV_5Y"] = {i: 0 for i in range(2, 62)}
    assert _run(registry, values)[target]["swap_spread"]["status"] == "skip"


def test_swap_band_is_specific_to_market_and_tenor(registry):
    values = {"USD5YSOFR": [0]*60 + [50], "CRV_US_GOV_5Y": [0]*61,
              "CRV_US_SWAP_10Y": [-10, 10]*30 + [50], "CRV_US_GOV_10Y": [0]*61}
    result = _run(registry, values)
    assert result["USD5YSOFR"]["swap_spread"]["status"] == "fail"
    assert result["CRV_US_SWAP_10Y"]["swap_spread"]["status"] == "pass"


def test_swap_band_rolls_after_252_and_ignores_future_observations(registry):
    values = {"USD5YSOFR": [100] * 300 + [0] * 252 + [80] * 90, "CRV_US_GOV_5Y": [0] * 642}
    verdict = _run(registry, values)["USD5YSOFR"]["swap_spread"]
    assert verdict["date"] == _day(300)
    # After 252 unchanged spreads every one of the final 90 moves is beyond
    # the lagged median. A lifetime median or a look-ahead band misses them.
    assert verdict["failures"] == 126 + 90


def test_trade_median_five_year_matches_its_own_index_only(registry):
    values = {"CRV_EU_SWAP_2Y": [0], "EUR5YESTR": [200], "EUR5YEURIBOR6M": [0],
              "CRV_EU_SWAP6M_10Y": [0], "CRV_EU_SWAP6M_20Y": [0]}
    result = _run(registry, values)
    assert "curve_kink" not in result.get("EUR5YESTR", {})
    assert result["CRV_EU_SWAP6M_10Y"]["curve_kink"]["status"] == "pass"
    usd = {"CRV_US_SWAP_3Y": [0], "USD5YSOFR": [200], "CRV_US_SWAP_7Y": [0]}
    assert _run(registry, usd)["USD5YSOFR"]["curve_kink"]["status"] == "fail"
