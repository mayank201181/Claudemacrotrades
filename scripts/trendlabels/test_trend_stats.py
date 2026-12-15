import datetime as dt

from scripts.trendlabels import trend_stats as ts


def _h(i, p, s, level, ma20, ma5=None, ma35=None):
    return dict(date=dt.date(2024, 1, 1) + dt.timedelta(days=i), primary=p, short=s, level=level, ma20=ma20,
                ma5=ma5 or level, ma35=ma35 or ma20, spread_atr=1.0)


def test_counter_episode_outcomes_and_hold():
    hist = []
    i = 0
    # episode 1: up primary, dips 3% below MA20, realigns and holds 30 sessions
    for k in range(5):
        hist.append(_h(i, 1, -1, 97, 100)); i += 1
    for k in range(31):
        hist.append(_h(i, 1, 1, 101, 100)); i += 1
    # episode 2: dips 4%, then primary flips first
    for k in range(5):
        hist.append(_h(i, 1, -1, 96, 100)); i += 1
    hist.append(_h(i, -1, -1, 95, 100)); i += 1
    for k in range(5):
        hist.append(_h(i, 1, 1, 101, 100)); i += 1
    # current: up primary, 2% below MA20
    hist.append(_h(i, 1, -1, 98, 100))
    st = ts.stats(hist, "fx", ["short trend flipped down (against the up primary trend)"])
    assert st["kind"] == "counter"
    assert st["close_vs_ma20"] == -2.0
    assert (st["episodes"], st["realigned"], st["flipped"]) == (2, 1, 1)
    assert (st["held"], st["held_n"]) == (1, 1)
    assert st["attention"] >= 6


def test_aligned_gap_in_bp_for_rates():
    hist = [_h(k, 1, 1, 4.0, 3.9, ma5=4.0 + k / 1000, ma35=3.9) for k in range(50)]
    st = ts.stats(hist, "rates")
    assert st["kind"] == "aligned" and st["unit"] == "bp"
    assert st["gap"] == round((hist[-1]["ma5"] - 3.9) * 100, 2)
    assert st["pct"] >= 95


def test_aligned_max_ignores_counter_bars():
    # a huge up-gap while the primary was down (short up = counter) must not become the aligned maximum
    hist = [_h(0, -1, 1, 150, 100, ma5=150, ma35=100)]
    hist += [_h(i, 1, 1, 101, 100, ma5=100 + i * .1, ma35=100) for i in range(1, 20)]
    st = ts.stats(hist, "fx")
    assert st["kind"] == "aligned" and st["max"] < 10 and st["max_date"] != "2024-01-01"


def test_native_bp_spread_scale():
    hist = [_h(i, 1, 1, 50, 45, ma5=50 + i * .1, ma35=35) for i in range(30)]
    st = ts.stats(hist, "bp")
    assert st["unit"] == "bp" and 15 <= st["gap"] < 20  # native bp gap, not x100
