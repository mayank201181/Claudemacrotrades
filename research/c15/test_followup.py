"""Checks for the panel shuffle, archive comparison and optional table export."""
import csv
import json

import numpy as np
import pandas as pd
import pytest

from . import analysis, bridge, export, luck, prepare


def test_leave_one_out_boundary_and_ties():
    r = np.zeros(1, dtype=analysis.DIST)[0]
    r["gap"] = np.arange(500)
    r["consistent"] = 1
    assert list(luck.shortlist(r)) == list(range(475, 500))
    r["gap"][475] = r["gap"][474]
    r["consistent"][499] = 0
    assert list(luck.shortlist(r)) == list(range(476, 499))


def test_permuted_dates_and_halves_ignore_future_maturities():
    d = np.arange(22)[::-1]
    y = np.ones((22, 3))
    mask = np.ones_like(y, dtype=bool)
    y[:2, 2] = np.nan
    with pytest.raises(ValueError):
        luck.stable(d, y, mask)
    mask[:2, 2] = False
    assert luck.stable(d, y, mask)
    assert not luck.stable(d//2, y, mask)
    y[:7, 1] = -1
    assert not luck.stable(d, y, mask)
    # All but one date sit on the early side of the middle entry.
    assert not luck.stable(np.r_[np.ones(25), np.arange(2, 22)], np.ones((45, 3)), np.ones((45, 3), bool))


def test_panel_totals_keep_repeated_conditions_and_comparator_policy():
    frame = pd.DataFrame(dict(cohort="extreme", sample="period", comparable=[True, False, True],
                              mode=["inclusive", "exact", "inclusive"]))
    groups = {key: len(g) for key, g in luck.groups(frame)}
    assert groups[("extreme", "period", "positive", "all_modes")] == 3
    assert groups[("extreme", "period", "comparable", "all_modes")] == 2


def test_bridge_compares_only_assessed_rows():
    events = np.zeros(3, dtype=prepare.EVENT)
    mask = np.zeros((3, 7))
    mask[:, 0] = [0, 1, -1]
    events["yes"], events["no"] = prepare.masks(mask)
    yes, no = bridge.domains(events, "i1")
    assert yes.tolist() == [False, True, False] and no.tolist() == [True, False, False]
    yes, no = bridge.domains(events, "all")
    assert yes.all() and not no.any()


def record():
    row = dict(tab="technicals", metric="H4.stretch200", signal="EXTREME LOW", role="own", direction="-1",
               unit="%", band="60-75", family="vix", label="gt25", series="11801", cut="46", test="all",
               consistent="reversal", comparable="True", assessment="worth a look", cohort="extreme",
               draws="500", beats="476", entry_last="2020-03-17", kind="regime")
    for h in ("2", "5", "10"):
        row.update({k+h: v for k, v in dict(n="22", dates="20", first_n="11", second_n="11", median="0.7",
                    first_median="0.5", second_median="0.8", read="reversal").items()})
    return row


def test_no_half_direction_or_date_mismatch_can_pass_export(tmp_path):
    row = record()
    for bad in ({"beats": "475"}, {"dates10": "19"}, {"first_median2": "0"}, {"second_median5": "-1"},
                {"median5": "inf"}, {"entry_last": "2027-01-01"}, {"read2": "nothing"}):
        with pytest.raises(ValueError):
            export.eligible(dict(row, **bad))
    with (tmp_path / "diagnostics.csv").open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(row))
        w.writeheader()
        w.writerows([row, dict(row, kind="period"), dict(row, cohort="combined"),
                     dict(row, assessment="chance level")])
    dest = tmp_path / "regime_table.json"
    export.build(tmp_path, dest)
    table = json.loads(dest.read_text())
    arm, = table["cells"]["technicals|H4.stretch200|EXTREME LOW|-1|own|%|60-75"]
    assert arm["n"] == 22 and arm["beats"] == 476 and arm["last_entry"] == "2020-03-17"
