"""Below-cutoff C14 rows must never displace a C11 seat or bypass publication guards."""
from datetime import datetime, timedelta
import json

import pytest

from attention import catalysts, desk
from attention.score import TOP, report
from technicals import attention as technicals


NOW = datetime.fromisoformat("2026-12-18T06:30:00+08:00")
OBS = "2026-12-17"


def item(name, score=88, *, tab="trend", move=None, signal="EXTREME HIGH", stale=False):
    return dict(tab=tab, id=name, label=name, signal=signal, score=score, obs_date=OBS,
                reason="Outside recent range", pctl=99, age=0, stale=stale, z=None,
                chg_1w_sd=move, chg_1m_sd=None, link=None,
                x=dict(instrument=name, metric="momentum", direction=1,
                       stale_after=(NOW + timedelta(hours=1)).isoformat()))


def publish(*more):
    rows = [item(f"sample_{i}") for i in range(TOP)]
    return report(rows + list(more), NOW.date(), built_at=NOW.isoformat())


def test_changes_after_the_fiftieth_winner_reach_only_the_catalyst_scan():
    doc = publish(item("USDJPY", 45, move=-2), item("EURUSD", 44, signal="DROP"),
                  item("sample_1", 31, signal="SURGE"), item("AUDUSD", 43, move=1.999),
                  item("GBPUSD", 42, signal="FLIP", stale=True))
    assert doc["count"] == 54 and len(doc["rows"]) == TOP
    assert [r["id"] for r in doc["extra_changes"]] == ["USDJPY", "EURUSD"]
    assert not any("fwd" in row for row in doc["extra_changes"])
    peers = []
    ranked = desk.build({"trend": doc}, NOW, peer_rows=peers)
    assert ranked == desk.build({"trend": {k: v for k, v in doc.items() if k != "extra_changes"}}, NOW)
    assert len(peers) == TOP + 2
    event = dict(country="JP", kind="meeting", what="BoJ", when="2026-12-21")
    inputs = dict(calendar=[event], seasonality={}, trend={})
    tagged = catalysts.build(ranked, inputs, peers, history=None)
    assert tagged["additional_changes"] == 2
    row, = tagged["rows"]
    assert row["id"] == "USDJPY" and row["desk_rank"] is None
    assert [chip["kind"] for chip in row["catalysts"]] == ["meeting", "change"]


def test_expired_duplicate_invalid_or_oversized_extras_cannot_spoil_the_desk():
    doc = publish(*[item(f"extra_{i}", 32, move=2) for i in range(6)])
    rows = doc["extra_changes"]
    rows[0]["x"]["stale_after"] = NOW.isoformat()
    rows[1]["id"] = doc["rows"][0]["id"]
    rows[2]["chg_1w_sd"] = "2"
    rows[3]["stale"] = True
    rows[4]["chg_1w_sd"] = 0
    expected = desk.build({"trend": doc}, NOW)
    for extras, n in ((rows, 1), (rows * 2, 0), ("invalid", 0)):
        peers = []
        candidate = dict(doc, extra_changes=extras)
        assert desk.build({"trend": candidate}, NOW, peer_rows=peers) == expected
        assert len(peers) == TOP + n
        if n:
            assert peers[-1]["id"] == "extra_5"


def test_hybrid_changes_past_the_balanced_shortlist_respect_desk_filters():
    def pair(name, **more):
        row = dict(a="EURUSD", b=name, adir="up", bdir="down", cohort="1Y", end=OBS,
                   tenor=21, score=92, signal="joint_drop", why="Joint change", pj=99, px=89,
                   dj=-.1, dex=-.06, win=126, neff=12, zj=3, zx=2)
        return {**row, **more}
    doc = dict(cohort="1Y", as_of=OBS, rows=[
        pair("A"), pair("B"), pair("C"), pair("D", dex=0), pair("E", bc="vol"), pair("F", related=True)])
    peers = []
    ranked = desk.build({"hybrid": doc}, NOW, peer_rows=peers)
    assert [r["x"]["b"] for r in ranked["rows"]] == ["A", "B"]
    assert [r["x"]["b"] for r in peers] == ["A", "B", "C"]


def test_technicals_checks_supplementary_expiries_identity_and_public_fields(tmp_path, monkeypatch):
    deadline = (NOW + timedelta(hours=1)).isoformat()
    monkeypatch.setattr(technicals, "_expiry", lambda asset, frame, stamp: deadline)
    scanner = technicals.Scanner()
    assets = []
    for i in range(TOP + 1):
        name = f"ITEM{i}"
        row = item(name, 85-i, tab="technicals", move=2)
        row.update(link="?view=technicals",
                   x=dict(instrument=name, study="rsi", frame="D", n=260, z_plain=2, magnitude=.5,
                          significance=.5, rarity=1, depth=1, tails=1, families=1, eligible=10, event=None,
                          hits=None, state_only=False, direction=1))
        row["label"], row["reason"] = technicals._explain(row)
        scanner.rows.append(row)
        assets.append(dict(id=name, daily=OBS, status="fresh", sessions_behind=0))
    source = dict(build_id="sample", snapshot_utc=NOW.isoformat(), assets=assets)
    scanner.publish(tmp_path, source)
    doc = json.loads((tmp_path / "attention.json").read_bytes())
    extra, = doc["extra_changes"]
    technicals.audit(doc, source)
    assert extra["id"] == f"ITEM{TOP}" and extra["x"]["stale_after"] == deadline
    extra["x"]["private"] = 1
    with pytest.raises(ValueError):
        technicals.audit(doc, source)
    del extra["x"]["private"]
    extra["id"] = doc["rows"][0]["id"]
    with pytest.raises(ValueError, match="supplementary"):
        technicals.audit(doc, source)
