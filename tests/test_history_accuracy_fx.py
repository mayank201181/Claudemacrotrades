"""In-memory artificial quotes for the History consistency checks."""
from copy import deepcopy
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from history import accuracy_fx as fx, sources
from history.accuracy import Book


def day(i):
    return (date(2000, 1, 3) + timedelta(days=i)).isoformat()


def sample(values, *, opens=None, start=0):
    return dict(d=[day(i + start) for i in range(len(values))], c=values,
                o=opens or [None] * len(values), h=[None] * len(values), l=[None] * len(values))


def spot(key, feed="duka"):
    return dict(id=key, asset_class="FX", feed=feed, unit="price")


def check(data, *, specs=None, meta=None, full=True):
    specs = specs or {key: spot(key) for key in data}
    book = Book(specs, {key: (meta or {}).get(key, {}) for key in data}, data, full=full)
    original = deepcopy(data)
    fx.run(book)
    assert data == original
    return book


@pytest.mark.parametrize("pair,left,right,x,y,expected", [
    ("EURJPY", "EURUSD", "USDJPY", 2, 3, 6),
    ("EURGBP", "EURUSD", "GBPUSD", 2, 4, 0.5),
    ("CADJPY", "USDCAD", "USDJPY", 2, 4, 2),
    ("CADGBP", "USDCAD", "GBPUSD", 2, 4, 0.125),
])
def test_close_and_open_orientations_and_no_extremes(pair, left, right, x, y, expected):
    data = {left: sample([x], opens=[x]), right: sample([y], opens=[y]),
            pair: sample([expected], opens=[expected * 1.05])}
    for candle in data.values():
        candle.update(h=[1234], l=[0.01])
    book = check(data)
    assert set(book.results()[pair]) == {"fx_triangle_open", "fx_triangle_close"}
    assert book.results()[pair]["fx_triangle_close"]["status"] == "pass"
    assert book.results()[pair]["fx_triangle_open"]["worst"] == pytest.approx(500)
    assert [r["bp"] for r in book.top()] == [0]


def test_only_same_date_native_observations_and_separate_open_scoring():
    data = {"EURUSD": sample([2] * 5, opens=[2] * 5),
            "USDJPY": sample([3] * 3, start=1),
            "EURJPY": sample([12, 12, 6, 6, 12], opens=[8] * 5)}
    book = check(data, meta={"EURUSD": {"prefix_last": day(0)},
                            "USDJPY": {"primary_first": day(2), "splice": day(3)}})
    result = book.results()["EURJPY"]
    assert result["fx_triangle_close"]["n"] == 2
    assert result["fx_triangle_open"]["status"] == "skip"
    assert {r["date"] for r in book.top()} == {day(2), day(3)}
    specs = {k: spot(k) for k in data}
    specs["USDJPY"]["feed"] = "h10"
    assert not check(data, specs=specs).top()


def test_computed_cross_requires_both_native_legs_and_does_not_enter_ranking():
    data = {"AUDUSD": sample([2, 2, 2]), "USDTWD": sample([4, 4, 4]),
            "AUDTWD": sample([3, 7, 8, 8])}
    specs = {k: spot(k, "cross" if k == "AUDTWD" else "nyhour") for k in data}
    book = check(data, specs=specs, meta={"USDTWD": {"prefix_last": day(0)}})
    checks = book.results()["AUDTWD"]
    assert checks["fx_inputs"]["failures"] == 2
    assert checks["fx_computed"]["n"] == 2
    assert checks["fx_computed"]["worst"] == pytest.approx(-1250)
    assert not book.top()


def test_actual_cross_constructor_requires_same_day_and_cut(monkeypatch):
    specs = {"EURUSD": spot("EURUSD"), "USDJPY": spot("USDJPY", "nyhour")}
    ctx = SimpleNamespace(specs=specs)

    def direct(ctx, key, feed, start, end):
        assert feed in {"duka", "nyhour"}
        base = 0 if key == "EURUSD" else 1
        return [[day(i), None, None, None, i + base + 1] for i in (base, base + 1)]

    monkeypatch.setattr(sources, "_direct", direct)
    rows = sources._ny_cross(ctx, "EURJPY", day(0), day(2))
    assert rows == [[day(1), None, None, None, 6]]
    specs["USDJPY"]["feed"] = "h10"
    with pytest.raises(ValueError, match="native"):
        sources._ny_cross(ctx, "EURJPY", day(0), day(2))


def test_cross_allowances_ranking_and_daily_window():
    data = {"EURUSD": sample([1] * 25)}
    for ccy in ("GBP", "SGD", "INR"):
        data["USD" + ccy] = sample([2] * 25)
        data["EUR" + ccy] = sample([2 * (1 + b / 10000) for b in [80] * 5 + [10] * 20])
    book = check(data, full=False)
    for ccy, status in (("GBP", "fail"), ("SGD", "pass"), ("INR", "pass")):
        item = book.results()["EUR" + ccy]["fx_triangle_close"]
        assert item["n"] == 20 and item["status"] == status
    assert len(book.top()) == 10
    assert all(r["date"] >= day(5) and r["bp"] == pytest.approx(10) for r in book.top())
    result = check(data)
    assert result.top()[0]["bp"] == pytest.approx(80)
    assert result.top(recent=True)[0]["bp"] == pytest.approx(10)


def test_inverse_strict_rounding_and_historical_fixing_exclusions():
    book = check({"EURUSD": sample([3] * 3), "USDEUR": sample([1, 0.3333, 0.34])},
                 meta={"USDEUR": {"primary_first": day(1)}})
    for key in ("EURUSD", "USDEUR"):
        result = book.results()[key]["fx_inverse"]
        assert result["n"] == 2 and result["failures"] == 1
        assert result["date"] == day(2) and result["worst"] == pytest.approx(200)


def test_explicit_duplicate_converts_units_and_ignores_ambiguous_search_labels():
    data = {"EU2Y": sample([-10, 0, 10]), "CRV_EU_GOV_2Y": sample([-0.1, 0, 0.11]),
            "DE2Y": sample([11]), "CRV_DE_GOV_2Y": sample([7])}
    specs = {k: dict(asset_class="Rates", unit="%" if k.startswith("CRV") else "bp",
                     aliases="DE2Y EU2Y") for k in data}
    result = check(data, specs=specs).results()
    assert result["EU2Y"]["duplicate"]["worst"] == pytest.approx(-1)
    assert result["CRV_EU_GOV_2Y"]["duplicate"]["failures"] == 1
    assert "duplicate" not in result["DE2Y"] and "duplicate" not in result["CRV_DE_GOV_2Y"]


def test_provider_duplicate_requires_identical_series_and_cut():
    data = {k: sample([1 + i]) for i, k in enumerate(("IDX", "ALT", "LATE"))}
    specs = {k: dict(asset_class="Equities", unit="price", source="Example",
                     symbol="INDEX", source_url="https://example.org/index",
                     calendar="FX" if k == "LATE" else "XNYS") for k in data}
    result = check(data, specs=specs).results()
    assert result["IDX"]["duplicate"]["failures"] == 1
    assert "duplicate" not in result["LATE"]


def test_iv_band_and_correlation_use_only_matching_positive_dates_and_tenors():
    data = {"EURUSD_IV_1M": sample([3] * 6), "USDJPY_IV_1M": sample([4] * 5),
            "EURJPY_IV_1M": sample([1, 7, 8, 0, 0.5, 151]),
            "EURJPY_IV_1W": sample([2]), "EURUSD_IV_1W": sample([7])}
    specs = {k: dict(asset_class="Vol", unit="%", feed="dtcc", symbol=k[:6]) for k in data}
    result = check(data, specs=specs).results()
    band = result["EURJPY_IV_1M"]["iv_band"]
    assert band["n"] == 6 and band["failures"] == 2 and band["worst"] == 1
    triangle = result["EURJPY_IV_1M"]["iv_triangle"]
    assert triangle["n"] == 4 and triangle["failures"] == 2
    assert triangle["worst"] == pytest.approx(0.625)  # opposite USD directions
    assert result["EURJPY_IV_1W"]["iv_triangle"]["status"] == "skip"


def test_unavailable_series_cannot_be_given_a_pass():
    specs = {"AUDTHB": spot("AUDTHB", "cross"),
             "EURGBP_IV_1M": dict(asset_class="Vol", feed="dtcc", unit="%")}
    results = check({}, specs=specs).results()
    assert results["AUDTHB"]["fx_inputs"]["status"] == "skip"
    assert results["AUDTHB"]["fx_computed"]["status"] == "skip"
    assert results["EURGBP_IV_1M"]["iv_band"]["status"] == "skip"
    assert results["EURGBP_IV_1M"]["iv_triangle"]["status"] == "skip"


@pytest.mark.parametrize("bad,reason", [
    ("CADJPY", "direct_gap"), ("USDCAD", "base_leg_gap"), ("USDJPY", "quote_leg_gap")])
def test_isolate_one_bad_quote_only_after_checking_the_other_venue(bad, reason):
    values = {"CADJPY":2, "USDCAD":3, "USDJPY":6}
    observations = {k: sample([v * (4 if k == bad else 1)]) for k,v in values.items()}
    specs = {k: dict(spot(k), second_feed="nyhour") for k in values}
    second = {k: {day(0):v} for k,v in values.items()}
    b = Book(specs, {}, observations, secondary=second)
    fx.run(b)
    assert b.top()[0]["reason"] == reason
    assert b.results()["CADJPY"]["fx_triangle_close"]["reason"] == reason
    second["CADJPY"][day(0)] *= 5
    b = Book(specs, {}, observations, secondary=second)
    fx.run(b)
    assert b.top()[0]["reason"] == "scale_or_symbol"
    specs["CADJPY"]["second_feed"] = "h10"
    second["CADJPY"][day(0)] = values["CADJPY"]
    b = Book(specs, {}, observations, secondary=second)
    fx.run(b)
    assert b.top()[0]["reason"] == "scale_or_symbol"
