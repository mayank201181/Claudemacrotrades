"""Generated fixtures for the common point-in-time API and legacy Hybrid score."""
import datetime as dt
import json
import math
import random
from statistics import mean, median, stdev

import pytest

from attention.score import expires_at, percentile, place, report, score, session_age, weighted, write_report
from attention.hybrid import top_rows

DAY = dt.date(2024, 1, 5)


def test_next_session_clock_is_bounded_to_the_first_expired_second():
    start = dt.datetime.combine(DAY, dt.time(17), tzinfo=dt.timezone.utc)
    stop = start + dt.timedelta(days=32)
    for seconds in (0, 1, 321, 3601, 86400*3, 86400*33):
        end = start + dt.timedelta(seconds=seconds)
        assert expires_at(start, stop, lambda t: t < end) == min(stop, end)
    with pytest.raises(ValueError):
        expires_at(stop, start, lambda t: True)


def series(values):
    return [(DAY - dt.timedelta(len(values)-i), v) for i, v in enumerate(values)]


def row(value, values, **kw):
    opts = dict(tab="cftc", item_id="test", label="Example", obs_date=DAY, as_of=DAY)
    return score(value, series(values), **{**opts, **kw})


def test_trailing_only_unsorted_dates_revisions_and_future_cutoff():
    values = list(range(60))
    args = dict(tab="cftc", item_id="test", label="Example", obs_date=DAY, as_of=DAY)
    bad_dates = [(DAY, -50), ((DAY+dt.timedelta(1)).isoformat(), 1e6), ("bad", 9)]
    prior = series(values)
    actual = score(50, bad_dates + [(prior[-1][0], 0)] + prior[::-1], **args)
    assert actual == row(50, values) == score(50, dict(prior), **args)
    assert row(50, values, as_of=DAY-dt.timedelta(1)) is None
    assert row(50, values, obs_date="not a date") is None
    assert row(50, [1]*19) is None
    assert row(50, [1]*19+[float("nan")]) is None


def test_ranks_evidence_and_two_signed_z_scores():
    values = list(range(21)) + [300]
    r = row(-8, values)
    assert (r["signal"], r["pctl"]) == ("EXTREME LOW", 0)
    assert r["z"] == round((-8-median(values))/(1.4826*median(abs(v-median(values)) for v in values)), 3)
    assert r["x"]["z_plain"] == round((-8-mean(values))/stdev(values), 3)
    assert r["x"]["n"] == 22 and r["x"]["depth"] < 1 and r["x"]["rarity"] == 1
    assert r["link"] == "?view=cftc" and r["obs_date"] == DAY.isoformat()
    assert row(99, list(range(100)))["signal"] == "EXTREME HIGH"
    assert row(1, [1]*20)["pctl"] == 50
    assert percentile([15, 2, 2, 2, 10, 0], 2) == 100*2.5/6


def test_zero_variance_and_nonfinite_never_fabricate_z():
    for bad in (None, math.nan, math.inf, -math.inf, True, "7"):
        assert row(bad, list(range(100))) is None
        assert percentile([4, bad, 4, None], 4) == 50
        assert row(5, [bad]*100) is None
    flat = row(.1, [.1]*21)
    assert flat["z"] is flat["x"]["z_plain"] is flat["signal"] is None
    assert flat["chg_1w_sd"] is None
    assert row(.2, [.1]*24)["x"]["z_plain"] is None
    noise = row(math.nextafter(.1, 1), [.1]*24)
    assert noise["pctl"] == 100 and noise["signal"] is None
    for step in (.1, 1):
        drift = row(step*120, [step*i for i in range(120)])
        assert drift["chg_1w_sd"] is drift["chg_1m_sd"] is None
    discontinuous = row(9, [0]*30+[1])
    assert discontinuous["z"] is None and discontinuous["x"]["z_plain"] > 0
    json.dumps(discontinuous, allow_nan=False)


def test_gaps_preserved_and_prior_only_horizon_standardization():
    rng = random.Random(20261217)
    values = [rng.gauss(0, 1) for _ in range(100)]
    out = row(.8, values)
    for lag, field in [(5, "chg_1w_sd"), (21, "chg_1m_sd")]:
        sigma = stdev(b-a for a, b in zip(values, values[lag:]))
        assert out[field] == round((.8-values[-lag])/sigma, 3)
        gap = values.copy()
        gap[-lag] = math.nan
        assert row(.8, gap)[field] is None
    weekly = row(.8, values, lags=(1, 4), deltas=(.25, None))
    assert weekly["chg_1w_sd"] == round(.25/stdev(b-a for a, b in zip(values, values[1:])), 3)
    assert weekly["chg_1m_sd"] is None
    assert row(.8, values, lags=(None, 1))["chg_1w_sd"] is None


def test_transition_flags_and_fast_change():
    history = list(range(-60, 60)) + [-1]
    assert row(1, history, flip=history[-1] < 0 < 1)["signal"] == "FLIP"
    assert row(1, history, new=True)["signal"] == "NEW"
    assert row(1, history, lags=(None, None))["signal"] is None
    assert row(20, list(range(101)), lags=(1, 4), flip=True)["signal"] == "FLIP"
    assert row(20, list(range(101))+[81])["signal"] == "DROP"
    assert row(75, list(reversed(range(101)))+[21])["signal"] == "SURGE"


def test_place_is_the_side_of_the_past_year_on_closes():
    days = [DAY + dt.timedelta(days=i-500) for i in range(501)]
    up = list(zip(days, range(-250, 251)))  # A yield can be negative.
    assert place(up) == 100 and place([(d, -v) for d, v in up]) == 0
    # The last close halfway between the low of 52 weeks ago and yesterday's high. An older spike does not count.
    half = [(days[0], 1e6), *up[1:-1], (DAY, (up[-365][1] + up[-2][1]) / 2)]
    assert place(half) == place((str(d), v) for d, v in half) == 50
    assert place([*up[:-1], (DAY, None)]) == 100  # A blank close is no close.
    # No side without a year of closes, enough of them, and a range.
    assert place(up[-334:]) == 100
    for thin in ([], up[-333:], up[::10], [(d, .1 + .2) for d in days]):
        assert place(thin) is None


def test_age_and_atomic_report(tmp_path):
    monday = DAY + dt.timedelta(days=3)
    assert session_age(DAY, monday) == 1
    assert session_age(DAY, monday+dt.timedelta(days=7)) == 6
    assert session_age(DAY, DAY+dt.timedelta(2)) == 0
    old = row(150, list(range(100)), as_of=monday)
    valid = row(150, list(range(100)), as_of=monday, stale=False)
    assert old["stale"] and not valid["stale"] and valid["age"] == 1
    rows = [None, old, valid, row(2, [2]*40)]
    rows.extend(dict(valid, id=str(i), score=i) for i in range(60))
    doc = report(rows, monday)
    assert doc == report(reversed(rows), monday)
    assert doc["count"] == 61 and len(doc["rows"]) == 50
    assert doc["rows"][0] == valid and doc["rows"][-1]["id"] == "11"
    path = tmp_path / "attention.json"
    write_report(path, doc)
    with pytest.raises(ValueError):
        write_report(path, {"unserializable": math.inf})
    assert json.loads(path.read_text()) == doc


def test_weighting_matches_original_hybrid_formula_and_rounding():
    assert [weighted(*(int(i == j) for j in range(4))) for i in range(4)] == [35, 30, 20, 15]
    rng = random.Random(20261217)
    for _ in range(1000):
        m, s, r, d = (rng.random() for _ in range(4))
        assert weighted(m,s,r,d) == round(100*(.35*m + .30*s + .20*r + .15*d), 1)


def test_hybrid_uses_published_evidence_and_distinct_pairs():
    rec = dict(a="A", b="B", adir="up", bdir="down", score=90, signal="correl_rise",
               cohort="1Y", tenor=63, pj=7, px=89, zj=2.3, zx=3.1, end=str(DAY),
               win=120, neff=9, why="Excess joint changed")
    doc = dict(as_of=str(DAY), rows=[rec, dict(rec, ac="vol"), dict(rec, related=True)])
    r, = top_rows(doc)
    assert r["score"] == rec["score"] and r["signal"] == "FLIP" and r["pctl"] == rec["px"]
    assert r["z"] is None and r["x"]["z_excess"] == rec["zx"] and r["id"] == "A__B"
