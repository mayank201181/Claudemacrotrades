"""Attention > Moves: moves, the usual day they are measured against, and the futures contract rule."""
from datetime import date, datetime
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from scripts.marketpack import marketpack
from seasonality import core, moves, moves_feeds as feeds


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
    (_, name, days, closes, doubt), = list(moves.slopes(history))
    assert name == "US 2s10s curve" and days == d[:2] and closes == pytest.approx([50, 60]) and not doubt


def test_build_ranks_current_and_lists_late():
    rows = []
    for k in [*moves.USD_PAIRS, *moves.CROSSES, *moves.INDICES]:
        walk = 100 + np.random.default_rng(len(rows)).normal(size=120).cumsum()
        s = series(walk, end="2026-11-30" if k == "USDIDR" else "2026-12-21")
        rows.append((dict(id=k, unit="price", asset_class="FX", calendar="", status="ok"), [str(x) for x in s.d], list(s.c)))
    doc, kept = moves.build(dict(asof="2026-12-21"), rows, lambda asof: ([], ["WTI crude", "S&P 500"], dict(front={})))
    assert doc["count"] == len(rows) == len(doc["rows"])    # one pair is late, the dollar index is built from six
    assert [x["name"] for x in doc["late"]] == ["USD/IDR"] and doc["missing"] == ["WTI crude"] and kept == dict(front={})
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


def fx(closes, dates, **meta):
    return dict(unit="price", asset_class="FX", calendar="FX") | meta, dates, closes


def test_crosses_and_the_dollar_index_come_from_pairs_struck_together():
    d = ["2026-12-17", "2026-12-18", "2026-12-21"]
    history = {k: fx([1.0, 1.0, 1.0], d) for k in moves.DXY}
    history |= {"EURUSD": fx([1.0, 1.0, 1.01], d), "USDJPY": fx([150.0, 150.0, 151.5], d), "USDNOK": fx([10.0, 10.0, 10.1], d)}
    last = lambda name: (lambda c: c[-1] / c[-2] - 1)(moves.basket(history, name)[2])  # noqa: E731
    assert last(moves.dollar_legs("EURJPY")) == pytest.approx(1.01 * 1.01 - 1)
    assert last(moves.dollar_legs("NOKJPY")) == pytest.approx(0, abs=1e-12)
    assert last(moves.DXY) == pytest.approx(1.01 ** -.576 * 1.01 ** .136 - 1)
    assert sum(abs(p) for p in moves.DXY.values()) == pytest.approx(1)
    assert moves.basket(history, moves.dollar_legs("EURPLN")) is None       # falls back to History's own cross
    history["USDJPY"] = fx([150.0, 151.5], [d[0], d[2]], calendar="FX+JPY")
    meta, days, _, _ = moves.basket(history, moves.dollar_legs("EURJPY"))
    assert days == [d[0], d[2]] and meta["calendar"] == "FX+JPY"


def found(check, verdict, reason, *dates):
    return dict(check=check, verdict=verdict, reason=reason, dates=list(dates))


def test_only_an_open_dispute_on_a_close_in_use_is_shown():
    meta = dict(accuracy=dict(verdicts=dict(groups=[
        found("secondary", "UNRESOLVED", "close_mismatch", "2009-01-05", "2026-12-16", "2026-12-18"),
        found("secondary", "EXPLAINED", "different_cut", "2026-12-21"),
        found("secondary", "UNRESOLVED", "alternate_outlier", "2026-12-14"),
        found("jumps", "UNRESOLVED", "unconfirmed_move", "2026-12-21"),
        found("gaps", "UNRESOLVED", "missing_sessions", "2026-12-21")])))
    assert moves.doubts(meta) == {"2009-01-05", "2026-12-16", "2026-12-18"} and moves.doubts({}) == set()
    s = series(zigzag(120, 1.0))
    # 18 December starts the one-day move. 16 December starts none of the five windows.
    assert moves.row("Y", "FX", "y", s, "", date(2026, 12, 21), doubt=moves.doubts(meta))["disputed"] == ["2026-12-18"]
    assert "disputed" not in moves.row("Y", "FX", "y", s, "", date(2026, 12, 21))


def test_bank_of_spain_and_vstoxx_files(monkeypatch):
    files = {"bde.es": b'"C\xd3DIGO DE LA SERIE",X,DPUDNBBN308,DPUG0B1F0ZPD\n"FRECUENCIA","","",""\n"17 DIC 2026",1,3.1,0.5\n'
                       b'"18 DIC 2026",1,3.2,_\n"21 DIC 2026",1,3.2,0.55\n"FUENTE","","",""\n',
             "stoxx.com": b"Date;Symbol;Indexvalue\r\n18.12.2026;V2TX;16.6\r\n21.12.2026;V2TX;15.9\r\n"}
    monkeypatch.setattr(feeds, "fetch", lambda url, *a, **k: next(v for f, v in files.items() if f in url))
    whole, gap = feeds.spain(date(2026, 1, 1))
    assert whole[4] == gap[4] == [date(2026, 12, 17), date(2026, 12, 21)]
    assert whole[5] == pytest.approx([360, 375]) and gap[5] == pytest.approx([50, 55])
    vol, = feeds.vstoxx(date(2026, 12, 21))
    assert vol[4] == [date(2026, 12, 21)] and vol[5] == [15.9]


def eurex(levels, held):
    """A reader over {day: {delivery: yield}} that records what it was asked."""
    asked = []

    def read(product, day=""):
        asked.append((product, day))
        days = sorted(levels)
        return days, {k: (v, held[k]) for k, v in levels[day or days[-1]].items()}
    return read, asked


def test_eurex_asks_only_for_days_it_has_not_seen(monkeypatch):
    monkeypatch.setattr(feeds, "EUREX", {"FBTP": (1, 8.75)})
    levels = {"2026-12-16": dict(a=400, b=404), "2026-12-17": dict(a=407, b=411), "2026-12-18": dict(a=406, b=410),
              "2026-12-21": dict(a=409, b=413.5)}
    read, asked = eurex(levels, dict(a=900, b=5))
    kept = feeds.refresh(dict(front={}, moves={}), read, pause=0)
    assert kept["front"] == dict(FBTP="a") and kept["moves"]["FBTP"]["a"] == {"2026-12-17": 7, "2026-12-18": -1, "2026-12-21": 3}
    assert kept["moves"]["FBTP"]["b"]["2026-12-21"] == 3.5 and len(asked) == 4
    read, asked = eurex(levels | {"2026-12-22": dict(a=411, b=415)}, dict(a=1, b=900))     # the roll
    kept = feeds.refresh(kept, read, pause=0)
    assert asked == [("FBTP", ""), ("FBTP", "2026-12-21")]
    assert kept["front"] == dict(FBTP="b") and kept["moves"]["FBTP"] == dict(b={
        "2026-12-17": 7, "2026-12-18": -1, "2026-12-21": 3.5, "2026-12-22": 1.5})
    # A blocked site keeps everything, and a run never asks for more than its share.
    def blocked(*what):
        raise OSError
    assert feeds.refresh(json.loads(json.dumps(kept)), blocked, pause=0) == kept
    read, asked = eurex(levels, dict(a=900, b=5))
    assert list(feeds.refresh(dict(front={}, moves={}), read, pause=0, calls=2)["moves"]["FBTP"]["a"]) == ["2026-12-21"]


def test_a_missing_settlement_ends_the_futures_history_there():
    assert feeds.path({"2026-12-15": 5, "2026-12-17": 2, "2026-12-18": 1, "2026-12-21": -4}) == {
        "2026-12-17": 7, "2026-12-18": 8, "2026-12-21": 4}
    kept = dict(front=dict(FBTP="20270308", FGBL="20270308"), moves=dict(
        FBTP={"20270308": {"2026-12-18": 1, "2026-12-21": 6}}, FGBL={"20270308": {"2026-12-18": 2, "2026-12-21": 4}}))
    italy, spread = feeds.eurex_rows(kept)
    assert italy[2] == "Italy 10Y yield, BTP future" and italy[-1] == "FBTPH27"
    assert spread[5][1] - spread[5][0] == 2


def test_notional_yield_of_a_future():
    assert feeds.bond_yield(100, 8.75) == pytest.approx(6)
    assert feeds.bond_yield(100 + 6 * 2, 2, 12) == pytest.approx(6, abs=.5)
    up, down = feeds.bond_yield(113, 8.75), feeds.bond_yield(114, 8.75)
    assert .10 < up - down < .14                # one point is about 12bp near nine years


def test_a_failed_build_republishes_the_last_edition(monkeypatch, tmp_path):
    monkeypatch.setattr(feeds, "fetch", lambda url, *a, **k: url.rsplit("/", 1)[1].encode())
    moves.keep_last(tmp_path / "out")
    assert (tmp_path / "out/moves.json").read_text() == "moves.json"
    assert (tmp_path / "out/moves_kept.json").read_text() == "moves_kept.json"
