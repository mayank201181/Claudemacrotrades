"""Check the public producer/reader contract and the desk's publication boundary."""
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
from statistics import stdev

import numpy as np
import pandas as pd
import pytest

from attention import catalyst_inputs as inputs
from attention import desk
from scripts.trendlabels import ta_metrics, ta_summary

CUT = datetime.fromisoformat("2026-12-18T06:30:00+08:00")
DAY = "2026-12-17"


def market_row(name, *, quote="return", cls="g10_fx"):
    return dict(asset=name, cls=cls, last_bar_date=DAY, as_of=CUT.isoformat(),
                sessions_behind=0, status="fresh", rv20=dict(basis=quote))


def make_frame(series):
    return pd.DataFrame({"close": series}, index=pd.bdate_range(end=DAY, periods=len(series)))


def summary():
    rng = np.random.default_rng(3141)
    prices = 100 + rng.normal(size=120).cumsum()
    prices[-6:] = [90, 91, 92, 93, 94, 89]
    x = make_frame(prices)
    y = make_frame(prices + .001)
    y = y.drop(y.index[-15])
    frames = {"USDJPY": x, "USDCHF": y, "UST2Y": make_frame((rng.normal(size=120)+.1).cumsum())}
    rows = [market_row("USDJPY"), market_row("USDCHF"), market_row("UST2Y", quote="bp", cls="rates")]
    metrics = ta_metrics.catalyst_metrics(frames, rows)
    return dict(as_of=CUT.isoformat(), rows=rows, catalyst_metrics=metrics), frames


def test_exact_reciprocal_cross_and_60_date_peers_no_public_levels():
    doc, frames = summary()
    values = doc["catalyst_metrics"]
    assert values["USDJPY"]["turn"] == values["USDJPY"]["recent"] == values["USDJPY"]["ma_side"] == -1
    assert values["JPYUSD"]["turn"] == 1
    joined = pd.concat([frames[k].close.pct_change() for k in ("USDJPY", "USDCHF")], axis=1).dropna().tail(60)
    expected = joined.iloc[:, 0].corr(joined.iloc[:, 1])
    assert expected > .5
    assert values["USDJPY"]["peers"]["USDCHF"] == round(expected, 6)
    assert "JPYUSD" not in values["USDJPY"]["peers"]
    assert inputs.momentum(doc, CUT)["JPYUSD"]["turn"] == 1
    ta_summary.guard(values)
    assert all(set(v) == {"asset", "turn", "recent", "ma_side", "run5_sd", "peers"} for v in values.values())


@pytest.mark.parametrize("bp", [False, True])
def test_runup_uses_realized_sample_volatility_through_the_current_close(bp):
    delta = np.tile([-.1, .2], 50)
    delta[-5:] = [-2, -2, -2, -2, -2]
    v = 25 + delta.cumsum()
    f = make_frame(v)
    name = "UST2Y" if bp else "USDJPY"
    r = market_row(name, quote="bp" if bp else "return", cls="rates" if bp else "g10_fx")
    metrics = ta_metrics.catalyst_metrics({name: f}, [r])
    def z(x):
        d = np.diff(x)
        if not bp:
            d = d / np.abs(x[:-1])
        amount = (x[-1]-x[-6]) / (1 if bp else abs(x[-6]))
        return amount / (stdev(d[-20:]) * 5**.5)
    assert z(v) < -1.5 and metrics[name]["run5_sd"] == round(z(v), 6)
    if not bp:
        assert metrics["JPYUSD"]["run5_sd"] == round(z(1 / v), 6)
    flat = make_frame([1]*100)
    assert ta_metrics.catalyst_metrics({name: flat}, [r])[name]["run5_sd"] is None
    assert ta_metrics.catalyst_metrics({name: f.drop(f.index[-40:-4])}, [r]) == {}
    assert ta_metrics.catalyst_metrics({name: f}, [dict(r, bar_note="thin FX")]) == {}


def test_trend_freshness_clock_and_fallback_require_explicit_turns():
    doc, _ = summary()
    now = CUT.astimezone(desk.UTC)
    with pytest.raises(ValueError):
        inputs.momentum(doc, now - timedelta(seconds=1))
    with pytest.raises(ValueError):
        inputs.momentum(doc, now + timedelta(days=1))
    doc["rows"][0]["status"] = "stale"
    assert "JPYUSD" not in inputs.momentum(doc, now)
    del doc["catalyst_metrics"]
    doc["rows"][1]["mom_state"] = -2
    assert not inputs.momentum(doc, now)
    doc["changes"] = [dict(asset="USDCHF", kind="momentum_turn", as_of=CUT.isoformat(),
                           sessions_behind=0, last_bar_date=DAY)]
    assert inputs.momentum(doc, now) == {"USDCHF": dict(turn=-1, tl1=True)}
    doc["changes"][0]["last_bar_date"] = "2026-12-16"
    assert not inputs.momentum(doc, now)


def seasonal_files(day):
    meta = dict(generated=CUT.isoformat(), asof=str(day-timedelta(days=1)), entries=[str(day)],
                series=[dict(id="USDJPY", status="ok", stale=0, last=str(day-timedelta(days=1)))],
                horizons=[5, 10], sha256={})
    files = {"seasonality/meta.json": (meta, "")}
    def add(name, data):
        digest = sha256(json.dumps(data).encode()).hexdigest()
        files["seasonality/" + name] = (data, digest)
        meta["sha256"][name] = digest
    add("upcoming.json", {"USDJPY": [[[-1]*10, [1]*10]]})
    for group in inputs.GROUPS:
        add(f"calendar_{group}.json", {})
    add("calendar_fx.json", {"USDJPY": {"w": {str(year): [1]*52+[None] for year in range(2008, 2026)}}})
    return files


def test_seasonality_digest_edition_integrity_and_week53():
    files = seasonal_files(date.fromisoformat(DAY))
    signs = inputs.seasonality(files, CUT)
    assert signs["USDJPY"] == {5: (1, -1), 10: (1, 1)}
    assert signs["JPYUSD"] == {5: (-1, 1), 10: (-1, -1)}
    series = files["seasonality/meta.json"][0]["series"][0]
    series["last"] = DAY  # Some venues have already closed on the next forecast date.
    assert inputs.seasonality(files, CUT) == signs
    series["last"] = "2026-12-18"
    assert inputs.seasonality(files, CUT) == {}
    files["seasonality/upcoming.json"] = ({}, "different")
    with pytest.raises(ValueError, match="Mixed"):
        inputs.seasonality(files, CUT)
    day = date(2027, 1, 4)
    files = seasonal_files(day)
    files["seasonality/meta.json"][0]["generated"] = "2027-01-04T21:14:00+00:00"
    signs = inputs.seasonality(files, datetime.fromisoformat("2027-01-05T06:30:00+08:00"))
    assert signs["USDJPY"] == {5: (None, -1), 10: (None, 1)}


def test_new_year_iso_comparison_pairs_the_right_years():
    day = date(2026, 1, 6)
    meta = dict(asof=str(day), entries=[str(day)], horizons=[5, 10],
                series=[dict(id="SPX", status="ok", stale=0, last=str(day))])
    # Week 1 of 2026 follows week 52 of 2025. Exactly five paired
    # observations, possible only when the two ISO years are kept distinct.
    weekly = {"SPX": {"w": {str(y): [None]*53 for y in range(2015, 2026)}}}
    for y in range(2021, 2026):
        weekly["SPX"]["w"][str(y)][0] = -1
        weekly["SPX"]["w"][str(y-1)][51] = 2
    out = inputs._season(meta, {"SPX": [[[1]*10, [1]*10]]}, weekly, day)
    assert out == {"SPX": {5: (-1, 1), 10: (1, 1)}}


def test_offline_desk_end_to_end_with_invalid_optional_source(tmp_path, monkeypatch):
    import sys
    from attention import calendar_events

    root, out = tmp_path / "mirror", tmp_path / "edition"
    def put(path, doc):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(json.dumps(doc))

    def row(key, score, *, signal="EXTREME HIGH"):
        return dict(tab="trend", id=key, label=key, reason="sample", signal=signal,
                    score=score, pctl=99, z=None, chg_1w_sd=None, chg_1m_sd=None,
                    obs_date=DAY, stale=False, age=0, x=dict(instrument=key, metric="short",
                    stale_after=(CUT + timedelta(hours=12)).isoformat()))
    rows = [row("USDJPY", 97), row("USDCHF", 93)] + [row(f"M{i}", 85) for i in range(20)]
    rows += [row("AUDUSD", 40, signal="FLIP")]
    put("trend/attention.json", dict(built_at=CUT.isoformat(), as_of=str(CUT.date()),
                                    count=len(rows), rows=rows))
    put("trend/ta_summary.json", summary()[0])
    put("countries/countries.json", dict(fetch_utc=CUT.isoformat(),
        cal=[dict(c="Japan", d="2026-12-21", k="cb", ev="Monetary policy decision"),
             dict(c="Australia", d="2026-12-22", k="data", ev="Consumer prices")]))
    put("drivers/laggards.json", {"invalid": True})
    for module in (desk, inputs, calendar_events):
        monkeypatch.setattr(module, "urlopen", lambda *a, **k: pytest.fail("offline replay"))
    monkeypatch.setattr(sys, "argv", ["desk", "--root", str(root), "--out", str(out), "--now", CUT.isoformat()])
    desk.main()
    snapshot = json.loads((out / "desk_attention.json").read_text())
    report = json.loads((out / "potential_trades.json").read_text())
    assert snapshot["count"] == report["desk_checked"] == 20
    assert all(not r.get("catalysts") for r in snapshot["rows"])
    assert report["inputs"]["drivers"] == report["inputs"]["seasonality"] == "missing"
    usd, extra = (next(r for r in report["rows"] if r["id"] == key) for key in ("USDJPY", "AUDUSD"))
    assert [c["kind"] for c in usd["catalysts"]] == ["meeting", "momentum"]
    assert extra["desk_rank"] is None and [c["kind"] for c in extra["catalysts"]] == ["data", "change"]
    assert "AU CPI" in (out / "potential_trades.txt").read_text()
