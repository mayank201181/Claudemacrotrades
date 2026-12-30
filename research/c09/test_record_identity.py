"""Exact equality of dates, responses and inputs in the discovery comparisons."""
import csv
import gzip

import numpy as np

from audit_release import keyed, record_identity, ROOT
from record_identity import distinct


def test_remove_anchor_copies_before_counting_representatives():
    labels = np.array([0, 0, 2, 3, 2, 0, 3])
    positive = np.array([True, True, True, False, True, True, False])
    ids = np.array([4, 5, 6, 3, 1])
    assert distinct(ids, labels, positive, 0) == (2, 1, 2)
    assert distinct(ids, labels, positive) == (3, 2, 0)


def test_observed_ties_use_same_dates_and_lead_clock():
    cells = [55894, 88758, 4532327, 4845991]
    signals = keyed("signals", "signal")
    targets = keyed("targets", "target")
    menus = keyed("menus", "menu", "slot")
    configs = {}
    with gzip.open(ROOT/"grid.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if len(configs) == 4:
                break
            cell = cells[len(configs)]
            slot = cell-int(r["first_cell"])
            if 0 <= slot < int(r["size"]):
                configs[cell] = r
                target = targets[menus[r["menu"], str(slot)]["target"]]
                assert (target["economy"], target["instrument"], target["event"]) == ("USA", "IP_USA", "peak")
    assert list(configs) == cells
    tapes = set()
    for i, r in enumerate(configs.values()):
        s = signals[r["signal"]]
        assert s["series"] == "PMI_USA" and s["rule"] == "BB6"
        assert s["transform"] == ("d3" if i % 2 == 0 else "slope")
        tapes.add(s["clock_sha256"])
        assert r["side"] == "-1" and r["window"] == "1" and r["state"] == "all"
        if i < 2:
            assert r["confirm"] == "-1"
        else:
            assert signals[r["confirm"]]["series"] == "curve3m" and r["side2"] == "1"
    assert len(tapes) == 1
    record_identity()
