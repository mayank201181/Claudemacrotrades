"""Attention > Moves: swap rates from the trades DTCC publishes."""
from datetime import date, datetime, timezone

import pytest

from history import swap_curves  # noqa: F401 - the History job's packages
from scripts.marketpack import marketpack
from seasonality import moves, moves_swaps
from technicals import sdr_prints

MONDAY, TUESDAY, WEDNESDAY = (date(2026, 12, d) for d in (21, 22, 23))
SOFR, TONA, CORRA = "USDSOFR:5", "JPYTONA:10", "CADCORRA:5"
TRADES = {      # UTC report: (swap, local day, UTC time, rate in bp, venue). A New York day ends in the next report.
    MONDAY: [(SOFR, "2026-12-21", "21T20:10", 390, "TWSF"), (SOFR, "2026-12-21", "21T20:20", 391, "BBSF"),
             (TONA, "2026-12-21", "21T01:00", 170, "TWSF"), (TONA, "2026-12-21", "21T06:30", 172, "TWSF")],
    TUESDAY: [(SOFR, "2026-12-21", "22T03:00", 395, "TWSF"), (SOFR, "2026-12-22", "22T20:10", 396, "TWSF"),
              (SOFR, "2026-12-22", "22T21:00", 398, "TWSF"), (TONA, "2026-12-22", "22T06:10", 174, "TWSF"),
              (TONA, "2026-12-22", "22T06:20", 176, "TWSF"), (TONA, "2026-12-23", "22T15:10", 1, "TWSF"),
              (TONA, "2026-12-23", "22T15:20", 1, "TWSF"), (CORRA, "2026-12-22", "22T20:00", 300, "TWSF")]}


def report(day, trades=TRADES):
    """One report as History's parser returns it."""
    rows = [[swap, local, datetime.fromisoformat(f"2026-12-{at}:00+00:00").timestamp(), rate, 1e6, "native", venue]
            for swap, local, at, rate, venue in trades.get(day, [])]
    rows = [[100 * (day - date(2026, 1, 1)).days + i, *r] for i, r in enumerate(rows)]
    return dict(version=sdr_prints.VERSION, date=str(day), roots=[r[0] for r in rows], trades=rows, updates=[])


def read(*now, posted=MONDAY, trades=TRADES):
    """({History id: {day: rate}}, the days read from the small files) at a UTC time, with full reports up to posted."""
    small = []

    def part(day):
        small.append(day)
        return report(day, trades)

    found = moves_swaps.rates(["USD5YSOFR", "CRV_JP_SWAP_10Y", "CAD5YCORRA", "EURUSD"], datetime(*now, tzinfo=timezone.utc),
                              lambda days: [report(d, trades) if d <= posted else None for d in days], part)
    return {sid: closes for sid, (_, closes) in found.items()}, small


# ---- which sessions ------------------------------------------------------------------------------------------------
def test_only_days_without_a_full_report_are_read_from_the_small_files():
    assert read(2026, 12, 22, 23, 26)[1] == [TUESDAY]
    assert read(2026, 12, 23, 0, 5)[1] == [TUESDAY, WEDNESDAY]      # Tuesday's full report comes at about 00:15


def test_a_session_counts_once_it_is_over_where_the_swap_trades():
    morning_run, _ = read(2026, 12, 22, 23, 26)
    assert morning_run["USD5YSOFR"] == {"2026-12-21": 390.5, "2026-12-22": 397}     # not the trade at 22:00 in New York
    assert morning_run["CRV_JP_SWAP_10Y"] == {"2026-12-21": 171, "2026-12-22": 175}     # Tokyo's Wednesday has just begun
    assert morning_run["CAD5YCORRA"] == {} and "EURUSD" not in morning_run              # one trade is too few
    before_the_close, _ = read(2026, 12, 22, 21, 30)
    assert before_the_close["USD5YSOFR"] == {"2026-12-21": 390.5} and "2026-12-22" in before_the_close["CRV_JP_SWAP_10Y"]


def test_a_session_that_began_before_the_first_report_is_left_out(monkeypatch):
    monkeypatch.setattr(moves_swaps, "REPORTS", 4)
    found, _ = read(2026, 12, 25, 23, 0, posted=date(2026, 12, 24))     # the oldest report read is Monday's
    assert "2026-12-21" in found["USD5YSOFR"] and "2026-12-21" not in found["CRV_JP_SWAP_10Y"]


def test_a_recent_day_that_cannot_be_read_stops_the_read_and_an_old_one_does_not():
    def part(day):
        raise ValueError("no intraday files listed for the day")

    def full(days):
        return [report(d) if d != date(2026, 11, 2) else None for d in days]

    now = datetime(2026, 12, 22, 23, 26, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        moves_swaps.rates(["USD5YSOFR"], now, full, part)
    assert moves_swaps.rates(["USD5YSOFR"], now, full, report)["USD5YSOFR"][1]["2026-12-22"] == 397


def test_extra_months_keep_report_order_and_an_older_failure_cannot_erase_the_close(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import timedelta

    assert moves_swaps.REPORTS * 5 // 7 > moves.WARMUP
    days = [MONDAY + timedelta(days=i) for i in range(moves_swaps.REPORTS)]
    monkeypatch.setattr(moves_swaps, "ProcessPoolExecutor", lambda n, **kwargs: ThreadPoolExecutor(n))

    def read(day):
        if day == days[0]:
            raise OSError("older report offline")
        return day

    monkeypatch.setattr(moves_swaps, "full_day", read)
    assert moves_swaps.full_days(days) == [None, *days[1:]]
    with pytest.raises(OSError):
        moves_swaps.full_days(days[:moves_swaps.REQUIRED])


def test_a_block_reported_many_times_has_one_vote():
    block = [(SOFR, "2026-12-21", "21T20:15", 385, "TWEM")] * 5
    found, _ = read(2026, 12, 22, 23, 26, trades=TRADES | {MONDAY: TRADES[MONDAY] + block})
    assert found["USD5YSOFR"]["2026-12-21"] == 390      # of 390, 385 and 391


# ---- in place of History's -------------------------------------------------------------------------------------------
def test_the_rates_replace_historys_and_the_spread_follows():
    days = ["2026-12-17", "2026-12-18"]
    disputed = dict(verdicts=dict(groups=[1]))
    withheld = [dict(date="2026-12-16", action="quarantine")]
    history = {"USD5YSOFR": (dict(unit="bp", accuracy=disputed), days, [310.0, 389.0]),
               "EURUSD": (dict(unit="price"), days, [1.1, 1.2]),
               "CRV_US_GOV_5Y": (dict(unit="%", calendar="UST", accuracy=disputed, quarantine=withheld),
                                 [*days, "2026-12-21"], [4.1, 4.1, 4.2]),
               "USD5YSPREAD": (dict(unit="bp"), days, [-100.0, -21.0])}
    asked = []

    def rates(ids):
        asked.extend(ids)
        return {"USD5YSOFR": ("USD", {"2026-12-18": 389.5, "2026-12-21": 391.0, "2026-12-22": 396.0}),
                "CRV_UK_SWAP_2Y": ("GBP", {"2026-12-21": 380.0})}

    moves_swaps.replace(history, ["USD5YSOFR", "CRV_UK_SWAP_2Y"], rates)
    assert asked == ["USD5YSOFR", "CRV_UK_SWAP_2Y"]
    meta, *closes = history["USD5YSOFR"]
    assert closes == [["2026-12-18", "2026-12-21", "2026-12-22"], [389.5, 391, 396]] and "accuracy" not in meta
    assert (meta["unit"], meta["calendar"], meta["cadence"], meta["struck"]) == ("bp", "USD", "print", "late trades")
    assert history["CRV_UK_SWAP_2Y"][1:] == (["2026-12-21"], [380])
    meta, *closes = history["USD5YSPREAD"]
    assert closes == [["2026-12-18", "2026-12-21"], [pytest.approx(-20.5), pytest.approx(-29)]]     # no par yield later
    assert meta["accuracy"] is disputed and meta["calendar"] == "UST" and history["EURUSD"][1] == days
    assert moves.quarantined(meta) == {"2026-12-16"}


def test_every_swap_on_the_page_has_a_contract_and_nothing_else_does():
    found = {sid: moves_swaps.contract(sid) for sid in moves.universe()}
    assert {sid for sid, key in found.items() if key} == {
        sid for sid, (_, name) in moves.universe().items() if "swap" in name and "spread" not in name or name.endswith("OIS")
    } - {"HUF5YIRS"}
    assert (found["EUR5YESTR"], found["CRV_EU_SWAP6M_30Y"], found["CRV_UK_SWAP_2Y"], found["CRV_US_GOV_2Y"]) == (
        ("EURESTR", 5), ("EUREURIBOR6M", 30), ("GBPSONIA", 2), None)
    assert all(key[0] in sdr_prints.SERIES and key[1] in swap_curves.YEARS for key in found.values() if key)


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
    (number, key, day, _, rate, _, _, venue), = got["trades"]
    assert (number, key, day, rate, venue) == (77, "USDSOFR:5", "2026-12-22", pytest.approx(396), "TWSF")


def test_a_weekend_without_files_is_not_a_failed_read(monkeypatch):
    def none(*_):
        raise ValueError("no intraday files listed for the day")

    monkeypatch.setattr(marketpack, "dtcc_slices", none)
    assert moves_swaps.part_day(date(2026, 12, 26)) is None
    with pytest.raises(ValueError):
        moves_swaps.part_day(TUESDAY)

    def broken(*_):
        raise ValueError("Expecting value")

    monkeypatch.setattr(marketpack, "dtcc_slices", broken)
    with pytest.raises(ValueError):
        moves_swaps.part_day(date(2026, 12, 26))
