"""Scanner and moves replays against the public C11 adapters, on generated bars."""
from statistics import stdev
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from attention import feeds
from research.c13 import feeds as replay
from scripts.scanner import scanner


@pytest.fixture(autouse=True)
def replay_only(monkeypatch):
    monkeypatch.setenv("ATTENTION_REPLAY", "1")


def tapes(n=900):
    dates = pd.bdate_range(end="2026-12-16", periods=n)
    base = np.sin(np.arange(n) * .72) * .01
    shock = base.copy()
    shock[-20:] += .01
    return [pd.Series(np.exp(x.cumsum()), index=dates) for x in (shock, base)]


def test_index_scale_error_is_removed_without_consulting_the_next_bar():
    bars = pd.DataFrame(dict(close=[100.] * 10 + [.2, 101., 84.], high=[102.] * 13,
                             low=[98.] * 10 + [.2, .2, 82.]))
    assert 10 not in replay._jse_bars(bars.iloc[:11]).index
    clean = replay._jse_bars(bars)
    assert 10 not in clean.index
    assert clean.at[11, "close"] == 101 and clean.loc[11, ["high", "low"]].isna().all()
    assert clean.loc[12].equals(bars.loc[12])


def test_scanner_preserves_all_studies_native_lookback_and_prefix():
    series, _ = tapes()
    bars = replay._bars(series, "px")
    rows = list(replay._single("SOX", "px", bars, replay.STUDIES))
    assert {r["x"]["study"] for r in rows} == set(replay.STUDIES)
    assert any(r["score"] < 90 for r in rows)
    assert not list(replay._single("SOX", "px", bars[-299:], replay.STUDIES))
    # Re-run on just one prefix. No later reading should influence that row.
    row = next(r for r in rows if r["x"]["study"] == "RSI")
    prefix = [r for r in bars if r[0] <= row["obs_date"]]
    readings = {}
    _, _, _, flags, _ = scanner.conditions("SOX", dict(kind="px", rows=prefix), readings)
    flag = dict(asset="SOX", signal="RSI", dir=flags["RSI"][-1], verdict=None)
    sample = {("SOX", "RSI"): ([r[0] for r in prefix], readings["RSI"])}
    expected = feeds.extremes([flag], [], sample, replay._now(row["obs_date"]))
    assert expected["rows"] == [row]
    assert row["x"]["n"] == 756


def test_pair_id_is_sorted_but_direction_belongs_to_first_leg():
    a, b = tapes()
    series = {k: dict(kind="px", rows=replay._bars(s, "px")) for k, s in (("SOX", a), ("KOSPI", b))}
    final = list(replay._pair("SOX", "KOSPI", 1, series))[-1]
    samples = {}
    flags, _ = scanner.pair_scan(series, samples)
    expected = feeds.extremes(flags, [], samples, replay._now("2026-12-16"))["rows"]
    assert final == expected[0]
    assert final["id"] == "KOSPI__SOX" and final["signal"] == "EXTREME HIGH"
    assert not list(replay._pair("SOX", "KOSPI", 1, {"SOX": series["SOX"]}))


def test_scanner_position_release_clock_chart_and_sign():
    dates = pd.date_range(end="2026-12-08", periods=156, freq="W-TUE").strftime("%Y-%m-%d").tolist()
    data = dict(d=dates + ["2026-12-14", "2026-12-16"], lev=[i % 9 for i in range(156)] + [50, -90])
    jpy = next(s for s in scanner.CFTC if s[4] == "USDJPY")
    assert not list(replay._cot(data, jpy, "2026-12-15"))
    first, = replay._cot(data, jpy, "2026-12-16")
    assert first[1:] == ("2026-12-16", "2026-12-16", -1)
    assert first[0]["x"]["n"] == 155
    assert first[0]["x"]["week_from"] is None and first[0]["chg_1w_sd"] is None
    assert first[0]["obs_date"] == "2026-12-14"
    before, after = replay._cot(data, jpy, "2026-12-18")
    assert before == first and after[1:] == ("2026-12-18", "2026-12-18", 1)
    bonds = next(s for s in scanner.CFTC if s[4] == "UST10Y")
    held, = replay._cot(data, bonds, "2026-12-16")
    assert held[1:] == ("2026-12-16", "2026-12-17", -1)  # settlement before release


def test_moves_native_cap_rounding_no_fillers_and_future_invariance():
    prices = {}
    dates = pd.bdate_range(end="2026-12-16", periods=83)
    prior = 100 + np.sin(np.arange(81))
    for j, label in enumerate(list(replay.EXTRA)[:18]):
        prices[label] = pd.Series([*prior, 103 + j, 1000], index=dates)
    cutoff = str(dates[-2].date())
    rows = [r for r in replay._move_rows(prices) if r["obs_date"] == cutoff]
    assert len(rows) == 15 and {r["id"] for r in rows} == set(list(prices)[3:])
    prefix = {k: y.iloc[:-1] for k, y in prices.items()}
    assert rows == [r for r in replay._move_rows(prefix) if r["obs_date"] == cutoff]
    # Close-snapshot changes are rounded to 3 decimals. The volatility
    # denominator uses unrounded prior data, excluding the day being ranked.
    prices = {"EURUSD": pd.Series([*prior, 104.1235, 55], index=dates),
              "SPX": pd.Series(np.ones(len(dates)), index=dates)}
    fx, = (r for r in replay._move_rows(prices) if r["obs_date"] == cutoff)
    historical = np.diff(prior) / prior[:-1] * 100
    move = round((104.1235 / prior[-1] - 1) * 100, 3)
    assert fx["x"]["n"] == 60
    assert fx["x"]["move_z"] == round(move / stdev(historical[-60:]), 3)
    assert fx["id"] == "EURUSD" and fx["signal"] == "SURGE"


def test_yield_rebasing_zero_is_a_valid_prior_observation():
    dates = pd.bdate_range(end="2026-12-16", periods=80)
    close = pd.Series(np.r_[np.sin(np.arange(78)), 0., -8.], index=dates)
    row = list(replay._move_rows({"UST10Y": close}))[-1]
    assert row["obs_date"] == "2026-12-16" and row["signal"] == "DROP"
    assert row["x"]["move_z"] == round(-8 / stdev(np.diff(close)[:-1][-60:]), 3)
    assert scanner.moves("yld", [b[1] for b in replay._bars(close, "yld")])[-1] == -8


def test_gap_resets_a_sample_before_measuring_a_fresh_move():
    a, b = tapes()
    a.index = b.index = a.index[:845].append(a.index[845:] + pd.Timedelta(days=365))
    day = str(a.index[845].date())
    series = {k: dict(kind="px", rows=replay._bars(s, "px")) for k, s in (("SOX", a), ("KOSPI", b))}
    assert all(r["obs_date"] < day for r in replay._single("SOX", "px", series["SOX"]["rows"], replay.STUDIES))
    assert not list(replay._pair("SOX", "KOSPI", 1, series))
    a.iloc[845:] *= 10
    assert all(r["obs_date"] != day for r in replay._move_rows({"SOX": a}))
    assert not list(replay._move_rows({"BTC": a}))


def test_moves_restart_after_nonpositive_prices():
    prices, _ = tapes(120)
    prices.iloc[-6:-4] = [-1, 0]
    prices.iloc[-1] = 500
    cutoff = str(prices.index[-6].date())
    assert all(r["obs_date"] < cutoff for r in replay._move_rows({"WTI": prices}))


def test_stretch_rejects_a_hole_in_the_true_range_window():
    a, _ = tapes(330)
    bars = replay._bars(a, "px")
    full = list(replay._single("SOX", "px", bars, ["STRETCH"], a.index))
    assert full and full[-1]["obs_date"] == str(a.index[-1].date())
    missing = bars[:-15] + bars[-14:]
    after_gap = list(replay._single("SOX", "px", missing, ["STRETCH"], a.index))
    assert all(r["obs_date"] < str(a.index[-15].date()) for r in after_gap)


def test_replay_keeps_one_native_winner_and_filters_bad_sources(monkeypatch):
    from research.c13 import cftc, prices

    universe = {k: replay.SCANNER[k] for k in ("RUT", "USDBRL", "MOVE")}
    for registry in ("MOVES", "SCANNER"):
        monkeypatch.setattr(replay, registry, universe)
    for registry in ("SYNTH", "PAIRS", "CFTC"):
        monkeypatch.setattr(scanner, registry, [])
    monkeypatch.setattr(cftc, "histories", lambda ctx: {})
    monkeypatch.setattr(prices, "yahoo", lambda *args: pytest.fail("Unexpected network request"))
    series, _ = tapes(350)
    sources = {"RUT": "Analogs", "tech:RTY": "Yahoo ^RUT", "USDBRL": "FX fix", "MOVE": "Yahoo ^MOVE"}
    frame = pd.DataFrame(dict(close=series, high=series * 1.001, low=series * .999))
    rows = []
    ctx = SimpleNamespace(as_of="2026-12-16", sources=sources, prices=dict.fromkeys(sources, series),
                          bars={"RTY": frame}, missing=set(), map=lambda *a, **kw: None,
                          emit=lambda r, key, **kw: rows.append((r, key)))
    replay.replay(ctx)
    assert {r["tab"] for r, _ in rows} == {"moves", "scanner"}
    assert all(key == r["x"]["instrument"] == "RUT" for r, key in rows)
    assert len({(r["tab"], r["obs_date"]) for r, _ in rows}) == len(rows)
    assert any(r["score"] < 90 for r, _ in rows)
    assert any("ICE MOVE" in issue for issue in ctx.missing)


def test_scanner_contract_direction_matches_live_lookup():
    from attention.forward import direction

    for _, _, _, _, price, sign in scanner.CFTC:
        row = replay._template("scanner", price, "CFTC")
        assert direction(dict(row, signal="EXTREME HIGH")) == sign
        assert direction(dict(row, signal="DROP")) == -sign


def test_scanner_restores_observed_flat_range_for_atr(monkeypatch):
    from research.c13 import prices

    series, _ = tapes(340)
    frame = pd.DataFrame(dict(close=series, high=series * 1.001, low=series * .999))
    frame.iloc[-8] = series.iloc[-8]
    monkeypatch.setattr(replay, "SCANNER", {"Silver": ("SI=F", "px")})
    monkeypatch.setattr(replay, "MOVES", {})
    monkeypatch.setattr(scanner, "SYNTH", [])
    monkeypatch.setattr(prices, "yahoo", lambda ctx, ticker: {"SI=F": frame}[ticker])
    ctx = SimpleNamespace(as_of="2026-12-16", missing=set(), prices={"tech:SILVER_FUT": series},
                          bars={"SILVER_FUT": frame.drop(frame.index[-8])},
                          add_price=lambda key, s, unit, source: None)
    keys, ranges = replay._load(ctx)
    assert keys == {"Silver": "tech:SILVER_FUT"}
    assert ranges["Silver"][1].equals(frame)
