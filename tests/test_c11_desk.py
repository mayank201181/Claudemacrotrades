"""Desk selection and cross-reader checks using generated, dated inputs only."""
from collections import Counter
from datetime import UTC, datetime, timedelta
import json
import random
import sys

import pytest

from attention import desk
from attention.score import write_report
from scripts.deskpack import deskpack

NOW = datetime(2026, 12, 17, 6, 23, tzinfo=desk.SGT)
DAY = "2026-12-16"
H4 = desk.H4
SEED = 20261217


def row(tab, i="A", score=90.0, **kwargs):
    extra = dict(instrument=str(i), n=400, stale_after=(NOW + timedelta(days=1)).isoformat())
    obs = DAY
    if tab == H4:
        tab = "technicals"
        extra.update(frame="H4", bar_end_utc="2026-12-16T22:00:00Z")
    elif tab == "technicals":
        extra["frame"] = "D"
    elif tab == "cftc":
        obs = "2026-12-14"
    item = dict(tab=tab, id=str(i), label=f"{i} · sample", reason="p99 vs 400 earlier readings",
                signal="EXTREME HIGH", score=score, obs_date=obs, stale=False, age=0, pctl=99,
                z=3.1, chg_1w_sd=None, chg_1m_sd=-0.3, x=extra)
    return {**item, **kwargs}


def source(*rows, built=NOW, **kw):
    return dict(rows=list(rows), count=len(rows), built_at=built.isoformat(),
                as_of=str(built.astimezone(desk.SGT).date()), **kw)


def hybrid():
    a = dict(a="A", b="B", adir="up", bdir="down", cohort="1Y", end=DAY, tenor=21,
             score=95.1, signal="joint_surge", why="Joint +10 pp", pj=99, px=89, dj=0.10, dex=0.06,
             win=126, neff=12, zj=3, zx=2)
    return dict(cohort="1Y", rows=[a], as_of=DAY)


def test_normalization_aliases_contracts_and_unrelated_proxies():
    for a, b in (("N225", "NKY"), ("TAIEX", "TWSE"), ("HenryHub", "NATGAS"),
                 ("BOND", "US30Y"), ("US 2s10s", "US2Y10Y"), ("ASX200", "AS51"),
                 ("HeatOil", "ULSD"), ("IBOV", "BOVESPA"), ("Gasoline", "RBOB"),
                 ("UST2 fut", "UST2Y"), ("MEXBOL", "MXX"), ("DJIA", "DJI"),
                 ("US2Y__N225", "NKY__UST2Y")):
        assert desk.canonical(a) == desk.canonical(b)
    distinct = ("XAU", "GOLD", "GLD", "US2Y", "US2Y__NKY", "US2Y10Y", "XX|trade", "XX|cpi")
    assert len({desk.canonical(s) for s in distinct}) == len(distinct)
    docs = {"scanner": source(row("scanner", "B__A"), row("scanner", "N225", 75)),
            "trend": source(row("trend", "NKY", 85)), "hybrid": hybrid(),
            "moves": source(row("moves", "N225", 82), row("moves", "A"))}
    pair, single, nky = desk.build(docs, NOW)["rows"]
    assert pair["id"] == "A__B" and pair["also_flagged_by"] == ["scanner"] and pair["pctl"] == 99
    assert single["id"] == "A" and nky["id"] == "NKY" and nky["also_flagged_by"] == ["moves", "scanner"]


def test_one_technicals_strip_and_cap_after_dedup():
    docs = {
        "technicals": source(*(row("technicals", i, 100-i/2) for i in range(50))),
        H4: source(row(H4, 2, 99.5), row(H4, 60, 30)),
        "trend": source(row("trend", 4, 99.2), row("trend", 60, 28)),
        "scanner": source(*(row("scanner", i, 94-i/2) for i in range(61, 81))),
        "moves": source(*(row("moves", i, 69.5-i/4) for i in range(81, 86))),
    }
    result = desk.build(docs, NOW)
    rows, ids = result["rows"], [r["id"] for r in result["rows"]]
    assert ids[:4] == ["0", "1", "2", "4"] and rows[2]["x"]["frame"] == "H4"
    assert rows[3]["tab"] == "trend" and rows[3]["also_flagged_by"] == ["technicals"]
    assert len(ids) == len(set(ids)) == 47  # 20 Technicals (capped) + 2 Trend + 20 scanner + 5 moves
    head = Counter(r["tab"] for r in rows[:desk.DIGEST])
    assert head["technicals"] == desk.DIGEST * 2 // 5 and max(head.values()) == head["technicals"]
    assert Counter(r["tab"] for r in rows)["technicals"] == desk.TOP * 2 // 5
    # H4 #60 misses Technicals' combined shortlist, so it cannot defeat Trend #60.
    assert next(r for r in rows if r["id"] == "60")["tab"] == "trend"
    assert result["count"] == len(rows)


def test_cutoffs_expiry_delayed_report_and_h4_weekend():
    cftc = source(row("cftc"))
    next_release = datetime(2026, 12, 18, 20, 30, tzinfo=UTC)
    assert desk.build({"cftc": cftc}, next_release - timedelta(seconds=1))["count"] == 1
    with pytest.raises(ValueError):
        desk.build({"cftc": cftc}, next_release)
    for tab in ("technicals", H4, "trend", "analogs"):
        alert = row(tab)
        alert["x"]["stale_after"] = (NOW + timedelta(seconds=30)).isoformat()
        assert desk.build({tab: source(alert)}, NOW)["count"] == 1
        with pytest.raises(ValueError):
            desk.build({tab: source(alert)}, NOW + timedelta(seconds=30))
    intraday = source(row(H4))
    assert desk.build({H4: intraday}, NOW + timedelta(hours=3))["count"] == 1
    with pytest.raises(ValueError):
        desk.build({H4: intraday}, NOW + timedelta(hours=3, seconds=1))
    fri = datetime(2026, 12, 18, 23, tzinfo=UTC)
    last = row(H4, obs_date="2026-12-18")
    last["x"].update(bar_end_utc="2026-12-18T22:00:00Z", stale_after="2026-12-21T02:00:00Z")
    assert desk.build({H4: source(last, built=fri)}, fri + timedelta(hours=24))["count"] == 1
    for tab in ("scanner", "moves"):
        with pytest.raises(ValueError):
            desk.build({tab: source(row(tab))}, NOW + timedelta(hours=21))
    with pytest.raises(ValueError):
        desk.build({"hybrid": hybrid()}, NOW + timedelta(hours=24))
    with pytest.raises(ValueError):
        desk.build({"trend": source(row("trend"), built=NOW - timedelta(hours=31))}, NOW)


def test_countries_take_no_seat_and_flag_no_market():
    """Owner 22 Dec 2026: the desk list is for traded markets; Countries keeps its own tab and strip."""
    docs = {"countries": source(row("countries", "A", 100), row("countries", "ONLY", 99)), "trend": source(row("trend", "A", 80))}
    peers = []
    d = desk.build(docs, NOW, peer_rows=peers)
    assert [(r["tab"], r["id"], r["also_flagged_by"]) for r in d["rows"]] == [("trend", "A", [])]
    assert "countries" not in d["sources"] and "countries" not in {r["tab"] for r in peers}
    assert "Countries" not in desk.render(d) and "countries" not in desk.render(d)
    with pytest.raises(ValueError):
        desk.build({"countries": docs["countries"]}, NOW)


def test_analogs_that_disagree_stay_on_their_own_tab():
    """Owner 26 Dec 2026: an analog earns a place on the desk list when its past paths agree."""
    apart, agree, near, none = (row("analogs", i, s) for i, s in (("HYG", 99.5), ("CAC", 88), ("EIS", 75), ("KRE", 76)))
    apart["x"]["metric"], near["x"]["metric"], none["x"]["metric"] = "dispersion", "distance", "distance"
    near.update(pctl=1.9, signal="EXTREME LOW")  # a closer match than usual. KRE keeps p99: nothing in the past fits
    apart["chg_1w_sd"] = 3.9
    agree["x"].update(metric="agreement", up=5, usual=60.4)
    peers, change = [], {**apart, "id": "OSX"}
    d = desk.build({"analogs": {**source(apart, agree, near, none), "extra_changes": []}}, NOW, peer_rows=peers)
    assert [r["id"] for r in d["rows"]] == ["CAC", "EIS"] == [r["id"] for r in peers]
    assert d["rows"][0]["x"]["up"] == 5 and d["rows"][0]["x"]["usual"] == 60.4
    assert list(desk._changes("analogs", dict(count=9, extra_changes=[change]), [], NOW.date(), NOW, NOW)) == []


def test_invalid_or_missing_inputs_are_isolated_and_reported(monkeypatch):
    bar = row(H4)
    bar["x"]["bar_end_utc"] = (NOW + timedelta(minutes=1)).isoformat()
    bad = [row("trend", i, **kw) for i, kw in enumerate((
        {"label": "bad\nline"}, {"obs_date": "2030-01-01"}, {"score": True}, {"score": float("nan")},
        {"pctl": 120}, {"stale": "False"}, {"z": float("inf")}, {"x": None}))]
    clean = row("trend", "ok", link="javascript:bad")
    clean["x"]["history"] = [123]
    docs = {"trend": source(*bad, row("trend", "stale", stale=True), clean),
            "scanner": source(row("scanner"), built=NOW + timedelta(seconds=1)),
            "vol": source(row("cftc")), "cftc": {}, H4: source(bar),
            "moves": source(row("moves"), built=NOW.replace(tzinfo=UTC)), "hybrid": hybrid()}
    d = desk.build(docs, NOW)
    assert d["sources"]["trend"]["invalid"] == len(bad)
    assert d["sources"][H4]["state"] == "invalid"
    assert d["sources"]["analogs"]["state"] == "missing"
    assert {r["id"] for r in d["rows"]} == {"ok", "A__B"}
    text = desk.render(d)
    assert "omitted" in text and "analogs" in text and "joint p99" in text
    assert "javascript" not in json.dumps(d) and "history" not in json.dumps(d)
    monkeypatch.setattr(deskpack, "get", lambda *a, **k: text)
    section = deskpack.attention_section(NOW)
    assert "omitted" in section and text.splitlines()[1:] == section.splitlines()[1:]
    with pytest.raises(ValueError):
        desk.build({}, NOW)
    assert desk.build({"trend": source()}, NOW)["rows"] == []


def test_cli_offline_and_deterministic_ties(tmp_path, monkeypatch):
    mirror, out = tmp_path / "in", tmp_path / "out"
    write_report(mirror / "moves/attention.json", source(row("moves")))
    write_report(mirror / "trend/attention.json", source(row("trend")))
    write_report(mirror / "hybrid/evolving/attention/1Y.json", hybrid())
    write_report(mirror / "analogs/attention.json", {"bad": "x" * desk.MAX_BYTES})
    monkeypatch.setattr(desk, "urlopen", lambda *a, **kw: pytest.fail("offline only"))
    monkeypatch.setattr(sys, "argv", ["desk", "--root", str(mirror), "--out", str(out), "--now", NOW.isoformat()])
    desk.main()
    d = json.loads((out / "desk_attention.json").read_text())
    assert [r["tab"] for r in d["rows"]] == ["hybrid", "moves"]
    assert "also flagged by Trend" in (out / "desk_attention.txt").read_text()
    assert {p.name for p in out.iterdir()} == {
        "desk_attention.json", "desk_attention.txt", "potential_trades.json", "potential_trades.txt"}
    assert json.loads((out / "potential_trades.json").read_text())["built_at"] == d["built_at"]


def test_bounded_text_and_ranking_on_shuffled_long_inputs(monkeypatch):
    rng = random.Random(SEED)
    for _ in range(100):
        docs = {}
        for tab in desk.SOURCES:
            if tab == "hybrid":
                continue
            sample = rng.sample(range(40), 25)
            docs[tab] = source(*(row(tab, i, rng.randint(1, 100), label="x"*480, reason="σ"*500) for i in sample))
        d = desk.build(docs, NOW)
        rows = d["rows"]
        assert len({r["id"] for r in rows}) == len(rows) <= desk.TOP
        assert max(Counter(r["tab"] for r in rows[:desk.DIGEST]).values()) <= desk.DIGEST * 2 // 5
        assert max(Counter(r["tab"] for r in rows).values()) <= desk.TOP * 2 // 5
        for part in (rows[:desk.DIGEST], rows[desk.DIGEST:]):
            assert part == sorted(part, key=lambda r: -r["score"])
        text = desk.render(d)
        assert len(text) <= desk.BUDGET and len(text.splitlines()) == min(len(rows), desk.DIGEST) + 1
        monkeypatch.setattr(deskpack, "get", lambda *a, **kw: text)
        assert deskpack.attention_section(NOW).splitlines()[1:] == text.splitlines()[1:]
        for doc in docs.values():
            rng.shuffle(doc["rows"])
        assert desk.build(docs, NOW) == d


def test_partial_http_read_does_not_abort_other_feeds(monkeypatch):
    from http.client import IncompleteRead

    def fetch(source, root, feeds):
        if source == "analogs":
            raise IncompleteRead(b"interrupted")
        if source == "trend":
            return source_report
        return None

    source_report = source(row("trend"))
    monkeypatch.setattr(desk, "read", fetch)
    monkeypatch.setattr(desk.time, "sleep", lambda seconds: None)
    collected = desk.collect()
    assert collected["trend"] == source_report and collected["analogs"] is None
    assert desk.build(collected, NOW)["rows"][0]["tab"] == "trend"


def test_desk_hybrid_keeps_only_correl_driven_rows():
    """Owner's card 17 Dec 2026: leg-driven joint surges stay on the Hybrid tab, not in the desk top 10."""
    from attention.hybrid import correl_driven
    assert not correl_driven({"signal": "joint_surge", "dj": 0.55, "dex": -0.03})
    assert correl_driven({"signal": "joint_surge", "dj": 0.30, "dex": 0.20})
    assert correl_driven({"signal": "rho_flip", "dj": 0.30, "dex": 0.0})
    assert not correl_driven({"signal": "joint_surge"})


def test_desk_ties_break_on_move_size():
    from attention.desk import _size
    small = {"z": 1.0, "chg_1w_sd": 2.0, "chg_1m_sd": None, "x": {}}
    big = {"z": None, "chg_1w_sd": -5.9, "chg_1m_sd": 1.0, "x": {"z_plain": 3.0}}
    assert _size(big) > _size(small) and _size({"z": None, "chg_1w_sd": None, "chg_1m_sd": None, "x": {}}) == 0


def test_each_tab_keeps_two_seats_in_the_top_twenty():
    docs = {
        "technicals": source(*(row("technicals", f"T{i}", 100 - i/4) for i in range(30))),
        "analogs": source(*(row("analogs", f"C{i}", 99 - i/4) for i in range(30))),
        "cftc": source(row("cftc", "F1", 40), row("cftc", "F2", 30), row("cftc", "F3", 20)),
        "trend": source(row("trend", "R1", 10)),
    }
    rows = desk.build(docs, NOW)["rows"]
    top = rows[:desk.DIGEST]
    assert {"F1", "F2", "R1"} <= {r["id"] for r in top}
    assert not any(r["floor"] for r in top if r["tab"] in ("technicals", "analogs"))
    assert top == sorted(top, key=lambda r: -r["score"])
    assert Counter(r["tab"] for r in top) == {"technicals": 8, "analogs": 8, "cftc": 3, "trend": 1}
    assert [r["id"] for r in top if r["floor"]] == ["F1", "F2", "R1"]
    assert "tab floor" in desk.render(desk.build(docs, NOW))
