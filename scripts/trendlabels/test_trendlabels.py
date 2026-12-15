"""Offline checks of the TL1 rules on synthetic bars: python3 -m pytest scripts/trendlabels -q"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import trendlabels as tl  # noqa: E402

FX = dict(id="EURUSD", cls="fx", src="yahoo_fx", tz="America/New_York", close="17:00")
EQ = dict(id="SPX", cls="equities", src="yahoo", tz="America/New_York", close="16:00")


def bars(closes, rng=0.002):
    d0 = dt.date(2024, 1, 1)
    return [(d0 + dt.timedelta(days=i), c, c * (1 + rng), c * (1 - rng)) for i, c in enumerate(closes)]


def test_trend_intact_on_steady_rise():
    hist, _ = tl.compute(EQ, bars([100 * 1.002 ** i for i in range(300)]))
    r = hist[-1]
    assert r["primary"] == 1 and r["short"] == 1 and r["mom"] > 0
    assert tl.read_tag(EQ, r) == "Trend intact"


def test_turned_below_prior_5day_low_in_uptrend_is_pullback():
    cl = [100 * 1.002 ** i for i in range(300)]
    cl.append(cl[-1] * 0.985)  # one close well below the last five lows
    hist, _ = tl.compute(EQ, bars(cl))
    r = hist[-1]
    assert r["short"] == 1 and r["mom"] == -2
    assert tl.read_tag(EQ, r).startswith("Pullback in trend")
    assert any("momentum turned down" in x for x in tl.changes(hist[-2], r))


def test_hysteresis_holds_short_trend_on_a_small_dip():
    cl = [100 * 1.002 ** i for i in range(300)] + [100 * 1.002 ** 299 * (1 - 0.0005 * k) for k in range(1, 4)]
    hist, _ = tl.compute(FX, bars(cl, rng=0.004))
    assert hist[-1]["short"] == 1  # the spread has not crossed -0.5 ATR yet


def test_counter_trend_fading():
    up = [100 * 1.003 ** i for i in range(200)]
    down = [up[-1] * 0.995 ** k for k in range(1, 61)]  # primary still up (MA20 vs MA100) ... then a bounce
    cl = up + down
    hist, _ = tl.compute(EQ, bars(cl))
    assert hist[-1]["short"] == -1
    bounce = cl + [cl[-1] * 1.004 ** k for k in range(1, 15)]
    hist, _ = tl.compute(EQ, bars(bounce))
    # whatever the bounce did, a close under the prior 5-day low against a short-up trend reads "fading"
    r = dict(hist[-1], short=1, mom=-2, primary=-1)
    assert tl.read_tag(EQ, r).startswith("Counter-trend move fading")


def test_turned_state_falls_back_one_step_on_recross_of_ma5():
    cl = [100 * 1.002 ** i for i in range(300)]
    cl.append(cl[-1] * 0.985)
    cl.append(cl[-1] * 1.02)  # back above MA5 but not above the prior 5-day high
    hist, _ = tl.compute(EQ, bars(cl, rng=0.0005))
    assert hist[-2]["mom"] == -2 and hist[-1]["mom"] in (-1, 1, 2)


def test_close_only_uses_closing_extremes():
    cl = [3 + 0.01 * i for i in range(300)]
    b = [(d, c, None, None) for d, c, _, _ in bars(cl)]
    hist, close_only = tl.compute(dict(id="UST10Y", cls="rates", src="treasury"), b)
    assert close_only and hist[-1]["lo5"] == min(cl[-6:-1])


def test_expected_session_and_behind():
    a = dict(id="SPX", cls="equities", src="yahoo", tz="America/New_York", close="16:00")
    now = dt.datetime(2026, 12, 12, 0, 30, tzinfo=dt.timezone.utc)  # Fri 11 Dec 19:30 New York
    assert tl.expected_session(a, now) == dt.date(2026, 12, 11)
    assert tl.sessions_behind(a, dt.date(2026, 12, 10), dt.date(2026, 12, 11)) == 1
    assert tl.sessions_behind(a, dt.date(2026, 11, 25), dt.date(2026, 11, 27)) == 1  # Thanksgiving skipped


def test_public_view_has_no_price_fields():
    from trendlabels import public_view, PRICE_FIELDS
    row = dict(asset="EURAUD", cls="fx", dp=4, up_means="EUR up", level=1.6123, atr20=0.01, ma5=1.6, ma35=1.59,
               ma20=1.6, ma100=1.58, prior5_high=1.62, prior5_low=1.6, spread_atr=0.7, last_date="2026-12-11",
               sessions_behind=0, stale=False, read="Pullback", changes=["short trend flipped up"],
               history=[dict(d="2026-12-11", c=1.6123, p=1, s=1, m=0)])
    pub = public_view(dict(rows=[row], reversals=[]))
    txt = repr(pub)
    assert all(k not in pub["rows"][0] for k in PRICE_FIELDS)
    assert "c" not in pub["rows"][0]["history"][0]
    assert "1.6123" not in txt and pub["reversals"][0]["line"].startswith("EURAUD:")


def test_flat_primary_never_reported_as_down():
    prev = dict(short=-1, primary=1, mom=0)
    flat = dict(short=1, primary=0, mom=0)
    assert tl.changes(prev, flat) == [
        "short trend flipped up (primary trend flat)", "primary trend (MA20 vs MA100) is now flat"]
    assert tl.changes(prev, dict(flat, primary=None)) == ["short trend flipped up (primary trend unavailable)"]
    assert tl.changes(prev, dict(flat, primary=-1)) == [
        "short trend flipped up (against the down primary trend)", "primary trend (MA20 vs MA100) flipped down"]


def test_close_only_tail_never_rewrites_earlier_momentum():
    observations = bars([1 + i / 1000 for i in range(180)], rng=0.02)
    prefix = observations[:-30]
    tail = [(d, c, None, None) for d, c, _, _ in observations[-30:]]
    old, was_close_only = tl.compute(EQ, prefix)
    new, close_only = tl.compute(EQ, prefix + tail)
    assert not was_close_only and close_only
    assert new[:len(old)] == old
    assert new[-1]["hi5"] == max(c for _, c, _, _ in tail[-6:-1])
