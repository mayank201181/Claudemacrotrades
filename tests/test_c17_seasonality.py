"""Synthetic C17 cross-unit digest and exchange-week regressions."""
from datetime import date, timedelta
import hashlib
import json

import numpy as np

from scripts.deskpack import deskpack
from seasonality import build, core


SEED = 20261219
DAY = timedelta(days=1)
CUT = date.fromisoformat(str(SEED)) - DAY


def edition(samples):
    series, data = [], {}
    for key, unit, values in samples:
        series.append(dict(id=key, unit=unit, scale=10 if unit == "bp" else 100,
                           last=str(CUT), status="ok"))
        data[key] = [[[], values]]
    text = json.dumps(data)
    return dict(asof=str(CUT), entries=[str(CUT)], horizons=[3, 5], series=series,
                sha256={"upcoming.json": hashlib.sha256(text.encode()).hexdigest()}), text


def test_digest_ranks_across_units_before_capping_at_25(tmp_path, monkeypatch):
    # Each yield passes and has a larger raw median than FX. The negative FX
    # window has tighter dispersion and no earlier history for the depth sort.
    samples = [(f"Y{i:02}", "bp", [20, 30, 70, 80, 210] + [40]*5) for i in range(25)]
    samples.extend([("FX", "%", [-38, -39, -40, -41, -42]),
                    ("OLD", "pts", [90, 90, 90, 90, 91])])
    meta, text = edition(samples)
    meta["series"][-1].update(last=str(CUT-DAY), stale=1, status="mismatch")
    build.summary(tmp_path, meta, json.loads(text))
    body = (tmp_path / "seasonality_summary.txt").read_text()
    rows = [line for line in body.splitlines() if "5/5 years" in line]
    assert "27 of 27 eligible" in body and len(rows) == 25
    assert "OLD" in rows[0] and "older close, stale by 1 session, mismatch" in rows[0]
    assert "FX DOWN" in rows[1] and "median -0.40%" in rows[1] and "threshold 0.40%" in rows[1]
    assert "threshold 4.00 bp" in rows[2] and "Y22" in rows[-1]
    monkeypatch.setattr(deskpack, "get", lambda name, **kw: meta if name.endswith("meta.json") else text)
    state, (note, *depth) = deskpack.seasonality(CUT+DAY)
    assert str(CUT) in state and "26/26 eligible" in note
    score = 40 / np.std(samples[-2][2], ddof=1)
    assert f"through {CUT} is FX {score:.2f}x" in note and f"score {score:.2f}x" in rows[1]
    assert len(depth) == 6 and all(line.startswith("- Y") for line in depth)


def test_summary_rescaling_ties_zero_dispersion_and_inclusive_threshold(tmp_path):
    vals = [35, 38, 40, 42, 45]
    meta, text = edition([("ZERO", "bp", [40]*5), ("B", "pips", [v*10 for v in vals]),
                          ("A", "bp", vals), ("BELOW", "%", [39]*5),
                          ("GAP", "pts", [40]*4 + [None, 41]), ("MIX", "%", [-40]+[40]*4)])
    build.summary(tmp_path, meta, json.loads(text))
    body = (tmp_path / "seasonality_summary.txt").read_text()
    rows = [line for line in body.splitlines() if "5/5 years" in line]
    assert "3 of 5 eligible" in body
    assert [r.split()[0] for r in rows] == ["A", "B", "ZERO"]
    assert rows[0].split()[-1] == rows[1].split()[-1]
    assert "threshold 0.40 pips" in rows[1] and "n/a (zero SD)" in rows[-1]
