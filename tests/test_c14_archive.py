"""Offline audit and export checks on small synthetic examples."""
import base64
import csv
import gzip
import json

import numpy as np
import pandas as pd
import pytest

from attention.forward import HORIZONS
from research.c14 import conditions, explorer, matrix, stats, verify


def test_price_evidence_checked_at_cutoff_on_each_leg():
    frame = pd.DataFrame(dict(known_date=["2026-02-05"] * 2, bar_utc=["03:00", None],
                              role=["own", "joint"], direction=[1, 1]))
    joint = pd.DataFrame(dict(side_a=[-1], side_b=[1]), index=[1])
    peers = pd.DataFrame(dict(peer=[1, 0], lead=["BBB", None], focal=["AAA", None],
                              rho=[.75, np.nan], cross_date=["2026-02-04", None]))
    px = pd.DataFrame(dict(price_date=["2026-02-04", None], ma_cross=[0., np.nan],
                           run5_sd=[1.6, np.nan], turn=[0., 1.], runup=[1., 1.], seasonal=[0., 1.]))
    for suffix, turn, run, season in (("_a", 1., -1.5, 0.), ("_b", 0., 0., 1.)):
        px["price_date" + suffix] = [None, "2026-02-05"]
        px["ma_cross" + suffix] = px["turn" + suffix] = [np.nan, turn]
        px["run5_sd" + suffix] = [np.nan, run]
        px["runup" + suffix] = [np.nan, float(run == -1.5)]
        px["seasonal" + suffix] = [np.nan, season]
    verify.validate_prices(frame, px, peers, joint)
    for field, index, error in (("price_date", 0, "2026-02-05"), ("price_date_b", 1, "2026-02-06"),
                                ("turn_a", 1, 0), ("runup_b", 1, 1), ("seasonal", 1, 0)):
        copy = px.copy()
        copy.loc[index, field] = error
        with pytest.raises(AssertionError):
            verify.validate_prices(frame, copy, peers, joint)
    with pytest.raises(AssertionError):
        verify.validate_prices(frame, px, peers.assign(cross_date="2026-02-05"), joint)


def test_reader_requires_strict_label_order_and_roundtrips_both_views(tmp_path):
    path = tmp_path / "grid.csv.gz"

    def write(block):
        with gzip.open(path, "wt", newline="") as file:
            out = csv.writer(file)
            out.writerow(matrix.COLUMNS)
            out.writerows(block)

    identity = ["47", "hybrid", "joint", "SURGE", "-1", "leg_a", "bp", "60-75"]
    rows = [[*identity, test, str(h), "2", "thin", "nothing", "nothing", "1", "0",
             *(str(i + h) for i in range(len(stats.COLUMNS) * 4))]
            for h in HORIZONS for test in conditions.TESTS]
    write(rows)
    assert list(explorer.groups(path)) == [rows]
    exact = [r.copy() for r in rows]
    exact[33][10] = "77"
    exact[33][-1] = "0.005"
    payload = explorer.encode((rows, exact))
    values, views = json.loads(gzip.decompress(base64.b64decode(payload)))
    for original, view in zip((rows, exact), views, strict=True):
        for row, packed in zip(original, view, strict=True):
            fields = [field for k in packed[6:] for field in values[k]]
            assert [*packed[:6], *fields] == row[10:]
    rows[7], rows[8] = rows[8], rows[7]
    write(rows)
    with pytest.raises(ValueError, match="Invalid cell layout"):
        list(explorer.groups(path))
