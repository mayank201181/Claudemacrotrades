"""C16 selection, optional waiting, downstream readers and monthly coverage."""
from datetime import UTC, datetime, timedelta
import json
import sys

import pytest

from attention import catalysts, desk, forward, morning
from attention.score import report, write_report
from research.c13 import aggregate
from scripts.bundle import bundle
from scripts.deskpack import deskpack

SEED = 20261218
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(tzinfo=UTC)
DAY = NOW.date() - timedelta(days=1)


def alert(tab, i, value):
    symbol = tab.upper() + str(i)
    x = dict(instrument=symbol, stale_after=(NOW+timedelta(hours=22)).isoformat(), n=100)
    if tab == "vol":
        x.update(kind="Vega", tenor=21, metric="iv", iv_date=str(DAY), iv_status="current", lookback="full")
    return dict(tab=tab, id=symbol, label=symbol + (" 1M Vega" if tab == "vol" else ""),
                signal="DROP", score=value, pctl=10, z=-1, chg_1w_sd=-2.1, chg_1m_sd=None,
                x=x, stale=False, obs_date=str(DAY), age=0, reason="IV at p10 vs 100 prior observations",
                link="javascript:untrusted")


def edition(*rows):
    return dict(report(rows, DAY), built_at=NOW.isoformat())


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(forward, "load_table", lambda: None)


def test_vol_best_two_floor_same_caps_and_strongest_instrument():
    docs = {tab:edition(*(alert(tab, i, 100-i/4) for i in range(30))) for tab in ("countries","trend","scanner")}
    rows = [alert("vol", i, 60 - i) for i in range(30)]
    duplicate = dict(rows[0], id="another-tenor", score=59.5)
    docs["vol"] = edition(duplicate, *rows)
    ranked = desk.build(docs, NOW)["rows"]
    seats = [r for r in ranked[:desk.DIGEST] if r["tab"] == "vol"]
    assert [r["score"] for r in seats] == [60, 59]
    assert all(r["floor"] and r["link"] == "?view=vol&sub=attention" for r in seats)
    assert all(r["id"] != duplicate["id"] for r in ranked)
    docs["vol"] = edition(*(dict(r, score=100) for r in rows))
    for item in docs["countries"]["rows"] + docs["trend"]["rows"] + docs["scanner"]["rows"]:
        item["score"] -= 10
    ranked = desk.build(docs, NOW)["rows"]
    assert sum(r["tab"] == "vol" for r in ranked[:20]) == 8
    assert sum(r["tab"] == "vol" for r in ranked) == 20


def test_only_live_completed_vol_and_no_spot_catalyst(monkeypatch):
    fresh = alert("vol", 0, 95)
    rows = [fresh]
    for i, overrides in enumerate([dict(iv_status="carried"), dict(iv_status="stale"),
                                   dict(stale_after=NOW.isoformat()), dict(lookback="5Y"),
                                   dict(iv_date=str(NOW.date()))], 1):
        item = alert("vol", i, 100)
        item["x"].update(overrides)
        rows.append(item)
    rows.append(dict(alert("vol", 8, 96), stale=True))
    d = desk.build({"vol":edition(*rows)}, NOW)
    assert [r["id"] for r in d["rows"]] == [fresh["id"]]
    assert forward.direction(fresh) == 0
    monkeypatch.setattr(catalysts, "events_for", lambda *a: pytest.fail("No directional prompt"))
    potential = catalysts.build(d, dict(calendar=[], seasonality={}, trend={}), peers=rows)
    assert not potential["rows"] and potential["additional_changes"] == 0
    with pytest.raises(ValueError):
        desk.build({"vol":edition(fresh)}, NOW+timedelta(hours=22))


def test_c13_excludes_vol_before_catalog_and_coverage_preserving_rank(tmp_path, monkeypatch):
    rows = [alert("vol", i, 100) for i in range(12)]
    native = alert("trend", 3, 85)
    for source in aggregate.SOURCES:
        file = tmp_path / (source+"-data") / aggregate.EDITION.get(source,"attention.json")
        items = {"attention": [*rows, native], "trend":[native]}.get(source, [])
        write_report(file, edition(*items))
    live = dict(aggregate.editions(tmp_path))
    assert [r["tab"] for r in live["attention"]] == ["trend"]
    assert live["attention"][0]["_desk_rank"] == len(rows) + 1
    monkeypatch.setattr(forward, "load_table", lambda: pytest.fail("Vol has no forward cells"))
    assert forward.lookup(rows[0]) is None
    assert forward.lookup(rows[0], {"as_of":str(DAY)}) is None


def test_desk_text_is_identical_in_section_b_and_bundle(tmp_path, monkeypatch):
    mirror, out = tmp_path / "inputs", tmp_path / "out"
    write_report(mirror / "vol/attention.json", edition(alert("vol", 1, 87),alert("vol", 2, 76)))
    monkeypatch.setattr(sys, "argv", ["desk","--root",str(mirror),"--out",str(out),"--now",NOW.isoformat()])
    desk.main()
    d = json.loads((out/"desk_attention.json").read_bytes())
    text = (out/"desk_attention.txt").read_text()
    assert d["sources"]["vol"]["eligible"] == 2
    assert "Vol · VOL1 1M Vega" in text and "Vol · VOL2 1M Vega" in text
    def reader(path, **kwargs):
        if path == deskpack.ATTENTION_PATH:
            return text
        raise OSError("offline")
    monkeypatch.setattr(deskpack, "get", reader)
    section = deskpack.attention_section(NOW)
    assert section.startswith("B DESK ATTENTION") and section.splitlines()[1:] == text.splitlines()[1:]
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: deskpack)
    assert section in "\n".join(bundle.deskpack(NOW))


@pytest.mark.parametrize("state, polls", [("success",2),("failed",0)])
def test_vol_follows_successful_hybrid_inside_the_original_budget(monkeypatch, state, polls):
    clock, checks = [65], []
    def status(job, start, timeout):
        checks.append(job)
        if job == "hybrid":
            return state
        if job == "vol" and checks.count("vol") < 2:
            return None
        return "success"
    monkeypatch.setattr(morning,"remaining",lambda start: clock[0])
    monkeypatch.setattr(morning,"status",status)
    monkeypatch.setattr(morning.time,"sleep",lambda seconds: clock.__setitem__(0,clock[0]-seconds))
    morning.wait(NOW)
    assert checks.count("vol") == polls and clock[0] >= 0


def test_vol_rows_keep_their_own_desk_key():
    from attention.desk import _key
    spot = {"tab": "technicals", "x": {"instrument": "USDCHF"}}
    vol = {"tab": "vol", "x": {"instrument": "USDCHF"}}
    assert _key(spot) != _key(vol) and _key(vol).startswith("VOL:")
