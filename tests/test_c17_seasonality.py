"""Synthetic C17 cross-unit digest and exchange-week regressions."""
from datetime import date, timedelta
import hashlib
import json

import numpy as np
import pytest

from scripts.deskpack import deskpack
from scripts.freshness import prior_close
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


def week(series, sunday, asof):
    iso = sunday.isocalendar()
    rows = core.calendar_years(series, asof, years=1)[1]
    assert len(rows[iso.year]) == 53
    return rows[iso.year][iso.week - 1]


@pytest.mark.parametrize("cal, sunday", [
    ("XSHG", "2025-10-05"), ("FX+CNY", "2024-10-06"), ("XTAI", "2024-02-11"),
    ("XJPX", "2023-05-07"), ("XJPX", "2026-01-04"),
])
def test_short_week_and_reopening_use_both_scheduled_endpoints(cal, sunday):
    sunday = date.fromisoformat(sunday)
    before, close, after = [prior_close(sunday + n*DAY, cal, "daily") for n in (-6, 1, 8)]
    assert before < close < sunday - 4*DAY < after
    s = core.Series(dict(calendar=cal, unit="bp", asset_class="Rates"),
                    [before, close, after], [0, 3, 1])
    assert week(s, sunday, close-DAY) is None
    assert week(s, sunday, close) == 30  # week complete even at the last available close
    assert week(s, sunday, after) == 30
    assert week(s, sunday+7*DAY, after) == -20


def test_all_closed_week_is_blank_and_reopening_uses_preclosure_session():
    sunday = date(2026, 2, 22)
    before, close, after = [prior_close(sunday+n*DAY, "XSHG", "daily") for n in (-6, 1, 8)]
    assert before == close < sunday - 7*DAY
    s = core.Series(dict(calendar="XSHG", unit="bp", asset_class="Rates"), [before, after], [4, 0])
    assert week(s, sunday, after) is None
    assert week(s, sunday+7*DAY, after) == -40


def test_missing_scheduled_close_does_not_substitute_a_quote_on_either_side():
    sunday = CUT + 2*DAY
    meta = dict(calendar="XNYS", unit="bp", asset_class="Rates")
    dates = [CUT-7*DAY, CUT-DAY, CUT, prior_close(sunday+8*DAY, "XNYS", "daily")]
    missing = core.Series(meta, dates, [1, 3, np.nan, 8])
    assert week(missing, sunday, dates[-1]) is None
    assert week(missing, sunday+7*DAY, dates[-1]) is None
    tape = core.Series(dict(meta, cadence="print"), dates, [1, 3, np.nan, 8])
    assert week(tape, sunday, CUT-DAY) is None
    assert week(tape, sunday, CUT) == 20
    assert week(tape, sunday+7*DAY, dates[-1]) == 50


def test_no_weekly_inference_across_unverified_calendar_year():
    sunday = date(2017, 3, 12)
    s = core.Series(dict(calendar="FX+INR"), [sunday-9*DAY, sunday-2*DAY], [3, 6])
    assert week(s, sunday, sunday) is None
