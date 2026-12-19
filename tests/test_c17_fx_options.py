"""Generated Vol reports. Dates come from the checked issuer calendar."""
from copy import deepcopy
from datetime import date, datetime, time, timedelta, timezone
import json
from math import sqrt

import numpy as np
import pandas as pd
import pytest

from vol import audit, daily, dtcc, engine, fx_options as fx, sources
from vol.print_mix import PrintMix

SEED = 20261219
DAY = timedelta(days=1)
WEEK = 7 * DAY
CUT = date.fromisoformat("2027-03-15")  # week containing the three decisions in 032
KNOWN = CUT + DAY
UTC = timezone.utc
PAIR = "USDJPY"
META = [dict(symbol=PAIR, asset_class="fx", stale=False)]


def sample(jump=.5, rr=1., bf=.25, n=3, basis=1, ndo=0, dte=7):
    # σ(T)² = b + J²/T, with J in percent of spot. Wing levels in annual vol points.
    short = sqrt(64 + jump**2 * 365 / dte)
    long = sqrt(64 + jump**2 * 365 / 28)
    atm = [[short, dte, ndo, basis, .5], [long, 28, ndo, basis, -.5]] * n
    wings = [[long + bf + rr/2, 28, ndo, basis, .25], [long + bf - rr/2, 28, ndo, basis, -.25]] * n
    return {PAIR: atm}, {PAIR: wings}


def put(root, stamp, samples=None, gaps=(), legacy=False, **kw):
    atm, wings = samples or sample(**kw)
    doc = dict(date=str(stamp), version=dtcc.VERSION, raw=100, spot_gaps=gaps, atm=atm)
    if not legacy:
        doc["wings"] = wings
    dtcc.gzip_json(root / "vol/dtcc/days" / f"{stamp}.json.gz", doc)


def build(root, end=CUT, known=KNOWN, meta=META, now=None):
    mix = PrintMix(root/"vol", [], str(end), str(known), dtcc.configure())
    doc = fx.build(mix, meta, now)
    compare = dict(due_date=mix.due, report_date=mix.report)
    symbols = {m["symbol"] for m in meta}
    audit.options(doc, compare, symbols)
    audit.options(fx.digest(doc), compare, symbols, compact=True)
    return doc


def metrics(doc):
    return {r["metric"]: r for r in doc["smile"]}


def test_checked_decision_calendar_and_no_rollover_guess():
    calendar = fx.calendar()
    next_year = [r for r in calendar if r["date"].startswith("2027")]
    assert len(next_year) == 35
    assert all(r["timing"] == "date_only" for r in next_year if r["name"] == "BoJ")
    assert not any(r["name"] == "FOMC" and r["date"].startswith("2027-10") for r in next_year)
    assert next(r for r in next_year if r["name"] == "US CPI")["cutoff_utc"] == "2027-01-13T13:30:00+00:00"
    assert fx.schedule(CUT)[0] == "verified"
    assert [r["name"] for r in fx.schedule(CUT)[1]] == ["FOMC", "BoJ", "ECB"]
    assert fx.schedule(date(2028, 1, 2)) == ("unsupported", [], [])
    assert fx.schedule(date(2026, 12, 18)) == ("verified", [], [])


def test_actual_solution_sign_units_joint_events_and_strict_history(tmp_path):
    for i in range(1, 21):
        put(tmp_path, CUT - WEEK*i, jump=.25, rr=-1, bf=.5)
    put(tmp_path, CUT, jump=.5, rr=1, bf=-.25)
    put(tmp_path, CUT + WEEK, jump=2, rr=3, bf=-1)
    doc = build(tmp_path)
    rr, bf = (metrics(doc)[k] for k in ("rr", "bf"))
    assert doc["history_days"] == 21 and doc["week_days"] == 1
    assert (rr["value"], rr["n"], rr["prior_n"], rr["p"], rr["change"]) == (1, 3, 20, 100, 2)
    assert (bf["value"], bf["n_atm"], bf["p"], bf["change"]) == (-.25, 3, 0, -.75)
    move, = doc["moves"]
    assert (move["events"], move["week_n"], move["month_n"]) == (["FOMC", "BoJ"], 3, 3)
    assert move["value"] == pytest.approx(.5, abs=1e-8) and move["p"] == 100 and move["prior_n"] == 20
    assert move["change"] == pytest.approx(.25)
    assert doc["report_date"] == str(CUT) and move["date"] == str(CUT)
    assert not build(tmp_path, known=CUT)["smile"]
    with pytest.raises(ValueError, match="Unpublished"):
        build(tmp_path, now=datetime.combine(CUT, time(23, 59), UTC))


def test_ties_and_week_change_fallback_including_real_zero(tmp_path):
    put(tmp_path, CUT, jump=0, rr=0, bf=0)
    doc = build(tmp_path)
    assert all(r["state"] == "history" and r["value"] is None for r in doc["moves"] + doc["smile"])
    put(tmp_path, CUT-WEEK, jump=0, rr=0, bf=0)
    doc = build(tmp_path)
    assert all(r["value"] == r["change"] == 0 and r["p"] is None for r in doc["moves"] + doc["smile"])
    for i in range(2, 21):
        put(tmp_path, CUT-WEEK*i, jump=0, rr=0, bf=0)
    doc = build(tmp_path)
    assert all(r["p"] == 50 and r["prior_n"] == 20 for r in doc["moves"] + doc["smile"])


@pytest.mark.parametrize("fault", ["expiry", "product", "basis", "day", "delta", "unmatched_weight", "no_centre"])
def test_exact_matched_print_counts_and_no_crossing_strata(tmp_path, fault):
    put(tmp_path, CUT-WEEK)
    atm, wings = sample()
    if fault in ("expiry", "product", "basis", "delta"):
        col, value = {"expiry": (1, 29), "product": (2, 1), "basis": (3, 0), "delta": (4, -.31)}[fault]
        wings[PAIR] = [list(x) for x in wings[PAIR]]
        wings[PAIR][1][col] = value
    if fault == "day":
        put(tmp_path, CUT - 3*DAY, (atm, {PAIR: wings[PAIR][1::2]}))
        wings[PAIR] = wings[PAIR][::2]
    if fault == "no_centre":
        atm[PAIR] = [[v, d+1, a, b, c] for v, d, a, b, c in atm[PAIR]]
    if fault == "unmatched_weight":
        # 6 calls and 6 puts overall but only one pair at each expiry.
        wings[PAIR] = ([wings[PAIR][0]]*5 + [wings[PAIR][1]]
                       + [[v, d+1, a, b, c] for v, d, a, b, c in [wings[PAIR][0]]+[wings[PAIR][1]]*5])
    put(tmp_path, CUT, (atm, wings))
    rows = metrics(build(tmp_path))
    if fault == "day":
        assert rows == {}
    elif fault == "no_centre":
        assert "bf" not in rows and rows["rr"]["value"] == 1
    else:
        assert rows["rr"]["n"] == 2
        assert all(r["state"] == "thin" and r["value"] is None for r in rows.values())


def test_weighted_week_needs_latest_contribution_excludes_prior_window(tmp_path):
    put(tmp_path, CUT - WEEK, rr=.5)
    put(tmp_path, CUT - 4*DAY, rr=-.5, n=2)
    put(tmp_path, CUT, rr=4, n=1)
    rows = metrics(build(tmp_path))
    assert (rows["rr"]["n"], rows["rr"]["value"], rows["rr"]["change"]) == (3, -.5, -1)
    assert rows["rr"]["start"] == str(CUT - 4*DAY)
    put(tmp_path, CUT, (sample()[0], {}))
    assert not metrics(build(tmp_path))


@pytest.mark.parametrize("short,long,reason", [(7,9,"negative"), (20,8,"inverted")])
def test_no_negative_square_root_or_negative_forward_variance(tmp_path, short, long, reason):
    put(tmp_path, CUT-WEEK)
    put(tmp_path, CUT, ({PAIR: [[short, 7, 0, 1, .51], [long, 28, 0, 1, -.5]] * 3}, {}))
    event, = build(tmp_path)["moves"]
    assert event["state"] == reason and event["value"] is event["change"] is event["p"] is None


def test_event_requires_both_matching_buckets_beyond_event_and_before_release(tmp_path):
    put(tmp_path, CUT-WEEK)
    for dte in (3, 7):
        atm, wings = sample(dte=dte)
        if dte == 7:
            atm[PAIR] = [[v, d, ndo, int(d == 7), delta] for v, d, ndo, _, delta in atm[PAIR]]
        put(tmp_path, CUT, (atm, wings))
        events = build(tmp_path)["moves"]
        assert events and all(r["state"] == "thin" and r["value"] is None for r in events)
    put(tmp_path, CUT)
    released = min(datetime.fromisoformat(r["cutoff_utc"]) for r in fx.schedule(CUT)[1])
    assert build(tmp_path, now=released)["moves"][0]["state"] == "elapsed"
    assert build(tmp_path, now=released-timedelta(seconds=1))["moves"][0]["value"] == .5
    # A second event just outside 1W can still be inside a 10d expiry.
    pivot = CUT-5*DAY
    put(tmp_path, pivot, dte=10)
    row, = build(tmp_path, pivot, pivot+DAY)["moves"]
    assert row["events"] == ["FOMC"] and row["week_n"] == 0


@pytest.mark.parametrize("fault", ["legacy", "partial", "bad_schema", "spot_gap", "stale", "issuer_down"])
def test_bad_inputs_cannot_cross_publish(tmp_path, monkeypatch, fault):
    put(tmp_path, CUT-WEEK)
    put(tmp_path, CUT, legacy=fault == "legacy", gaps={"bad_schema": None, "spot_gap": [PAIR+"/21"]}.get(fault, []))
    if fault == "partial":
        dtcc.put_state(tmp_path/"vol/dtcc/state.json", dict(partial=[str(CUT)]))
    if fault == "issuer_down":
        monkeypatch.setattr(fx, "calendar", lambda: (_ for _ in ()).throw(OSError()))
    doc = build(tmp_path, meta=[dict(META[0], stale=fault == "stale")])
    if fault == "issuer_down":
        assert doc["calendar"] == "unverified" and metrics(doc)["rr"]["value"] == 1
    else:
        assert not doc["smile"]
    assert all(r["state"] != "ok" for r in doc["moves"])


def test_full_offline_publication_and_guards(tmp_path, monkeypatch):
    for step in range(22):
        put(tmp_path, CUT - WEEK*step, jump=.5 if not step else .25, rr=-1 if step else 1)
    dtcc.aggregate(tmp_path, str(CUT))
    root = tmp_path / "vol"
    days = pd.bdate_range(end=CUT, periods=150)
    closes = np.exp(np.random.default_rng(SEED).normal(0,.006,len(days)).cumsum())
    sources.write_bars(root, PAIR, {str(d.date()):(v,v*1.01,v*.99,v) for d,v in zip(days, closes)})
    coverage = dict(rows=len(days), ny17_rows=len(days), h10_rows=0, ny17_pct=100,
                    source_counts={'ny17-yahoo':len(days)}, first_date=str(days[0].date()),
                    last_date=str(CUT), latest_source='ny17-yahoo', h10_ranges=[])
    meta = dict(sources.spec(PAIR), status='ok', stale=False, source='ny17-yahoo', as_of=str(CUT),
                fx_history='ny17-v1', fx_coverage=coverage, first_date=coverage['first_date'], last_date=str(CUT))
    engine.dump(root/'catalog.json', [meta])
    monkeypatch.setattr(sources, "fx_universe", lambda: {PAIR})
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.combine(KNOWN, time(), tzinfo=tz)
    monkeypatch.setattr(daily, "datetime", Clock)
    out = tmp_path/"out"
    daily.run(tmp_path, None, None, out, str(CUT), 1, offline=True)
    data = json.loads((out/"vol.json").read_bytes())
    brief = json.loads((out/"brief.json").read_bytes())
    assert data["brief"]["fx_options"] == brief["fx_options"] == fx.digest(data["fx_options"])
    assert len(data["fx_options"]["moves"]) == 1 and len(data["fx_options"]["smile"]) == 2
    for bad in ({"p": -1}, {"value": float("nan")}, {"n": 2}, {"date": str(KNOWN)},
                {"wings": [[1]]}, {"n_call": 2}, {"prior_n": 1}):
        altered = deepcopy(data)
        altered["fx_options"]["smile"][0].update(bad)
        with pytest.raises(ValueError):
            audit.catalog(altered)
    for bad in ({"week_min": 3}, {"week_n": 2}, {"events":["FOMC"]}, {"price": 1}):
        altered = deepcopy(data)
        altered["fx_options"]["moves"][0].update(bad)
        with pytest.raises(ValueError):
            audit.catalog(altered)
    data.pop("fx_options")
    data["brief"].pop("fx_options")
    monkeypatch.setattr(fx, "build", lambda *args: {"forged": "payload"})
    daily.optional_fx_options(data, None)
    assert "fx_options" not in data and "fx_options" not in data["brief"]
    audit.catalog(data)
