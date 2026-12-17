"""C13 public contract, horizon math, optional fields and publication checks."""
import json
from math import sqrt
from statistics import stdev

import numpy as np
import pandas as pd
import pytest

from attention import desk, forward as fwd, hybrid, score
from research.c13 import model
from research.c13.outcomes import Event, Outcomes, Tape, change, compact, day_num, read, select, statistics

DAY = "2025-10-24"


def row(tab="trend", score_=74.5, **extra):
    return dict(tab=tab, id="XYZ", label="XYZ", signal="EXTREME LOW", score=score_, obs_date=DAY,
                x=dict(instrument="XYZ", metric="momentum", **extra), reason="At a low",
                stale=False, pctl=.1, also_flagged_by=[])


def table():
    series = []
    for h in (2, 5, 10):
        series.append([44, 27, 17, .3, .4, .6, -.5, 1., 2., 3., -2., 22, .1, .3, 1])
    return dict(v=1, as_of=DAY, yields=["yield_10y"], basis={"trend": {"XYZ": "%"}},
                signs={}, cells={fwd.key(fwd.group(row(), "own", "%")): series})


@pytest.mark.parametrize("value,expected", [
    (0, "<60"), (59.99, "<60"), (60, "60-75"), (74.99, "60-75"), (75, "75-90"),
    (89.99, "75-90"), (90, "90-95"), (94.99, "90-95"), (95, "95-99"),
    (98.99, "95-99"), (99, "99-100"), (100, "99-100"),
    (True, None), (-1, None), ("99", None), (100.1, None), (float("nan"), None),
])
def test_band_is_disjoint_and_complete(value, expected):
    assert fwd.band(value) == expected


def test_round_trip_and_thin_do_not_change_rank_or_publish_a_baseline(monkeypatch, tmp_path):
    data = fwd.validate_table(table())
    monkeypatch.setattr(fwd, "load_table", lambda: data)
    a, b = row(), row(score_=91.4)
    b["id"] = "ABC"
    doc = score.report([a, b], DAY, built_at=DAY + "T18:00:00Z")
    assert all("fwd" not in r for r in (a, b))
    assert [r["id"] for r in doc["rows"]] == ["ABC", "XYZ"]
    empty, full = (r["fwd"] for r in doc["rows"])
    assert empty["n"] == 0 and empty["read"] == "thin" and empty["h5"]["median"] is None
    assert full["n"] == 44 and full["h10"]["share_up"] == 61.36 and full["read"] == "nothing"
    assert full["h5"]["mfe"] == .6 and full["h2"]["mae_raw"] == -2
    assert "base" not in json.dumps(doc)
    dest = tmp_path / "attention.json"
    score.write_report(dest, doc)
    assert json.loads(dest.read_bytes()) == doc
    assert fwd.lookup(row(), data, as_of="2025-10-23") is None
    assert fwd.lookup(row("unknown"), data) is None
    assert "fwd" not in score.report([a], DAY)["rows"][0]
    assert score.write_report(tmp_path / "legacy", {"rows": [a]}) is None
    monkeypatch.setenv("ATTENTION_REPLAY", "1")
    assert "fwd" not in score.report([a], DAY, built_at=DAY)["rows"][0]


@pytest.mark.parametrize("bad", [
    {"n": True}, {"up": -1}, {"down": 18}, {"first_n": 45}, {"first_med": None},
    {"read": "thin"}, {"median": float("nan")}, {"mean": "0.5"}, {"mae": 1},
    {"mfe_raw": -1}, {"price": 12.}, {"share_up": 80}, {"baseline": {"up": 12}},
])
def test_bad_optional_data_never_replaces_an_edition(bad, tmp_path):
    r = row()
    r["fwd"] = fwd.lookup(r, table())
    r["fwd"]["h10"].update(bad)
    out = tmp_path / "edition"
    out.write_text("previous")
    with pytest.raises(ValueError):
        score.write_report(out, dict(rows=[r], as_of=DAY))
    assert out.read_text() == "previous"


def test_reject_mixed_bands_dates_roles_and_arbitrary_nesting():
    r = row()
    r["fwd"] = value = fwd.lookup(r, table())
    with pytest.raises(ValueError):
        score.validate_forward(dict(r, score=88), DAY)
    for changes in ({"direction": -2}, {"direction": False}, {"n": 13}, {"read": "advice"},
                    {"band": "0-100"}, {"as_of": "2025-11-10"}, {"unit": "% strike"}):
        with pytest.raises(ValueError):
            fwd.validate(dict(value, **changes), DAY)
    for changes in ({}, {"role": "fx", "others": []}, {"role": "fx", "band": "95-99"},
                    {"role": "fx", "as_of": "2025-01-01"}):
        with pytest.raises(ValueError):
            fwd.validate(dict(value, others=[dict(value, **changes)]), DAY)


def test_desk_text_only_adds_the_prescribed_suffix_and_protects_budget():
    r = row()
    r["fwd"] = fwd.lookup(r, table())
    r["label"], r["reason"] = "ABC" * 100, "reason " * 100
    digest = desk.render(dict(rows=[r] * 50, built_at=DAY, sources={}))
    suffix = " · 5d after similar +0.4σ med 27↑17↓"
    assert digest.count(suffix) == 20 and all(s.endswith(suffix) for s in digest.splitlines()[1:])
    assert len(digest) <= 5000 and len(digest.splitlines()) == 21
    assert desk._similar(row()) == ""
    assert desk._similar(dict(r, fwd=fwd.lookup(row(score_=90), table()))) == ""
    for med, display in ((.25, "+0.3"), (-.25, "-0.3"), (-.01, "+0.0")):
        r["fwd"]["h5"]["median"] = med
        assert desk._similar(r) == suffix.replace("+0.4", display)


def test_direction_legacy_flags_flips_and_multi_outcome_units():
    data = table()
    data["basis"].update(technicals={"XYZ": "%"}, hybrid={"A": "bp", "B": "%"})
    data["signs"]["outside.Bearish outside bar"] = -1
    r = row("technicals", study="outside", frame="H4", event="Bearish outside bar")
    r["signal"] = "RARE EVENT"
    assert fwd.lookup(r, data)["direction"] == -1
    assert "direction" not in r["x"]
    assert fwd.direction(row("analogs")) == 0
    assert fwd.direction(row("technicals", study="adx")) == 0
    assert fwd.direction(dict(row("cftc", flip="short to long"), signal="FLIP")) == 1
    assert fwd.direction(dict(row("cftc", flip="top decile to middle"), signal="FLIP")) == -1
    r = row("trend", cls="rates", tm1={"previous": "NEUTRAL", "state": "UP"})
    r["x"]["metric"] = "tm1"
    assert fwd.direction(dict(r, signal="FLIP")) == -1
    country = fwd.lookup(row("countries", indicator="yield_10y"), data)
    assert [o["role"] for o in [country, *country["others"]]] == ["fx", "equity", "yield"]
    assert country["others"][1]["unit"] == "bp"
    pair = hybrid.normalized(dict(a="A", b="B", adir="up", bdir="down", end=DAY,
                                  signal="rho_flip", drho=.3, score=60, tenor=21))
    joint = fwd.lookup(pair, data)
    assert joint["role"] == "joint" and joint["unit"] == "% strike" and joint["direction"] == -1
    assert [(leg["unit"], leg["direction"]) for leg in joint["others"]] == [("bp", 1), ("%", -1)]


def test_bounded_remote_table_and_offline_fallback(monkeypatch, tmp_path):
    from io import BytesIO
    original = table()
    fallback = tmp_path / "fallback.json"
    fallback.write_text(json.dumps(original))
    monkeypatch.setattr(fwd, "LOCAL", fallback)
    for key, value in dict(GITHUB_ACTIONS="true", GITHUB_REF="refs/heads/main",
                           GITHUB_REPOSITORY="mayank201181/Claudemacrotrades").items():
        monkeypatch.setenv(key, value)
    calls = []
    response = dict(original, as_of="2025-10-30")

    def get(req, timeout):
        assert req.full_url == fwd.RAW and timeout <= 10 and not req.has_header("Authorization")
        calls.append(req)
        return BytesIO(json.dumps(response).encode())

    monkeypatch.setattr(fwd, "urlopen", get)
    try:
        fwd.load_table.cache_clear()
        assert fwd.load_table() == response and fwd.load_table() == response and len(calls) == 1
        for response in (dict(original, as_of="2222-01-01"), dict(original, v=True),
                         dict(original, cells={next(iter(original["cells"])): [[], 0, False]}),
                         dict(original, extra="bad"), dict(original, cells={})):
            fwd.load_table.cache_clear()
            assert fwd.load_table() == original
        fwd.load_table.cache_clear()
        monkeypatch.setenv("GITHUB_REF", "refs/heads/not-main")
        fallback.write_text("unavailable")
        assert fwd.load_table() is None and fwd.attach([row()], DAY) == [row()]
        with pytest.raises(ValueError):
            fwd._decode(b"x" * (fwd.MAX_BYTES+1))
    finally:
        fwd.load_table.cache_clear()


def context(tmp_path):
    ctx = model.Replay(tmp_path / "inputs", tmp_path / "cache", DAY)
    dates = pd.bdate_range("2025-01-02", periods=90).delete([2, 24, 62, 63])
    values = np.arange(len(dates)) % 7 + 100.
    ctx.add_price("XYZ", pd.Series(values, index=dates), "%", "Synthetic")
    return ctx


def event(ctx, pos=60, side=-1, entry=None):
    when = str(ctx.prices["XYZ"].index[pos].date())
    return Event(fwd.group(row(), "own", "%", side), "XYZ", "XYZ", when, when, "", 74.5,
                 "XYZ", entry, None, pos)


def test_session_clock_point_in_time_vol_and_signed_excursions(tmp_path):
    ctx = context(tmp_path)
    price = ctx.prices["XYZ"]
    lookup = Outcomes(ctx)
    raw = price.values
    sd, paths = lookup.measure(event(ctx))
    daily = np.diff(raw[:61]) / raw[:60] * 100
    assert sd == pytest.approx(stdev(daily))
    assert set(paths) == {2, 5, 10}
    for h, observed in paths.items():
        path = (raw[60:61+h] / raw[60] - 1) * 100
        assert observed[::2] == pytest.approx([path[-1], -path.min(), -path.max()])
        assert observed[1::2] == pytest.approx(np.array(observed[::2]) / (sd * sqrt(h)))
    assert lookup.measure(event(ctx, pos=59)) is None
    assert set(lookup.measure(event(ctx, pos=len(price)-4))[1]) == {2}
    assert lookup.measure(event(ctx, pos=len(price)-1)) is None
    assert lookup.measure(event(ctx, side=0))[1] == lookup.measure(event(ctx, side=1))[1]
    price.iloc[66:] *= 2
    altered, after = Outcomes(ctx).measure(event(ctx))
    assert sd == altered and paths[2] == after[2] and paths[5] == after[5] and paths[10] != after[10]


def test_h4_uses_bar_close_and_only_completed_risk_days(tmp_path):
    ctx = context(tmp_path)
    e = event(ctx, pos=61, entry=101.)
    sd, paths = Outcomes(ctx).measure(e)
    # Settlement could be earlier or later than the H4 bar. Neither can
    # change its entry, its starting volatility, or its future excursions.
    ctx.prices["XYZ"].iloc[61] = 300
    assert Outcomes(ctx).measure(e) == (sd, paths)
    assert paths[2][0] == pytest.approx(100 * (ctx.prices["XYZ"].iloc[63] - e.entry) / e.entry)
    assert Outcomes(ctx).measure(event(ctx, pos=60, entry=99)) is None


def test_daily_and_four_hour_share_ten_session_lock_across_bands(tmp_path):
    ctx = context(tmp_path)
    dates = [str(d.date()) for d in ctx.prices["XYZ"].index]
    for i, frame, s, stamp in [(70,"W",62,""), (69,"D",99,""), (60,"D",100,""),
                               (60,"H4",80,"15:00"), (60,"H4",60,"11:00"), (70,"D",71,"")]:
        r = row("technicals", s, frame=frame, study="rsi")
        r["obs_date"] = dates[i]
        if stamp:
            r["x"]["bar_end_utc"] = dates[i] + "T" + stamp + ":00Z"
        ctx.emit(r, "XYZ", entry=100. if stamp else None)
    ctx.save("fixture")
    candidates = list(select(ctx, "fixture", set(), set()))
    assert [(e.pos, e.score) for e in candidates] == [(60, 60), (70, 71)]
    with pytest.raises(ValueError):
        list(model.Replay(ctx.inputs, ctx.cache, "2025-10-23").load("fixture"))


def test_gap_flat_spread_and_unconditional_session_year():
    days = np.arange(110) + day_num("2024-11-01")
    values = np.arange(len(days)) % 5 * .1
    tape = Tape(days, values, "bp")
    base = tape.baseline(2025, 5)
    assert len(base) == 44 and (base == 0).all()
    assert len(tape.baseline(2024, 5)) == 1
    days[66:] += 15
    tape = Tape(days, values, "bp")
    assert np.isnan(tape.path(60)[1][6]) and tape.path(85) is None
    assert change(1., 1. + 2e-13, "bp") == 0
    assert change(-25., -20., "%") == 20


def test_joint_on_common_calendar_and_strike_touch(tmp_path):
    ctx = context(tmp_path)
    p = ctx.prices["XYZ"]
    b = pd.Series(15. + np.arange(len(p)) % 4, index=p.index).drop(p.index[62])
    ctx.add_price("B", b, "bp", "Synthetic")
    e = event(ctx, side=1)
    p.iloc[63] = p.iloc[60] * 1.01
    ctx.prices["B"].iloc[62] = ctx.prices["B"].iloc[60] - 2.
    e.legs = (("XYZ", 1, 1.), ("B", -1, 2.))
    outcomes = Outcomes(ctx)
    sd, paths = outcomes.measure(e)
    assert paths[2][0] == 100 and paths[2][1] == pytest.approx(100 / (sd*sqrt(2)))
    assert len(outcomes.baseline(e.legs, 2025, 2)) == len(b) - 60 - 2


def test_statistics_halves_flat_counts_baseline_and_read_rules():
    entries = [(i // 3, x, x / 10, 4, .4, -2, -.2) for i, x in enumerate([-2, 0, *range(1, 19)])]
    controls = np.array([[-2, -.2], [0, 0], [1, .1], [2, .2]])
    res = statistics(entries, controls, -1)
    assert (res["n"], res["up"], res["down"], res["share_up"]) == (20, 18, 1, 90)
    assert res["entry_dates"] == 7
    assert res["base_share_up"] == 50 and res["base_n"] == 4 and res["base_median_raw"] == .5
    assert (res["mfe"], res["mae_raw"], res["worst_raw"]) == (.4, -2, 18)
    assert res["first_n"] == 9 and res["second_n"] == 11 and res["read"] == "reversal"
    packed = compact(res)
    assert fwd._expand(packed, False)["mean"] == round(res["mean"], 4)
    assert "base_n" not in fwd._expand(packed, False)
    assert read(20, -.8, -1, -.5, .3) == "continuation"
    assert read(20, .3, 1, -.5, .3) == "nothing"
    assert read(100, .9, 0, -.2, .4) == "nothing"
    assert read(19, .9, -1, -.2, .4) == "thin"


def test_momentum_softening_looks_up_the_dated_transition_not_atr(tmp_path):
    from research.c13.aggregate import _trend_signs

    prior = dict(row(atr_units=-.728), signal="FLIP")
    meta = dict(as_of=DAY, built_at=DAY + "T22:00:00Z")
    labels = dict(run_date=DAY, generated_utc=meta["built_at"],
                  rows=[dict(asset="XYZ", history=[dict(d="2025-10-23", m=-2), dict(d=DAY, m=-1)])])
    directory = tmp_path / "trend-data"
    directory.mkdir()
    (directory / "attention.json").write_text(json.dumps(meta))
    (directory / "labels.json").write_text(json.dumps(labels))
    data = table()
    data["signs"].update(_trend_signs(tmp_path, [prior]))
    assert fwd.lookup(prior, data)["direction"] == 1
    assert fwd.lookup(dict(prior, obs_date="2025-10-20"), data) is None
    with pytest.raises(ValueError):
        _trend_signs(tmp_path, [dict(prior, obs_date="2025-10-20")])


def test_export_round_trip_sparse_horizons_and_mapping(tmp_path, monkeypatch):
    from research.c13 import aggregate, verify

    ctx = context(tmp_path)
    (ctx.inputs / "hybrid-data").mkdir(parents=True)
    (ctx.inputs / "hybrid-data" / "hybrid.json").write_text('{"universe":[]}')
    candidate = row()
    monkeypatch.setattr(aggregate, "editions", lambda path: [("trend", [candidate])])
    for i in (60, 70, 82):
        ctx.emit(dict(candidate, obs_date=str(ctx.prices["XYZ"].index[i].date())), "XYZ")
    ctx.save("one")
    out = tmp_path / "results"
    data = aggregate.build(ctx, ["one"], out, check_coverage=False)
    verify.verify(out)
    matched = fwd.lookup(candidate, data)
    assert [matched["h"+str(h)]["n"] for h in (2, 5, 10)] == [3, 2, 2]
    assert all(matched["h"+str(h)]["read"] == "thin" for h in (2, 5, 10))
    assert len(pd.read_csv(out/"forward_table.csv")) == 18
    entries = pd.read_csv(out/"events.csv")
    assert "price" not in entries.columns and entries.r5.notna().sum() == 2
    assert pd.read_csv(out/"coverage.csv").n5.tolist() == [2]
    assert pd.read_csv(out/"mapping.csv").source.tolist() == ["Synthetic"]
    assert "base_" not in (out/"forward_table.json").read_text()
