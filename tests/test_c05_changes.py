"""C05 changes. Synthetic dated states omit all price observations."""
from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
import sys
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from scripts import freshness
from scripts.trendlabels.changes import build_changes, changes_text


DAY = datetime.strptime(str(20261215), "%Y%m%d").date()
PREV = freshness.prior_close(DAY, "FX", "daily")
NOW = datetime.combine(DAY, datetime.min.time(), ZoneInfo("America/New_York")).replace(hour=18).astimezone(UTC)


def timing(day=DAY):
    return dict(as_of=NOW.isoformat(), last_bar_date=day.isoformat(), sessions_behind=0)


def sample():
    confluence = dict(**timing(), matched=True, net=1, change_1=2, change_5=-1, prior_date=PREV.isoformat())
    confluence["as_of"] = (NOW - timedelta(minutes=5)).isoformat()
    div = dict(**timing(), status="ok", flag=True, **{
        "1d": dict(flag=True, z=2.8, residual_atr=1.21), "5d": dict(flag=False, z=1.11, residual_atr=.55)})
    band = dict(basis="high_low", new_high=True, new_low=False, days_high=0, days_low=4, pct=87.25)
    ext = {"20": dict(prior_pct=94.8, pct=95, atr=1.23),
           "100": dict(prior_pct=5.1, pct=5, atr=-2.1),
           "200": dict(prior_pct=1.5, pct=4.99, atr=-4)}
    row = dict(**timing(), asset="EURUSD", cls="g10_fx", status="fresh", range52=band,
               confluence=confluence, divergence=div, extension=ext)
    states = dict(EURUSD=[dict(date=PREV, primary=-1, short=-1, mom=-1),
                          dict(date=DAY, primary=1, short=1, mom=-2)])
    metric = dict(n=1, prior_n=1, prior_pct5y=83, pct5y=96, prior_partial=False, share_pct=100)
    breadth = dict(**timing(), n_members=1, n_fresh=1, primary_up=metric, prior_date=PREV.isoformat(), partial=False)
    return dict(as_of=NOW.isoformat(), rows=[row], breadth=dict(g10_fx=breadth)), states


def select(doc, states, kind):
    return [x for x in build_changes(doc, states) if x["kind"] == kind]


def test_all_categories_and_order_are_price_free():
    doc, states = sample()
    states["EURUSD"][-1].update(level="SECRET", ma20="SECRET")
    doc["rows"][0]["confluence"].update(trigger="SECRET")
    events = build_changes(doc, states)
    assert [e["kind"] for e in events] == [
        "primary_flip", "short_flip", "momentum_turn", "new_high", "confluence",
        "extension", "extension", "breadth", "divergence",
    ]
    assert [e["measure"] for e in events] == [None]*5 + ["100", "20", "primary_up", "1d"]
    assert [e["rank"] for e in events] == list(range(1, len(events)+1))
    assert events[-2]["asset"] is None
    assert all(e["as_of"] == doc["as_of"] and e["sessions_behind"] == 0
               and e["last_bar_date"] == DAY.isoformat() and e["cls"] == "g10_fx" for e in events)
    assert events[0]["line"] == "Primary trend down to up"
    assert events[1]["line"] == "Short trend down to up"
    assert events[2]["line"].startswith("Momentum turned down")
    assert "87.25%" in events[3]["line"] and "-1 to +1" in events[4]["line"]
    assert "p5.1 to p5" in events[5]["line"] and "p94.8 to p95" in events[6]["line"]
    assert "p83 to p96" in events[-2]["line"] and "+1.21 ATR" in events[-1]["line"]
    assert "SECRET" not in json.dumps(events, allow_nan=False) + changes_text(events)


def test_reversals_neutral_states_and_persistent_turns():
    doc, states = sample()
    prev, latest = states["EURUSD"]
    prev.update(primary=1, short=1, mom=-1)
    latest.update(primary=-1, short=-1, mom=2)
    assert "up to down" in select(doc, states, "primary_flip")[0]["line"]
    assert "up to down" in select(doc, states, "short_flip")[0]["line"]
    assert "turned up" in select(doc, states, "momentum_turn")[0]["line"]
    prev.update(primary=None, short=-1, mom=2)
    for kind in ("primary_flip", "short_flip", "momentum_turn"):
        assert not select(doc, states, kind)
    prev.update(primary=0)
    assert not select(doc, states, "primary_flip")
    latest.update(mom=-2)  # with the short trend
    assert not select(doc, states, "momentum_turn")
    prev.update(primary=1, short=1, date=freshness.prior_close(PREV, "FX", "daily"))
    assert not select(doc, states, "primary_flip")


def test_own_state_clock_must_match_and_two_extremes_can_coexist():
    doc, states = sample()
    r = doc["rows"][0]
    r["range52"].update(new_low=True, days_low=0)
    assert len(select(doc, states, "new_low")) == len(select(doc, states, "new_high")) == 1
    r["range52"].update(basis="close", new_high=False, pct=0)
    assert "closing low" in select(doc, states, "new_low")[0]["line"]
    states["EURUSD"][-1]["date"] = PREV
    assert not any(e["asset"] for e in build_changes(doc, states))


@pytest.mark.parametrize("field,bad", [
    ("sessions_behind", 1), ("sessions_behind", None), ("status", "unavailable"), ("status", "partial"),
    ("last_bar_date", PREV.isoformat()), ("last_bar_date", (DAY+timedelta(days=1)).isoformat()),
    ("as_of", (NOW+timedelta(minutes=1)).isoformat()), ("expected", PREV.isoformat())])
def test_stale_and_future_rows_cannot_generate_events(field, bad):
    doc, states = sample()
    doc["rows"][0][field] = bad
    assert build_changes(doc, states) == []


def test_fx_session_cutoff_and_clock_integrity():
    doc, states = sample()
    doc["as_of"] = doc["rows"][0]["as_of"] = (NOW-timedelta(hours=2)).isoformat()
    assert build_changes(doc, states) == []
    doc["as_of"] = DAY.isoformat()
    with pytest.raises(ValueError):
        build_changes(doc, states)


def test_stale_or_unmatched_subdocuments_and_bad_deltas():
    doc, states = sample()
    r = doc["rows"][0]
    r["confluence"]["change_1"] = -2
    assert "3 to +1" in select(doc, states, "confluence")[0]["line"]
    for d in (-1, 0, 1, -6, None):
        r["confluence"]["change_1"] = d
        assert not select(doc, states, "confluence")
    r["confluence"].update(change_1=3, matched=False)
    assert not select(doc, states, "confluence")
    r["confluence"]["matched"] = True
    for key, value in (("last_bar_date", PREV.isoformat()), ("sessions_behind", 1),
                       ("as_of", (NOW+timedelta(hours=1)).isoformat())):
        modified = deepcopy(doc)
        for item in ("confluence", "divergence"):
            modified["rows"][0][item][key] = value
            assert not select(modified, states, item)
        assert select(modified, states, "short_flip")


def test_extremes_need_a_prior_rank_and_full_class_on_both_dates():
    doc, states = sample()
    r = doc["rows"][0]
    r["extension"]["20"].update(prior_pct=95)
    r["extension"]["100"].update(pct=5.01)
    r["extension"]["200"].update(prior_pct=None)
    assert not select(doc, states, "extension")
    c = doc["breadth"]["g10_fx"]
    for field, value in (("partial", True), ("n_fresh", 0), ("prior_date", DAY.isoformat())):
        modified = deepcopy(doc)
        modified["breadth"]["g10_fx"][field] = value
        assert not select(modified, states, "breadth")
    c["primary_up"].update(prior_n=0)
    assert not select(doc, states, "breadth")
    c["primary_up"].update(prior_n=1, prior_partial=True)
    assert not select(doc, states, "breadth")
    c["primary_up"].update(prior_partial=False, prior_pct5y=99)
    assert not select(doc, states, "breadth")
    for key in ("turned_week", "short_up"):
        c[key] = dict(c["primary_up"], prior_pct5y=65, pct5y=2, share_pct=0)
    assert {e["measure"] for e in select(doc, states, "breadth")} == {"turned_week", "short_up"}


def test_divergence_horizon_flags_use_signed_values_and_unrounded_cut():
    doc, states = sample()
    d = doc["rows"][0]["divergence"]
    d["5d"].update(flag=True, z=-3.2, residual_atr=-1.5)
    events = select(doc, states, "divergence")
    assert [e["measure"] for e in events] == ["5d", "1d"]
    assert "-1.50 ATR" in events[0]["line"]
    d.update(status="partial")
    d["1d"] = None
    d["5d"]["z"] = -2
    assert len(select(doc, states, "divergence")) == 1
    d["5d"]["flag"] = False
    assert not select(doc, states, "divergence")


def test_same_class_prior_session_not_repeated_on_mixed_session_builds():
    doc, states = sample()
    recent = doc["rows"][0]
    recent.update(asset="NKY", technical_id="N225", cls="equities")
    old = deepcopy(recent)
    old.update(asset="SPX", technical_id="SPX", last_bar_date=PREV.isoformat())
    doc["rows"].append(old)
    events = build_changes(doc, {})
    assert events and {e["asset"] for e in events} == {"NKY"}


def test_determinism_and_budget_omit_only_a_suffix():
    doc, states = sample()
    for i in range(60):
        name = f"S{i}"
        doc["rows"].append(dict(doc["rows"][0], asset=name))
        states[name] = states["EURUSD"]
    events = build_changes(doc, states)
    doc["rows"].reverse()
    assert events == build_changes(doc, states)
    full = changes_text(events, budget=10**6).splitlines()[1:]
    for budget in (0, 15, 95, 510, 2000):
        text = changes_text(events, budget)
        assert len(text.encode()) <= budget
        if not text:
            continue
        header, *lines = text.splitlines()
        assert f"{len(lines)}/{len(events)}" in header
        assert lines == full[:len(lines)]
        if lines:
            assert doc["as_of"] in header
    assert "Changes 0" in changes_text([])
    events[-1]["as_of"] = (NOW-timedelta(minutes=1)).isoformat()
    with pytest.raises(ValueError):
        changes_text(events)


def test_inconsistent_labels_intraday_fx_and_forward_fit_are_excluded():
    doc, states = sample()
    row = doc["rows"][0]
    row["short"] = "Trend down"
    assert not select(doc, states, "short_flip")
    row["short"] = "Trend up"
    assert select(doc, states, "short_flip")
    row["confluence"]["as_of"] = (NOW - timedelta(hours=2)).isoformat()
    assert not select(doc, states, "confluence")
    row["divergence"]["1d"]["fit_to"] = DAY.isoformat()
    assert not select(doc, states, "divergence")
    row["divergence"]["1d"].update(fit_to=PREV.isoformat(), driver_dates={"DXY": (DAY+timedelta(days=1)).isoformat()})
    assert not select(doc, states, "divergence")
    events = build_changes(doc, states)
    events[0]["sessions_behind"] = 1
    with pytest.raises(ValueError):
        changes_text(events)


def test_missing_session_suppresses_transitions_but_keeps_observed_52w_extreme():
    doc, states = sample()
    earlier = freshness.prior_close(PREV, "FX", "daily")
    states["EURUSD"][0]["date"] = earlier
    doc["breadth"]["g10_fx"]["prior_date"] = earlier.isoformat()
    assert [e["kind"] for e in build_changes(doc, states)] == ["new_high"]
    states["EURUSD"][0]["date"] = PREV
    assert not select(doc, states, "breadth")
    assert select(doc, states, "primary_flip")
    for day in (None, earlier.isoformat(), DAY.isoformat()):
        doc["rows"][0]["confluence"]["prior_date"] = day
        assert not select(doc, states, "confluence")


def test_ratio_joint_holiday_and_missing_joint_session(monkeypatch):
    # The E4 dependency is supplied by the integrated job. This fixture uses
    # real joint sessions so this item can also be tested in isolation.
    market = "XNYS+XHKG"
    fixture = SimpleNamespace(SPECS={"HSI_SPX": SimpleNamespace(calendar=market)})
    monkeypatch.setitem(sys.modules, "scripts.trendlabels.ratio_rows", fixture)
    doc, states = sample()
    hist = states.pop("EURUSD")
    states["HSI_SPX"] = hist
    today = DAY
    for j in range(366):
        today = DAY - timedelta(days=j)
        if not freshness.is_session(market, today):
            continue
        prev = freshness.prior_close(today, market, "daily")
        if prev != freshness.prior_close(today, "XNYS", "daily"):
            break
    else:
        pytest.fail("Expected a Hong Kong closure on a US cash session")
    hist[0]["date"], hist[1]["date"] = prev, today
    r = doc["rows"][0]
    r.update(asset="HSI_SPX", cls="ratio", last_bar_date=today.isoformat())
    doc["as_of"] = r["as_of"] = (NOW - timedelta(days=j)).isoformat()
    assert select(doc, states, "primary_flip") and select(doc, states, "extension")
    hist[0]["date"] = freshness.prior_close(prev, market, "daily")
    assert [e["kind"] for e in build_changes(doc, states)] == ["new_high"]


def test_rounded_display_boundary_is_not_a_tail_entry():
    doc, states = sample()
    row = doc["rows"][0]
    # Nearest possible midrank just above p5 that would print as 5.00.
    p = next(50*k/n for n in range(252, 1261) for k in [n//10+1] if round(50*k/n, 2) == 5)
    row["extension"]["100"]["pct"] = round(p, 4)
    row["extension"]["20"]["pct"] = round(100-p, 4)
    doc["breadth"]["g10_fx"]["primary_up"]["pct5y"] = round(100-p, 4)
    assert not select(doc, states, "extension")
    assert not select(doc, states, "breadth")
