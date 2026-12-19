"""Exercise the actual stand-alone entry points on generated histories."""
import datetime as dt
import json
import math
from statistics import stdev
from types import SimpleNamespace

import pytest

from attention.feeds import extremes, moves
from scripts.angle_sweep import moves as sweep
from scripts.scanner import scanner

NOW = dt.datetime(2026, 12, 17, 6, 15, tzinfo=scanner.SGT)
OBS = NOW.date() - dt.timedelta(1)
FIELDS = set("tab id label signal score pctl z chg_1w_sd chg_1m_sd obs_date age stale reason link x".split())


def dates(n, end=OBS, step=1):
    return [(end - dt.timedelta((n-i-1)*step)).isoformat() for i in range(n)]


def validate(file, tab):
    doc = json.loads(file.read_text())
    assert doc["as_of"] == NOW.date().isoformat() and doc["count"] >= 1
    for r in doc["rows"]:
        assert set(r) == FIELDS and r["tab"] == tab
        assert r["signal"] and r["reason"] and r["x"]["n"] > 20
        assert not {"close", "price", "net", "coverage", "notes", "chgs", "hist"} & r["x"].keys()
    return doc["rows"]


def test_scanner_does_not_change_default_files(tmp_path, monkeypatch):
    def bars():
        for i, day in enumerate(dates(440)):
            v = 100 + math.sin(i) + max(0, i-418)
            yield day, v, v+1, v-1
    data = {"Example": dict(rows=list(bars()), kind="px", group="Test")}
    monkeypatch.setattr(scanner, "now_ts", NOW.timestamp)
    monkeypatch.setattr(scanner, "load_history", lambda *a: data)
    monkeypatch.setattr(scanner, "cftc_fetch_cached", lambda *a: {})
    target = tmp_path / "attention.json"
    scanner.build(str(tmp_path), False)
    original = {p: p.read_bytes() for p in tmp_path.iterdir()}
    assert set(p.name for p in original) == {"flags_history.csv", "extremes_latest.md"}
    scanner.build(str(tmp_path), False, target)
    assert all(p.read_bytes() == expected for p, expected in original.items())
    r, = validate(target, "scanner")
    assert r["id"] == "Example" and r["obs_date"] == str(OBS) and not r["stale"]
    assert r["x"]["study"] in ("RSI", "STRETCH", "Z20")


def test_pair_and_unreleased_or_stale_cot():
    label = "A vs B"
    samples = {(label, "PAIR_DIV"): (dates(251), list(range(251)))}
    flags = [dict(asset=label, signal="PAIR_DIV", dir=1, verdict="THIN")]
    reports = [dict(label="group", px="C", asof="2026-12-14", net=159, flag=1)]
    days = dates(159, dt.date(2026, 12, 8), 7) + ["2026-12-14"]
    samples["group", "CFTC"] = days, list(range(160)), {d: [i, 200] for i, d in enumerate(days)}
    before = dt.datetime(2026, 12, 16, 20, 29, tzinfo=dt.timezone.utc)
    assert extremes([], reports, samples, before)["rows"] == []
    by_id = {r["id"]: r for r in extremes(flags, reports, samples, NOW)["rows"]}
    assert set(by_id) == {"A__B", "C"}
    assert not by_id["C"]["stale"] and by_id["C"]["age"] == 3
    assert all(r["stale"] for r in extremes(flags, reports, samples, NOW+dt.timedelta(days=4))["rows"])


def test_cot_matches_weekly_tab_and_preserves_default_event_filter(monkeypatch):
    days = dates(159, dt.date(2026, 12, 8), 7) + ["2026-12-14", "2026-12-16", "2026-12-21"]
    nets = [i * 31 % 83 for i in range(159)] + [35, 15, 100]
    raw = {d: [v, 200] for d, v in zip(days, nets)}
    monkeypatch.setattr(scanner, "CFTC", [("group", "test", "code", "kind", "C", 1)])
    cache, samples = {"test:code:kind": raw}, {}
    reports = scanner.cftc_scan(cache, {}, samples)
    assert reports == scanner.cftc_scan(cache, {})
    row, = extremes([], reports, samples, NOW + dt.timedelta(days=7))["rows"]
    prior = nets[:-3][-154:]  # Tuesdays only, leaving out the transition.
    assert row["x"]["n"] == 155 and row["x"]["week_from"] == days[-3]
    assert row["chg_1w_sd"] == round(65 / stdev(b - a for a, b in zip(prior, prior[1:])), 3)
    assert row["chg_1m_sd"] is None and row["x"]["month_from"] is None
    assert "Mon vs Mon" in row["reason"]
    del raw[days[-3]]  # A Wednesday cannot stand in for a missing Monday.
    unmatched, = extremes([], scanner.cftc_scan(cache, {}, samples), samples, NOW + dt.timedelta(days=7))["rows"]
    assert unmatched["chg_1w_sd"] is None and unmatched["x"]["week_from"] is None
    del raw[days[-10]]
    assert not extremes([], scanner.cftc_scan(cache, {}, samples), samples, NOW + dt.timedelta(days=7))["rows"]


def test_moves_preserves_legacy_output_and_skips_unverified_rows(tmp_path, monkeypatch, capsys):
    now = dt.datetime.now(sweep.SGT)
    end = now.date() - dt.timedelta(days=1)
    bars = [(d, 50 + math.sin(i) + (12 if i == 79 else 0)) for i, d in enumerate(dates(80, end))]
    monkeypatch.setattr(sweep, "daily", lambda symbol: (bars, str(end)))
    monkeypatch.setattr(sweep, "EXTRA", [("Confirmed", "T1", "test")])
    snapshot = tmp_path / "closes.txt"
    latest = dict(built=now.isoformat(), rows=[dict(label="Mismatch", source="T2", session=str(end),
                                                   check="MISMATCH", chg_1d=400)])
    snapshot.write_text(json.dumps(latest))
    args = SimpleNamespace(closes=snapshot, out=tmp_path / "moves.json")
    sweep.rank(args)
    legacy, output = json.loads(args.out.read_text()), capsys.readouterr().out
    args.attention_out = tmp_path / "attention.json"
    sweep.rank(args)
    repeated = json.loads(args.out.read_text())
    for doc in (legacy, repeated):
        del doc["built"]
    assert legacy == repeated and capsys.readouterr().out == output
    r, = json.loads(args.attention_out.read_text())["rows"]
    assert r["id"] == "Confirmed" and r["x"]["n"] == 60 and r["signal"] == "SURGE"
    assert r["x"]["move_z"] == round(legacy["big"][0]["z"], 3)
    assert "Mismatch" not in args.attention_out.read_text() and set(r) == FIELDS


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_fx_moves_need_completed_session_and_fresh_source(offset):
    obs = OBS + dt.timedelta(days=offset)
    r = dict(label="Pair", session=str(obs), citable=True, src="closes_latest", sym="XX=X", z=2.4, chg=12)
    history = {"Pair": list(zip(dates(61, obs)[:-1], range(60)))}
    def read(ref, threshold=1.5):
        return moves([r], history, NOW, ref.isoformat(), threshold)["rows"]
    assert bool(read(NOW)) == (offset == 0)
    assert not read(NOW-dt.timedelta(hours=21)) and not read(NOW+dt.timedelta(seconds=30))
    assert not read(NOW, 3)


@pytest.mark.parametrize("primary,basis", [(True, "fx60"), (False, "fxday")])
def test_public_flags_exclude_proxy_and_unverified_cache(tmp_path, monkeypatch, primary, basis):
    # The legacy daily scanner can show a proxy with a fallback note. The
    # derived file cannot establish an identical index or an hourly FX cut.
    def bars():
        for i, d in enumerate(dates(440)):
            v = 100 + math.sin(i) + max(0, i-418)
            yield d, v, v+1, v-1

    def get(symbol, period):
        if not primary and symbol == "000300.SS":
            raise OSError
        return list(bars())

    monkeypatch.setattr(scanner, "ASSETS", [s for s in scanner.ASSETS if s[0] in ("EURUSD", "CSI300")])
    monkeypatch.setattr(scanner.time, "sleep", lambda n: None)
    monkeypatch.setattr(scanner, "now_ts", NOW.timestamp)
    monkeypatch.setattr(scanner, "yahoo_bars", get)
    monkeypatch.setattr(scanner, "fx_bars", lambda *a: (list(bars()), basis))
    monkeypatch.setattr(scanner, "merge", lambda old, new: new)
    monkeypatch.setattr(scanner, "cftc_fetch", lambda *a: {})
    result = tmp_path / "alerts.json"
    scanner.build(str(tmp_path), True, result)
    assert {r["id"] for r in json.loads(result.read_bytes())["rows"]} == (
        {"EURUSD", "CSI300"} if primary else set())
    original = (tmp_path / "extremes_latest.md").read_text()
    assert "EURUSD" in original and "CSI300" in original
    scanner.build(str(tmp_path), False, result)
    assert json.loads(result.read_bytes())["count"] == 0
