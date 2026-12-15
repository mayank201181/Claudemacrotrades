"""Offline source checks with archived receipts and isolated calendar fixtures.

Run with WORK pointing to a completed local build. No downloads, new archives,
forecast calculations or chart changes. The calendar fixtures reuse observed
prices under shifted dates solely to test the source readers.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import pandas as pd


def replay(cash, gas, work, cut, symbol, folder):
    """Compare the original two price and adjustment files exactly in memory."""
    if symbol == "WTI":
        market = cash.Y[symbol]
        day = cash.data.clock(symbol, cut)[0]
        frame, _, _, links = cash._source(symbol, folder, day, cut, False, [])
        for col in ("cut_utc", "available_utc"):
            frame[col] = frame[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        frame = frame[[*cash.feeds.OHLC, "cut_utc", "available_utc", "unscaled_close", "raw_to_adjusted"]]
        destination, ledger = work / "core", "cash_rolls.csv"
    else:
        item = next(m for m in gas.MARKETS if m.asset == symbol)
        market = item.symbol
        frame, links, _ = gas.one(item, folder, cut, False, [])
        destination, ledger = work / "wide", "gas_rolls.csv"
    assert frame.to_csv(float_format="%.17g").encode() == (destination / "bars" / (symbol+".csv")).read_bytes()
    assert links.to_csv(index=False, float_format="%.17g").encode() == (destination / ledger).read_bytes()
    return market, len(frame), len(links)


def exercise_link(cash, symbol, ticker, folder, observed, expiry):
    """A switch needing an observed open must either use one or stop at expiry."""
    days = pd.DatetimeIndex([expiry-pd.offsets.BDay(), expiry, expiry+pd.offsets.BDay()])
    quote = observed.dropna().tail(3).copy()
    quote.index = days
    assert quote.notna().all().all() and quote.gt(0).all().all()
    # The linked vendor era is after the archived pair has become stale.
    pair = quote.iloc[[0]].close.to_frame("f1")
    pair["f2"] = pair.f1
    pair.index -= pd.Timedelta(days=14)
    def single(_):
        return [expiry]

    full, normal = cash._roll(quote, pair, days[-1], calendar=single)
    assert len(normal) == 1 and normal.method.iloc[0] == "open_link"
    assert np.isclose(full.open.iloc[-1], full.close.iloc[-2])
    close_only = quote.copy()
    close_only.iloc[-1, :3] = np.nan
    expected, earlier = cash._roll(close_only.iloc[:-1], pair, expiry, calendar=single)
    fallback, omitted = cash._roll(close_only, pair, days[-1], calendar=single)
    pd.testing.assert_frame_equal(fallback, expected)
    pd.testing.assert_frame_equal(earlier, omitted)

    # Stub two genuine-looking resolutions, using archived OHLC as test
    # values. Only the exact previous-evening timestamp can qualify.
    fixture = quote.copy()
    fixture.index = days - pd.Timedelta(hours=6)
    fixture["volume"] = 1
    def probe(mode):
        notes = []
        def source(root, asset, code, interval, fetch, kind):
            assert (root, asset, code, fetch, kind) == (folder, symbol, ticker, False, "FUTURE")
            assert interval in ("1m", "5m")
            if mode == "absent":
                raise FileNotFoundError("No cached opening records")
            response = fixture.copy()
            if mode == "quiet":
                response.iloc[-1, -1] = 0
            if mode == "late":
                response.index += pd.Timedelta(minutes=1)
            if mode == "mismatch" and interval == "5m":
                response.loc[response.index[-1], "open"] *= 1.1
            if mode == "bad convention":
                response.iloc[0, :4] *= 1.1
            if mode == "bad range":
                response.iloc[-1, response.columns.get_loc("high")] = 0
            return response, {"exchangeTimezoneName": "UTC" if mode == "wrong zone" else cash.NY}

        def opening(day):
            assert day == days[-1]
            return cash._verified_roll_open(folder, symbol, ticker, close_only, day)
        with patch.object(cash, "intraday", source):
            result, links = cash._roll(close_only, pair, days[-1], calendar=single,
                                       terminal_open=opening, notes=notes)
        assert len(notes) == 1
        if mode == "verified":
            pd.testing.assert_frame_equal(result[["open", "close"]], full[["open", "close"]])
            pd.testing.assert_frame_equal(links, normal)
            assert result.iloc[-1][["high", "low"]].isna().all()
        else:
            assert "Withheld" in notes[0]
            pd.testing.assert_frame_equal(result, expected)
            pd.testing.assert_frame_equal(links, earlier)

    for mode in ("verified", "absent", "quiet", "late", "mismatch", "bad convention", "bad range", "wrong zone"):
        probe(mode)
    # An interior hole cannot be repaired using a subsequent session.
    extra = quote.tail(1).copy()
    extra.index += pd.offsets.BDay()
    try:
        cash._roll(pd.concat([close_only, extra]), pair, extra.index[-1], calendar=single,
                   terminal_open=lambda _: (_ for _ in ()).throw(AssertionError("Interior lookup")))
    except ValueError as exc:
        assert "roll link" in str(exc)
    else:
        raise AssertionError("Interior gap accepted")
    # A native F1/F2 pair supersedes the need for an endpoint open.
    paired = quote.iloc[[1]].close.to_frame("f1")
    paired["f2"] = quote.close.iloc[0]
    result, links = cash._roll(close_only, paired, days[-1], calendar=single)
    assert result.index[-1] == days[-1] and links.method.iloc[0] == "expiry"
    return str(days[-1].date())


def terminal_capture(cash, gas, symbol, ticker, folder, observed, meta, expiry):
    """Pass a close-only session through each instrument's actual source path."""
    # Shift the end of a complete vendor history to expiry. Keep the
    # published EIA overlap untouched and do not alter any cached files.
    day = expiry + pd.offsets.BDay()
    stamp = (day + pd.Timedelta(hours=23)).tz_localize("UTC")
    frame = observed.loc[:expiry].copy()
    clean = frame.dropna()
    missing = pd.bdate_range(frame.index[-1] + pd.offsets.BDay(), expiry)
    if len(missing):
        extension = clean.tail(len(missing)).copy()
        extension.index = missing
        frame = pd.concat([frame, extension])
    terminal = (clean.close.iloc[0], "test fixture")
    with patch.object(cash, "intraday", side_effect=FileNotFoundError()):
        if symbol == "WTI":
            with patch.object(cash, "chart", return_value=(frame, meta)), \
                    patch.object(cash, "endpoint", return_value=terminal):
                result, _, notes, _ = cash._source(symbol, folder, day, stamp, False, [])
                assert any("Withheld" in note for note in notes)
        else:
            item = next(m for m in gas.MARKETS if m.asset == symbol)
            with patch.object(gas, "native", return_value=(frame, ticker, meta)), \
                    patch.object(gas, "endpoint", return_value=terminal):
                result, _, summary = gas.one(item, folder, stamp, False, [])
                assert summary["status"] == "stale" and "Withheld" in summary["detail"]
    assert result.index[-1] == expiry


def energy(work, cut, cash, gas):
    month = pd.Period(year=cut.year, month=12, freq="M")
    bound = pd.DatetimeIndex([month.start_time, (month+1).end_time.normalize()])
    checks = {}
    for sym, feed, expiries in (("WTI", "cash", cash.expiries), ("NATGAS", "extended", gas.gas_expiries)):
        folder = work / "raw" / feed / cut.strftime("%Y%m%dT%H%M%SZ")
        ticker, n, count = replay(cash, gas, work, cut, sym, folder)
        observed, meta = cash.chart(folder, sym, ticker, cut, False)
        terminal_capture(cash, gas, sym, ticker, folder, observed, meta, expiries(bound)[0])
        days = [exercise_link(cash, sym, ticker, folder, observed, day) for day in expiries(bound)]
        assert len(days) == 2
        checks[sym] = f"{n:,} original bars and {count:,} links byte-identical. Terminal and interior cases on {', '.join(days)}."
    return checks

def calendars(work, cut, cash, gas):
    """Run exchange visibility and A49 roll boundaries through year-end."""
    last = pd.Timestamp(year=cut.year, month=12, day=31)
    first = pd.offsets.BDay().rollforward(last + pd.Timedelta(days=1))
    days = pd.bdate_range(last - pd.Timedelta(days=8), first + pd.Timedelta(days=7))
    for date in days:
        instant = (date + pd.Timedelta(hours=23)).tz_localize("UTC")
        for name in cash.SYMBOLS:
            endpoint = cash.data.clock(name, instant)[0]
            assert endpoint <= instant.tz_localize(None).normalize()
        for item in gas.MARKETS:
            endpoint, zone, hour = gas.expected_day(item, instant)
            assert (endpoint + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert("UTC") <= instant

    # Shift 24 actual complete source candles onto both sides of the local year
    # boundary. The roll must disappear one second early or with one hole.
    sample = pd.read_csv(work/"core"/"bars"/"EURUSD.csv", usecols=cash.feeds.OHLC).dropna().tail(24)
    for date in (pd.offsets.BDay().rollback(last), first):
        instant = (date + pd.Timedelta(hours=17)).tz_localize(cash.NY).tz_convert("UTC")
        sample.index = pd.date_range(end=instant-pd.Timedelta(hours=1), periods=24, freq="h")
        assert cash.data.clock("EURUSD", instant)[0] == date
        assert cash.data.ny_daily(sample, "EURUSD", instant, []).index.tolist() == [date]
        assert cash.data.ny_daily(sample, "EURUSD", instant-pd.Timedelta(seconds=1), []).empty
        assert cash.data.ny_daily(sample.iloc[1:], "EURUSD", instant, []).empty
    return f"{len(days)} year-end weekdays. Exchange clocks and 24-hour New York boundaries verified."


def credit_csv(work, cut, credit):
    """Exercise direct CSV parsing on data from verified local receipts, never a network request."""
    raw = work / "raw" / "credit"
    ledger = credit._archive(raw, cut, False)
    count = 0
    for code in credit.SERIES:
        original, _, _ = credit._fred(raw, ledger, code)
        if original is None:
            continue
        index = original.index.to_period("M").to_timestamp() if code in ("AAA", "BAA") else original.index
        mock = pd.DataFrame({"observation_date": index, code: original.to_numpy()/100})
        payload = mock.to_csv(index=False, date_format="%Y-%m-%d").encode()
        fixture = pd.DataFrame([dict(series=code, status=200, kind="direct", part=0, path=code+".csv")])
        parser = pd.read_csv
        with patch.object(pd, "read_csv", side_effect=lambda _, **kw: parser(BytesIO(payload), **kw)):
            parsed, stamp, kind = credit._fred(raw, fixture, code)
        assert stamp is None and kind == "direct FRED CSV"
        assert parsed.index.equals(original.index)
        np.testing.assert_allclose(parsed, original, atol=1e-8, rtol=0)
        count += 1
    assert count
    return f"{count} available series round-tripped through the direct FRED CSV parser."


def run(work: Path) -> dict:
    """Read only original local receipts. A network attempt always fails the test."""
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    work = Path(work)
    cut = pd.Timestamp((work/"core"/"as_of.txt").read_text().strip())
    code = Path(__file__).resolve().parent
    with ExitStack() as guard:
        for function in ("socket.socket.connect", "socket.create_connection", "urllib.request.urlopen",
                         "requests.sessions.Session.request"):
            guard.enter_context(patch(function, side_effect=AssertionError("Unexpected network request")))
        guard.enter_context(patch.object(sys, "path", [str(code), str(code.parents[2]), *sys.path]))
        import cash_source as cash
        import extended_cash as gas
        import credit_source as credit
        checks = energy(work, cut, cash, gas)
        checks["Clocks"] = calendars(work, cut, cash, gas)
        checks["Credit"] = credit_csv(work, cut, credit)
    return checks


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path, metavar="WORK")
    args = cli.parse_args()
    for label, detail in run(args.work).items():
        print("PASS", label, detail)
