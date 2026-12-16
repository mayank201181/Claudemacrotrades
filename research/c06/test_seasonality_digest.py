"""Offline reader regression. Point C06_CACHE at the audit snapshots for a public-data replay."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import mock_open

import pytest
from scripts.bundle import bundle
from scripts.deskpack import deskpack

TODAY = dt.date.fromisoformat(str(20261216))
DAY = dt.timedelta(days=1)


def install(monkeypatch, meta, text):
    def load(name, **kw):
        if name == "seasonality-data/meta.json":
            return meta
        if name == "seasonality-data/upcoming.json":
            return text
        raise OSError("offline")
    monkeypatch.setattr(deskpack, "get", load)
    monkeypatch.setattr(deskpack, "sgt_today", lambda: TODAY)


@pytest.fixture
def fixtures(monkeypatch):
    cut = str(TODAY-DAY)
    good = dict(id="AAA", last=cut, unit="bp", scale=10, status="ok", stale=0)
    rows = [good, dict(good,id="BBB",unit="%",scale=100), dict(good,id="OLD",last=str(TODAY-2*DAY)),
            dict(good,id="GAP",stale=1), dict(good,id="MISS",status="mismatch"), dict(good,id="ZERO"),
            dict(good,id="SOME"), dict(good,id="BAD\nTEXT")]
    data = {r["id"]:[[[40]*5+[-20]*5], [[-40]*5]] for r in rows}
    data["BBB"][0][0][4] = -40
    data["ZERO"][0][0][0] = 0
    data["SOME"][0][0][1] = None
    text = json.dumps(data)
    meta = dict(asof=cut, entries=[cut,str(TODAY)], horizons=[5], series=rows,
                sha256={"upcoming.json":hashlib.sha256(text.encode()).hexdigest()})
    install(monkeypatch, meta, text)
    return meta


def test_two_blocks_and_prior_morning(fixtures):
    state, lines = deskpack.seasonality(TODAY)
    assert "STALE" not in state and len(lines)==2
    assert "1/3 eligible" in lines[0] and "AAA" in lines[1]
    assert "4 bp for yields and spreads" in lines[0]
    assert "+4.00 bp" in lines[1] and "0/5" in lines[1]
    state, lines = deskpack.seasonality(TODAY+DAY)
    assert "STALE" in state and "Upcoming" in state
    assert str(TODAY) in lines[0] and all("n/a" in s for s in lines[1:])
    assert "-4.00 bp" in lines[1] and "-0.40 %" in lines[2]
    assert deskpack.seasonality(TODAY+2*DAY)[1] == []
    with pytest.raises(ValueError,match="invalid edition"):
        deskpack.seasonality(TODAY-DAY)


def test_bad_file_cannot_interrupt_other_sections(monkeypatch, fixtures, capsys):
    fixtures["sha256"] = {"upcoming.json":"wrong"}
    monkeypatch.setattr("builtins.open",mock_open())
    deskpack.main()
    body = capsys.readouterr().out
    assert "S SEASONALITY (historical context only) — unavailable" in body
    assert "AAA" not in body and "END OF DESK PACK" in body
    del fixtures["sha256"]
    assert deskpack.seasonality(TODAY)[1] == []


def test_embedded_pack_prints_once(monkeypatch, fixtures):
    monkeypatch.setattr("builtins.open",mock_open())
    spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda mod:None))
    monkeypatch.setattr(bundle.importlib.util,"spec_from_file_location",lambda *a:spec)
    monkeypatch.setattr(bundle.importlib.util,"module_from_spec",lambda spec:deskpack)
    body = "\n".join(bundle.deskpack())
    assert body.count("S SEASONALITY") == 1 and body.count("AAA") == 1
    assert body.index("A ALT DATA") < body.index("S SEASONALITY") < body.index("R DESK")


@pytest.mark.skipif("C06_CACHE" not in os.environ, reason="public cache not supplied")
def test_public_edition(monkeypatch):
    root = Path(os.environ["C06_CACHE"]) / "seasonality"
    meta = json.loads((root / "meta.json").read_bytes())
    text = (root / "upcoming.json").read_text()
    # Add only the derived checksum to replay pre-checksum public editions.
    meta.setdefault("sha256", {"upcoming.json":hashlib.sha256(text.encode()).hexdigest()})
    install(monkeypatch, meta, text)
    for i in (0, 1):
        state, lines = deskpack.seasonality(dt.date.fromisoformat(meta["entries"][i])+DAY)
        assert ("STALE" in state) == bool(i) and 1 <= len(lines) <= 7
        assert meta["entries"][i] in lines[0]
        assert all(meta["asof"] in ln and "same sign" in ln for ln in lines[1:])
        print(state, lines[0], len(lines)-1, "rows")
