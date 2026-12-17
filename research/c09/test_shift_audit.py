"""Check the actual placement counts, period reduction and short-record rule."""
import numpy as np

from audit_release import shift_support
from shift_audit import DRAWS, describe, distinct, movement, offsets


def test_wrap_and_tied_months_against_direct_assignments():
    m = np.arange(57)
    m[40:] -= 1
    signs = np.resize([1, 0, -1, 0, -1], len(m))
    shifts = np.array([24, 24, 25, 32, 33])
    close, active, flags = movement(m, signs, np.bincount(shifts, minlength=len(m)))
    total = live = 0
    for k in shifts:
        gap = np.abs(np.roll(m, k)-m)
        assigned = np.roll(signs, k)[gap < 24]
        total += len(assigned)
        live += np.count_nonzero(assigned)
        assert flags[k] == int(1 in assigned) + 2*int(-1 in assigned)
    assert (close, active) == (total, live) and live > 0


def test_constant_period_and_distinct_joint_offsets():
    t = np.arange(60)
    dates = (2000+t//12)*10000 + (t%12+1)*100 + 1
    roll = np.resize([24, 25, 26, 27], DRAWS)
    row, periodic, flags = describe(dates, dates, np.resize([1, -1], len(t)), roll)
    assert (row["offsets"], row["patterns"]) == (4, 2)
    assert not flags.any() and distinct([periodic, periodic]) == 2
    assert distinct([periodic, roll]) == 4


def test_minimum_circular_displacement_in_both_screens():
    for stage in ("A1", "B"):
        for n in (0, 1, 2, 23, 24, 25, 47, 48, 49, 120):
            x = offsets(stage, "history", n)
            if n < 2:
                assert not x.any()
            elif n < 48:
                assert x.min() > 0 and x.max() < n
            else:
                assert x.min() >= 24 and x.max() <= n-24
            if n == 48:
                assert (x == 24).all()


def test_both_release_inventories():
    shift_support()
