"""G8-15. Matched UTC windows, revisions, carry and coverage failures."""
import datetime as dt
from types import SimpleNamespace

import pandas as pd
import pytest

from altdata import build, corridor, edition, releases
from altdata.sources import portwatch as pw

NOW = dt.datetime.strptime(str(20261217), "%Y%m%d").replace(tzinfo=dt.timezone.utc)
D = dt.timedelta(days=1)


def tables():
    out = {}
    for market in [*pw.PASSAGES, "World"]:
        world = market == "World"
        data = pd.DataFrame(index=[NOW.date() - i*D for i in range(2 if world else 0, 59)])
        for t in pw.TYPES:
            data[("export_" if world else "n_")+t] = 100 if world else 1
        data["export" if world else "n_total"] = data.sum(axis=1)
        out[market] = data
    return out


def test_matched_types_units_and_overlapping_dates():
    frames = tables()
    at = NOW.date()-2*D
    frames["Suez"].loc[at, ["n_total","n_tanker"]] += 2
    frames["World"].loc[at, ["export","export_dry_bulk"]] -= 20
    c = corridor.matched(frames, {}, NOW)
    assert c["as_of"] == str(at) and c["matched"] == 56
    assert c["rows"]["tanker"]["Suez"] == dict(change=2,relative=round(2/28, 6))
    assert c["rows"]["dry bulk"]["World"]["change"] == -20
    assert c["rows"]["all vessels"]["Bab el-Mandeb"]["change"] == 0
    assert corridor.matched(frames, c, NOW)["events"] == []
    frames["Suez"].loc[at, ["n_total","n_tanker"]] += 1
    frames["Cape"].loc[at-D, "n_total"] += 1
    revised = corridor.matched(frames, c, NOW)
    assert "rows" not in revised and revised["matched"] == 55
    event = revised["events"][-1]
    assert event["revised"] == [str(at)] and event["lost"] == [str(at-D)] and event["overlap"] == 56
    assert "STALE" in build.corridor_line(c, at + 14*D)


def test_zero_and_duplicate_dates_withheld():
    f = tables()
    f["Cape"]["n_tanker"] = 0
    f["Cape"]["n_total"] -= 1
    result = corridor.matched(f, {}, NOW)
    assert result["rows"]["tanker"]["Cape"]["relative"] is None
    f["Suez"].attrs["duplicate"] = {NOW.date()-3*D}
    assert "rows" not in corridor.matched(f, result, NOW)
    failed = corridor.compare(set(), result, NOW)
    assert failed["marks"] == result["marks"] and failed["unavailable"] and "rows" not in failed


@pytest.mark.parametrize("lag", [0, 2])
def test_recession_retains_fingerprint_and_does_not_reprint_old_block(lag):
    f = tables()
    old = corridor.matched(f, {}, NOW)
    d = dt.date.fromisoformat(old["as_of"]) - lag*D
    broken = dict(f, World=f["World"].drop(d))
    lost = corridor.matched(broken, old, NOW+D)
    assert lost["matched"] == 55 and lost["marks"] == old["marks"] and "rows" not in lost
    assert lost["events"][-1]["lost"] == [str(d)]
    if not lag:
        assert lost["unavailable"] and lost["regressed_to"] == str(d-D)
        assert "cutoff fell" in build.corridor_line(lost, NOW.date()+D)
    again = corridor.matched(broken, lost, NOW+2*D)
    assert again["events"] == lost["events"]
    f["World"].loc[d, ["export","export_dry_bulk"]] += 10
    restored = corridor.matched(f, again, NOW+3*D)
    assert restored["events"][-1]["gained"] == restored["events"][-1]["revised"] == [str(d)]
    assert restored["matched"] == 56 and restored["rows"]["all vessels"]["World"]["change"] == 10


def test_bootstrap_and_authenticity(monkeypatch):
    doc = dict(built_at=str(NOW-D), series=[dict(id=k) for k in ("tsa", "indeed_us", "pw_exp_wld")])
    assert edition.verify(doc, NOW) == {}
    c = dict(version=1, checked_at=str(NOW-D), route={"unavailable": True}, releases=releases.update({}, {}, NOW-D))
    doc.update(comparisons=c, comparison_sha256=edition.checksum(c))
    monkeypatch.setattr(edition.subprocess,"check_output",lambda *a,**kw: (_ for _ in ()).throw(OSError()))
    monkeypatch.setattr(edition, "get", lambda u, **kw: SimpleNamespace(
        json=lambda: {"object": {"sha": "a"*40}} if "/git/ref/" in u else doc))
    assert edition.previous() == c
    with pytest.raises(ValueError):
        edition.verify(dict(doc, comparison_sha256=None), NOW)
    with pytest.raises(ValueError):
        edition.verify(dict(doc, comparisons=dict(c, releases={})), NOW)
    monkeypatch.setattr(edition, "get", lambda *a, **kw: (_ for _ in ()).throw(OSError()))
    with pytest.raises(OSError):
        edition.previous()
    c["route"]["bad"] = 1
    with pytest.raises(ValueError):
        edition.verify(doc, NOW)
    with pytest.raises(ValueError):
        edition.verify(dict(doc,built_at=str(NOW+D)), NOW)


def test_publish_round_trip_and_partial_inputs(monkeypatch):
    import json
    end = NOW.date()-3*D
    daily = pd.Series({end-i*D:100-i%11 for i in range(1000)})
    months = pd.Series({d:float(d.month+1) for d in daily.index if d.day == 1})
    specs = [dict(s,fetch=lambda:daily) for s in build.SERIES if s["id"] in ("tsa","indeed_us","pw_exp_wld")]
    monkeypatch.setattr(build,"SERIES",specs)
    monkeypatch.setattr(releases.fred,"fetch",lambda k:months)
    doc, summary = build.build(NOW.date(), {})
    assert not doc["errors"] and "US release checks" in summary
    latest = dt.datetime.now(dt.timezone.utc)
    checked = edition.verify(json.loads(json.dumps(doc,allow_nan=False)), latest)
    assert checked["route"]["unavailable"]
    ledger = checked["releases"]["archive"]["JTSJOL"]
    assert len(ledger["points"]) == 1 and "alignment" in doc["series"][0]["latest"]
    monkeypatch.setattr(releases.fred,"fetch",lambda k: (_ for _ in ()).throw(OSError()))
    failed, _ = build.build(NOW.date(), checked)
    assert not failed["errors"]
    cached = failed["comparisons"]["releases"]["archive"]["JTSJOL"]
    assert cached["unavailable"] and cached["points"] == ledger["points"]


def test_unavailable_breakdown_keeps_legacy_panel(monkeypatch):
    def query(service, where, fields):
        if "n_container" in fields:
            raise pw.HTTPError("Bad request")
        return pd.DataFrame([dict(date=str(NOW.date()), n_total=1)])
    monkeypatch.setattr(pw, "_query", query)
    df = pw._table("passages", "demo", ["n_total"], "n_")
    assert df.at[NOW.date(), "n_total"] == 1
    assert "n_container" not in df
