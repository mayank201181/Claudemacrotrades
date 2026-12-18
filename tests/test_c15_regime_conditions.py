"""Synthetic alerts against the committed publication calendars. No network."""
from datetime import date, datetime, timedelta

import pytest

from attention import calendar_events, forward
from attention.regime_conditions import _day, known_day, matches

NOW = datetime.fromisoformat("2026-12-18T06:30:00+08:00")
AS_OF = NOW.date()
DAY = AS_OF - timedelta(days=1)
PCE = dict(country="US", kind="data", when="2026-12-23", time_sgt="21:30", what="US PCE")
A = dict(role="leg_a", direction=-1, unit="bp")
B = dict(role="leg_b", direction=1, unit="%")


def hybrid(a="US10Y", b="DAX", obs=DAY, side=-1):
    pair = "__".join(sorted((a, b)))
    return dict(tab="hybrid", signal="SURGE", obs_date=str(obs), stale=False, score=84, id=pair,
                x=dict(instrument=pair, a=a, b=b, adir=side, bdir=1, direction=1,
                       pctl_metric="joint", original_signal="joint_surge"))


def fires(test, row=None, group=A, known=DAY, now=NOW, **data):
    return matches(row or hybrid(), group, test, known, now.date(), dict(now=now, **data))


def test_only_same_observation_verified_at_entry():
    row = hybrid()
    assert known_day(row, forward.group(row, "leg_a", "bp"), AS_OF) == DAY
    assert fires("all")
    assert not fires("all", known=AS_OF)
    assert not fires("all", group=dict(A, direction=1))
    for other in [dict(row, stale=True), hybrid(b="USDKRW"), hybrid(a="UK10Y"), hybrid(obs=AS_OF+timedelta(days=1)),
                  dict(row, x=dict(row["x"], adir=False)), dict(row, tab="countries")]:
        assert known_day(other, A, AS_OF) is None


def test_unmatched_clocks_are_omitted():
    for tab in ("cftc", "scanner", "moves", "countries", "analogs", "trend"):
        row = dict(tab=tab, signal="EXTREME LOW", stale=False, obs_date="2026-12-16",
                   x=dict(instrument="SPX", study="CFTC"), id="SPX")
        assert known_day(row, dict(role="own", direction=-1), AS_OF) is None


def test_h4_needs_matching_completed_bar_and_uses_prior_session_for_flags():
    group = dict(role="own", direction=-1, unit="%")
    x = dict(frame="H4", instrument="SPX", study="stretch200", bar_end_utc="2026-12-17T22:00+00:00")
    row = dict(tab="technicals", stale=False, obs_date=str(DAY), signal="EXTREME LOW", x=x)
    assert fires("all", row, group)
    assert not fires("i4", row, group, trend={"SPX": {"turn": 1}})
    assert not fires("all", dict(row, x=dict(x, bar_end_utc="2026-12-18T02:00Z")), group)
    assert not fires("all", dict(row, x=dict(x, bar_end_utc="2026-12-17T22:00")), group)
    daily = dict(row, x=dict(x, frame="D"))
    assert not fires("all", daily, group)


def test_release_and_change_must_match_the_focal_leg_and_public_schedule():
    assert fires("i2", calendar=[PCE])
    assert fires("i2+6", calendar=[PCE])
    assert not fires("i6", row=dict(hybrid(), signal="EXTREME LOW"), calendar=[PCE])
    assert not fires("i2", group=B, calendar=[PCE])
    assert not fires("i6", group=B, calendar=[PCE])
    assert not fires("i2", calendar=[dict(PCE, what="US CPI")])
    assert not fires("i6", calendar=[dict(PCE, when="2026-12-24")])
    assert not fires("i6", calendar=[dict(PCE, when="2026-12-18")])  # withdrawn date
    assert not fires("i6", calendar=[PCE], now=datetime.fromisoformat("2026-12-23T22:30+08:00"))
    assert not fires("i6", calendar=[])
    assert not fires("i2", known=DAY, calendar=[PCE], now=NOW.replace(tzinfo=None))


def test_2027_announcements_use_issuer_day_and_observation_window(tmp_path):
    now = datetime.fromisoformat("2027-01-15T06:30:00+08:00")
    calendar = calendar_events.load(tmp_path, now)
    meeting = next(e for e in calendar if e["what"] == "FOMC")
    assert meeting["when"] == "2027-01-28"
    assert _day(meeting) == date(2027, 1, 27)
    for day, expected in [(date(2027, 1, 13), True), (date(2027, 1, 12), False)]:
        assert fires("i1", hybrid(obs=day), known=day, now=now, calendar=[meeting]) == expected


def test_inclusive_triple_needs_three_positive_flags_no_duplicate_calendar_credit():
    assert not fires("i3+", calendar=[PCE, PCE])
    season = {5: (0, 1)}
    assert not fires("i3+", calendar=[PCE], seasonality={"DAX": season})
    assert fires("i3+", calendar=[PCE], seasonality={"UST10Y": season})
    assert fires("i3+", calendar=[PCE], trend={"UST10Y": {"run5_sd": -1.5}})
    assert not fires("i3+", calendar=[PCE], trend={"UST10Y": {"run5_sd": 1.5}})
    assert not fires("i3+", calendar=[PCE], trend={"DAX": {"run5_sd": 2}})
    for test in ("e3+", "e2+6", "i6+2", "i2+2", "i0", "i8", "i4+5", "i26"):
        assert not fires(test, calendar=[PCE], seasonality={"UST10Y": season})


def test_leader_and_change_same_focus_with_an_opposing_recent_cross():
    lead = hybrid("US2Y", "SPX")
    own = dict(ma_side=-1, turn=0, recent=-1, peers={"UST2Y": .5})
    trend = {"UST10Y": own, "UST2Y": dict(turn=0, recent=1, ma_side=1)}
    data = dict(calendar=[PCE], peer_rows=[lead], trend=trend)
    assert fires("i5+6", **data)
    assert not fires("i5+6", **dict(data, calendar=[]))
    assert not fires("i5+6", **dict(data, peer_rows=[]))
    assert not fires("i5+6", **dict(data, now=NOW+timedelta(hours=4)))  # bar dates no longer bounded
    for peer in (dict(lead, score=59), dict(lead, stale=True), dict(lead, tab="trend"),
                 hybrid("US2Y", "SPX", side=1), hybrid("US2Y", "SPX", obs=DAY-timedelta(days=1))):
        assert not fires("i5+6", **dict(data, peer_rows=[peer]))
    for focus in (dict(own, turn=1), dict(own, recent=1), dict(own, ma_side=0),
                  dict(own, peers={"UST2Y": .499}), dict(own, tl1=True)):
        assert not fires("i5+6", **dict(data, trend=dict(trend, UST10Y=focus)))
    assert not fires("i5+6", **dict(data, trend=dict(trend, UST2Y={"recent": -1})))


@pytest.mark.parametrize("bad", [None, {}, 0, [PCE], {"now": NOW, "calendar": [None]}])
def test_missing_or_malformed_optional_inputs(bad):
    assert not matches(hybrid(), A, "i2", DAY, AS_OF, bad)
    assert matches(hybrid(), A, "all", DAY, AS_OF, bad)


def test_morning_inputs_and_desk_peers_match_a_secondary_leg_offline(tmp_path, monkeypatch):
    import json
    from attention import catalyst_inputs, desk

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("ATTENTION_REPLAY", raising=False)
    raw = dict(a="US10Y", b="DAX", adir="down", bdir="up", cohort="1Y", end=str(DAY), tenor=21,
               score=84, signal="joint_surge", why="sample", pj=90, px=89, dj=.1, dex=.06,
               win=126, neff=12, zj=3, zx=2)
    docs = dict(hybrid=dict(cohort="1Y", as_of=str(DAY), rows=[raw, dict(raw, a="US2Y", b="SPX")]))
    peers = []
    row = next(r for r in desk.build(docs, NOW, peer_rows=peers)["rows"] if r["x"]["a"] == "US10Y")
    group = next(h for h in row["fwd"]["others"] if h["role"] == "leg_a")
    assert group["direction"] == -1 and row["fwd"]["direction"] == 1
    stamp = NOW.isoformat()
    bar = dict(asset="UST10Y", cls="rates", last_bar_date=str(DAY), as_of=stamp, status="fresh", sessions_behind=0)
    trend = dict(as_of=stamp, rows=[bar, dict(bar, asset="UST2Y")], catalyst_metrics={
        "UST10Y": dict(asset="UST10Y", turn=0, recent=0, ma_side=-1, run5_sd=None, peers={"UST2Y": .7}),
        "UST2Y": dict(asset="UST2Y", turn=1, recent=1, ma_side=1, run5_sd=None, peers={"UST10Y": .7})})
    calendar = dict(fetch_utc=stamp, cal=[dict(c="United States", d="2026-12-23", t="21:30", k="data",
                                                  ev="Personal Income and Outlays")])
    for filename, obj in [("countries/countries.json", calendar), ("trend/ta_summary.json", trend)]:
        path = tmp_path / filename
        path.parent.mkdir()
        path.write_text(json.dumps(obj))
    for valid in (True, False):
        if not valid:
            bar["last_bar_date"] = "2026-12-16"
            (tmp_path / "trend/ta_summary.json").write_text(json.dumps(trend))
        inputs, _ = catalyst_inputs.load(tmp_path, NOW)
        assert fires("i5+6", row, group, peer_rows=peers, **inputs) == valid


def test_joint_uses_either_meeting_and_each_leg_own_opposing_turn(tmp_path):
    now = datetime.fromisoformat("2027-01-20T06:30:00+08:00")
    known = date(2027, 1, 19)
    meeting = next(e for e in calendar_events.load(tmp_path, now) if e["what"] == "FOMC")
    group = dict(role="joint", direction=1, unit="% strike")
    row = hybrid(obs=known)
    args = dict(row=row, group=group, known=known, now=now, calendar=[meeting])
    # DAX is the up leg. Its downward turn can coincide with the US leg's event.
    assert fires("i1+4", **args, trend={"DAX": {"turn": -1}})
    assert fires("i1+4", **args, trend={"UST10Y": {"turn": 1}})
    assert not fires("i1+4", **args, trend={"UST10Y": {"turn": -1}, "DAX": {"turn": 1}})
    assert not fires("i1+4", **args, trend={"UST10Y": {"turn": 1, "tl1": True}})
    assert not fires("i1+4", **args, trend={"SPX": {"turn": -1}})
    assert not fires("i1+4", **dict(args, group=A), trend={"DAX": {"turn": -1}})
    assert not fires("i1+4", **dict(args, group=B), trend={"DAX": {"turn": -1}})
    assert not fires("i1+4", **dict(args, calendar=[]), trend={"DAX": {"turn": -1}})


def scanner(name="SPX", study="STRETCH", side=1):
    return dict(tab="scanner", signal="EXTREME HIGH" if side == 1 else "EXTREME LOW", id=name,
                score=80, stale=False, obs_date=str(DAY), chg_1w_sd=2 * side, x=dict(instrument=name, study=study))


def test_scanner_quote_and_weekly_reading_are_distinct_from_the_five_day_runup():
    row = scanner("Copper")
    group = forward.group(row, "own", "%")
    data = dict(calendar=[PCE], trend={"COPPER": {"run5_sd": 1.5}})
    for test in ("i6", "i2+6", "i2+7", "i6+7"):
        assert fires(test, row, group, **data)
    assert not fires("i6", dict(row, chg_1w_sd=1.999), group, **data)
    assert not fires("i2+7", row, group, calendar=[PCE], trend={"COPPER": {"run5_sd": -1.6}})
    assert not fires("i2+7", row, group, calendar=[PCE], trend={"CPER": {"run5_sd": 2}})
    assert not fires("i6+7", row, group, trend=data["trend"])
    for other in (scanner("MOVE"), scanner("Gold__USDJPY", "PAIR_DIV"), scanner("SPX", "CFTC")):
        assert not fires("i6", other, group, **data)
    for name, key in (("WTI", "WTI"), ("HenryHub", "NATGAS")):
        # A front price cannot establish an aligned move on linked contracts.
        assert not fires("i2+7", scanner(name), group, calendar=[PCE], trend={key: {"run5_sd": 2}})


def test_scanner_extreme_low_usd_first_stays_in_quote_direction():
    row = scanner("USDJPY", "Z20", -1)
    group = forward.group(row, "own", "%")
    assert group[3] == -1
    assert fires("i3+", row, group, calendar=[PCE], trend={"USDJPY": {"run5_sd": -2}})
    assert not fires("i3+", row, group, calendar=[PCE], trend={"JPYUSD": {"run5_sd": 2}})
    assert not fires("i3+", row, group, calendar=[PCE], trend={"USDJPY": {"run5_sd": 2}})


def test_cash_index_cannot_use_scaled_etf_as_focus_or_peer(tmp_path):
    now = datetime.fromisoformat("2027-01-15T06:30:00+08:00")
    known = date(2027, 1, 14)
    calendar = calendar_events.load(tmp_path, now)
    row = hybrid("CSI300", "SPX", obs=known)
    group = dict(role="joint", direction=1, unit="% strike")
    assert not fires("i1+4", row, group, known=known, now=now, calendar=calendar, trend={"CSI300": {"turn": 1}})
    assert fires("i1+4", row, group, known=known, now=now, calendar=calendar, trend={"SPX": {"turn": -1}})
    trend = dict(UST10Y=dict(ma_side=-1, turn=0, recent=0, peers={"CSI300": .6}), CSI300=dict(recent=1))
    assert not fires("i5+6", calendar=[PCE], trend=trend, peer_rows=[hybrid("CSI300", "SPX")])


@pytest.mark.parametrize("symbol", ["USDIDR", "USDPHP"])
def test_hybrid_ecb_fixes_cannot_borrow_ny_spot_timing_from_scanner(symbol, tmp_path):
    now = datetime.fromisoformat("2027-01-15T06:30:00+08:00")
    known = date(2027, 1, 14)
    calendar = calendar_events.load(tmp_path, now)
    row = hybrid(symbol, "SPX", obs=known)
    params = dict(row=row, known=known, now=now, calendar=calendar)
    group = dict(role="joint", direction=1, unit="% strike")
    assert not fires("i1+4", **params, group=group, trend={symbol: {"turn": 1}})
    assert fires("i1+4", **params, group=group, trend={"SPX": {"turn": -1}})
    fx = dict(role="leg_a", direction=-1, unit="%")
    assert fires("i1", **params, group=fx)  # USD calendar remains valid
    assert not fires("i3", **params, group=fx, seasonality={symbol: {5: (0, 1)}})
    assert not fires("i7", **params, group=fx, trend={symbol: {"run5_sd": -1.6}})
    # Scanner outcomes for these same labels use the NY close.
    direct = scanner(symbol)
    assert fires("i2+7", direct, forward.group(direct, "own", "%"),
                 calendar=[PCE], trend={symbol: {"run5_sd": 1.6}})


@pytest.mark.parametrize("symbol", ["USDIDR", "USDPHP", "CSI300"])
def test_price_proxy_as_either_leader_leg_is_excluded(symbol):
    focus = hybrid(side=1)
    group = dict(A, direction=1)
    trend = {"UST10Y": dict(ma_side=1, turn=0, recent=0, peers={symbol: .65, "UST5Y": .72}),
             symbol: dict(recent=-1), "UST5Y": dict(recent=-1)}
    common = dict(row=focus, group=group, calendar=[PCE], trend=trend)
    for peer in (hybrid(symbol, "DAX", side=1), hybrid("DAX", symbol)):
        assert not fires("i5+6", **common, peer_rows=[peer])
    assert fires("i5+6", **common, peer_rows=[hybrid(symbol, "US5Y")])
    assert not fires("i5+6", **common, peer_rows=[hybrid("DE10Y", "US5Y")])


def test_no_hybrid_entry_without_verified_outcome_calendars():
    for symbol in ("MOVE", "DE10Y", "DE2Y", "FTXIN9", "SET", "USDTWD", "NEW_CLOCK"):
        assert known_day(hybrid(b=symbol), A, AS_OF) is None
    assert known_day(scanner("USDTWD"), dict(role="own", direction=1), AS_OF) == DAY
