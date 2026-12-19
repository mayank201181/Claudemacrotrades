"""Offline publisher → digest replay. Executable as the synthetic site fixture too."""
from datetime import timedelta
import json
from pathlib import Path

from drivers_live import build as d, laggard as lag
from flows import build as f
from scripts.bundle import bundle
from scripts.deskpack import deskpack
from research.c07.g6 import spot, test_match, test_pairs, test_peers


def fixture():
    now = test_pairs.NOW
    inputs = test_pairs.inputs(sorted(d.YAHOO.keys() | d.DRIVER_NAME.keys()), periods=520)
    drivers = spot.publisher(inputs, now)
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
    assert len(lines) == 5 and all(len(s) < 180 and "unavailable" not in s for s in lines)
    assert all(str(now.date()) in s for s in lines[:2])
    assert all(docs["flows"]["week_end"] in s for s in lines[2:4])
    assert "DXY %" in lines[4] and str(now.date()) in lines[4]
    assert any("Peer check" in s and "class changed" in s for s in bundle.laggards(today, now))
    row = dict(docs["laggards"]["rates"]["1Y"][0], key="CNY repo 1Y")
    assert "CNY repo 1Y" in bundle.peer_comparison([row], today)
    assert bundle.peer_comparison([dict(row, key="Bad\nname")], today) is None
    old = today + timedelta(days=10)
    assert not any("Peer check" in s for s in bundle.laggards(old, now + timedelta(days=10)))
    assert all("STALE" in s for s in deskpack.driver_comparisons(old, now + timedelta(days=10)))
    before = now - timedelta(seconds=1)
    assert all("unavailable" in s for s in deskpack.driver_comparisons(today, before))
    assert not any("Peer check" in s for s in bundle.laggards(today, before))
    docs["flows"]["matched_4w"]["origins"]["Japan"]["latest"]["pct"] *= -1
    assert "unavailable" in deskpack.driver_comparisons(today, now)[2]
    for stamp in (None, now.replace(tzinfo=None).isoformat(), "bad"):
        docs["drivers"]["built_at"] = docs["laggards"]["built_at"] = docs["flows"]["generated_utc"] = stamp
        assert all("unavailable" in s for s in deskpack.driver_comparisons(today, now))
        assert not any("Peer check" in s for s in bundle.laggards(today, now))
    docs.clear()
    assert all("unavailable" in s for s in deskpack.driver_comparisons(today, now))


if __name__ == "__main__":
    print(json.dumps(fixture(), allow_nan=False))
