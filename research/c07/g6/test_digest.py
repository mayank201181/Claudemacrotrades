"""Offline publisher → digest replay. Executable as the synthetic site fixture too."""
from contextlib import redirect_stderr
from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from drivers_live import build as d, laggard as lag
from drivers_live.audit import audit
from flows import build as f
from scripts.bundle import bundle
from scripts.deskpack import deskpack
from research.c07.g6 import test_match, test_pairs, test_peers


def fixture():
    now = test_pairs.NOW
    inputs = test_pairs.inputs(sorted(d.YAHOO.keys() | d.DRIVER_NAME.keys()), periods=520)
    by_symbol = {v[1]: inputs[k] for k, v in d.YAHOO.items()}
    with TemporaryDirectory() as folder, redirect_stderr(StringIO()), patch.multiple(
            d, NOW=now, yahoo=by_symbol.__getitem__, ust2y=lambda: inputs["US2Y"],
            ecb2y=lambda: inputs["DIFF_EUR"], jgb2y=lambda: inputs["DIFF_JPY"],
            cftc_usd=lambda *_: {}), patch.object(d.time, "sleep", lambda _: None):
        drivers = d.build(folder)
        audit(Path(folder) / "drivers.json")
    raw = test_peers.panel()
    rows = lag.rows_out(test_peers.run(raw, raw=raw, observed=raw), raw, "bp", None, {}, now=now)
    flows = f.document(*test_match.sample(), now)
    return dict(drivers=drivers, laggards=dict(built_at=now.isoformat(), rates={"1Y": rows}), flows=flows)


def test_digest_comparisons(monkeypatch):
    docs = fixture()
    now = test_pairs.NOW
    today = now.astimezone(bundle.SGT).date()

    def get(path, **kwargs):
        return docs[Path(path).stem]

    monkeypatch.setattr(deskpack, "get", get)
    monkeypatch.setattr(bundle, "get", get)
    lines = deskpack.driver_comparisons(today, now)
    assert len(lines) == 4 and all(len(s) < 180 and "unavailable" not in s for s in lines)
    assert all(str(now.date()) in s for s in lines[:2])
    assert all(docs["flows"]["week_end"] in s for s in lines[2:])
    assert any("Peer check" in s and "class changed" in s for s in bundle.laggards(today))
    row = dict(docs["laggards"]["rates"]["1Y"][0], key="CNY repo 1Y")
    assert "CNY repo 1Y" in bundle.peer_comparison([row], today)
    assert bundle.peer_comparison([dict(row, key="Bad\nname")], today) is None
    old = today + timedelta(days=10)
    assert not any("Peer check" in s for s in bundle.laggards(old))
    assert all("STALE" in s for s in deskpack.driver_comparisons(old, now + timedelta(days=10)))
    docs["flows"]["matched_4w"]["origins"]["Japan"]["latest"]["pct"] *= -1
    assert "unavailable" in deskpack.driver_comparisons(today, now)[2]
    docs.clear()
    assert all("unavailable" in s for s in deskpack.driver_comparisons(today, now))


if __name__ == "__main__":
    print(json.dumps(fixture(), allow_nan=False))
