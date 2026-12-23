"""Synthetic Part 43 regression checks. No reports or market data in Git."""
import csv
from datetime import date, datetime, UTC
from io import StringIO
from zipfile import ZipFile

import pytest

from history import swap_curves as sc
from history.engine import observation
from tests.technicals.test_sdr_prints import row, update


def parse(tmp_path, events, curve=True):
    path = tmp_path / "synthetic.zip"
    csvfile = StringIO()
    writer = csv.DictWriter(csvfile, fieldnames=sorted(sc.prints._REQUIRED | {"Platform identifier"}))
    writer.writeheader()
    writer.writerows(events)
    with ZipFile(path, "w") as archive:
        archive.writestr("CFTC_CUMULATIVE_RATES_2026_02_10.csv", csvfile.getvalue())
    return sc.prints.parse_archive(path, curve_key=sc._key if curve else None)


def test_tenor_changes_reclassify_without_duplication(tmp_path):
    terms = {"Expiration Date": "2028-02-12", "Platform identifier": "TWSF"}
    events = [row(1, **terms), row(2), row(3, **terms),
              update(4, 1, **{"Expiration Date": "2036-02-12", "Platform identifier": "BBSF"}),
              update(5, 3, "CANC")]
    curve = sc.prints.aggregate_archives([parse(tmp_path, events)], groups_for=sc._groups)
    assert "USDSOFR:2" not in curve
    assert curve["USDSOFR:10:holdout"]["2026-02-10"]["print_count"] == 1
    assert "USDSOFR:10:reference" not in curve
    original = sc.prints.aggregate_archives([parse(tmp_path, events, curve=False)])
    assert curve["USDSOFR:5"] == original["USDSOFR"]
    assert original["USDSOFR"]["2026-02-10"]["print_count"] == 1


def test_invalid_terms_and_reset_still_rejected(tmp_path):
    events = [row(1, **{"Expiration Date": "2026-11-12"}),
              row(2, **{"Expiration Date": "2056-02-12", "Package indicator": "TRUE"}),
              row(3, **{"Expiration Date": "2027-02-12", "UPI Underlier Name": "USD-SOFR CME Term"}),
              row(4, **{"Execution Timestamp": "1900-01-01T00:00:00Z"}),
              row(5, **{"Expiration Date": "2028-02-12", "Effective Date": "2026-03-05"})]
    assert not parse(tmp_path, events)["trades"]


def test_disjoint_venue_reference_and_missing_platform():
    assert list(sc._groups("a:1:TWSF")) == ["a:1", "a:1:reference"]
    assert list(sc._groups("a:1:BBSF")) == ["a:1", "a:1:holdout"]
    assert list(sc._groups("a:1:XOFF")) == ["a:1"]
    assert list(sc._groups("a:1:XXXX")) == ["a:1"]


def test_venues_are_compared_on_every_common_day():
    bars = {f"2026-01-{i:02}": dict(close=i, print_count=3) for i in range(1, 7)}
    def check(*gaps):
        return sc._compare(bars, {d: i + gap for i, (d, gap) in enumerate(zip(bars, gaps), 1)}, "2026-01-01", "2026-01-31")
    assert check(*[3] * 6)["agree"] and not check(*[3.001] * 6)["agree"]
    assert check(0, 0, 0, 0, 0, 160) == dict(n=6, median=0, largest=160, agree=True, far=1)
    bars["2026-01-01"]["print_count"] = 2
    assert check(*[0] * 6)["agree"] and check(*[0] * 6)["n"] == 5
    bars["2026-01-02"]["close"] = None
    assert not check(*[0] * 6)["agree"]
    assert not sc._compare({}, {}, "2026-01-01", "2026-01-31")["agree"]


def test_missing_interior_report_fails_closed():
    days = sc.sdr_feed._days(date(2026, 1, 1), date(2026, 1, 4))
    assert list(sc._continuous([None, 1, 2, None], days)) == [1, 2]
    with pytest.raises(ValueError):
        list(sc._continuous([1, None, 2, 3], days))
    with pytest.raises(ValueError):
        list(sc._continuous([1, None, None, None], days))


def test_tenor_calendar_units_and_threshold(monkeypatch):
    specs = {r["id"]: r for r in sc.universe()}
    assert not any(r["symbol"].endswith(":5") for r in specs.values())
    for r in specs.values():
        assert r["unit"] == "%" and r["bar_type"] == "close"
        assert r["source_url"] == sc.PUBLIC_URL and r["second_source_url"] == sc.PUBLIC_URL
        observation(r, datetime(2026, 12, 13, tzinfo=UTC))
    spec = specs["CRV_US_SWAP_2Y"]
    key = spec["symbol"]
    first, last = "2026-02-09", "2026-02-10"
    series = {first: dict(print_count=2, close=100), last: dict(print_count=3, close=125)}
    status = dict(admitted=True, currency="USD", history_coverage_from=first, window_end=last)
    class Context:
        def once(self, _, load):
            return {key: series}, {key: (status, {last: 122})}
    packet = sc.fetch(Context(), spec, first, last)
    assert packet["primary"] == [[last, None, None, None, 1.25]]
    assert packet["secondary"] == [[last, None, None, None, 1.22]]
    # Three trades without a rate leave a gap that the tape explains.
    series.update({"2026-02-11": dict(print_count=4, close=None), "2026-02-12": dict(print_count=3, close=130)})
    status["window_end"] = "2026-02-12"
    packet = sc.fetch(Context(), spec, first, "2026-02-12")
    assert [r[0] for r in packet["primary"]] == [last, "2026-02-12"] and packet["thin_sessions"] == ["2026-02-11"]
    status["admitted"] = False
    with pytest.raises(ValueError):
        sc.fetch(Context(), spec, first, last)
