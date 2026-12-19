"""Offline G2 checks, plus a public replay when C07_CACHE is set."""
from datetime import date, timedelta
import hashlib
from itertools import product
import json
import os
from pathlib import Path
from statistics import median
from types import SimpleNamespace
from unittest.mock import mock_open

import pytest
from scripts.bundle import bundle
from scripts.deskpack import deskpack

SEED = 20261217
CUT = date.fromisoformat(str(SEED))


def run(monkeypatch, meta, data):
    def load(path, **kwargs):
        if path == "seasonality-data/meta.json":
            return meta
        if path == "seasonality-data/upcoming.json":
            return data
        raise OSError("offline")

    day = date.fromisoformat(meta["asof"]) + timedelta(days=1)
    monkeypatch.setattr(deskpack, "get", load)
    monkeypatch.setattr(deskpack, "sgt_today", lambda: day)
    monkeypatch.setattr("builtins.open", mock_open())
    spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda mod: None))
    monkeypatch.setattr(bundle.importlib.util, "spec_from_file_location", lambda *a: spec)
    monkeypatch.setattr(bundle.importlib.util, "module_from_spec", lambda spec: deskpack)
    state, lines = deskpack.seasonality(day)
    assert str(day - timedelta(days=1)) in state and len(lines) <= 7
    body = "\n".join(bundle.deskpack())
    assert body.count(lines[0]) == 1 and body.count("S SEASONALITY") == 1
    return lines


def test_shared_flip_digest_uses_only_dated_verified_samples(monkeypatch):
    row = dict(id="AAA", status="ok", stale=0, last=str(CUT), unit="bp", scale=10,
               month_end_5d=[dict(entry=str(CUT), n=5, medians=[40,-10], left=4)])
    data = json.dumps({"AAA": [[[40] * 5 + [-10] * 5 + [10] * 10]],
                       "BBB": [[[0, 40, 40, 40, 40]]], "OLD": [[[50] * 5]]})
    meta = dict(asof=str(CUT), entries=[str(CUT)], horizons=[5],
                sha256={"upcoming.json":hashlib.sha256(data.encode()).hexdigest()},
                series=[row, dict(row,id="BBB"), dict(row,id="OLD",stale=1)])
    note, line = run(monkeypatch, meta, data)
    assert "1/2 eligible" in note and "median 0 names (0–1)" in note
    assert "AAA" in line and "0/5" in line
    assert "11–20 10/10" in line and "drop one +4.000 to +4.000 bp" in line
    assert "4 sessions to month-end matched median -1.00 bp (5 paired years)" in line
    for wrong in [dict(n=4), dict(entry=str(CUT-timedelta(days=1))), dict(medians=[10,40])]:
        row["month_end_5d"] = [dict(dict(entry=str(CUT), n=5, medians=[40,-10], left=4),**wrong)]
        assert "month-end" not in deskpack.seasonality(CUT+timedelta(days=1))[1][1]


def test_january_digest_preserves_equal_year_shocks_and_requires_roll_evidence(monkeypatch):
    cut = date(2026,1,5)
    row = dict(id="AAA", status="ok", stale=0, last=str(cut), unit="bp", scale=10, year_rolls={"0":1})
    data = json.dumps({"AAA": [[[40,-40,40,40,40]]]})
    meta = dict(asof=str(cut), entries=[str(cut)], horizons=[5],
                sha256={"upcoming.json":hashlib.sha256(data.encode()).hexdigest()}, series=[row])
    note, = run(monkeypatch, meta, data)
    assert "16 shared" in note and "(0–0)" in note
    del row["year_rolls"]
    assert deskpack.seasonality(cut+timedelta(days=1))[1] == []


@pytest.mark.skipif(not os.getenv("C07_CACHE"), reason="optional public snapshot")
def test_public_digest_against_explicit_sign_flips(monkeypatch):
    root = Path(os.environ["C07_CACHE"]) / "seasonality"
    meta = json.loads((root/"meta.json").read_bytes())
    text = (root/"upcoming.json").read_text()
    note, *rows = run(monkeypatch, meta, text)
    moves = json.loads(text)
    pool = []
    for m in meta["series"]:
        if m["status"] != "ok" or m["stale"] or m["last"] != meta["asof"]:
            continue
        v = moves[m["id"]][0][meta["horizons"].index(5)][:5]
        if None not in v:
            pool.append((v, m["scale"] * (4 if m["unit"] == "bp" else 0.4)))
    draws = []
    for signs in product((-1,1), repeat=5):
        count = 0
        for v, floor in pool:
            u = [x*s for x,s in zip(v,signs)]
            count += (min(u)>0 or max(u)<0) and abs(median(u)) >= floor
        draws.append(count)
    assert f"{draws[-1]}/{len(pool)} eligible" in note
    assert f"median {median(draws):g} names ({min(draws)}–{max(draws)})" in note
    assert all(meta["asof"] in line for line in rows)
    print(note)


def test_calendar_warning_survives_deskpack_and_bundle(monkeypatch):
    cut = date(2027, 1, 4)
    row = dict(id="AAA", status="ok", stale=0, last=str(cut), unit="bp", scale=10, year_rolls={"0":0})
    data = json.dumps({"AAA": [[[40]*5]]})
    meta = dict(asof=str(cut), entries=[str(cut)], horizons=[5],
                month_end_unsupported=[dict(calendar="FX+INR", year="2027"), dict(calendar="TWD", year="2028")],
                sha256={"upcoming.json":hashlib.sha256(data.encode()).hexdigest()}, series=[row])
    run(monkeypatch, meta, data)
    block = next(line for line in bundle.deskpack() if line.startswith("S SEASONALITY"))
    assert "history through 2027-01-04" in block and "unavailable 2027 for FX+INR" in block
    assert "2028" not in block
