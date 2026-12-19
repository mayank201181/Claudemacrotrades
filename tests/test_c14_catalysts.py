"""Synthetic C14 examples. No external calls or native market observations."""
from datetime import date, datetime, timedelta
import json

import pytest

from attention import catalysts as c
from attention import catalyst_inputs as inputs
from cftc_live.attention import net_change
from cftc_live.schedule import SEMIWEEKLY_FROM, release_utc
from scripts.deskpack import deskpack

NOW = datetime.fromisoformat("2026-12-18T06:30:00+08:00")
DAY = "2026-12-17"


def row(name, side=1, score=90, tab="trend", **fields):
    base = dict(tab=tab, id=name, label=name, obs_date=DAY,
                signal="EXTREME HIGH" if side > 0 else "EXTREME LOW", score=score,
                chg_1w_sd=None, x=dict(instrument=name, direction=side))
    return {**base, **fields}


def event(country="JP", kind="meeting", what="BoJ", when="2026-12-21"):
    return dict(country=country, kind=kind, what=what, when=when)


def history(r, number, day):
    assert day == NOW.date()
    n = 19 if number == 2 else 22
    return dict(n=n, up=7, down=n-7, median_sd=-.4, base_n=413, base_median_sd=.1,
                without_n=41, without_median_sd=-.01, read="thin" if n < 20 else "nothing")


def edition(*rows):
    return dict(as_of=str(NOW.date()), built_at=NOW.isoformat(), sources={}, rows=list(rows))


def kinds(r):
    return [item["kind"] for item in r["catalysts"]]


def test_multiple_dates_count_once_and_do_not_change_the_original():
    events = [event("US", what="FOMC", when="2026-12-22"), event(),
              event("JP", "data", "JP CPI", "2026-12-23")]
    items = [row("USDJPY", chg_1w_sd=2), row("XYZ")]
    saved = json.dumps(items)
    a, b = c.tag(items, events, {"USDJPY": {5: (-1, -1)}},
                 {"USDJPY": dict(turn=-1, run5_sd=1.5)}, now=NOW, history=history)
    assert json.dumps(items) == saved
    assert kinds(a) == ["meeting", "meeting", "data", "seasonality", "momentum", "change", "runup"]
    assert a["catalysts"][0]["what"] == "BoJ" and a["catalyst_count"] == 6
    assert a["catalysts"][2]["hist"]["read"] == "thin"
    assert all(set(t) == {"kind", "what", "when", "lead", "hist"} for t in a["catalysts"])
    assert "1.5σ" in a["catalysts"][-1]["what"]
    assert not b["catalysts"] and not b["watch"]
    with pytest.raises(ValueError):
        c.tag(items, [], {}, {}, now=NOW.replace(tzinfo=None))


@pytest.mark.parametrize("events,side,move,expected", [
    ([], 1, 2, []),
    ([event()], 1, 1.4999, ["meeting", "change"]),
    ([event()], -1, 1.6, ["meeting", "change"]),
    ([event()], -1, -1.5, ["meeting", "change", "runup"]),
    ([event()], 0, -1.5, ["meeting", "change"]),
    ([event(when=DAY), event(when="2027-02-01")], 1, 9, []),
])
def test_change_and_aligned_run_require_an_upcoming_event(events, side, move, expected):
    target, = c.tag([row("USDJPY", side, signal="FLIP")], events, {},
                    {"USDJPY": dict(turn=0, run5_sd=move)}, now=NOW, history=None)
    assert kinds(target) == expected
    assert all(t["hist"] is None for t in target["catalysts"])


def test_seasonality_strength_sign_and_against_with_missing_windows():
    assert "flips" in c._seasonal({5: (-1, 1)}, 1)
    assert "strengthens" in c._seasonal({5: (0, 1)}, 1)
    assert "weakens" in c._seasonal({10: (1, 0)}, 0)
    assert "opposes" in c._seasonal({10: (None, 1)}, -1)
    assert c._seasonal({5: (1, None), 10: (-1, -1)}, -1) is None
    assert inputs._strength([1]*7 + [-1]*3) == 1
    assert inputs._strength([-1]*4 + [None]) is None
    assert inputs._strength([-1]*6 + [None]*4) == -1
    assert inputs._strength([-1]*6 + [0]*4) == 0


def test_change_describes_native_move_and_selects_larger_monthly_reading():
    item = row("AUDUSD", signal="SURGE", chg_1w_sd=-2.4, chg_1m_sd=2.8)
    assert c._change(item, {}) == "1m +2.8σ"
    assert c._change(dict(item, tab="moves"), {}) == "1d move surge"
    assert c._change(dict(item, signal="EXTREME HIGH"), {}) == "1w -2.4σ"
    assert c._change(dict(item, signal="FLIP"), {}) == "reading flip"


def test_cash_index_turn_is_not_a_historical_turn_in_the_cftc_etf_proxy():
    item = row("VIX", tab="cftc")
    us = event("US", what="FOMC")
    trend = {"VIX": dict(turn=-1, recent=-1, run5_sd=1.6)}
    focus, = c.tag([item], [us], {"VIX": {5: (0, -1)}}, trend, now=NOW, history=history)
    assert kinds(focus) == ["meeting", "seasonality", "momentum", "runup"]
    assert [bool(t["hist"]) for t in focus["catalysts"]] == [True, False, False, False]
    focus["catalysts"][0]["hist"]["median_sd"] = -.25
    assert "5d VIXY med with meeting -0.3σ" in c._comparison(focus)
    trend["DXY"] = dict(turn=0, recent=0, ma_side=1, peers={"VIX": .7})
    other, = c.tag([row("DXY", tab="cftc")], [], {}, trend, [item], now=NOW, history=history)
    assert kinds(other) == ["leader"] and other["catalysts"][0]["hist"] is None


@pytest.mark.parametrize("symbol,tab", [("WTI", "cftc"), ("HenryHub", "moves"), ("NATGAS", "scanner")])
def test_roll_sensitive_proxy_uses_calendar_history_only(symbol, tab):
    name = c.market(symbol)
    events = [event("US", what="FOMC")]
    trend = {name: dict(turn=-1, recent=-1, run5_sd=1.6)}
    focus, = c.tag([row(symbol, tab=tab)], events, {}, trend, now=NOW, history=history)
    assert kinds(focus) == ["meeting", "momentum", "runup"]
    assert [bool(t["hist"]) for t in focus["catalysts"]] == [True, False, False]
    assert name + " linked" in c._comparison(focus)
    native, = c.tag([row(name, tab="trend")], events, {}, trend, now=NOW, history=history)
    assert all(t["hist"] for t in native["catalysts"])


def test_hybrid_leg_directions_and_same_leg_event():
    a = row("AUDNZD__SPX", tab="hybrid",
            x=dict(a="AUDNZD", b="SPX", adir=1, bdir=-1, instrument="AUDNZD__SPX", direction=-1))
    metrics = {"AUDNZD": dict(turn=0, run5_sd=1.8), "SPX": dict(turn=0)}
    events = [event("US", what="FOMC")]
    first, = c.tag([a], events, {}, metrics, now=NOW, history=None)
    assert kinds(first) == ["meeting"]
    events.append(event("AU", "data", "AU CPI", "2026-12-22"))
    second, = c.tag([a], events, {}, metrics, now=NOW, history=None)
    assert kinds(second) == ["meeting", "data", "runup"]
    assert "AUDNZD" in second["catalysts"][-1]["what"] and "AU CPI" in second["watch"]
    metrics["SPX"] = dict(turn=1)
    third, = c.tag([a], events, {"SPX": {5: (0, 1)}}, metrics, now=NOW, history=None)
    assert "SPX" in third["catalysts"][2]["what"] and "SPX" in third["catalysts"][3]["what"]


def test_leader_requires_unturned_focus_same_side_extreme_and_correlated_turn():
    target = row("USDJPY")
    peers = [row("EURUSD", score=99), row("USDCHF", -1), row("USDKRW", score=59),
             row("USDCAD"), row("USDNOK"), row("NKY", tab="technicals")]
    metrics = {"USDJPY": dict(turn=0, recent=0, ma_side=1, peers=dict(EURUSD=.5, USDCHF=.9, USDKRW=.95,
                                               USDCAD=.49, USDNOK=.95, NKY=.7))}
    metrics.update({r["id"]: dict(recent=-1) for r in peers})
    metrics["USDNOK"] = dict(recent=1)
    def chips():
        return c.tag([target], [], {}, metrics, peers, now=NOW, history=history)[0]["catalysts"]
    assert chips()[0]["lead"] == "NKY"  # strongest eligible, including local equity
    metrics["NKY"]["recent"] = 0
    assert chips()[0]["lead"] == "EURUSD"
    metrics["USDJPY"]["recent"] = -1
    assert not chips()  # already turned on a prior close
    metrics["USDJPY"].update(recent=0, ma_side=-1)
    assert not chips()  # across the MA for longer than five sessions
    metrics["USDJPY"]["turn"] = -1
    assert [t["kind"] for t in chips()] == ["momentum"]
    del metrics["USDJPY"]["turn"]
    assert not chips()  # unknown is not a measured absence of a turn
    del metrics["USDJPY"]
    assert not chips()


def test_drivers_leader_is_only_a_candidate_not_proof_of_a_turn():
    lag = dict(expected_session=DAY, built_at=NOW.isoformat(), fx=[
        dict(key="USDJPY", flag="laggard", overdue_sessions=0, obs_date=DAY, horizon="1w",
             h={"1w": dict(date=DAY, panel_date=DAY, flag="laggard", carried_sessions=0, largest="USDMXN")})])
    leaders = inputs.laggards(lag, NOW)
    target, peer = row("USDJPY"), row("USDMXN", tab="moves")
    metrics = {"USDJPY": dict(turn=0, recent=0, ma_side=1, peers={"USDMXN": .6})}
    def chips():
        return c.tag([target], [], {}, metrics, [peer], drivers=leaders, now=NOW, history=history)[0]["catalysts"]
    assert not chips()
    metrics["USDMXN"] = dict(recent=-1)
    assert chips()[0]["lead"] == "USDMXN" and chips()[0]["hist"] is None
    lag["fx"][0]["h"]["1w"]["carried_sessions"] = 1
    assert not inputs.laggards(lag, NOW)
    with pytest.raises(ValueError):
        inputs.laggards(lag, NOW + timedelta(days=1))


def cot_fixture():
    # Weekly chart ending on a Wednesday. A previous Monday no longer
    # appears in the chart but was the participant's last published net.
    start = SEMIWEEKLY_FROM + timedelta(weeks=5, days=2)
    days = [str(d if d >= SEMIWEEKLY_FROM else d - timedelta(days=1))
            for d in (start - timedelta(weeks=w) for w in range(155, -1, -1))]
    values = [(i*13) % 73 - 36 for i in range(154)] + [-1, 1]
    from attention.score import percentile
    g = dict(net=1, chg_last=2, chg=1-values[-2], p3y=round(percentile(values[:-1], 1), 1))
    contract = dict(key="JPY", d=days[-1], wk_ago=days[-2], prev=str(start - timedelta(days=2)), g={"lev": g, "am": g.copy()})
    meta = dict(generated=release_utc(start).isoformat(), report_date=days[-1])
    return dict(meta=meta, rows=[contract]), {"JPY": dict(d=days, lev=values, am=values.copy())}


def test_cftc_sign_and_all_group_change_histories_only_after_release():
    table, chart = cot_fixture()
    cutoff = datetime.fromisoformat(table["meta"]["generated"])
    with pytest.raises(ValueError):
        inputs.changes(table, chart, cutoff - timedelta(seconds=1))
    rows = inputs.changes(table, chart, cutoff)
    assert {r["x"]["group"] for r in rows} == {"lev", "am"}
    assert all(r["x"]["direction"] == 1 and r["signal"] == "FLIP" for r in rows)
    assert not any({"net", "chg", "chg_last"} & (set(r) | set(r["x"])) for r in rows)
    focus = dict(rows[0], score=80, x=dict(instrument="USDJPY", group="lev", flip="short to long"))
    upcoming = event(when=str(cutoff.date() + timedelta(days=3)))
    tagged = c.tag([focus], [upcoming], {}, {"JPYUSD": dict(turn=-1)}, changes=rows,
                   now=cutoff, history=None)
    assert len(tagged) == 2 and "change_only" not in tagged[0]["x"]
    assert tagged[1]["x"]["change_only"] and tagged[1]["desk_rank"] is None
    assert all(kinds(r) == ["meeting", "momentum", "change"] for r in tagged)
    chart["JPY"]["lev"][-1] = 2
    assert [r["x"]["group"] for r in inputs.changes(table, chart, cutoff)] == ["am"]
    with pytest.raises(ValueError, match="matching CFTC"):
        inputs.changes(table, {}, cutoff)
    with pytest.raises(ValueError):
        inputs.changes(table, chart, cutoff + timedelta(weeks=1))


def test_cftc_rounded_threshold_and_decile_flip_need_confirming_chart():
    item = row("JPY", tab="cftc", signal="FLIP", chg_1w_sd=-2,
               x=dict(instrument="USDJPY", group="lev", flip="middle to bottom decile"))
    assert c._change(item, {}) is None
    assert c._change(item, {c._identity(item): dict(reason="CFTC 1w -2.0σ")}) == "CFTC 1w -2.0σ"
    assert c._change(dict(item, chg_1w_sd=-2.001), {}) == "CFTC 1w -2.0σ"


def test_cftc_three_week_move_uses_prior_dispersion_and_no_gap():
    table, chart = cot_fixture()
    m, h = table["rows"][0], chart["JPY"]
    values = [(i % 5) + 20 for i in range(156)]
    values[-3:] = [24, 25, 28]
    h["lev"] = values
    g = dict(net=28, chg=1, chg_last=1)
    from statistics import stdev
    prior = values[:-1]
    moves = [1, values[-1]-values[-3], values[-1]-values[-4]]
    # Exclude all changes crossing the reporting switch.
    largest, lag = max((d / stdev(b-a for part in (prior[:-5], prior[-5:])
                                  for a, b in zip(part, part[k:])), k)
                       for k, d in enumerate(moves, 1))
    assert lag == 3 and largest >= 2
    assert net_change(m, h, "lev", g) == ("SURGE", 1, f"CFTC 3w {largest:+.1f}σ · Wed vs Wed")
    h["d"][-3] = h["d"][-4]
    assert net_change(m, h, "lev", g) is None


def test_sort_and_bounded_text_are_consumable_and_keep_supplements_separate(monkeypatch):
    d = edition(row("ASX200"), row("AUDUSD"), row("DXY", score=88), row("SPX", score=90), row("UNKNOWN"))
    data = dict(calendar=[event("US", "data", "US CPI", "2026-12-22"),
                          event("US", "data", "US PCE", "2026-12-24"),
                          event("AU", what="RBA")], seasonality={}, trend={})
    peers = [row("AU10Y", -1, 52, signal="DROP")]
    report = c.build(d, data, peers, history=history)
    assert report["desk_checked"] == 5 and report["additional_changes"] == 1
    assert [r["id"] for r in report["rows"]] == ["AUDUSD", "AU10Y", "ASX200", "SPX", "DXY"]
    assert [r["desk_rank"] for r in report["rows"]] == [2, None, 1, 4, 3]
    report["rows"] *= 25
    body = c.render(report)
    assert len(body) <= 3000 and 1 < len(body.splitlines()) <= 21
    assert "with meeting -0.4σ 7↑ 15↓ n 22 vs without 0.0σ n 41 vs base +0.1σ n 413" in body
    assert "with data thin n 19" in body
    monkeypatch.setattr(deskpack, "get", lambda *a, **kw: body)
    assert deskpack.potential_section(NOW).splitlines()[1:] == body.splitlines()[1:]
    assert "STALE" in deskpack.potential_section(NOW + timedelta(hours=20, seconds=1))
