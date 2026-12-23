"""The price of a future's settlement window (scripts/settlement.py)."""
import json
from datetime import date, datetime

import pytest

from history import catalog
from scripts import settlement
from seasonality import moves

DAY = date(2026, 12, 22)


def at(hour, minute, day=22):
    return int(datetime(2026, 12, day, hour, minute, tzinfo=settlement.NY).timestamp())


def reader(bars, asked=None):
    """Yahoo's answer with these bars of a minute: (time, high, low, close, volume)."""
    def get(url):
        if asked is not None:
            asked.append(url)
        quote = dict(zip(("high", "low", "close", "volume"), map(list, zip(*(b[1:] for b in bars)))))
        return json.dumps(dict(chart=dict(result=[dict(timestamp=[b[0] for b in bars], indicators=dict(quote=[quote]))])))
    return get


def test_the_window_is_weighted_by_volume_and_nothing_outside_it_counts():
    bars = [(at(13, 28), 90, 90, 90, 500), (at(14, 27), 80, 80, 80, 900), (at(14, 28), 61, 59, 60, 300),
            (at(14, 29), 71, 69, 70, 100), (at(14, 30), 99, 99, 99, 5000)]
    asked = []
    assert settlement.at_settlement("CLG27.NYM", DAY, reader(bars, asked)) == (62.5, True)
    assert f"period1={at(8, 28)}&period2={at(17, 0)}&interval=1m" in asked[0] and "/CLG27.NYM?" in asked[0]
    # The same minutes belong to other windows for other contracts.
    assert settlement.at_settlement("GCG27.CMX", DAY, reader([(at(13, 29), 11, 10, 9, 4), *bars])) == (10, True)


def test_without_a_trade_in_the_window_it_is_the_last_one_before_its_end():
    early = [(at(10, 0), 50, 48, 49, 7), (at(12, 58), None, None, None, None), (at(14, 28), 47, 47, 47, 0)]
    assert settlement.at_settlement("CLG27.NYM", DAY, reader(early)) == (47, False)
    assert settlement.at_settlement("CLG27.NYM", DAY, reader(early[:2])) == (49, False)     # closed at midday
    for bars in ([], [(at(14, 28, 21), 47, 47, 47, 9)], [(at(18, 5), 47, 47, 47, 9)]):       # another day, the evening
        with pytest.raises(LookupError):
            settlement.at_settlement("CLG27.NYM", DAY, reader(bars))
    with pytest.raises(LookupError):
        settlement.at_settlement("TTFF27.NYM", DAY, reader(early))


def test_when_the_bars_stop_before_the_window_it_is_the_quote_of_the_day():
    # 24 December: Yahoo's bars end at 13:00, its quote goes on to the settlement.
    bars = [(at(12, 59), 48, 48, 48, 7), (at(13, 0), 49, 49, 49, 7)]
    assert settlement.at_settlement("CLG27.NYM", DAY, reader(bars), 52) == (52, False)
    assert settlement.at_settlement("CLG27.NYM", DAY, reader([]), 52) == (52, False)
    assert settlement.at_settlement("CLG27.NYM", DAY, reader([*bars, (at(18, 5), 60, 60, 60, 7)]), 52) == (52, False)
    # Copper's window came before. A thin contract that traded after its window: the last trade before the end of it.
    assert settlement.at_settlement("HGH27.CMX", DAY, reader(bars), 52) == (48, True)
    assert settlement.at_settlement("CLG27.NYM", DAY, reader([*bars, (at(14, 45), 60, 60, 60, 7)]), 52) == (49, False)


def test_every_future_of_the_desk_has_a_window():
    fronts = {row["symbol"][:-2] for row in catalog.universe() if str(row["symbol"]).endswith("=F")}
    traded = (set(moves.FUTURES) - set(moves.SGX)) | {"ZQ"}
    assert fronts | traded == set(settlement.WINDOWS) | {"TTF"}
