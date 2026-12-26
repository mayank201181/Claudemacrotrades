"""C11 matching quality on generated, completed session histories."""
from hashlib import sha256
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from analogs import attention as scanner, packed, paths, publish
from tests.test_analogs_builder import make_edition, write


def _bars(symbol="SPX", *, n=1850, gap=False, skip_week=False):
    end = pd.Timestamp(str(20261217))
    dates = pd.bdate_range(end=end, periods=n)
    if gap:
        dates = dates.delete(slice(401, 421))
    if skip_week:
        dates = dates.delete(slice(-10, -5))
    z = np.random.default_rng(20261217).normal(size=len(dates)).cumsum()
    return pd.DataFrame({symbol: z if symbol == "US10Y" else np.exp(z / 100)}, index=dates)


@pytest.mark.parametrize("symbol,unit", [("SPX", "%"), ("US10Y", "bp")])
def test_history_equals_original_reranked_prefix_no_lookahead(symbol, unit):
    frame = _bars(symbol, gap=True)
    units = {symbol: unit}
    cutoff = len(frame) - 52
    book = paths.daily(frame.iloc[:cutoff + 1], units)
    ranked = book["groups"]["120"]["vol"]["60"]["refs"]
    for replacement in (False, True):
        if replacement:
            frame.iloc[cutoff + 1:] *= 3
        tape = paths.Tape.make(frame, units)
        eligible = tape.headroom(120) >= 60
        leads = scanner._leads(tape)
        refs, gap = scanner._search(leads, eligible, cutoff, scanner._means(leads))
        np.testing.assert_array_equal(refs, [r[0] for r in ranked])
        assert gap == pytest.approx(ranked[0][1], abs=1e-9)
        for j in refs:
            assert j + 60 < cutoff - 120
            assert tape.segment[j - 120] == tape.segment[j + 60]
        expected = []
        for j in refs:
            p = frame[symbol].iloc[j:j + 61].to_numpy()
            path = p[1:] - p[0]
            if unit == "%":
                path *= 100 / p[0]
            expected.append(path / book["traces"][str(j)]["legs"][0]["sigma"])
        match = scanner._match(tape, refs, gap)
        assert match.dispersion == pytest.approx(np.sqrt(np.mean(np.var(expected, axis=0))))


def test_exact_pruning_preserves_spaced_ties_and_falls_back_for_too_few_seeds():
    x = np.full((2001, scanner.WINDOW + 1), 1e12)
    x[:, 0] = 0
    x[::2, 5] += .0005
    means = scanner._means(x)
    for last in (2000, 241):
        eligible = np.arange(len(x)) <= last
        refs, distance = scanner._search(x, eligible, 2000, means)
        full, expected = scanner._search(x, eligible, 2000)
        np.testing.assert_array_equal(refs, full)
        assert distance == expected == 0


def test_continuation_spread_captures_different_paths_with_identical_endpoints():
    tape = SimpleNamespace(values=np.zeros((400, 1)), multiplier=np.ones((400, 1)))
    refs = np.arange(0, 350, 70)
    assert scanner._match(tape, refs, 0).dispersion == 0
    tape.values[refs[0] + 30, 0] = 10
    # Four paths at zero and one at ten give variance 16 at offset 30.
    assert scanner._match(tape, refs, 0).dispersion == pytest.approx(np.sqrt(16 / 60))


def test_agreement_needs_one_direction_and_tight_paths_and_carries_the_usual_odds():
    values, segment = np.zeros((400, 1)), np.zeros(400, int)
    tape = SimpleNamespace(values=values, multiplier=np.ones((400, 1)), segment=segment)
    refs = np.arange(0, 350, 70)
    prior = [("w", dict(dispersion=d)) for d in (2., 3., None, 4., 9.)]  # the last is the current week
    for j, end in zip(refs, (4, 5, 6, 7, 8)):
        values[j + 1:j + 61, 0] = np.linspace(0, end, 60)
    up = scanner._match(tape, refs, 0)
    assert (up.up, up.down, up.move) == (5, 0, 6) and up.strength == pytest.approx(6 / up.dispersion)
    assert scanner._agree(up, prior)
    assert not scanner._agree(up, [("w", dict(dispersion=.1))] * 3)  # same way, but not close together
    values *= -1
    down = scanner._match(tape, refs, 0)
    assert (down.up, down.down) == (0, 5) and scanner._agree(down, prior)
    values[refs[0] + 60, 0] = 1
    assert not scanner._agree(scanner._match(tape, refs, 0), prior)
    assert not scanner._agree(scanner._match(SimpleNamespace(values=values * 0, multiplier=tape.multiplier), refs, 0), prior)

    climb = SimpleNamespace(values=np.arange(200.)[:, None], segment=np.repeat([0, 1], 100))
    climb.values[100:, 0] *= -1  # rises before the break, falls after it, and nothing is measured across it
    assert scanner._usual(climb) == (50, 50)


def test_an_agreeing_market_is_shown_as_such_and_only_once(monkeypatch):
    series = _bars().SPX
    chart = packed.compact(paths.daily(series.to_frame(), {"SPX": "%"}), series)
    day = str(series.index[-1].date())
    item = dict(symbol="SPX", packed=True, expected=day, clock="US")
    idx = dict(as_of=day, cutoff=day + "T23:00:00+00:00", clocks={"US": [[0, day]]})
    assert all(r["x"]["metric"] != "agreement" for r in scanner.asset_rows(idx, item, chart))
    monkeypatch.setattr(scanner, "_agree", lambda now, stats: True)
    found, = scanner.asset_rows(idx, item, chart)
    assert found["x"]["metric"] == "agreement" and found["label"] == "SPX · Past paths agree"
    assert found["signal"].startswith("5 OF 5 ") and 0 <= found["x"]["usual"] <= 100
    assert f"normally {found['x']['usual']:.0f}% of the time" in found["reason"]


def test_turnover_ignores_small_date_drift_and_order_changes():
    old = scanner.Match((50, 150, 250, 350, 450), 1, 1)
    now = scanner.Match((480, 279, 49, 157, 650), 1, 1)
    assert scanner._new(now, old) == [480, 650]


def test_missing_week_stays_missing_and_no_comparison_crosses_gap():
    frame = _bars(skip_week=True)
    units = {"SPX": "%"}
    refs = paths.daily(frame, units)["groups"]["120"]["vol"]["60"]["refs"]
    points = scanner._weekly(paths.Tape.make(frame, units), refs)
    assert points[-2][1] is None
    assert points[-3][1] and points[-1][1]
    metrics = list(scanner._metrics(points))
    assert metrics[-1][1]["turnover"] is None
    assert set(metrics[-2][1].values()) == {None}
    assert metrics[-1][1]["distance"] == refs[0][1]


def test_sparse_and_restricted_histories_never_supply_comparisons():
    for sym in (*publish.CREDIT, "BASKET"):
        assert scanner.asset_rows({}, dict(symbol=sym, packed=True), {}) == []
    short = _bars(n=400).SPX
    book = packed.compact(paths.daily(short.to_frame(), {"SPX": "%"}), short)
    assert scanner.asset_rows({}, dict(symbol="SPX", packed=True), book) == []


def test_stale_close_and_report_use_actual_chart_clock_and_published_ranks():
    series = _bars().SPX
    # An unusually smooth climb generates a large gap in daily volatility units.
    steps = np.arange(61)
    series.iloc[-61:] = series.iloc[-62] * np.exp(.003 * steps + .0002 * np.sin(steps))
    chart = packed.compact(paths.daily(series.to_frame(), {"SPX": "%"}), series)
    day = series.index[-1]
    due = day + pd.Timedelta(days=1)
    item = dict(symbol="SPX", packed=True, expected=str(due.date()), clock="US")
    cutoff = due.tz_localize("UTC") + pd.Timedelta(hours=23)
    idx = dict(as_of=str(due.date()), cutoff=cutoff.isoformat(),
               clocks={"US": [[int(cutoff.timestamp()), item["expected"]],
                              [int(cutoff.timestamp()) + 3 * 86400, str((due + pd.Timedelta(days=3)).date())]]})
    rows = scanner.asset_rows(idx, item, chart)
    distance = next(r for r in rows if r["x"]["metric"] == "distance")
    assert distance["obs_date"] == str(day.date())
    assert distance["age"] == 1 and distance["stale"]
    assert distance["x"]["value"] == round(chart["groups"]["120"]["vol"]["60"]["refs"][0][1], 6)
    assert distance["pctl"] == 100 and distance["x"]["n"] == 156
    assert "median" in distance["reason"] and distance["link"] == "?view=analogs"
    assert distance["x"]["prior_date"] == str((day - pd.Timedelta(days=7)).date())
    assert distance["x"]["stale_after"] == (cutoff + pd.Timedelta(days=3)).isoformat()


def test_missed_sessions_follow_the_venue_across_a_weekend():
    friday = pd.Timestamp(str(20261217)) + pd.offsets.Week(weekday=4)
    monday = friday + pd.Timedelta(days=3)
    cutoff = monday.tz_localize("UTC") + pd.Timedelta(hours=25)
    for symbol, sessions in (("SPX", 1), ("BTCUSD", 3)):
        item = dict(symbol=symbol, expected=str(monday.date()))
        assert scanner._age(item, str(friday.date()), cutoff) == sessions


def test_optional_edition_is_bound_to_the_index_and_rejects_extra_data(tmp_path, monkeypatch):
    # The atlas fixture repeats one generated book 141 times. Share only
    # identical path searches while still scoring and verifying every asset.
    weekly, cached = scanner._weekly, {}

    def reuse(tape, current):
        key = (tape.dates.asi8.tobytes(), tape.rates, tape.values.tobytes(), tuple(map(tuple, current)))
        if key not in cached:
            cached[key] = weekly(tape, current)
        return cached[key]

    monkeypatch.setattr(scanner, "_weekly", reuse)
    source, out = tmp_path / "normal", tmp_path / "optional"
    files = make_edition()
    write(source, files)
    scanner.attach(source, out)
    assert all((source / name).read_bytes() == raw for name, raw in files.items())
    assert all((out / name).read_bytes() == raw for name, raw in files.items() if name != "index.json")
    index_path = out / "index.json"
    sidecar = out / "attention.json"
    index = json.loads(index_path.read_bytes())
    doc = json.loads(sidecar.read_bytes())
    assert len(doc["rows"]) == min(50, doc["count"]) > 0
    assert len({r["id"] for r in doc["rows"]}) == len(doc["rows"])
    assert doc["built_at"] == index["cutoff"] and doc["as_of"] == index["as_of"]

    def reject(raw, why="Inconsistent attention"):
        sidecar.write_bytes(raw)
        index["attention"] = sha256(raw).hexdigest()
        del index["build_id"]
        index["build_id"] = sha256(publish.encode(index)).hexdigest()[:24]
        index_path.write_bytes(publish.encode(index))
        with pytest.raises(ValueError, match=why):
            publish.verify(out)

    # Correctly hashed rows from an incomplete universe must also fail.
    top = doc["rows"][0]["id"]
    subset = [r for r in index["universe"] if r["symbol"] != top]
    lower = scanner.build(source, dict(index, universe=subset))
    assert lower["count"] == doc["count"] - 1 and len(lower["rows"]) == min(50, lower["count"])
    reject(publish.encode(dict(doc, count=lower["count"])))
    reject(publish.encode(dict(doc, rows=lower["rows"])))
    reject(b'{"rows":[1,2,3],' + publish.encode(doc)[1:], "Duplicate attention field")
    doc["rows"][0]["x"]["raw"] = [1, 2, 3]
    sidecar.write_bytes(publish.encode(doc))
    with pytest.raises(ValueError, match="Mixed attention"):
        publish.verify(out)
    reject(publish.encode(doc))
    assert publish.verify(source)


def test_failed_attention_never_mutates_the_original(tmp_path, monkeypatch):
    source = tmp_path / "normal"
    files = make_edition()
    write(source, files)
    with pytest.raises(ValueError, match="outside"):
        scanner.attach(source, source / "nested")

    def fail(*args):
        raise OSError("simulated write failure")

    monkeypatch.setattr(scanner, "write_report", fail)
    monkeypatch.setattr(scanner, "build", lambda *args: {})
    with pytest.raises(OSError, match="simulated"):
        scanner.attach(source, tmp_path / "optional")
    assert publish.verify(source)
    assert not (source / "attention.json").exists()
    assert (source / "index.json").read_bytes() == files["index.json"]
