"""Offline checks on generated probabilities and strike indices."""
from math import isclose
from unittest.mock import patch

from scripts.predmkt import predmkt as pm


def ladder(*centiles):
    return [dict(strike=i / 10, p=x / 100) for i, x in enumerate(centiles)]


def test_ten_cent_boundaries_for_both_venues():
    def check(b, a, result, flag):
        p = pm.pm_quote(dict(bestBid=str(b), bestAsk=str(a), lastTradePrice="0.5"))
        k = pm.kalshi_quote(dict(yes_bid_dollars=str(b), yes_ask_dollars=str(a), last_price_dollars="0.5"))
        for value, wide in (p, k):
            assert wide is flag and isclose(value, result)

    for i in range(91):
        check(i / 100, (i + 10) / 100, (i + 5) / 100, False)
    check(.3, .4001, .5, True)
    check(.4, .3, .5, False)


def test_quartile_at_last_strike_and_first_point_of_plateau():
    rows = ladder(90, 75, 40, 25)
    assert pm.implied_quantile(rows, .75) == rows[-1]["strike"]
    assert pm.implied_quantile(ladder(80, 25, 25, 20), .75) == .1
    assert pm.implied_quantile(ladder(90, 10), .9) == .1
    assert pm.implied_median(ladder(90, 50)) == .1
    assert isclose(pm.implied_quantile(ladder(75, 25), .5), .05)
    assert pm.implied_quantile(rows, .95) is None


def test_invalid_distribution_is_withheld_and_individual_quotes_survive():
    rows = ladder(80, 45, 60, 25)
    assert not pm.print_odds(rows)
    assert pm.implied_median(rows) is None
    assert pm.implied_quantile(rows, .25) is None
    assert not pm.print_odds(ladder(80, 50, -1))
    assert not pm.print_odds([rows[0]] * 2)
    good = pm.print_odds(ladder(80, 60, 60, 25))
    assert min(p for _, p in good) == 0 and isclose(sum(p for _, p in good), 1)

    markets = [dict(floor_strike=r["strike"], strike_type="greater", ticker=str(i),
                    last_price_dollars=r["p"], volume_24h_fp=2000) for i, r in enumerate(rows)]
    with patch.object(pm, "KALSHI_SERIES", ["KXCPI"]), patch.object(pm.time, "sleep"), \
            patch.object(pm, "get", return_value={"events": [{"markets": markets}]}):
        event, = pm.kalshi()
    assert len(event["outcomes"]) == len(rows) and event["ladder_warning"]
    assert not any(event.get(k) for k in ("median", "prints", "iqr", "w1090"))
    assert "invalid ladder" in pm.render([event], "").lower()
