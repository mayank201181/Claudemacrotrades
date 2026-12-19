"""C14 prefix checks using synthetic CFTC histories and alert identities only."""
from datetime import date, timedelta
from random import Random
from statistics import stdev
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c13 import cftc
from research.c13.model import Replay
from research.c13.outcomes import day_num, iso
from research.c14 import changes as ch, changes_weekly as wk


def test_strict_net_flip_precedes_a_large_move_and_can_follow_a_second_report():
    values = [10 + i % 5 for i in range(155)] + [1]
    assert ch.net_change(values, values[:-2] + [-1]) == ("net_flip", "FLIP", 1)
    assert ch.net_change(values[:-1] + [-100]) == ("net_flip", "FLIP", -1)
    assert ch.net_change([1] * 155 + [0]) is None
    assert ch.net_change([1] * 156) is None
    for invalid in ([], [1] * 155, [1] * 155 + [np.nan]):
        with pytest.raises(ValueError, match="complete"):
            ch.net_change(invalid)


@pytest.mark.parametrize("lag", [2, 3])
def test_largest_lag_can_reverse_the_weekly_change(lag):
    prior = [50 + 10 * (i % lag) + i % (5 - lag) for i in range(155)]
    delta = 55 - prior[-1]
    assert ch.net_change(prior + [55]) == (f"net_{lag}w", "DROP", -1)
    # The two-week case rises over one week, but falls by more than
    # two prior two-week standard deviations over the chosen span.
    assert (delta > 0) == (lag == 2)


def test_cftc_threshold_is_not_applied_to_rounded_fields():
    rng = Random(0)
    prior = [rng.randrange(10_000, 15_000) for _ in range(155)]
    sd = stdev(b - a for a, b in zip(prior, prior[1:]))
    delta = int(2 * sd)
    assert delta / sd < 2 and round(delta / sd, 3) == 2
    assert ch.net_change(prior + [prior[-1] + delta]) is None
    delta += 1
    assert ch.net_change(prior + [prior[-1] + delta]) == ("net_1w", "SURGE", 1)


def history():
    monday = date(2027, 1, 11)
    # Include earlier observations of *both* weekdays. A short Monday
    # follows a long Monday, a long Wednesday follows a short Wednesday.
    days = [monday + timedelta(days=1, weeks=-k) for k in range(155, 4, -1)]
    positions = [i % 21 + 1 for i in range(len(days))]
    for k in range(4, 0, -1):
        days.extend(monday + timedelta(days=d, weeks=-k) for d in (0, 2))
        positions.extend([k, -k])
    days.extend((monday, monday + timedelta(days=2)))
    return {"d": [d.isoformat() for d in days], "lev": positions + [-10, 100]}


def test_quiet_native_row_can_have_a_three_week_drop():
    # Ordinary weekly history before the switch.
    hist = {"d": [str(date(2026, 12, 8) - timedelta(weeks=i)) for i in range(155, -1, -1)],
            "lev": [50 + 10 * (i % 3) + i % 2 for i in range(155)] + [55]}
    assert cftc._winner("JPY", hist, 155, date(2026, 12, 11)) is None
    row, = ch.readings("JPY", "FX", "tff", hist, "2026-12-11", "NY roll")
    assert row.score < 60
    assert (row.kind, row.signal, row.direction) == ("net_3w", "DROP", -1)


def test_release_clock_and_replacement_do_not_leak_into_monday():
    hist = history()

    def replay(as_of, key="JPY", asset="FX"):
        return list(ch.readings(key, asset, "tff", hist, as_of, "NY roll"))

    assert not replay("2027-01-12")
    first, = replay("2027-01-13")
    assert first.obs == "2027-01-11" and first.available == first.release == "2027-01-13"
    assert first.direction == -1
    assert first.score == cftc._winner("JPY", hist, len(hist["d"])-2, date(2027, 1, 13))["score"]
    assert replay("2027-01-13", "UST10", "Rates")[0].available == "2027-01-14"
    a, b = replay("2027-01-15")
    assert a == first and b.kind == "net_flip" and b.direction == 1
    hist["lev"][-1] = -10_000
    assert replay("2027-01-13") == [first]
    hist["lev"][50] = None
    assert not replay("2027-01-15")


def test_cooldown_distinguishes_groups_and_caps_roll():
    start = day_num("2025-01-01")
    tape = SimpleNamespace(days=np.arange(start, start + 30))

    def row(i, group="lev"):
        day = iso(start + i)
        return ch.Reading("JPY", group, day, day, day, "net_1w", "DROP", -1, 30.)

    a, b, c = row(0), row(1, "am"), row(10)
    assert list(ch.spaced([row(-8), a, b, row(9), c, row(31)], tape)) == [(a, 0), (b, 1), (c, 10)]


def test_c13_extreme_is_not_duplicated_and_nonwinner_uses_own_sign(tmp_path, monkeypatch):
    ctx = Replay(tmp_path / "inputs", tmp_path / "cache", "2027-01-31")
    prices = pd.Series(100 + np.sin(np.arange(100)), index=pd.bdate_range(end=ctx.as_of, periods=100))
    ctx.add_price("JPYUSD", prices, "%", "NY roll")
    market = next(x for x in ch.MARKETS if x[0] == "JPY")
    monkeypatch.setattr(ch, "MARKETS", [market])
    hist = history()
    hist["lev"][-2] = -1_000
    hist["nc"] = [-x for x in hist["lev"]]
    monkeypatch.setattr(cftc, "histories", lambda _: {market[2]: hist})
    mapping = pd.DataFrame([dict(tab="cftc", id="JPY", instrument="USDJPY", map=2,
                                 outcome="JPYUSD", unit="%", source="NY roll")])
    original = next(ch.readings("JPY", "FX", "tff", hist, ctx.as_of, "NY roll"))
    assert original.group == "lev" and original.score >= 60
    native = pd.DataFrame([dict(id="JPY", metric="lev", obs_date=original.obs, event=123, score=original.score)])
    overlay, added = ch.cot(ctx, native, mapping)
    assert overlay.values.tolist() == [[123, "net_flip", "2027-01-13"]]
    r, = added.itertuples(index=False)
    assert (r.metric, r.direction, r.entry_date) == ("nc", 1, original.release)
    i = prices.index.get_loc(r.entry_date)
    moves = 100 * (prices.iloc[i:i+6] - prices.iloc[i]) / prices.iloc[i]
    assert (r.r5, r.mfe5, r.mae5) == pytest.approx((moves.iloc[-1], moves.max(), moves.min()))


def test_recovered_field_matches_exact_alert_and_missing_is_unknown(tmp_path):
    cases = pd.DataFrame([
        [1, "technicals", "AAA", "H4.ma", "RARE EVENT", "2025-04-04", "a", 72],
        [2, "technicals", "AAA", "H4.ma", "RARE EVENT", "2025-04-04", "b", 72],
        [3, "technicals", "AAA", "H4.ma", "RARE EVENT", "2025-04-04", "c", 72],
        [4, "hybrid", "B", "joint", "SURGE", "2025-04-04", "", 78],
        [5, "trend", "C", "short", "FLIP", "2025-04-04", "", 41],
    ], columns=["event", "tab", "id", "metric", "signal", "obs_date", "bar_utc", "score"])
    ctx = wk.Weekly(tmp_path / "inputs", tmp_path / "cache", wk.AS_OF)
    ctx.target(cases)
    for bar, value in [("a", -2), ("b", 1.99)]:
        ctx.emit(dict(tab="technicals", id="AAA", signal="RARE EVENT", score=72,
                      x=dict(frame="H4", study="ma", bar_end_utc=bar),
                      obs_date="2025-04-04", chg_1w_sd=value), None)
    overlay = ch.other(cases, pd.Series(ctx.found))
    assert dict(zip(overlay.event, overlay.change_kind)) == {1: "weekly", 2: "", 3: "unknown", 4: "surge", 5: "flip"}


def test_scanner_cftc_cutoff_does_not_depend_on_whether_change_is_observable():
    cases = pd.DataFrame([
        [10, "scanner", "CFTC", "HIGH", "2026-12-14"],
        [11, "scanner", "CFTC", "LOW", "2026-12-14"],
        [12, "scanner", "RSI", "LOW", "2026-12-14"],
    ], columns=["event", "tab", "metric", "signal", "obs_date"])
    overlay = ch.other(cases, pd.Series({11: 0, 12: 1}))
    assert overlay.values.tolist() == [[10, "unknown", "2026-12-16"],
                                       [11, "", "2026-12-16"], [12, "weekly", ""]]
