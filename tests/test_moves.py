"""Attention > Moves: moves, the usual day they are measured against, and the futures contract rule."""
from datetime import date, datetime
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from scripts.marketpack import marketpack
from seasonality import core, moves


def series(closes, end="2026-12-21", **meta):
    days = [np.datetime64(end)]
    while len(days) < len(closes):
        d = days[-1] - np.timedelta64(1, "D")
        while not np.is_busday(d):
            d -= np.timedelta64(1, "D")
        days.append(d)
    return core.Series(dict(id="X", asset_class="FX", unit="price") | meta, days[::-1], closes)


def zigzag(n, step, start=100.0):
    return [start + (step if i % 2 else 0) for i in range(n)]


def test_usual_day_excludes_the_move_being_measured():
    c = zigzag(101, 1.0, 400) + [420.0]            # the usual day is 1bp, then a jump from 400 to 420
    s = series(c, asset_class="Rates", unit="bp")
    got = moves.measure(s)
    assert got[1][0] == 20
    assert got[1][1] == pytest.approx(20 / math.sqrt(math.pi / 2))
    # Two sessions from 401: 19bp against the same 1bp day, scaled by root two.
    assert got[2][1] == pytest.approx(19 / (math.sqrt(math.pi / 2) * math.sqrt(2)))


def test_long_windows_use_three_months():
    calm, busy = zigzag(70, 1.0, 400), zigzag(35, 4.0, 400)
    s = series(calm + busy, asset_class="Rates", unit="bp")
    i = s.n - 1 - 10
    usual = np.mean([abs(s.c[j] - s.c[j - 1]) for j in range(i - 62, i + 1)])
    move, sigma = moves.measure(s)[10]
    assert sigma == pytest.approx(move / (math.sqrt(math.pi / 2) * usual * math.sqrt(10)) if move else 0)
    assert 1 < usual < 4


def test_percent_yields_are_reported_in_basis_points():
    r = moves.row("Y", "Bonds", "y", series(zigzag(101, 0.01, 4.0) + [4.1], asset_class="Rates", unit="%"), "",
                  date(2026, 12, 21))
    assert r["unit"] == "bp" and r["move"][0] == pytest.approx(10)


def test_missing_sessions_are_not_a_one_day_move():
    s = series(zigzag(100, 1.0))
    cut = core.Series(s.meta, np.delete(s.d, -2), np.delete(s.c, -2))
    for loose in (False, True):  # a swap that did not print yesterday has no one-day move either
        got = moves.measure(cut, loose=loose)
        assert got[1] is None and got[2] is None and got[5] is not None
    two = core.Series(s.meta, np.delete(s.d, [-2, -4]), np.delete(s.c, [-2, -4]))
    assert moves.measure(two)[5] is None and moves.measure(two, loose=True)[5] is not None


def test_no_sigma_when_the_market_does_not_move():
    s = series([7.8] * 100 + [7.9])
    assert moves.measure(s)[1][1] is None and moves.measure(s)[1][0] > 0


def test_older_close_carries_its_date():
    r = moves.row("Y", "Bonds", "y", series(zigzag(100, 1.0), end="2026-12-17"), "", date(2026, 12, 21))
    assert r["last"] == "2026-12-17" and r["behind"] == 2


def book(n, volume, last=date(2026, 12, 21)):
    return [last] * n, [1.0] * n, [volume] * n


def test_contract_pick_is_volume_among_current_ones():
    books = dict(A=book(60, 10), B=book(60, 500), C=book(60, 9000, date(2026, 12, 18)), D=book(5, 9999))
    assert moves.pick(books) == "B"
    assert moves.pick(dict(D=book(5, 1))) is None


def test_listed_months_follow_the_calendar():
    assert moves.listed("GC", date(2026, 12, 22), 3) == ["GCZ26.CMX", "GCG27.CMX", "GCJ27.CMX"]


def test_slopes_need_the_same_date():
    d = ["2026-12-17", "2026-12-18", "2026-12-21"]
    meta = lambda: dict(unit="%", calendar="")  # noqa: E731
    history = {"CRV_US_GOV_2Y": (meta(), d[:2], [4.0, 4.1]), "CRV_US_GOV_10Y": (meta(), d, [4.5, 4.7, 4.9])}
    (_, name, days, closes), = list(moves.slopes(history))
    assert name == "US 2s10s curve" and days == d[:2] and closes == pytest.approx([50, 60])


def test_build_ranks_current_and_lists_late():
    rows = []
    for k in [*moves.USD_PAIRS, *moves.CROSSES, *moves.INDICES]:
        s = series(zigzag(120, 1.0), end="2026-11-30" if k == "USDIDR" else "2026-12-21")
        rows.append((dict(id=k, unit="price", asset_class="FX", calendar="", status="ok"), [str(x) for x in s.d], list(s.c)))
    doc = moves.build(dict(asof="2026-12-21"), rows, lambda asof: ([], ["CL"]))
    assert doc["count"] == len(rows) - 1 == len(doc["rows"])
    assert [x["name"] for x in doc["late"]] == ["USD/IDR"] and doc["missing"] == ["CL"]
    assert doc["horizons"] == [1, 2, 5, 10, 20] and "c" not in doc["rows"][0]


def test_forming_session_is_dropped_and_dividends_are_not_moves():
    ny = marketpack.NY
    stamps = [int(datetime(2026, 12, d, 9, 30, tzinfo=ny).timestamp()) for d in (17, 18, 21, 22)]
    res = dict(timestamp=stamps, meta=dict(exchangeTimezoneName="America/New_York", regularMarketPrice=99,
               regularMarketTime=stamps[-1] + 60,
               currentTradingPeriod=dict(regular=dict(end=int(datetime(2026, 12, 22, 16, tzinfo=ny).timestamp())))),
               indicators=dict(quote=[dict(close=[100, 100, 99, 99], volume=[1] * 4)],
                               adjclose=[dict(adjclose=[99, 99, 99, 99])]))
    fake = SimpleNamespace(get=lambda *a, **k: json.dumps(dict(chart=dict(result=[res]))).encode())
    meta, raw = moves.chart(fake, "HYG", adjusted=True)
    dates, closes, _ = moves.bars(marketpack, meta, raw, stamps[-1] + 120, "US", False)
    assert dates[-1] == date(2026, 12, 21) and closes == [99, 99, 99]
