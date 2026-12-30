"""Attention > Moves: moves, the usual day they are measured against, and the futures contract rule."""
from datetime import date, datetime
import json
import math
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from urllib.error import HTTPError

import numpy as np
import pytest

from scripts.marketpack import marketpack
from seasonality import core, moves, moves_extremes as extremes, moves_feeds as feeds, moves_late, moves_swaps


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
    # The preceding two-day net changes all cancel, despite an active one-day tape.
    assert got[2] == (19, None)


@pytest.mark.parametrize("h,n,minimum", [(1, 21, 15), (2, 21, 15), (5, 63, 45), (10, 63, 45), (20, 126, 90)])
def test_same_length_absolute_windows_with_a_hand_calculated_first_and_last(h, n, minimum):
    assert moves.BASE[h] == n and moves.MIN_BASE[n] == minimum
    # A ramp normally moves h bp. Only the first of the N windows moves
    # twice that far. The jump before it and the final -3h are outside.
    c = np.arange(n + 2*h, dtype=float)
    c[0] = -h
    c[-1] = c[-1-h] - 3*h
    s = series(np.r_[-10000, c], asset_class="Rates", unit="bp")
    bases = {}
    move, sigma = moves.measure(s, bases=bases)[h]
    assert move == -3*h
    assert bases[h] == pytest.approx(h * (n + 1) / n)
    assert sigma == pytest.approx(-3*n / ((n + 1) * math.sqrt(math.pi / 2)))
    for count in (minimum - 1, minimum):
        cut = series(c[-(count + 2*h):], asset_class="Rates", unit="bp")
        move, sigma = moves.measure(cut)[h]
        assert move == -3*h
        assert sigma == (None if count < minimum else pytest.approx(-3 / moves.TO_SD))


def test_trend_and_reversion_have_different_scales_despite_identical_daily_magnitudes():
    trend = np.arange(201, dtype=float)
    alternating = np.cumsum(np.resize([1, -1, 1], len(trend)))
    for c in (trend, alternating):
        c[-1] = c[-11] + 10
    def read(c):
        return moves.measure(series(c, asset_class="Rates", unit="bp"))
    steady, reverting = read(trend), read(alternating)
    assert steady[10][1] == pytest.approx(1 / moves.TO_SD)
    assert reverting[10][1] == pytest.approx(3 / moves.TO_SD)
    doubled = read(2 * alternating)
    for h in moves.HORIZONS:
        assert doubled[h] == (2 * reverting[h][0], reverting[h][1])


def test_percent_yields_are_reported_in_basis_points():
    r = moves.row("Y", "Bonds", "y", series(zigzag(101, 0.01, 4.0) + [4.1], asset_class="Rates", unit="%"), "",
                  date(2026, 12, 21))
    assert r["unit"] == "bp" and r["move"][0] == pytest.approx(10)


def without(s, *places):
    return core.Series(s.meta, np.delete(s.d, places), np.delete(s.c, places))


def test_missing_sessions_are_not_a_one_day_move():
    s = series(zigzag(100, 1.0))
    got = moves.measure(without(s, -2))
    assert got[1] is None and got[2] is None and got[5] is not None
    assert moves.measure(without(s, -2, -4))[5] is None


def test_a_swap_window_counts_sessions_not_the_days_it_traded():
    s = series(400 + np.random.default_rng(1).normal(size=100).cumsum(), asset_class="Rates", unit="bp")
    full = lambda i: s.c[-1] - s.c[i]  # noqa: E731
    got = moves.measure(without(s, -2), loose=True)
    assert got[1] is None and got[2][0] == pytest.approx(full(-3)) and got[5][0] == pytest.approx(full(-6))
    assert moves.measure(s, loose=True) == moves.measure(s)                 # nothing changes when it traded every day

    # The move starts a session early. There are 62 actual five-session
    # windows in the preceding 63 slots, including one ending at the start.
    thin = without(s, -6, -8)
    usual = np.mean([abs(s.c[j] - s.c[j-5]) for j in range(-69, -6) if j != -8])
    move, sigma = moves.measure(thin, loose=True)[5]
    assert move == pytest.approx(full(-7))
    assert sigma == pytest.approx(move * math.sqrt(5/6) / (math.sqrt(math.pi / 2) * usual))
    assert moves.windows(thin, loose=True)[5] == (thin.n - 6, 6)
    assert moves.measure(without(s, -6, -7, -8), loose=True)[5] is None     # more than two sessions early is another window


def test_holidays_the_settlement_tables_miss_are_not_gaps():
    count = lambda calendar: moves.sessions_between(calendar, date(2027, 2, 1), date(2027, 2, 10))  # noqa: E731
    assert [count(x) for x in ("", "CNY", "TWD", "CNY+INR")] == [7, 3, 0, 3]
    assert moves.sessions_between("CNY", date(2026, 12, 18), date(2026, 12, 22)) == 2
    assert moves.sessions_between("KRW", date(2026, 7, 16), date(2026, 7, 20)) == 1      # Constitution Day
    assert moves.sessions_between("PLN", date(2026, 12, 23), date(2026, 12, 28)) == 1     # Christmas Eve


def test_no_sigma_when_the_market_does_not_move():
    s = series([7.8] * 100 + [7.9])
    assert moves.measure(s)[1][1] is None and moves.measure(s)[1][0] > 0


def test_edition_keeps_the_raw_move_even_when_every_scale_is_missing():
    s = series([7.8] * 200 + [7.9])
    item = moves.row("PEG", "FX", "Peg", s, "", date(2026, 12, 21))
    assert item["sigma"] == [None] * 5 and all(item["move"])
    others = [dict(item, id=str(i), name=str(i), sigma=[1.0] * 5) for i in range(100)]
    doc = moves.edition(others + [item], [], item["last"])
    assert item in doc["rows"] and doc["base"] == [21, 21, 63, 63, 126]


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
    more = [], ["WTI crude", "S&P 500"], dict(front={})
    doc, kept = moves.build(dict(asof="2026-12-21"), rows, lambda asof: more, no_new_swaps)
    assert doc["count"] == len(rows) == len(doc["rows"])    # one pair is late, the dollar index is built from six
    assert [x["name"] for x in doc["late"]] == ["USD/IDR"] and doc["missing"] == ["WTI crude"] and kept == dict(front={})
    assert doc["horizons"] == [1, 2, 5, 10, 20] and "c" not in doc["rows"][0]


def enough_rows():
    return [(dict(id=k, unit="price", asset_class="FX", calendar="", status="ok"), [str(x) for x in s.d], list(s.c))
            for i, k in enumerate(moves.USD_PAIRS + moves.CROSSES + list(moves.INDICES))
            for s in [series(100 + np.random.default_rng(i).normal(size=120).cumsum())]]


def no_new_swaps(history, ids):
    pass


def test_swaps_say_whether_they_are_the_late_trades_or_historys_median(capsys):
    walk = series(zigzag(100, 1.0))
    days, closes = [str(x) for x in walk.d], list(walk.c)
    rows = [*enough_rows(), (dict(id="USD5YSOFR", unit="bp", asset_class="Rates", calendar=""), days, closes)]

    def down(history, ids):
        raise OSError

    def read(history, ids):
        moves_swaps.replace(history, ids, lambda ids: {k: ("USD", dict(zip(days, closes))) for k in ("USD5YSOFR", "CRV_US_SWAP_30Y")})

    def swaps(reader):
        doc, _ = moves.build(dict(asof="2026-12-21"), rows, lambda asof: ([], [], {}), reader)
        return {x["name"]: x["contract"] for x in doc["rows"] if "swap" in x["name"]}

    assert swaps(read) == {"US 5Y SOFR swap": "late trades", "US 30Y swap": "late trades"}
    assert swaps(down) == {"US 5Y SOFR swap": "median trade"} and "trades did not load (OSError)" in capsys.readouterr().out


def test_a_row_that_can_be_ranked_beats_a_newer_one_that_cannot():
    rows = enough_rows()
    young = series([3.6, 3.7], end="2026-12-22", unit="%", asset_class="Rates")
    rows.append((dict(id="CRV_KR_GOV_10Y", unit="%", asset_class="Rates", calendar=""), [str(x) for x in young.d], [3.6, 3.7]))
    more = [moves.row("KTB10Y", "Bonds", "Korea 10Y yield", series(zigzag(100, 1.0)), "", date(2026, 12, 21))]
    doc, _ = moves.build(dict(asof="2026-12-21"), rows, lambda asof: (more, [], {}), no_new_swaps)
    assert [x["id"] for x in doc["rows"] if x["name"] == "Korea 10Y yield"] == ["KTB10Y"] and not doc["short"]


def test_the_midday_fixing_stands_in_only_until_the_settlement_is_out():
    rows = enough_rows()
    for tenor, end in (("10Y", "2026-12-21"), ("30Y", "2026-12-22")):
        fixing = series(zigzag(100, .02, 3.0), end=end)
        rows.append((dict(id=f"CRV_DE_GOV_{tenor}", unit="%", asset_class="Rates", calendar=""), [str(x) for x in fixing.d],
                     list(fixing.c)))

    def german(asof):
        more = [moves.row(k, "Bonds", name, series(zigzag(100, 1.0)), "", date.fromisoformat(asof), contract=k + "H27")
                for k, name in (("FGBL", "Germany 10Y yield"), ("FGBX", "Germany 30Y yield"))]
        doc, _ = moves.build(dict(asof=asof), rows, lambda _: (more, [], {}), no_new_swaps)
        return {x["name"][8:]: (x["last"], x["contract"]) for x in doc["rows"] if x["name"].startswith("Germany")}

    curve = {"10s30s curve": ("2026-12-21", "midday fixing")}
    settled = {"10Y yield": ("2026-12-21", "FGBLH27")}
    assert german("2026-12-21") == curve | settled | {"30Y yield": ("2026-12-21", "FGBXH27")}
    assert german("2026-12-22") == curve | settled | {"30Y yield": ("2026-12-22", "midday fixing")}
    assert {n: moves.struck(n) for _, n in moves.universe().values() if moves.struck(n) and "Germany" not in n} == {
        n: "11:00 fixing" if n == "Hungary 5Y swap" else "median trade" for n in
        [*moves.SWAP5.values(), "US 5Y swap spread", "Euro 10Y Euribor swap", "Euro 30Y Euribor swap",
         *(f"{moves.SWAP_NAME[c]} {t}Y swap" for c, ts in moves.SWAP_CURVE.items() for t in ts)]}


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


def test_a_dividend_yahoo_lists_but_has_not_taken_out_is_no_fall():
    day, plain = 86400, [12.24, None, 12.27, 11.84]
    def res(adjusted, events=True, last=3):
        return dict(timestamp=[i * day for i in range(4)], indicators=dict(quote=[dict(close=plain)], adjclose=[dict(adjclose=adjusted)]),
                    **(dict(events=dict(dividends={"x": dict(amount=.377, date=last * day)})) if events else {}))
    due = 1 - .377 / 12.27
    got = moves.without_dividends(res(plain))                       # not taken out yet: BIZD, 29 December 2026
    assert got == pytest.approx([12.24 * due, None, 12.27 * due, 11.84]) and 100 * (got[3] / got[2] - 1) == pytest.approx(-.445, abs=.01)
    kept = [12.24 * due, None, 12.27 * due, 11.84]
    assert moves.without_dividends(res(kept)) == pytest.approx(kept)  # already taken out: left alone
    assert moves.without_dividends(res(plain, events=False)) == plain
    assert moves.without_dividends(res(plain, last=9)) == plain       # an ex-date to come


def test_a_close_yahoo_left_blank_is_filled_and_never_stretches_a_window(monkeypatch):
    days = [d.astype(object) for d in series([1.0] * 41, "2026-12-23").d]
    days.remove(date(2026, 11, 26))         # Thanksgiving
    at = lambda d, h, m=0: int(datetime(d.year, d.month, d.day, h, m, tzinfo=marketpack.NY).timestamp())  # noqa: E731
    price = {d: 100.0 + i for i, d in enumerate(days)}
    blank, ex = days[-2], [days[-2]]        # ex: the days from which a dividend of 1% no longer counts
    now = at(days[-1], 18, 24)
    meta = dict(exchangeTimezoneName="America/New_York", regularMarketPrice=price[days[-1]],
                regularMarketTime=at(days[-1], 16), previousClose=price[blank])
    bars = [(at(d, h, 55), price[d], price[d], price[d], price[d], 9) for d in days[-20:] for h in (9, 15)]

    def read(adjusted, five_minute):
        close = [None if d == blank else price[d] for d in days]
        kept = [c and c * (1 if d >= ex[0] else 0.99) for d, c in zip(days, close)]
        res = dict(timestamp=[at(d, 9, 30) for d in days], meta=meta, indicators=dict(
            quote=[dict(close=close, volume=[1] * len(days))], adjclose=[dict(adjclose=kept)]))
        monkeypatch.setattr(marketpack, "get", lambda *a, **k: json.dumps(dict(chart=dict(result=[res]))).encode())
        monkeypatch.setattr(marketpack, "yahoo_chart", lambda sym, rng, interval: (meta, five_minute if rng == "1mo" else []))
        dates, closes, _, loose = moves.filled(marketpack, "XLK", adjusted, now)
        s = core.Series(dict(id="XLK", asset_class="Equities", unit="price"), dates, closes)
        return moves.row("XLK", "Equities", "X", s, "XNYS", days[-1], loose=loose)["move"], loose

    def true(n):
        return pytest.approx(100 * (price[days[-1]] / price[days[-1 - n]] - 1), abs=0.001)

    assert read(False, bars) == ([true(n) for n in moves.HORIZONS], False)
    # Not to be found: no one-day move, and five days are still five sessions.
    assert read(False, []) == ([None, *(true(n) for n in moves.HORIZONS[1:])], True)
    # An adjusted fund. The dividend long before the blank does no harm. One next to it leaves the close out.
    ex[0] = days[0]
    assert read(True, bars) == ([true(n) for n in moves.HORIZONS], False)
    ex[0] = days[-1]
    got, loose = read(True, bars)
    assert loose and got[0] is None and got[1] == pytest.approx(100 * (price[days[-1]] / (0.99 * price[days[-3]]) - 1), abs=0.001)


def test_short_fund_read_extends_only_on_matching_adjusted_closes(monkeypatch):
    days = list(series(np.arange(190)).d.astype(object))
    calls = []

    def chart(mp, symbol, adjusted, span="1y"):
        assert adjusted and symbol == "HYG"
        calls.append(span)
        if span == "2y" and shift is None:
            raise OSError("unavailable")
        return {}, span

    def session_bars(meta, span, now, **opts):
        days_used = days if span == "2y" else days[-105:]
        prices = {d: i + 100.0 + (shift if span == "2y" else 0) for i, d in enumerate(days)}
        return days_used, [(None, None, None, None, prices[d], 1) for d in days_used], {"gaps": []}

    monkeypatch.setattr(moves, "chart", chart)
    for shift in (0, 2, None):
        d, c, _, loose = moves.filled(SimpleNamespace(session_bars=session_bars), "HYG", True, 0)
        assert not loose and d == (days if shift == 0 else days[-105:])
        assert c[-105:] == list(range(185, 290))
        s = core.Series(dict(id="HYG", asset_class="Credit", unit="price"), d, c)
        assert (moves.measure(s)[20][1] is not None) == (shift == 0)
    assert calls == ["1y", "2y"] * 3


def ny(day, hour=0, minute=0):
    return int(datetime(2026, 12, day, hour, minute, tzinfo=marketpack.NY).timestamp())


def last_two(rows, quoted, now, price=None):
    """The last two sessions of a futures contract, from Yahoo's (time, close) rows and the time of its live quote, and
    what the page says of the last one."""
    meta = dict(exchangeTimezoneName="America/New_York", regularMarketPrice=rows[-1][1], regularMarketTime=quoted)
    raw = [(stamp, None, None, None, close, 5) for stamp, close in rows]
    dates, closes, volumes, said = moves.settled(marketpack, meta, raw, now, price)
    assert len(dates) == len(closes) == len(volumes)
    return [(d.day, c) for d, c in zip(dates, closes)][-2:] + [said] * bool(said)


def test_a_future_ends_on_its_settlement_not_on_the_last_trade_or_the_evening():
    old = [(ny(18), 100.0), (ny(21), 101.0)]
    # Reopened at 18:00: the day's own row has the settlement, or is blank, and a second row carries the evening's price.
    evening = ny(22, 18, 21)
    open_ = ", last trade"
    assert last_two([*old, (ny(22), 98.5), (evening, 99.4)], evening, evening + 60) == [(21, 101), (22, 98.5), open_]
    assert last_two([*old, (ny(22), None), (evening, 99.4)], evening, evening + 60) == [(18, 100), (21, 101)]
    assert last_two([*old, (ny(22), None), (evening, 99.4)], evening, evening + 60, 98.5) == [(21, 101), (22, 98.5)]
    assert last_two([*old, (evening, 99.4)], evening, evening + 60) == [(18, 100), (21, 101)]
    # Not reopened: the row is the last trade.
    coffee = [*old, (ny(22), 99.0)]
    assert last_two(coffee, ny(22, 13, 29), evening, 98.5) == [(21, 101), (22, 98.5)]
    assert last_two(coffee, ny(22, 13, 29), evening) == [(21, 101), (22, 99), open_]
    # Before the day's settlement is out, Yahoo still gives the one of the day before.
    assert last_two(coffee, ny(22, 13, 29), evening, 101.00000001) == [(21, 101), (22, 99), open_]
    # Fed funds seldom trade in the evening and often settle unchanged: one row, of the evening. After 20:00 it is sure.
    quiet, traded = [*old, (ny(22), 101.5)], ny(22, 18, 40)
    assert last_two(quiet, traded, ny(22, 18, 50), 101) == [(21, 101), (22, 101.5), open_]
    assert last_two(quiet, traded, ny(22, 20, 10), 101) == [(21, 101), (22, 101)]
    assert last_two(quiet, ny(22, 16, 59), ny(22, 20, 10), 101) == [(21, 101), (22, 101.5), open_]     # as on a Friday
    # A day later the settlement can be the next day's, and that day itself is still trading.
    wednesday = [*old, (ny(22), 98.5), (ny(23, 12), 97.0)]
    assert last_two(wednesday, ny(23, 12), ny(23, 12, 1), 97.2) == [(21, 101), (22, 98.5)]
    assert last_two(wednesday[:-1] + [(ny(23, 9), 97.0)], ny(23, 9), ny(23, 9, 1), 98.5) == [(21, 101), (22, 98.5)]
    # Friday's settlement on a Sunday evening, which Yahoo dates Sunday.
    sunday = ny(20, 18, 30)
    week = [(ny(17), 99.0), (ny(18), 100.0), (sunday, 100.7)]
    assert last_two(week, sunday, sunday + 60, 100.2) == [(17, 99), (18, 100.2)]
    assert last_two(week, sunday, sunday + 60, 99) == [(17, 99), (18, 100), open_]      # still Thursday's
    assert last_two(week[:-1], ny(18, 16, 59), ny(19, 12), 100.2) == [(17, 99), (18, 100.2)]


def test_without_a_settlement_a_future_has_the_price_of_its_window():
    def last(book, now, *bars, calls=1):
        """The last two closes, and what is said, with these (hour, minute, price) of 22 December in the minute bars."""
        asked, stamps = [], [ny(22, *b[:2]) for b in bars]
        price = [b[2] for b in bars]
        quote = dict(high=price, low=price, close=price, volume=[5] * len(bars))

        def get(url, **_):
            asked.append(url)
            return json.dumps(dict(chart=dict(result=[dict(timestamp=stamps, indicators=dict(quote=[quote]))])))
        mp = SimpleNamespace(get=get, expected_session=marketpack.expected_session, prev_weekday=marketpack.prev_weekday)
        dates, closes, volumes, said = moves.windowed(mp, "CLG27.NYM", book, now)
        assert len(dates) == len(closes) == len(volumes) and len(asked) == calls
        return [(d.day, c) for d, c in zip(dates, closes)][-2:] + [said] * bool(said)
    d, open_, window = [date(2026, 12, x) for x in (18, 21, 22)], ", last trade", ", settlement window"
    evening, book = ny(22, 18, 24), (d, [100.0, 101.0, 99.0], [7, 7, 7], open_)
    bars = (9, 0, 97.0), (14, 28, 98.0), (14, 29, 99.0), (14, 30, 90.0), (16, 59, 99.0)
    assert last(book, evening, *bars) == [(21, 101), (22, 98.5), window]
    # A blank row counts as well. A day that has its settlement, or closed days ago, is left alone.
    blank = d[:2], [100.0, 101.0], [7, 7], ""
    assert last(blank, evening, *bars) == [(21, 101), (22, 98.5), window]
    settled = (*book[:3], "")
    assert last(settled, evening, *bars, calls=0) == [(21, 101), (22, 99)]
    old = d[:1], [100.0], [7], ""
    assert last(old, evening, *bars, calls=0) == [(18, 100)]
    # An early close: the bars stop before the window, and the row, Yahoo's quote, is the later price.
    assert last(book, evening, *bars[:1]) == [(21, 101), (22, 99), open_]
    assert last(blank, evening, *bars[:1]) == [(21, 101), (22, 97), open_]


def test_a_future_without_minute_bars_keeps_its_row():
    refuse = SimpleNamespace(get=None, expected_session=marketpack.expected_session, prev_weekday=marketpack.prev_weekday)
    book = [date(2026, 12, 21), date(2026, 12, 22)], [101.0, 99.0], [7, 7], ", last trade"
    for contract in ("CLG27.NYM", "TTFF27.NYM"):
        assert moves.windowed(refuse, contract, book, ny(22, 18, 24)) is book
    assert moves.windowed(refuse, "CLG27.NYM", empty := ([], [], [], ""), ny(22, 18, 24)) is empty


def test_settlements_come_in_twenties_and_a_refusal_costs_only_its_own(capsys):
    asked = []

    def get(url, **_):
        asked.append(url.split("symbols=")[1].split("%2C"))
        if len(asked) == 2:
            raise OSError
        return json.dumps({s: dict(previousClose=7.5) for s in asked[-1][:-1]} | {asked[-1][-1]: None}).encode()
    found = moves.settlements(SimpleNamespace(get=get), [f"CL{i}.NYM" for i in range(45)])
    assert [len(x) for x in asked] == [20, 20, 5]
    assert len(found) == 19 + 4 and set(found.values()) == {7.5} and "20 futures settlements" in capsys.readouterr().out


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


def test_vstoxx_file(monkeypatch):
    monkeypatch.setattr(feeds, "fetch", lambda url: b"Date;Symbol;Indexvalue\r\n18.12.2026;V2TX;16.6\r\n21.12.2026;V2TX;15.9\r\n")
    vol, = feeds.vstoxx(date(2026, 12, 21))
    assert vol[4] == [date(2026, 12, 18), date(2026, 12, 21)] and vol[5] == [16.6, 15.9]


def today(y, m, d):
    return type("Day", (date,), dict(today=classmethod(lambda c: date(y, m, d))))


def test_singapore_and_adb_curves(monkeypatch):
    head = "SGS Prices and Yields\n\n,,,2-Year,5-Year,10-Year,30-Year\n"
    page = ('<input type="hidden" name="__VIEWSTATE" id="__VIEWSTATE" value="a+/=" />'
            '<select name="x$StartYearDropDownList"><option selected="selected" value="2025">2025</option></select>'
            '<select name="x$EndYearDropDownList"><option value="2025">2025</option>\n<option selected="selected" '
            'value="2026">2026</option></select><select name="x$EndMonthDropDownList"><option selected="selected" value="11">')
    sent = {}

    def fetch(url, form=None, **k):
        if "adb.org" in url:
            assert "years=2016%5E2017" in url and "2026%5E2027" in url
            return b'Economy,Date,"Spread"\nHK,2026-12-31,15.0000\nHK,2027-01-04,17.0000\nHK,2016-01-01,70.0000\nVN,2027-01-04,73.0000\n'
        sent.update(form or {})
        return (head + "2026,Dec,31,2.03,2.00,2.15,2.28\n2027,Jan,04,2.05,2.04,2.20,2.32\n,,05,2.06,,2.21,2.33\n").encode(
        ) if form else page.encode()
    monkeypatch.setattr(feeds, "date", today(2027, 1, 5))
    monkeypatch.setattr(feeds, "fetch", fetch)
    got = {x[2]: x for x in feeds.singapore(date(2026, 12, 1))}
    assert sent["__VIEWSTATE"] == "a+/=" and {k.split("$")[-1][:-12]: str(v) for k, v in sent.items() if "Month" in k or
        "YearDrop" in k} == dict(StartYear="2016", StartMonth="11", EndYear="2026", EndMonth="11")
    assert got["Singapore 10Y yield"][4] == [date(2026, 12, 31), date(2027, 1, 4)]
    assert got["Singapore 10Y yield"][5] == pytest.approx([215, 220])
    assert got["Singapore 2s10s curve"][5] == pytest.approx([12, 15]) and len(got) == 5
    curves = {x[2]: x for x in feeds.adb_slopes(date(2026, 12, 1))}
    assert curves["Hong Kong 2s10s curve"][4:6] == ([date(2026, 12, 31), date(2027, 1, 4)], [15, 17])


def test_korea_adds_two_weeks_to_what_is_kept(monkeypatch):
    monkeypatch.setattr(feeds, "date", today(2026, 12, 22))
    closes = {"2Y": (3.60, 3.62, 3.57), "10Y": (3.65, 3.67, 3.66)}

    def fetch(url, **k):
        if "/20261209/20261222/" not in url:
            raise OSError("No earlier page")
        tenor = next((t for t, item in feeds.KTB.items() if url.endswith(item)))
        if tenor not in closes:
            raise OSError
        return json.dumps(dict(StatisticSearch=dict(row=[dict(TIME=t, DATA_VALUE=str(v)) for t, v in zip(
            ("20261218", "20261221", "20261222"), closes[tenor])]))).encode()
    monkeypatch.setattr(feeds, "fetch", fetch)
    kept = dict(front={}, moves=dict(KTB={"10Y": {"2026-12-17": 5.0, "2026-12-18": -1.0}, "5Y": {"2026-12-18": 2.0}}))
    feeds.korea(kept)
    assert kept["moves"]["KTB"] == {"10Y": {"2026-12-17": 5, "2026-12-18": -1, "2026-12-21": 2, "2026-12-22": -1},
                                    "5Y": {"2026-12-18": 2}, "2Y": {"2026-12-21": 2, "2026-12-22": -5}}
    rows = {x[2]: x for x in feeds.kept_rows(kept)}
    assert rows["Korea 10Y yield"][5] == pytest.approx([5, 4, 6, 5])
    curve = rows["Korea 2s10s curve"]
    assert curve[4] == ["2026-12-21", "2026-12-22"] and curve[5][1] - curve[5][0] == pytest.approx(4)


def test_korea_backfills_in_overlapping_ten_row_pages_without_losing_latest(monkeypatch):
    monkeypatch.setattr(feeds, "date", today(2026, 12, 22))
    monkeypatch.setattr(feeds, "KTB", {"2Y": "x"})
    calls = []

    def fetch(url, **options):
        start, end = url.split("/")[-3:-1]
        calls.append((start, end))
        days = np.arange(np.datetime64(date.fromisoformat(start)), np.datetime64(date.fromisoformat(end)) + 1)
        rows = [dict(TIME=str(d).replace("-", ""), DATA_VALUE=str(int(d.astype(int)) / 100)) for d in days[np.is_busday(days)]]
        assert len(rows) <= 10
        return json.dumps(dict(StatisticSearch=dict(row=rows))).encode()

    monkeypatch.setattr(feeds, "fetch", fetch)
    recent = {str(d): 1 for d in weekdays(103, "2026-12-22")}
    kept = dict(moves=dict(KTB={"2Y": recent}))
    feeds.korea(kept)
    assert len(recent) >= moves.WARMUP and max(recent) == "2026-12-22"
    assert 1 < len(calls) <= 12
    assert all(recent[str(d)] == pytest.approx(float((d - np.busday_offset(d, -1)).astype(int)))
               for d in weekdays(170, "2026-12-22")[:-103])
    feeds.korea(kept)
    assert calls.count(calls[0]) == 2 and len(calls) == len(set(calls)) + 1
    # A long store with a hole must restart from its last unbroken stretch.
    hole = str(weekdays(48, "2026-12-22")[0])
    del recent[hole]
    feeds.korea(kept)
    assert hole in recent and len(feeds.path(recent, "KRW")) >= 170


def test_switzerland_joins_the_monthly_file_and_the_last_five_days(monkeypatch):
    pages = {"data.snb.ch": '\ufeff"Date";"D0";"D1";"Value"\n"2026-11-27";"CHF";"10J";"0.589"\n"2026-11-30";"CHF";"10J";"0.583"\n',
             "www.snb.ch": "".join(f"<title>CH: {v} SNB</title>" for v in (
                 "0.599 R10 2026-12-22", "0.00 SNBLZ 2026-12-22", "0.570 R10 2026-12-21", "-0.010 R10 2026-12-18"))}
    monkeypatch.setattr(feeds, "date", today(2026, 12, 22))
    monkeypatch.setattr(feeds, "fetch", lambda url, **k: pages[url.split("/")[2]].encode())
    kept = dict(front={}, moves=dict(CHF={"10Y": {"2026-12-18": 1.5, "2026-12-21": 9.0}}))
    feeds.switzerland(kept)                 # 30 November to 18 December is no one-day move; the bank's own day replaces a kept one
    official = {"2026-11-30": -0.6, "2026-12-18": 1.5, "2026-12-21": 58, "2026-12-22": 2.9}
    assert kept["moves"]["CHF"]["10Y"] == pytest.approx(official)
    row, = feeds.kept_rows(kept)
    assert row[2] == "Switzerland 10Y yield" and row[4] == ["2026-12-18", "2026-12-21", "2026-12-22"]
    del pages["data.snb.ch"]
    kept = dict(front={}, moves={})
    feeds.switzerland(kept)
    assert list(kept["moves"]["CHF"]["10Y"]) == ["2026-12-21", "2026-12-22"]


def asx_page(day, **products):
    row = '<TR class="x"><TD align="left">{}</TD>' + '<TD align="right">{}</TD>' * 9 + "</TR>\n"
    return "".join([f"close of trade date {day}</font>", *(
        f'<TR class="Headbold"><TD align="left" colspan="10">{code} - A future (100 minus yield % p.a.)</TD></TR>\n'
        '<TR class="noHighlight"><TD align="left" valign="top" width="8%">Expiry</TD></TR>\n' +
        "".join(row.format(month, *"----", settled, change, held, "-", "-") for month, settled, change, held in rows)
        for code, rows in products.items())]).encode()


def test_asx_report_is_read_as_changes_in_yield(monkeypatch):
    page = asx_page("21/12/26", XT=[("Mar 2027", "95.2250", "-0.0350", "1,482,517"), ("Jun 2027", "95.2250", "-", "-")],
                    IR=[("Dec 2027", "95.610", "0.010", "219,573"), ("Dec 2031", "-", "-", "-")])
    asked = []
    monkeypatch.setattr(feeds, "fetch", lambda url, **k: asked.append(url) or page)
    assert feeds.asx_report(date(2026, 12, 21), "S") == {
        "XT": {"202703": (3.5, 1482517), "202706": (0, 0)}, "IR": {"202712": (-1, 219573)}}
    assert asked[0].endswith("/EODWebMarketSummary261221SFT.htm")
    with pytest.raises(ValueError):
        feeds.asx_report(date(2026, 12, 22), "S")       # yesterday's report under today's name


def test_asx_follows_the_most_held_bond_contract_and_the_next_decembers():
    asked = []

    def read(day, market):
        asked.append((str(day), market))
        if market == "Z":
            return dict(BB={"202703": (9, 60000), "202712": (day.day - 20, 14000)})
        if day == date(2026, 12, 22):
            raise OSError                               # not published yet
        held = 5 if day > date(2026, 12, 9) else 0
        return dict(YT={"202612": (1, 3), "202703": (2, held)}, XT={"202612": (4, 3), "202703": (6, held)},
                    IR={"202703": (7, 9), "202712": (3, 2), "202812": (5, 1)})
    kept = dict(front={}, moves={})
    feeds.asx(kept, read, date(2026, 12, 22), reports=11)
    store = kept["moves"]
    assert kept["front"] == dict(YT="202703", XT="202703") and "2026-12-22" not in store["XT"]["front"]
    assert store["XT"]["front"]["2026-12-10"] == 6 and store["XT"]["front"]["2026-12-09"] == 4      # the roll
    assert set(store["IR"]) == {"202712", "202812"} and store["BB"]["202712"]["2026-12-22"] == 2
    asked.clear()
    feeds.asx(kept, read, date(2026, 12, 22), reports=1)
    assert asked == [("2026-12-22", "S"), ("2026-12-07", "Z")]      # one step back at a time
    rows = {x[2]: x for x in feeds.kept_rows(kept, date(2026, 12, 22))}
    assert set(rows) == {"Australia 3Y yield", "Australia 10Y yield", "Australia 3s10s curve",
                         "Australia 90-day bill, December 2027", "New Zealand 90-day bill, December 2027"}
    assert rows["Australia 10Y yield"][-1] == "XTH27" and rows["Australia 3s10s curve"][-1] == "XTH27 YTH27"
    assert rows["New Zealand 90-day bill, December 2027"][-1] == "BBZ27"
    slope = rows["Australia 3s10s curve"][5]
    assert slope[-1] - slope[-2] == 4
    assert [feeds.policy_year(date(2027, m, 1)) for m in (1, 6, 7, 12)] == [2027, 2027, 2028, 2028]
    # Australia Day has a settlement, the real closures have none.
    asked.clear()
    feeds.asx(dict(front={}, moves={}), read, date(2027, 1, 27), reports=30)
    days = {d for d, m in asked if m == "S"}
    assert {"2027-01-26", "2026-12-24"} <= days and not days & {"2026-12-25", "2026-12-28", "2027-01-01"}


def test_one_broken_source_leaves_the_others_running(monkeypatch):
    def broken(kept):
        raise RuntimeError
    monkeypatch.setattr(feeds, "korea", broken)
    monkeypatch.setattr(feeds, "switzerland", lambda kept: kept.update(swiss=1))
    monkeypatch.setattr(feeds, "asx", lambda kept: kept.update(asx=1))
    monkeypatch.setattr(feeds, "refresh", lambda kept: kept.update(eurex=1))
    broken.__name__ = "korea"
    kept = {}
    feeds.renew(kept)
    assert kept == dict(swiss=1, asx=1, eurex=1)


def test_the_set_borrows_hourly_prices_only_for_the_days_before_its_own_closes(monkeypatch):
    def bars(prices):               # two bars a day, 10:00 and 16:00 in Bangkok; the last one with a price counts
        stamps = [int(datetime.fromisoformat(f"{d}T{h}:00:00+07:00").timestamp()) for d in prices for h in (10, 16)]
        close = [x for v in prices.values() for x in v]
        return json.dumps(dict(chart=dict(result=[dict(timestamp=stamps, indicators=dict(quote=[dict(close=close)]))]))).encode()

    own = (dict(id="SET", calendar="THB"), np.array(["2026-12-18", "2026-12-21"], "datetime64[D]"), [1442.0, 1451.7])
    day = {"2026-12-15": (1428, 1430), "2026-12-16": (1430, None), "2026-12-17": (1435, 1439), "2026-12-18": (1440, 1441.5),
           "2026-12-21": (1445, 1451), "2026-12-22": (1460, 1470)}
    history = dict(SET=own)
    feeds.bangkok(history, lambda url: bars(day))
    meta, days, closes = history["SET"]
    # 16 December has no late bar: a morning price is no close.
    assert dict(zip(days, closes)) == {"2026-12-15": 1430, "2026-12-17": 1439, "2026-12-18": 1442, "2026-12-21": 1451.7}
    assert meta["struck"] == "16:30 prices before 18 Dec"
    for wrong in ({d: (a, a * 1.03) for d, (a, _) in day.items()}, {"2026-11-02": (1, 2)}):
        history = dict(SET=own)
        with pytest.raises(ValueError):
            feeds.bangkok(history, lambda url, wrong=wrong: bars(wrong))
        assert history["SET"] is own


def test_metals_and_sgx_settlements(monkeypatch):
    page = ("<tr>\n<td >{}</td>\n<td >2,895.00</td>\n<td >{}</td>\n<td class=\"last\">218,700</td></tr>").format
    files = {"year=2026": page("31. December 2026", "2,700.00") + page("02. January 2026", "3,010.50"),
             "year=2027": page("04. January 2027", "2,727.00")}
    monkeypatch.setattr(feeds, "date", today(2027, 1, 5))
    monkeypatch.setattr(feeds, "fetch", lambda url, *a, **k: files[url[-9:]].encode())
    (sid, group, name, _, days, prices, calendar), = feeds.lme("Al", date(2026, 5, 1))
    assert (sid, group, name, calendar) == ("LMEAL", "Commodities", "Aluminium, LME 3-month", "XLON")
    assert days == [date(2026, 1, 2), date(2026, 12, 31), date(2027, 1, 4)] and prices == [3010.5, 2700, 2727]
    settled = [{"base-date": d, "daily-settlement-price-abs": p, "total-volume": v}
               for d, p, v in (("20261221", 98.0, 7.0), ("20261109", 0.0, 3.0), ("20261218", 100.0, None))]
    quote = {}

    def fetch(url, *a, **k):
        if "/history/" in url:
            return json.dumps(dict(data=settled)).encode()
        if not quote:
            raise OSError("no answer")
        return json.dumps(dict(data=[quote, {**quote, "preliminary-settlement-price-abs": None}])).encode()
    monkeypatch.setattr(feeds, "fetch", fetch)
    known = [[date(2026, 12, 18), date(2026, 12, 21)], [100, 98], [0, 7]]
    assert feeds.sgx("TFH27") == known                                  # no quote: the history alone
    # The evening's quote adds its day's settlement. During the day the price there is not that day's, and once the
    # history has the day its own row stands.
    for day, at, last in (("20261222", "2026-12-23 06:15:23.0", [date(2026, 12, 22), 97, 0]),
                          ("20261222", "2026-12-22 10:15:23.0", None), ("20261221", "2026-12-22 06:15:23.0", None)):
        quote.update({"base-date": day, "last-update-time": at, "preliminary-settlement-price-abs": 97.0})
        assert feeds.sgx("TFH27") == ([x + [y] for x, y in zip(known, last)] if last else known)
    monkeypatch.setattr(feeds, "fetch", lambda url, *a, **k: b'{"data":null}')
    assert feeds.sgx("TFZ26") == []


def test_iron_ore_and_the_far_end_of_the_oil_curve(monkeypatch):
    for name in ("FUNDS", "MORE_OAS", "MORE_VOLS"):
        monkeypatch.setattr(moves, name, {})
    monkeypatch.setattr(moves, "FUTURES", {k: moves.FUTURES[k] for k in ("CL", "FEF")})
    monkeypatch.setattr(moves, "FAR", ("CL",))
    monkeypatch.setattr(feeds, "last_kept", lambda: dict(front={}, bonds={}, moves={}))
    walk = lambda n: [100 * 1.01 ** (i % 2) for i in range(n)]  # noqa: E731
    days = [x.astype(object) for x in series(walk(100)).d]
    volume = {"FEFF27": 900, "FEFG27": 100, "CLG27.NYM": 900, "CLZ27.NYM": 100}
    asked = []

    def contract(symbol):
        asked.append(symbol)
        if symbol == "ZQZ28.CBT":
            raise HTTPError(symbol, 404, "Not listed yet", {}, None)
        return (days, walk(100), [volume.get(symbol, 1)] * 100)
    monkeypatch.setattr(moves, "settlements", lambda mp, symbols: {s: f"{s} settles" for s in symbols})
    monkeypatch.setattr(moves, "chart", lambda mp, symbol: (symbol, None))

    def settled(mp, symbol, raw, now, price):
        assert price == f"{symbol} settles"
        return *contract(symbol), ", last trade" if symbol == "CLZ27.NYM" else ""
    monkeypatch.setattr(moves, "settled", settled)
    finished = []
    monkeypatch.setattr(moves, "windowed", lambda mp, symbol, book, now: finished.append(symbol) or book)

    def renew(kept):
        kept["front"]["FBTP"] = "20270308"
        raise OSError
    now = datetime(2026, 12, 22, 12).timestamp()
    rows, missing, kept = moves.outside_rows(date(2026, 12, 21), now, object(), {}, renew, contract)
    assert {(r["name"], r["contract"]) for r in rows} == {("WTI crude", "CLG27"), ("Iron ore, Singapore", "FEFF27"),
                                                         ("WTI crude, December 2027", "CLZ27, last trade"),
                                                         ("US fed funds, December 2027", "ZQZ27")}
    assert "FEFG27" in asked and all(r["move"][0] for r in rows)
    assert sorted(finished) == ["CLG27.NYM", "CLZ27.NYM", "ZQZ27.CBT"]     # one read more a row, none for Singapore
    funds, = (r for r in rows if r["id"] == "ZQZ")
    assert funds["unit"] == "bp" and funds["move"][0] == -100          # a higher price is a lower rate
    assert missing == ["Euro area futures, Korea, Australia, New Zealand and Switzerland"]
    assert kept["front"] == dict(FBTP="20270308")
    autumn = datetime(2027, 8, 2, 12).timestamp()
    rows, _, _ = moves.outside_rows(date(2027, 7, 30), autumn, object(), {}, renew, contract)
    assert {r["name"] for r in rows if r["id"] == "ZQZ"} == {"US fed funds, December 2027"} and "ZQZ28.CBT" in asked


def eurex(monkeypatch, levels, held):
    """A reader over {day: {contract: yield}}, the list of bonds, and what the two were asked."""
    monkeypatch.setattr(feeds, "EUREX", dict(FBTP=(1, "Italy 10Y")))
    monkeypatch.setattr(feeds, "future_yield", lambda settled, *contract: settled)
    asked = []

    def read(product, day=""):
        asked.append(day)
        days = sorted(levels)
        return days, {k: (v, held(day or days[-1], k)) for k, v in levels[day or days[-1]].items()}

    def bonds():
        asked.append("bonds")
        return dict(FBTPa=[], FBTPb=[])
    return read, bonds, asked


LEVELS = {"2026-12-16": dict(a=400, b=404), "2026-12-17": dict(a=407, b=410), "2026-12-18": dict(a=406, b=410),
          "2026-12-21": dict(a=409, b=413.5)}


def rolled(day, contract):
    return contract == ("a" if day < "2026-12-21" else "b")


def test_eurex_follows_the_most_held_contract_and_asks_only_for_new_days(monkeypatch):
    read, bonds, asked = eurex(monkeypatch, LEVELS, rolled)
    kept = feeds.refresh(dict(front={}, bonds={}, moves={}), read, bonds, pause=0)
    line = {"2026-12-17": 7, "2026-12-18": -1, "2026-12-21": 3.5}
    assert kept["front"] == dict(FBTP="b") and kept["moves"]["FBTP"]["front"] == line
    assert asked == ["", "bonds", "2026-12-18", "2026-12-17", "2026-12-16"]
    read, bonds, asked = eurex(monkeypatch, LEVELS | {"2026-12-22": dict(b=415, c=430)}, rolled)
    kept = feeds.refresh(kept, read, bonds, pause=0)
    assert asked == ["", "2026-12-21"] and kept["moves"]["FBTP"]["front"] == line | {"2026-12-22": 1.5}
    # A blocked site keeps everything.
    def blocked(*what):
        raise OSError
    assert feeds.refresh(json.loads(json.dumps(kept)), blocked, blocked, pause=0) == kept
    # The next contract takes over before its bonds are known: the list is asked for, the older contract stands in.
    read, bonds, asked = eurex(monkeypatch, {"2026-12-22": dict(b=415, c=430), "2026-12-23": dict(b=417, c=433)},
                               lambda day, k: k == "c")
    kept = feeds.refresh(kept, read, bonds, pause=0)
    assert asked == ["", "bonds", "2026-12-22"] and kept["front"] == dict(FBTP="c")
    assert kept["moves"]["FBTP"]["front"]["2026-12-23"] == 2


def test_eurex_keeps_to_its_share_and_stops_when_refused(monkeypatch):
    empty = dict(front={}, bonds={}, moves={})
    read, bonds, asked = eurex(monkeypatch, LEVELS, rolled)
    got = feeds.refresh(json.loads(json.dumps(empty)), read, bonds, pause=0, calls=3)
    assert list(got["moves"]["FBTP"]["front"]) == ["2026-12-21"] and len(asked) == 3
    # A day without settlements is passed over; a site that stops answering is left for the next run.
    for error, days, calls in ((ValueError, ["2026-12-17"], 6), (OSError, [], 3)):
        read, bonds, asked = eurex(monkeypatch, LEVELS, rolled)

        def failing(product, day="", read=read, error=error):
            got = read(product, day)
            if day == "2026-12-18":
                raise error
            return got
        got = feeds.refresh(json.loads(json.dumps(empty)), failing, bonds, pause=0)
        assert list(got["moves"]["FBTP"]["front"]) == days and len(asked) == calls


def test_eurex_prices_posted_before_the_open_interest_stay_on_the_same_contract(monkeypatch):
    kept = dict(front=dict(FBTP="b"), bonds=dict(FBTPa=[], FBTPb=[]), moves=dict(FBTP=dict(front={"2026-12-21": 3.5})))
    read, bonds, asked = eurex(monkeypatch, {"2026-12-21": dict(a=409, b=413.5), "2026-12-22": dict(a=420, b=415)},
                               lambda day, k: 0 if day == "2026-12-22" else k == "b")
    kept = feeds.refresh(kept, read, bonds, pause=0)
    assert kept["front"] == dict(FBTP="b") and kept["moves"]["FBTP"]["front"]["2026-12-22"] == 1.5
    assert asked == ["", "2026-12-21"]


def test_christmas_eve_is_no_eurex_session_even_if_listed(monkeypatch):
    for days in (("22", "23", "24", "28"), ("22", "23", "24"), ("22", "23", "28")):
        read, bonds, _ = eurex(monkeypatch, {f"2026-12-{d}": dict(a=400 + int(d)) for d in days}, lambda *x: 1)
        moved = feeds.refresh(dict(front={}, bonds={}, moves={}), read, bonds, pause=0)["moves"]["FBTP"]["front"]
        assert moved == {"2026-12-23": 1} | ({"2026-12-28": 5} if "28" in days else {})
        assert len(feeds.path(moved)) == len(moved)


def test_a_late_settlement_joins_the_edition_that_was_built_without_it(monkeypatch, tmp_path):
    monkeypatch.setattr(feeds, "EUREX", dict(FGBL=(1, "Germany 10Y"), FBTP=(2, "Italy 10Y")))
    monkeypatch.setattr(feeds, "EUREX_GAPS", (("Italy-Germany 10Y spread", "FBTP", "FGBL"),))
    closes = series(zigzag(100, 1.0))
    kept = dict(front=dict(FGBL="20270308", FBTP="20270308"), bonds={}, moves={
        p: dict(front={str(d): float(m) for d, m in zip(closes.d[1:], np.diff(closes.c) * k)}) for p, k in (("FGBL", 1), ("FBTP", 2))})
    fixing = moves.row("DE", "Bonds", "Germany 10Y yield", series(zigzag(100, 1.0), end="2026-12-22"), "XETR",
                       date(2026, 12, 22), contract="midday fixing")
    stale = moves.row("OLD", "Bonds", "Peru 10Y yield", series(zigzag(100, 1.0), end="2026-11-30"), "", date(2026, 12, 22))
    before = [r for x in feeds.kept_rows(kept) for r in moves.single(date(2026, 12, 22), *x) if x[0] != "FGBL"]
    doc, _ = moves.build(dict(asof="2026-12-22"), enough_rows(), lambda _: ([fixing, stale, *before], ["LME tin"], {}), no_new_swaps)
    moves.save(tmp_path, doc, kept)
    asked, days, moved = [], ["2026-12-21"], dict(FGBL=3.0)

    def published():
        return [json.loads((tmp_path / name).read_text()) for name in ("moves.json", "moves_kept.json")]

    def read(product):
        asked.append(product)
        return days, {}

    def refresh(kept):
        asked.append("all")
        for p, move in moved.items():
            kept["moves"][p]["front"]["2026-12-22"] = move

    def blocked(product):
        raise OSError

    def euro():
        names = ("Germany 10Y yield", "Italy 10Y yield", "Italy-Germany 10Y spread")
        rows = published()[0]["rows"]
        assert [r for r in rows if r["name"] not in names] == [r for r in doc["rows"] if r["name"] not in names]
        return [(r["last"][-2:], r["move"][0], r["contract"]) for n in names for r in rows if r["name"] == n]

    built = euro()
    assert [x[0] for x in built] == ["22", "21", "21"] and built[0][2] == "midday fixing"
    # Refused, or not out yet: one call and nothing changes. Then the Bund's comes before Italy's.
    assert moves_late.main(tmp_path, blocked, refresh, 0) == 75 and moves_late.main(tmp_path, read, refresh, 0) == 75
    assert published() == [doc, kept] and asked == ["FBTP"]
    days.append("2026-12-22")
    assert moves_late.main(tmp_path, read, refresh, 0) == 75 and euro() == [("22", 3, "FGBLH27"), *built[1:]]
    moved["FBTP"] = 8.0
    assert moves_late.main(tmp_path, read, refresh, 0) == 0
    assert euro() == [("22", 3, "FGBLH27"), ("22", 8, "FBTPH27"), ("22", 5, "FBTPH27 FGBLH27")]
    new = published()[0]
    assert all(new[k] == doc[k] for k in ("asof", "count", "late", "short", "missing")) and new["late"][0]["name"] == "Peru 10Y yield"
    # With all of them in it the edition is left alone, and so is one of a day on which Eurex was shut.
    asked.clear()
    assert moves_late.main(tmp_path, read, refresh, 0) == 0 and published()[0] == new and not asked
    assert moves_late.missing(dict(asof="2026-12-25"), dict(moves={}))[0] == "2026-12-23"


def test_late_settlement_uses_all_six_months_and_same_20d_denominator(monkeypatch):
    assert feeds.KEEP >= moves.WARMUP
    monkeypatch.setattr(feeds, "EUREX", {"FGBL": (1, "Germany 10Y")})
    monkeypatch.setattr(feeds, "EUREX_GAPS", ())
    d = series(np.arange(moves.WARMUP), end="2026-12-22").d.astype(str).tolist()
    changes = {day: 3. if j < 80 else 1. for j, day in enumerate(d)}
    kept = dict(front={"FGBL": "20270308"}, moves={"FGBL": {"front": dict(list(changes.items())[:-1])}})

    def refresh(store):
        store["moves"]["FGBL"]["front"].update(changes)

    (late,), waiting = moves_late.euro(dict(asof=d[-1]), kept, lambda _: (d, {}), refresh, 0)
    assert not waiting
    s = series(np.cumsum(list(changes.values())), end=d[-1], asset_class="Rates", unit="bp")
    normal = moves.row("FGBL", "Bonds", "Germany 10Y yield", s, "XETR", date.fromisoformat(d[-1]))
    assert late["move"] == normal["move"] and late["sigma"] == normal["sigma"]
    end = len(d) - 20
    base = np.mean(s.c[end-126:end] - s.c[end-146:end-20])
    assert late["sigma"][-1] == round(20 / (moves.TO_SD * base), 2)


def test_japans_yields_join_once_the_ministry_has_posted_the_day(monkeypatch, tmp_path):
    days = [d.astype(object) for d in series(zigzag(180, 1.0), end="2026-12-22").d]
    curve = {t: [1 + t / 10 + .001 * i + 0.01 * ((-1) ** i) * (1 + t / 10) for i in range(len(days))] for t in (2, 5, 10, 30)}

    def page(rows):
        lines = [f"{d.year}/{d.month}/{d.day},-," + ",".join(f"{curve[t][days.index(d)]:.3f}" for t in curve) for d in rows]
        return "\n".join(["Interest Rate,,,,,(Unit : %)", "Date,1Y,2Y,5Y,10Y,30Y", *lines, ",,,,,", '"  \u203b clear the cache",,,,,']).encode("cp932")
    posted = days[:-1]
    files = {"jgbcme.csv": lambda: page([d for d in posted if d.month == 12]),
             "jgbcme_all.csv": lambda: page([d for d in posted if d.month < 12])}
    asked = []

    def fetch(url, *a, **k):
        asked.append(url.rsplit("/", 1)[1])
        return files[asked[-1]]()
    monkeypatch.setattr(feeds, "fetch", fetch)
    # The build has the day before only, with one close that another source disputes.
    history = feeds.japan(days[-2])
    rows = [(dict(meta, id=sid), d, c) for sid, (meta, d, c) in history.items()]
    built, _ = moves.build(dict(asof="2026-12-22"), rows + enough_rows(), lambda _: ([], [], {}), no_new_swaps)
    names = {"Japan 2Y yield", "Japan 5Y yield", "Japan 10Y yield", "Japan 30Y yield", "Japan 2s10s curve", "Japan 5s30s curve",
             "Japan 10s30s curve"}
    before = {r["name"]: r for r in built["rows"] if r["name"] in names}
    assert set(before) == names and {(r["last"], r["behind"]) for r in before.values()} == {("2026-12-21", 1)}
    before["Japan 5Y yield"]["disputed"] = [str(days[-2])]
    moves.save(tmp_path, built, dict(moves={p: dict(front={"2026-12-22": 1.0}) for p in feeds.EUREX}))
    asked.clear()
    assert moves_late.main(tmp_path) == 75 and asked == ["jgbcme.csv"]      # not out yet: one small file, nothing changes
    assert json.loads((tmp_path / "moves.json").read_text()) == built
    posted = days
    assert moves_late.main(tmp_path) == 0
    new = json.loads((tmp_path / "moves.json").read_text())
    after = {r["name"]: r for r in new["rows"] if r["name"] in names}
    assert {(r["last"], r["behind"]) for r in after.values()} == {("2026-12-22", 0)} and new["count"] == built["count"]
    assert after["Japan 10Y yield"]["move"][0] == pytest.approx(100 * (curve[10][-1] - curve[10][-2]), abs=0.11)
    assert after["Japan 10Y yield"]["sigma"][-1] == round(1 / moves.TO_SD, 2)
    assert after["Japan 2s10s curve"]["move"][0] == pytest.approx(
        after["Japan 10Y yield"]["move"][0] - after["Japan 2Y yield"]["move"][0], abs=0.002)
    assert after["Japan 5Y yield"]["disputed"] == [str(days[-2])] and "disputed" not in after["Japan 2Y yield"]
    assert [r for r in new["rows"] if r["name"] not in names] == [r for r in built["rows"] if r["name"] not in names]
    asked.clear()
    assert moves_late.main(tmp_path) == 0 and not asked                     # complete: nobody is asked again

    def refused(url, *a, **k):
        raise OSError
    monkeypatch.setattr(feeds, "fetch", refused)
    assert moves_late.japan(built, feeds.japan) == ([], True)


def test_a_missing_settlement_ends_the_futures_history_there():
    assert feeds.path({"2026-12-15": 5, "2026-12-17": 2, "2026-12-18": 1, "2026-12-21": -4}) == {
        "2026-12-17": 7, "2026-12-18": 8, "2026-12-21": 4}
    kept = dict(front=dict(FBTP="20270308", FGBL="20270308"), moves=dict(
        FBTP=dict(front={"2026-12-18": 1, "2026-12-21": 6}), FGBL=dict(front={"2026-12-18": 2, "2026-12-21": 4})))
    bund, italy, spread = feeds.kept_rows(kept)
    assert [r[2] for r in (bund, italy, spread)] == ["Germany 10Y yield", "Italy 10Y yield", "Italy-Germany 10Y spread"]
    assert italy[-1] == "FBTPH27" and spread[-1] == "FBTPH27 FGBLH27" and spread[5][1] - spread[5][0] == 2


def test_a_future_is_priced_off_the_cheapest_bond_to_deliver(monkeypatch):
    assert feeds.bond_yield(100, 8.75, 6) == pytest.approx(6)
    files = {feeds.EUREX_BONDS: '<a href="/resource/blob/28/c2/data/deliverable-bonds-and-conversion-factors.csv">',
             "https://www.eurex.com/resource/blob/28/c2/data/deliverable-bonds-and-conversion-factors.csv":
             "#Contract;ISIN;Coupon;Maturity;ConvFac\nCONF SI 20270308 PS;CH1;0.0;24.07.2039;0.88\n"
             "FGBL SI 20270308 PS;DE1;2.900000;15.02.2036;0.790223\nFGBL SI 20270308 PS;DE2;3.000000;15.08.2036;0.788289\n"}
    monkeypatch.setattr(feeds, "fetch", lambda url, **k: files[url].encode())
    bonds = feeds.deliverable(pause=0)
    assert bonds == dict(FGBL20270308=[[2.9, "2036-02-15", 0.790223], [3.0, "2036-08-15", 0.788289]])
    # 21 December 2026: the future settled at 123.74 and the Bundesbank had the 10 year at 3.20%.
    at = lambda price: feeds.future_yield(price, "20270308", bonds["FGBL20270308"])  # noqa: E731
    assert at(123.74) == pytest.approx(318.9, abs=.1) and at(123.24) - at(124.24) == pytest.approx(10.5, abs=.2)


def test_a_failed_build_republishes_the_last_edition(monkeypatch, tmp_path):
    monkeypatch.setattr(feeds, "fetch", lambda url, *a, **k: url.rsplit("/", 1)[1].encode())
    moves.keep_last(tmp_path / "out")
    assert (tmp_path / "out/moves.json").read_text() == "moves.json"
    assert (tmp_path / "out/moves_kept.json").read_text() == "moves_kept.json"


def test_the_wait_publishes_what_comes_and_yields_to_a_history_run(tmp_path):
    def git(*what, folder="seed"):
        return subprocess.run(["git", "-C", str(tmp_path / folder), "-c", "user.name=x", "-c", "user.email=x@x", *what],
                              check=True, capture_output=True, text=True).stdout.strip()

    for folder in ("remote", "seed", "bin"):
        (tmp_path / folder).mkdir()
    git("init", "-q", "--bare", folder="remote")
    git("init", "-q", "-b", "seasonality-data")
    (tmp_path / "seed/moves.json").write_text("0")
    git("add", "-A")
    git("commit", "-q", "-m", "edition")
    git("push", "-q", str(tmp_path / "remote"), "HEAD:seasonality-data")
    # Stands in for seasonality.moves_late: not out, some of them, all of them, then a crash.
    for name, text in (("gh", 'cat busy; [ -s busy ]'), ("python", 'read -r code body <<< "$(head -1 plan)"; sed -i 1d plan; '
                                            '[ -z "$body" ] || echo "$body" > "$3/moves.json"; exit "$code"')):
        (tmp_path / "bin" / name).write_text("#!/usr/bin/env bash\n" + text + "\n")
        (tmp_path / "bin" / name).chmod(0o755)
    (tmp_path / "plan").write_text("75\n75 some\n0 all\n1\n")
    script = Path(__file__).resolve().parents[1] / "scripts/moves_late.sh"

    def wait(busy):
        (tmp_path / "busy").write_text(busy)
        code = subprocess.run(["bash", str(script)], cwd=tmp_path, capture_output=True, env=dict(
            os.environ, PATH=f"{tmp_path}/bin:{os.environ['PATH']}", GITHUB_REPOSITORY="o/r", GH_TOKEN="x", EVERY="0",
            REMOTE=str(tmp_path / "remote"))).returncode
        return code, git("rev-list", "--count", "seasonality-data", folder="remote"), git("show", "seasonality-data:moves.json", folder="remote")

    assert wait("1") == (0, "1", "0")                  # a History run is on
    assert wait("") == (0, "1", "0")                   # GitHub does not say: asked again, nothing touched
    assert wait("0") == (0, "3", "all")
    assert wait("0") == (1, "3", "all")


# ---- highs and lows ----------------------------------------------------------------------------------------------
def weekdays(n, end="2026-12-21"):
    return series([1.0] * n, end).d


def test_a_new_high_says_since_when_and_when_the_last_one_was():
    days, flat = weekdays(400), np.array(zigzag(400, 1.0))
    c = flat.copy()
    c[100], c[-1] = 110, 105                        # higher once, 299 sessions ago
    assert extremes.extreme(days, c) == dict(side="high", since=str(days[100]), before=None) | {
        "before": str(days[-3])}                    # the zigzag's own top, two sessions earlier, was a high as well
    c[-60] = 104                                    # since then no close was a high of three months
    c[100 + 1:-60] = np.minimum(c[100 + 1:-60], 101)
    got = extremes.extreme(days, c)
    assert got["since"] == str(days[100]) and got["before"] == str(days[-60])
    c[100] = 100
    assert extremes.extreme(days, c) == dict(side="high", since=str(days[0]), before=str(days[-60]), record=True)
    c[-2] = 104.5                                   # the second day in a row
    assert extremes.extreme(days, c)["before"] == str(days[-2])
    assert extremes.extreme(days, -c)["side"] == "low"


def test_no_claim_without_three_months_of_closes_or_inside_the_range():
    days, c = weekdays(400), np.array(zigzag(400, 1.0))
    assert extremes.extreme(days, np.full(400, 3.0)) is None        # a rate that did not move
    c[-1], c[-50] = 105, 106
    assert extremes.extreme(days, c) is None                        # 49 sessions are not three months
    c[-50] = 100
    assert extremes.extreme(days, c)["side"] == "high"
    assert extremes.extreme(days[-60:], c[-60:]) is None            # the history is too short
    some = np.r_[0:340, 340:400:3, 399]
    assert extremes.extreme(days[some], c[some]) is None            # too few closes in the three months
    hole = np.r_[0:200, 230:400]                                    # what the market did in the hole is not known
    assert extremes.extreme(*extremes.unbroken(days[hole], c[hole]))["since"] == str(days[230])


def test_a_short_source_goes_on_with_the_long_one():
    days, c = weekdays(600), np.array(zigzag(600, 1.0, 300))
    c[50], c[-1] = 320, 310
    own = days[-130:], c[-130:] - 295                               # daily changes added up, from any level
    joined = extremes.continued(own, (days, c + .5), False)
    assert len(joined[0]) == 600 and extremes.extreme(*joined)["since"] == str(days[50])
    assert extremes.continued(own, (days, c + 30 * np.arange(600)), False) is own           # another market
    assert extremes.continued(own, (days[:475], c[:475]), False) is own                     # too few days in common
    rungs = json.loads(json.dumps(extremes.ladder(days, c)))
    assert len(rungs) < 300 and rungs[-1] == [str(days[-1]), 0]
    assert extremes.extreme(*extremes.continued(own, extremes.climbed(rungs), False)) == extremes.extreme(*joined)
    percent = series(c / 100, asset_class="Rates", unit="%", id="Y")
    assert extremes.line(percent)[1] == pytest.approx(c)


def test_rows_carry_their_highs_and_the_late_run_keeps_the_long_history(monkeypatch):
    n = 600
    level = np.array(zigzag(n, .01, 3.0))
    level[40] = 3.5
    s = series(level, end="2026-12-21", asset_class="Rates", unit="%")
    history = [(dict(id="CRV_DE_GOV_10Y", asset_class="Rates", unit="%"), list(s.d.astype(str)), list(level))]
    oil = np.array(zigzag(n, 1.0, 60.0))
    oil[-1] = 70
    history.append((dict(id="WTI", asset_class="Commodities", unit="price"), list(s.d.astype(str)), list(oil)))
    older = moves.long_histories({m["id"]: (m, d, c) for m, d, c in history})
    assert older["Germany 10Y yield"][1][40] == pytest.approx(350) and "WTI" in older
    changes = dict(zip(s.d[-130:].astype(str), np.round(100 * np.diff(level)[-130:], 2)))
    changes["2026-12-22"] = 12.0
    path = feeds.path(changes, "")
    row, = moves.single(date(2026, 12, 22), "FGBL", "Bonds", "Germany 10Y yield", feeds.BP, list(path), list(path.values()), "",
                        "FGBLH27", older=older)
    assert row["extreme"]["side"] == "high" and row["extreme"]["since"] == str(s.d[40]) and "day" not in row["extreme"]
    late, = moves.single(date(2026, 12, 22), "FGBL", "Bonds", "Germany 10Y yield", feeds.BP, list(path), list(path.values()), "",
                         "FGBLH27", older={"Germany 10Y yield": extremes.climbed(extremes.ladder(*older["Germany 10Y yield"]))})
    assert late == row
    oil_row, = moves.single(date(2026, 12, 22), "CL", "Commodities", "WTI crude", dict(asset_class="Commodities", unit="price"),
                            list(path), [50.0 + i % 3 for i in range(len(path))], "", "CLG27", other=older["WTI"],
                            basis="front month")
    assert oil_row["extreme"] == dict(side="high", since=str(s.d[0]), record=True, before=str(s.d[-3]), day="2026-12-21",
                                      basis="front month")


def test_ten_years_of_a_fund_that_do_not_load_leave_its_own_year(monkeypatch):
    def refused(*a, **k):
        raise OSError
    monkeypatch.setattr(moves, "chart", refused)
    days, closes = moves.years(None, "XLK", 0, [date(2026, 12, 21)], [5.0])
    assert str(days[0]) == "2026-12-21" and closes[0] == 5
