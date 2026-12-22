"""Attention > Moves: the swap sessions that DTCC's last full report does not have yet."""
from datetime import date, datetime, timezone

import pytest

from history import swap_curves  # noqa: F401 - the History job's packages
from scripts.marketpack import marketpack
from seasonality import moves_swaps
from technicals import sdr_prints

MONDAY, TUESDAY, WEDNESDAY = (date(2026, 12, d) for d in (21, 22, 23))
SOFR, TONA, CORRA = "USDSOFR:5:XXXX", "JPYTONA:10:XXXX", "CADCORRA:5:XXXX"
TRADES = {      # UTC report: (tape key, local day, rates in bp). A New York day has its last hours in the next report.
    MONDAY: [(SOFR, "2026-12-21", 390, 391), (TONA, "2026-12-21", 170, 171, 172)],
    TUESDAY: [(SOFR, "2026-12-21", 392), (SOFR, "2026-12-22", 395, 396, 397), (TONA, "2026-12-22", 174, 175, 176),
              (TONA, "2026-12-23", 1, 1, 1), (CORRA, "2026-12-22", 300, 301)]}


def report(day):
    """One report as History's parser returns it."""
    trades = [[key, local, 0.0, rate, 1e6, "native"] for key, local, *rates in TRADES.get(day, []) for rate in rates]
    trades = [[100 * day.day + i, *t] for i, t in enumerate(trades)]
    return dict(version=sdr_prints.VERSION, date=str(day), roots=[t[0] for t in trades], trades=trades, updates=[])


def read(*now, posted=MONDAY):
    """(the sessions found, the days read from the small files) at a UTC time, with full reports up to posted."""
    small = []

    def part(day):
        small.append(day)
        return report(day)

    found = moves_swaps.latest(datetime(*now, tzinfo=timezone.utc), lambda day: report(day) if day <= posted else None, part)
    return found, small


def test_only_days_without_a_full_report_are_read_from_the_small_files():
    assert read(2026, 12, 22, 23, 26)[1] == [TUESDAY]
    assert read(2026, 12, 23, 0, 5)[1] == [TUESDAY, WEDNESDAY]      # Tuesday's full report comes at about 00:15


def test_a_session_counts_once_it_is_over_where_the_swap_trades():
    morning_run, _ = read(2026, 12, 22, 23, 26)
    assert morning_run["USD5YSOFR"] == {"2026-12-21": 391, "2026-12-22": 396}       # Monday's trades span two reports
    assert morning_run["CRV_JP_SWAP_10Y"] == {"2026-12-21": 171, "2026-12-22": 175}     # Tokyo's Wednesday has just begun
    assert morning_run["CAD5YCORRA"] == {}                                              # two trades are too few
    before_the_close, _ = read(2026, 12, 22, 20, 0)
    assert before_the_close["USD5YSOFR"] == {"2026-12-21": 391} and "2026-12-22" in before_the_close["CRV_JP_SWAP_10Y"]


def test_a_session_that_began_before_the_first_report_is_left_out():
    found, _ = read(2026, 12, 25, 23, 0, posted=date(2026, 12, 24))     # the oldest report read is Monday's
    assert "2026-12-21" in found["USD5YSOFR"] and "2026-12-21" not in found["CRV_JP_SWAP_10Y"]


def test_a_day_that_cannot_be_read_stops_the_whole_read():
    def part(day):
        raise ValueError("no intraday files listed for the day")

    with pytest.raises(ValueError):
        moves_swaps.latest(datetime(2026, 12, 22, 23, 26, tzinfo=timezone.utc), report, part)


def test_new_sessions_follow_historys_own_closes():
    days = ["2026-12-17", "2026-12-18"]
    history = {"USD5YSOFR": (dict(unit="bp"), days, [388.0, 389.0]), "CRV_US_SWAP_10Y": (dict(unit="%"), days, [4.0, 4.1]),
               "CRV_US_GOV_5Y": (dict(unit="%"), [*days, "2026-12-21"], [4.1, 4.1, 4.2]),
               "USD5YSPREAD": (dict(unit="bp"), days, [-22.0, -21.0]), "EURUSD": (dict(unit="price"), days, [1.1, 1.2])}
    moves_swaps.extend(history, lambda: {
        "USD5YSOFR": {"2026-12-18": 1, "2026-12-21": 391, "2026-12-22": 396}, "CRV_US_SWAP_10Y": {"2026-12-22": 412.5},
        "GBP5YSONIA": {"2026-12-22": 1}})
    assert history["USD5YSOFR"][1:] == ([*days, "2026-12-21", "2026-12-22"], [388, 389, 391, 396])
    assert history["CRV_US_SWAP_10Y"][1:] == ([*days, "2026-12-22"], [4.0, 4.1, pytest.approx(4.125)])
    assert history["USD5YSPREAD"][1:] == ([*days, "2026-12-21"], [-22, -21, pytest.approx(-29)])    # no par yield later
    assert history["EURUSD"][1] == days and "GBP5YSONIA" not in history


def test_the_small_files_go_through_the_parser_of_the_full_report(monkeypatch):
    both = {"Notional amount-Leg": "1,000,000", "Notional currency-Leg": "USD", "Settlement currency-Leg": "USD"}
    trade = dict.fromkeys(sorted(sdr_prints._REQUIRED), "") | {
        "Dissemination Identifier": "77", "Action type": "NEWT", "Event type": "TRAD", "Platform identifier": "TWSF",
        "Execution Timestamp": "2026-12-22T15:00:00Z", "Effective Date": "2026-12-24", "Expiration Date": "2031-12-24",
        "Package indicator": "FALSE", "Fixed rate-Leg 1": "0.0396", "UPI FISN": "NA/Swap OIS USD",
        "UPI Underlier Name": "USD-SOFR-OIS Compound", "Fixed rate payment frequency period-Leg 1": "YEAR",
        "Floating rate payment frequency period-Leg 2": "YEAR"} | {f"{k} {n}": v for k, v in both.items() for n in (1, 2)}
    asked = []

    def slices(*what):
        asked.append(what)
        return iter([trade]), "20:30Z", 1

    monkeypatch.setattr(marketpack, "dtcc_slices", slices)
    got = moves_swaps.part_day(TUESDAY)
    assert asked == [(TUESDAY, "RATES", "CFTC_IR")] and (got["date"], got["roots"]) == ("2026-12-22", [77])
    (number, key, day, _, rate, _, _), = got["trades"]
    assert (number, key, day, rate) == (77, "USDSOFR:5:TWSF", "2026-12-22", pytest.approx(396))
