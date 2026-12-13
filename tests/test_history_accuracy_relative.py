"""Synthetic instruments and dates only. Never read the private shards."""
from copy import deepcopy
from datetime import date, timedelta
from math import exp

import pytest

from history.accuracy import Book
from history.accuracy_relative import run


def _dates():
    day = date(2024, 1, 1)
    while True:
        if day.weekday() < 5:
            yield day.isoformat()
        day += timedelta(days=1)


def _series(values, spot=None, rolls=()):
    days = [d for d, _ in zip(_dates(), values)]
    result = {"d": days, "c": values, "rolls": list(rolls)}
    if spot is not None:
        result["spot"] = [spot] * len(values)
    return result


def _check(shards, specs=None, **kwargs):
    registry = {k: dict(id=k, unit="%" if k.startswith("CRV_") else
                        "pips" if k.startswith("FWD_") else "price") for k in shards}
    for k, extra in (specs or {}).items():
        registry[k].update(extra)
    original = deepcopy(shards)
    book = Book(registry, {}, shards, **kwargs)
    run(book)
    assert shards == original
    return book.results()


USD, JPY, GBP = "CRV_US_SWAP_1Y", "CRV_JP_SWAP_1Y", "CRV_UK_OIS_1Y"
FWD = "FWD_USDJPY_1Y_O"


def _yen(n=81):
    # Ratio chosen to test both SOFR accrual and JPY pip scaling.
    points = (1.01 / (1 + .04 * 365 / 360) - 1) * 120 * 100
    return {USD: _series([4.0] * n), JPY: _series([1.0] * n),
            FWD: _series([points] * n, 120)}


def test_parity_only_records_diagnostics_and_warms_before_incremental_window():
    shards = _yen()
    for i in range(81):
        # Vary the differential to catch incorrect pip scales or sign.
        rate = 0.02 + (i % 2) * .04
        shards[USD]["c"][i] = rate * 100
        shards[FWD]["c"][i] = (1.01 / (1 + rate * 365 / 360) - 1) * 120 * 100
    shards[FWD]["c"][-1] *= -1
    results = _check(shards, full=False)[FWD]
    for code in ("fwd_cip", "fwd_sign"):
        row = results[code]
        assert row["status"] == "fail" and row["failures"] == 1
        assert row["n"] == 20 and row["date"] == shards[FWD]["d"][-1]
        assert row["unit"] == "bp" and row["worst"] > 0
    assert set(results) == {"fwd_cip", "fwd_sign", "fwd_term"}


def test_same_date_sonia_continuous_vs_sofr_simple_and_structural_basis():
    key = "FWD_GBPUSD_1Y_O"
    rates = [0.01] * 60 + [.05]
    points = [((1 + .03 * 365 / 360) / exp(r) - 1) * 1.25 * 10_000 for r in rates]
    shards = {GBP: _series([r * 10_000 for r in rates]), USD: _series([3.] * len(rates)),
              key: _series(points, 1.25)}
    out = _check(shards, {GBP: {"unit": "bp"}})[key]
    assert out["fwd_cip"]["status"] == out["fwd_sign"]["status"] == "pass"
    reversed_sign = _yen()
    reversed_sign[FWD]["c"] = [-v for v in reversed_sign[FWD]["c"]]
    result = _check(reversed_sign)[FWD]
    assert result["fwd_sign"]["status"] == "pass"  # normal historical basis
    reversed_sign[FWD]["c"][-1] += 24
    assert _check(reversed_sign)[FWD]["fwd_cip"]["worst"] == pytest.approx(20)


def test_parity_skips_wrong_tenor_date_spot_bucket_and_short_history():
    shards = _yen()
    assert _check(shards, {JPY: {"tenor": "3M"}})[FWD]["fwd_cip"]["reason"] == "missing_tenor_rate"
    for leg, field in ((FWD, "spot"), (JPY, "c")):
        unavailable = _yen()
        unavailable[leg][field] = [None] * 81
        assert _check(unavailable)[FWD]["fwd_cip"]["status"] == "skip"
    mismatched = _yen()
    mismatched[USD]["d"] = [day.replace("2024", "2023") for day in mismatched[USD]["d"]]
    assert _check(mismatched)[FWD]["fwd_cip"]["reason"] == "no_overlap"
    assert _check(_yen(60))[FWD]["fwd_cip"]["reason"] == "insufficient_history"
    tape = "FWD_USDJPY_1Y_T"
    shards[tape] = shards.pop(FWD)
    assert _check(shards)[tape]["fwd_sign"]["reason"] == "bucketed_maturity"


def test_term_monotone_absolute_points_with_same_source_and_carry_filter():
    keys = [f"FWD_GBPUSD_{term}_O" for term in ("1W", "1M", "3M", "1Y")]
    shards = {k: _series([-v, -v, -.001], 1.) for k, v in zip(keys, (7, 30, 91, 365))}
    shards[keys[2]]["c"][1] = -4
    shards["FWD_GBPUSD_2W_T"] = _series([-500] * 3, 1.)
    out = _check(shards)
    assert out[keys[0]]["fwd_term"]["status"] == "skip"
    assert out[keys[1]]["fwd_term"]["status"] == out[keys[3]]["fwd_term"]["status"] == "pass"
    row = out[keys[2]]["fwd_term"]
    assert (row["n"], row["failures"], row["worst"], row["unit"]) == (2, 1, -26, "pips")


@pytest.mark.parametrize("contract,cash", [
    ("WTI", "WTI_SPOT"), ("BRENT", "BRENT_SPOT"), ("NATGAS", "NATGAS_SPOT"),
    ("GOLD_FUT", "XAUUSD"), ("SILVER_FUT", "XAGUSD")])
def test_basis_excludes_rolls_and_uses_only_past_observations(contract, cash):
    future = _series([101.] * 60 + [200., 101., 103.])
    future["rolls"] = [future["d"][60]]
    out = _check({contract: future, cash: _series([100.] * 63)})[contract]["futures_basis"]
    assert (out["n"], out["failures"], out["unit"]) == (2, 1, "bp")
    assert out["worst"] == pytest.approx(200) and out["date"] == future["d"][-1]


def test_basis_rejects_invalid_physical_match():
    out = _check({"COPPER": _series([1.]), "LME_COPPER": _series([2.])},
                 {"COPPER": {"asset_class": "Commodities", "sub_class": "Future"}})
    assert out["COPPER"]["futures_basis"]["reason"] == "unverified_grade"


def _funds(key="CSI300_ETF", index="CSI300"):
    values = [100. + i % 3 for i in range(61)]
    return {key: _series(values), index: _series([x * 10 for x in values])}


@pytest.mark.parametrize("key,index", [("CSI300_ETF", "CSI300"), ("QQQ", "NDX"), ("SPY", "SPX")])
def test_tracking_gap_requires_exact_ex_date_and_explanatory_amount(key, index):
    shards = _funds(key, index)
    prev, last = shards[key]["d"][-2:]
    shards[key]["c"][-1] -= 3
    adjusted = _check(shards, dividends={key: {last: 3.}})[key]
    assert adjusted["etf_corr"]["status"] == adjusted["etf_gap"]["status"] == "pass"
    assert adjusted["etf_corr"]["n"] == 1 and adjusted["etf_gap"]["n"] == 60
    for dividends in ({prev: 3.}, {last: .5}, {}):
        gap = _check(shards, dividends={key: dividends})[key]["etf_gap"]
        assert gap["failures"] == 1 and gap["date"] == last and gap["unit"] == "bp"


def test_correlation_needs_sixty_matching_single_session_returns():
    shards = _funds()
    fund = shards["CSI300_ETF"]
    fund["c"] = [200. - v for v in fund["c"]]
    row = _check(shards, full=False)["CSI300_ETF"]["etf_corr"]
    assert row["failures"] == 1 and row["unit"] == "r"
    fund["c"][30] = None
    incomplete = _check(shards)["CSI300_ETF"]
    assert incomplete["etf_corr"]["status"] == "skip"
    assert incomplete["etf_gap"]["n"] == 58
    proxy = _check({"EEM": fund, "SPX": shards["CSI300"]})["EEM"]
    assert proxy["etf_gap"]["reason"] == "no_matching_index"


def test_two_series_missing_the_same_session_do_not_create_a_daily_gap():
    days = ["2024-01-03", "2024-01-04", "2024-01-08", "2024-01-09"]
    data = {"SPY": {"d": days, "c": [1, 1, 2, 2]}, "SPX": {"d": days, "c": [1] * 4}}
    out = _check(data, {"SPY": {"calendar": "XNYS"}})["SPY"]
    assert out["etf_gap"]["n"] == 2 and out["etf_gap"]["status"] == "pass"


def test_constant_returns_do_not_claim_a_correlation_pass():
    data = {"SPY": _series([1.] * 61), "SPX": _series([2.] * 61)}
    out = _check(data)["SPY"]["etf_corr"]
    assert out["status"] == "skip" and out["reason"] == "zero_variance"
