"""Regression cases for the published Hybrid scanner, with no remote reads."""
from datetime import datetime
import json

from hybrid import attention, evolving, scanner


def _cell(n, a, c, j, **values):
    return dict(n=n, a=a, c=c, j=j, effJ=20., stale=0, rho=.2, jointlo=None,
                jointhi=None, exclo=None, exchi=None) | values


def test_sign_flip_requires_nonzero_excess_and_cutoffs_are_inclusive():
    # 1/100 and (10/100)^2 are equal, regardless of binary rounding.
    full = _cell(1000, 100, 100, 10)
    recent = _cell(100, 20, 20, 10, exclo=.03, exchi=.09)
    assert attention.evaluate("A", 1, "B", 0, full, recent) is None
    recent["j"] = 30
    recent.update(a=50, c=50, jointlo=.1, jointhi=.3)
    exact = attention.evaluate("A", 1, "B", 0, _cell(1000, 300, 300, 100), recent)
    assert exact["signal"] == "joint_surge"
    assert exact["dj"] == .2


def test_standalone_extreme_survives_selection_and_reversed_chart_order(tmp_path):
    cutoff = datetime.strptime(str(20261216), "%Y%m%d").date().isoformat()
    base = tmp_path / "evolving"
    end = evolving._day(cutoff)
    full = _cell(1000, 400, 400, 160, si=0)
    tail = _cell(100, 60, 50, 30, si=2, jointlo=.06, jointhi=.22)
    assert attention.evaluate("B", -1, "A", 0, full, tail) is None
    assert attention.evaluate("B", -1, "A", 0, full, tail, 97, 50) is None
    wide = tail | dict(jointlo=-.2, jointhi=.5)
    assert attention.evaluate("B", -1, "A", 0, full, wide, 99, 50) is None
    data = [dict(ci=0, ti=0, side=1, move=1., end=end, **r) for r in [full, tail]]
    rows = [[r.get(k) for k in evolving.COLS] for r in data]
    evolving.dump(base / "B_down.json", dict(anchor="B", direction="down", anchor_move=5,
                   candidates=["A"], columns=evolving.COLS, data=scanner._encode(rows)))
    months = evolving._month_bounds(cutoff)[2][-48:].tolist()
    path = base / "charts" / "A__B.json"
    chart = [[1, -1, 0, m, 100, 60, 50, 30 if m == months[-1] else 15, .2, 100] for m in months]
    evolving.dump(path, dict(columns=evolving.CHART_COLS, data=scanner._encode(chart)))
    assert attention.build(tmp_path, {}, {}, cutoff)["1Y"] == 1
    out = json.loads((base / "attention" / "1Y.json").read_text())
    assert out["counts"]["unrelated"] == {"extreme": 1}
    assert out["rows"][0]["signals"] == ["extreme"]
    assert out["rows"][0]["pj"] == 99.0
