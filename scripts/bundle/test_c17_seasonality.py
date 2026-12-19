"""The dated, verified comparison is sent once via the existing 2g embedding."""
from datetime import date, timedelta
from hashlib import sha256
import json
from types import SimpleNamespace

from scripts.bundle import bundle
from scripts.deskpack import deskpack


def test_seasonal_comparison_follows_technical_sections(monkeypatch):
    cut = date.fromisoformat("20261219") - timedelta(days=1)
    raw = json.dumps({"FX": [[[], [40, 41, 42, 43, 44]]]})
    meta = dict(asof=str(cut), entries=[str(cut)], horizons=[3, 5],
                series=[dict(id="FX", unit="%", scale=100, last=str(cut), status="ok")],
                sha256={"upcoming.json": sha256(raw.encode()).hexdigest()})
    monkeypatch.setattr(deskpack, "get", lambda name, **kw: meta if name.endswith("meta.json") else raw)

    def emit():
        state, lines = deskpack.seasonality(cut + timedelta(days=1))
        print("T2 4-HOUR")
        print("S SEASONALITY", state)
        print(*lines, sep="\n")

    monkeypatch.setattr(bundle, "_deskpack_module", lambda: SimpleNamespace(main=emit))
    result = "\n".join(bundle.deskpack())
    assert result.count(f"through {cut} is FX") == 1
    meta["sha256"] = {}
    assert "through " + str(cut) + " is FX" not in "\n".join(bundle.deskpack())
