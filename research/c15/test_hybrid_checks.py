"""Guard the two Hybrid post-scan checks against clock, quote and filter mistakes."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c13.outcomes import Tape, day_num
from . import hybrid_checks as checks


def test_sampling_does_not_treat_unknown_or_extra_flags_as_exact_negatives():
    frame = pd.DataFrame(dict(c1=[0, 1, 0, -1, -1], c2=[1, 1, 0, 1, 0],
                              c3=0, c4=0, c5=0, c6=0, c7=0))
    assert [list(g.index) for g in checks.choose(frame, "e2")] == [[0], [2]]
    assert [list(g.index) for g in checks.choose(frame, "i2")] == [[0, 1, 3], [2, 4]]
    assert [len(g) for g in checks.choose(frame, "all")] == [5, 0]


def test_joint_signal_is_compatible_with_desk_when_excess_explains_half():
    item = dict(tenor=63, signal="joint_drop", a="GLD", b="US5Y", related=False, dj=-.22, dex=-.11)
    assert checks.live_checks(item)["passes_screen"]
    for alt in (dict(a="OVX"), dict(b="VIX"), dict(dex=-.10999), dict(dj=0), dict(related=True)):
        assert not checks.live_checks(dict(item, **alt))["passes_screen"]


def test_map_tapes_without_substituting_aliases_or_a_joint():
    maps = pd.DataFrame(dict(tab="hybrid", role=["leg_a", "leg_b", "joint"], id="N225__WTI_FUT",
                             outcome=["tech:WTI", "NKY", "N225__WTI_FUT"]))
    assert checks.targets(maps, ["N225__WTI_FUT"]) == {"WTI_FUT": "tech:WTI", "N225": "NKY"}
    maps.loc[0, "outcome"] = "WTI_LINKED"
    with pytest.raises(ValueError, match="Ambiguous"):
        checks.targets(maps, ["N225__WTI_FUT"])


def _example(unit="bp", start="2014-04-15"):
    i = 69
    tape = Tape(np.arange(100)+day_num(start)-i, 20 + .2*np.arange(100)+np.sin(np.arange(100)), unit)
    row = SimpleNamespace(entry_date=start, sd60=tape.sd[i],
                          **{f"r{h}": tape.moves(i, i+h) for h in checks.HORIZONS})
    return tape, row, i


@pytest.mark.parametrize("unit", ("%", "bp"))
def test_delay_moves_the_entry_and_risk_date_while_residual_keeps_the_exit(unit):
    tape, row, i = _example(unit)
    out = checks.path(tape, row)
    assert out["next_date"] == "2014-04-16" and out["exit10"] == "2014-04-25"
    for h in checks.HORIZONS:
        assert out[f"next{h}"] == pytest.approx(tape.moves(i+1, i+h+1) / (np.sqrt(h) * tape.sd[i+1]))
        assert out[f"residual{h}"] == pytest.approx(tape.moves(i+1, i+h) / (np.sqrt(h) * tape.sd[i]))


def test_wrong_year_or_risk_cannot_be_reused():
    tape, row, _ = _example()
    row.sd60 *= .9
    with pytest.raises(ValueError, match="risk"):
        checks.path(tape, row)
    tape, row, _ = _example(start="2011-12-31")
    with pytest.raises(ValueError, match="market-year"):
        checks.path(tape, row)
