"""C05 E2 synthetic checks, including independent next-close root solving."""
import json

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import brentq

from scripts.trendlabels.flip_distances import PROXY_NOTE, flip_distances
from scripts.trendlabels.ta_summary import guard


SEED = 20261215
END = pd.Timestamp(str(SEED))


def frame(values, width=1e-4):
    c = np.asarray(values, dtype=float)
    return pd.DataFrame(dict(close=c, high=c+width, low=c-width), index=pd.bdate_range(end=END, periods=len(c)))


def states(data):
    return {r["model"]: r["sign"] for r in data["states"]}


def rungs(data, side):
    return {model: r for r in data[side] for model in r["models"]}


def atr(x):
    return np.mean([max(h-l, abs(h-p), abs(l-p))
                    for h, l, p in zip(x.high.tail(20), x.low.tail(20), x.close.iloc[-21:-1])])


def difference(x, model):
    if model == "ma5_35":
        return np.mean(x[-5:]) - np.mean(x[-35:])
    return x[-1] - np.mean(x[-int(model[2:]):])


@pytest.mark.parametrize("direction", [1, -1])
def test_nearest_and_every_rung_against_root_finder(direction):
    x = frame(1 + direction * np.arange(300) / 1000)
    data = flip_distances(x)
    c = x.close.to_numpy()
    side, other = ("down", "up") if direction > 0 else ("up", "down")
    assert data["nearest_" + other] is None and data[other] == []
    assert data["nearest_" + side] == data[side][0]
    assert set(states(data).values()) == {direction}
    assert data[side][-1]["cumulative"] == len(states(data)) == 7
    assert len(data["continuation"]) == 2
    assert all(r["side"] == direction for r in data["continuation"])
    assert sorted(data[side], key=lambda r: abs(r["atr"])) == data[side]
    count = 0
    for step in data[side]:
        count += step["count"]
        assert step["cumulative"] == count
        assert step["count"] == len(step["models"])
        for model in step["models"]:
            if model.startswith("ma"):
                root = brentq(lambda y: difference(np.append(c, y), model), -10, 10)
            else:
                n = int(model.removeprefix("donchian"))
                root = x.low.tail(n).min() if direction > 0 else x.high.tail(n).max()
            assert step["atr"] == pytest.approx((root - c[-1])/atr(x), rel=1e-7)
            assert step["pct"] == pytest.approx(100*(root/c[-1] - 1), rel=1e-7)
            assert step["atr"] * direction < 0


def test_rank_real_coincidences_before_rounding():
    c = np.ones(255)
    c[-2:] = [1.125, .875]
    data = flip_distances(frame(c, width=.5))
    first = data["nearest_up"]
    assert first["models"] == ["ma20", "ma50", "ma100", "ma200"]
    assert first["count"] == first["cumulative"] == 4
    assert states(data)["ma5_35"] == 0
    assert "ma5_35" not in rungs(data, "up")
    c[-41] += 1e-7
    other = flip_distances(frame(c, width=.5))
    assert other["nearest_up"]["models"] == ["ma20"]
    assert other["up"][-1]["cumulative"] == 4


def test_roll_is_not_a_price_trigger():
    c = np.ones(255)
    c[-20], c[-2] = .625, 1.125
    data = flip_distances(frame(c))
    assert difference(c, "ma20") > 0 and difference(np.append(c, c[-1]), "ma20") < 0
    item = next(r for r in data["roll_through"] if r["model"] == "ma20")
    assert item["from"] == 1 and item["to"] == -1 and item["pct"] > 0
    assert "ma20" not in rungs(data, "up") | rungs(data, "down")
    assert difference(np.append(c, c[-1]*(1 + item["pct"]/100)), "ma20") == pytest.approx(0, abs=1e-10)


def test_directional_touch_needs_strict_move():
    c = np.ones(255)
    c[-20] -= .125
    data = flip_distances(frame(c))
    assert states(data)["ma20"] == 1
    assert rungs(data, "down")["ma20"]["atr"] == 0
    assert "ma20" not in rungs(data, "up")


def test_channel_body_break_then_wick_only_and_inside():
    c = np.ones(255)
    c[-7:] = 2
    x = frame(c, width=.25)
    x.iloc[-3, x.columns.get_loc("low")] = 0.5
    data = flip_distances(x)
    assert states(data)["donchian20"] == 1
    assert rungs(data, "down")["donchian20"]["pct"] == pytest.approx(-75)
    assert "donchian20" not in rungs(data, "up")
    entry = next(v for v in data["continuation"] if v["model"] == "donchian20")
    assert entry["side"] == 1 and entry["pct"] == pytest.approx(12.5)


def test_missing_range_does_not_rewrite_an_earlier_break():
    c = np.ones(255)
    c[-90:] = 2
    x = frame(c)
    assert states(flip_distances(x))["donchian55"] == 1
    x.iloc[-70, 1:] = np.nan
    assert states(flip_distances(x))["donchian55"] == 1


@pytest.mark.parametrize("n", [20, 55])
def test_missing_range_rolling_off_cannot_erase_a_close_break(n):
    c = np.ones(255)
    c[-10:] = 2
    x = frame(c, width=.05)
    x.iloc[-n, 1:] = np.nan
    model = f"donchian{n}"
    assert rungs(flip_distances(x), "down")[model]["pct"] == pytest.approx(-50)
    # Today the next boundary comes from closes. A later complete candle
    # restores high/low boundaries but cannot alter the preceding decision.
    for candidate, expected in [(1., 1), (.99, -1)]:
        y = frame(np.r_[c, candidate], width=.05)
        y.iloc[-n-1, 1:] = np.nan
        state = next(s for s in flip_distances(y)["states"] if s["model"] == model)
        assert state["basis"] == "high_low" and state["sign"] == expected


def test_zero_spread_tie_survives_translations():
    c = np.zeros(255)
    c[-4:-1] = [.1, .2, -.3]
    for shift in (0, -1, 1, 10):
        d = flip_distances(frame(c + shift, width=.01), signed=True)
        assert all(s["sign"] == 0 for s in d["states"] if s["model"].startswith("ma"))
        assert all(not name.startswith("ma") for side in ("up", "down") for name in rungs(d, side))


def test_nonpositive_channel_and_inaccessible_cancellation():
    c = np.ones(255)
    c[-3:] = 2
    x = frame(c, width=.1)
    x.iloc[-8, x.columns.get_loc("low")] = -.2
    d = flip_distances(x)
    for name in ("donchian20", "donchian55"):
        assert name not in rungs(d, "down")
        assert any(r["model"] == name for r in d["nonpositive"])
    c[-3:] = 1
    c[:-4] *= .5
    c[-35] *= 40
    d = flip_distances(frame(c))
    roll = next(r for r in d["roll_through"] if r["model"] == "ma5_35")
    assert not roll["cancel_in_domain"] and roll["to"] == 1 and roll["pct"] < -100
    assert states(flip_distances(frame(np.r_[c, c[-1]])))["ma5_35"] == roll["to"]


def test_yield_changes_are_relative_but_allow_crossing_zero():
    x = frame(np.linspace(-5, 1, 270))
    d = flip_distances(x, yield_rate=True)
    assert rungs(d, "down")["ma200"]["pct"] < -100
    assert rungs(flip_distances(x, signed=True), "down")["ma200"]["pct"] is None
    for shift in (1, 2):
        assert flip_distances(x-shift, yield_rate=True)["nearest_down"]["pct"] is None


def test_close_only_tape_does_not_require_fabricated_candles():
    x = frame(np.linspace(-3, 1, 300))
    data = flip_distances(x[["close"]], signed=True)
    channel = next(r for r in data["states"] if r["model"] == "donchian20")
    assert channel["basis"] == "close"
    step = rungs(data, "down")["donchian20"]
    assert step["pct"] is None and step["atr"] == pytest.approx(-19)
    assert data["tsmom_12_1"]["pct"] is None


def test_signed_spread_translation_changes_no_distances():
    x = frame(np.linspace(1, 2, 300))
    positive = flip_distances(x, signed=True)
    for shift in [-2, -4]:
        d = flip_distances(x + shift, signed=True)
        assert d == positive
        assert d["nearest_down"]["pct"] is None


def test_nonpositive_threshold_outside_positive_price_ladder():
    x = frame(np.r_[np.ones(250), np.repeat(10., 4)])
    data = flip_distances(x)
    assert next(r["pct"] for r in data["nonpositive"] if r["model"] == "ma5_35") < -100
    assert "ma5_35" not in rungs(data, "down")
    assert "ma5_35" in rungs(flip_distances(x, signed=True), "down")


def test_zero_and_nonnumeric_scales_never_produce_infinity():
    x = frame(np.zeros(255), width=0)
    d = flip_distances(x)
    assert set(states(d).values()) == {0}
    assert d["nearest_up"] is d["nearest_down"] is None
    assert d["tsmom_12_1"]["atr"] is d["tsmom_12_1"]["pct"] is None
    assert d["entries"] and not d["roll_through"]
    json.dumps(d, allow_nan=False)


def test_tsmom_excludes_recent_month_even_after_extreme_print():
    rng = np.random.default_rng(SEED)
    c = 1 + rng.uniform(-.1, .1, size=300)
    data = flip_distances(frame(c))
    result = data["tsmom_12_1"]
    assert result["lag_sessions"] == 21 and result["applies_in"] == 22
    assert result["sign"] == np.sign(c[-22] - c[-253])
    assert result["next_sign"] == np.sign(c[-21] - c[-252])
    assert result["pct"] == pytest.approx(100*(c[-231]/c[-1] - 1))
    assert result["atr"] == pytest.approx((c[-231]-c[-1])/atr(frame(c)))
    altered = c.copy()
    altered[-21:] *= 5
    assert flip_distances(frame(altered))["tsmom_12_1"]["sign"] == result["sign"]
    assert all("tsmom_12_1" not in rungs(data, side) for side in ["up", "down"])
    for target in [-1, 1]:
        extended = np.r_[c, c[-231]+target*.1, np.ones(21)]
        assert flip_distances(frame(extended))["tsmom_12_1"]["sign"] == target


def test_order_and_trailing_missing_observation():
    x = frame(np.linspace(1, 2, 300))
    with pytest.raises(ValueError):
        flip_distances(x[::-1])
    with pytest.raises(ValueError):
        flip_distances(pd.concat([x, x.tail(1)]))
    x.iloc[-1, 0] = np.nan
    assert not flip_distances(x)["states"]
    x.iloc[-1, 0] = 2
    x.iloc[-30, 0] = np.nan
    assert set(states(flip_distances(x))) == {"ma20", "donchian20"}


def test_insufficient_history_and_malformed_extremes():
    x = frame(np.linspace(1, 2, 252))
    assert flip_distances(x)["tsmom_12_1"] is None
    assert not flip_distances(x.iloc[:19])["states"]
    assert flip_distances(x.iloc[:20])["nearest_down"]["atr"] is None
    assert flip_distances(x.iloc[:21])["nearest_down"]["atr"] is not None
    x.iloc[-1, x.columns.get_loc("low")] = 3
    d = flip_distances(x)
    assert d["nearest_down"]["atr"] is None
    assert next(r["basis"] for r in d["states"] if r["model"] == "donchian20") == "close"


def test_public_guard_and_scale_invariance():
    x = frame(np.linspace(1, 1.5, 300))
    data = flip_distances(x)
    assert "CTA" in PROXY_NOTE and data["proxy"] == "price_only"
    assert flip_distances(x * 100) == data
    guard(data)
    assert json.loads(json.dumps(data, allow_nan=False)) == data
