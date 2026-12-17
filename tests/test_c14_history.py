from datetime import date
from unittest.mock import patch

import pytest

from attention import catalyst_history as history

ROW = {"id": "AUD", "tab": "cftc", "signal": "SURGE", "score": 81,
       "x": {"group": "am", "instrument": "AUDUSD"}}
DAY = date(2026, 12, 17)
KEY = "cftc|am|SURGE|1|own|%|75-90"


def test_exact_single_and_edition():
    stats = [22, -0.4, 7, 15, "nothing", 5, 0.3, 400, 0.01]
    tab = {"as_of": "2026-12-16", "cells": {KEY: {"1": stats}}}
    with patch.object(history, "_load", return_value=tab):
        assert history.lookup(ROW, 1, DAY) == dict(zip(history.FIELDS, stats), as_of=tab["as_of"], role="own", unit="%")
        assert history.lookup(ROW, 1, "2026-12-15") is None
        assert history.lookup(ROW, 2, DAY) is None
        assert history.lookup(dict(ROW, score=99), 1, DAY) is None
        assert history.lookup(dict(ROW, signal="DROP"), 1, DAY) is None
        change = dict(ROW, x=dict(ROW["x"], change_only=True))
        assert history.lookup(change, 1, DAY) is None
        tab["cells"][KEY.replace("75-90", "change")] = {"1": stats}
        assert history.lookup(change, 1, DAY)["n"] == 22
        assert history.lookup(dict(ROW, score=49), 1, DAY) is None


@pytest.mark.parametrize("bad", [[1], [2, 0, 1, 2, "thin", 0, None, 1, 0],
                                  [20, 0, 1, 2, "thin", 0, None, 1, 0],
                                  [1, float("nan"), 1, 0, "thin", 0, None, 1, 0]])
def test_invalid_optional_history(bad):
    tab = {"as_of": "2026-12-16", "cells": {KEY: {"1": bad}}}
    with patch.object(history, "_load", return_value=tab):
        assert history.lookup(ROW, 1, DAY) is None


def test_unchanged_low_score_seat_has_no_change_history():
    row = {"id": "ACWI", "tab": "analogs", "signal": "EXTREME LOW", "score": 54,
           "x": {"instrument": "ACWI", "metric": "dispersion"}}
    key = "analogs|dispersion|EXTREME LOW|0|own|%|change"
    stats = [22, -.4, 7, 15, "neutral", 5, .3, 400, .01]
    tab = {"as_of": "2026-12-16", "cells": {key: {"2": stats}}}
    with patch.object(history, "_load", return_value=tab):
        assert history.lookup(row, 2, DAY) is None
        assert history.lookup(dict(row, chg_1w_sd=-1.999), 2, DAY) is None
        assert history.lookup(dict(row, chg_1w_sd=2), 2, DAY)["n"] == 22


def test_snapshot_contract():
    table = history._load()
    assert table["cells"]
    for cell, samples in table["cells"].items():
        assert cell.split("|")[-1] in (*history.forward.BANDS[1:], "change")
        for key, values in samples.items():
            assert 1 <= int(key) <= 7
            assert history._unpack(values)
