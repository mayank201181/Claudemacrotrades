"""Publication contract for browser-side matching. Generated prices only."""
from base64 import b64decode, b64encode
from copy import deepcopy
import struct

import numpy as np
import pandas as pd
import pytest

from analogs import daily, packed, paths, publish


def example(name, unit):
    rng = np.random.default_rng(20261215)
    ix = pd.bdate_range(end=str(20261215), periods=1200).delete(slice(310, 350))
    z = rng.normal(size=len(ix)).cumsum()
    s = pd.Series(2*z if unit == "bp" else 50*np.exp(.015*z), index=ix, name=name)
    if name == "WTI":
        s.iloc[[210, -1]] *= -1
    book = paths.daily(s.to_frame(), {name:unit})
    row = dict(symbol=name, n=len(s), first=ix[0].date().isoformat(), last=ix[-1].date().isoformat(),
               windows=list(book["groups"]), projected=False, packed=True)
    return s, book, row


@pytest.mark.parametrize("symbol,unit", [("SPX","%"), ("WTI","%"), ("US10Y","bp")])
def test_independent_unpack_and_original_daily_marks(symbol, unit):
    s, book, row = example(symbol, unit)
    small = packed.compact(book, s)
    assert small == packed.compact(book, s)
    publish.check_book(row, small)
    assert small["groups"] == book["groups"]
    assert small["dates"] == book["dates"] and small["dates"]["breaks"]
    history = small["history"]
    words = struct.unpack(f"<{len(s)}i", b64decode(history["data"]))
    assert words[-1] == 0
    x = np.array(words)*history["step"]
    if unit == "%":
        assert history["codec"] == "log"
        x = np.exp(x)
        x[history.get("negative", [])] *= -1
        np.testing.assert_allclose(x, s/abs(s.iloc[-1]), atol=0, rtol=5.01e-9)
    else:
        assert history["codec"] == "bp" and "negative" not in history
        np.testing.assert_allclose(x, s-s.iloc[-1], atol=5.01e-7, rtol=0)
    np.testing.assert_array_equal(x, packed.decode(history, symbol, unit, len(s)))
    for i, trace in small["traces"].items():
        old = book["traces"][i]
        assert trace["past"] == old["past"]
        leg = old["legs"][0]
        assert trace["legs"] == [dict(sigma=leg["sigma"], moves=leg["moves"])]
        assert trace["tail"] + trace["past"] + 1 == len(b64decode(leg["data"]))//2


def test_do_not_cast_invalid_levels_or_shift_the_calendar():
    s, book, _ = example("SPX", "%")
    for bad in (0, np.inf, np.nan, -1, np.exp(35)):
        f = s.copy()
        f.iloc[55] = bad
        with pytest.raises(ValueError):
            packed.compact(book, f)
    for f in (s.rename("NDX"), s.iloc[:-1], s.shift(1, freq="D")):
        with pytest.raises(ValueError, match="chart differ"):
            packed.compact(book, f)


def test_malformed_history_and_inconsistent_marks_rejected():
    s, book, row = example("SPX", "%")
    small = packed.compact(book, s)
    data = b64decode(small["history"]["data"])
    for change in [dict(data=b64encode(data[:-4])), dict(data=b64encode(data[:-1]+b"\x01")),
                   dict(data="!"), dict(step=1), dict(codec="bp"), dict(negative=[0]), dict(raw="")]:
        with pytest.raises(ValueError):
            publish.check_book(row, dict(small, history=dict(small["history"], **change)))
    with pytest.raises(ValueError, match="coverage"):
        publish.check_book(dict(row, packed=False), small)
    with pytest.raises(ValueError, match="coverage"):
        publish.check_book(row, book)
    for field in ("moves", "sigma"):
        broken = deepcopy(small)
        leg = next(iter(broken["traces"].values()))["legs"][0]
        if field == "moves":
            leg["moves"]["20"] += 1
        else:
            leg["sigma"] *= 2
        with pytest.raises(ValueError, match="history disagree"):
            publish.check_book(row, broken)


def test_only_unrestricted_single_markets_receive_histories(monkeypatch):
    x, _, meta = example("SPX", "%")
    now = pd.Timestamp(meta["last"], tz="UTC")
    monkeypatch.setattr(daily, "clock", lambda sym: ("test", lambda _s, _t: meta["last"]))
    rows = {sym:dict(name=sym, group="Generated", source="Generated", expected=meta["last"],
                     series=x, unit=("bp" if sym in publish.CREDIT or sym == "US10Y" else "%"))
            for sym in (*paths.BASKET, *publish.CREDIT)}
    universe, books, _, available = daily.prepare(rows, now)
    assert not publish.CREDIT.intersection(available)
    assert {sym for sym, book in books.items() if "history" in book} == set(paths.BASKET)
    for row in universe:
        if row["symbol"] in publish.CREDIT or row["symbol"] == "BASKET":
            book = books[row["symbol"]]
            publish.check_book(row, book)
            with pytest.raises(ValueError, match="coverage"):
                publish.check_book(row, dict(book, history=books["SPX"]["history"]))
