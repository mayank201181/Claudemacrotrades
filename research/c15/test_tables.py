"""Tests for the embedded study tables and their separate reference groups."""
import pandas as pd
import pytest

from . import tables


def test_markers_preserve_narrative_and_fail_on_ambiguous_section():
    page = "one\n<!-- a -->\nold\n<!-- /a -->\ntwo"
    updated = tables.replace(page, "a", "new")
    assert updated == page.replace("old", "new")
    assert tables.replace(updated, "a", "new") == updated
    for broken in ("no section", page + page, page.split("<!-- /a -->")[0], "<!-- /a --><!-- a -->"):
        with pytest.raises(ValueError, match="markers"):
            tables.replace(broken, "a", "new")
    with pytest.raises(ValueError, match="length"):
        tables.tabulate(["N"], [(1, 2)])


def test_horizons_are_not_added_together_or_combined_with_the_holdout():
    row = dict(sample="period", cohort="extreme", mode="inclusive", read2="reversal",
               read5="reversal", read10="reversal", consistent="reversal", assessment="worth a look")
    frame = pd.DataFrame([row, dict(row, sample="reference"), dict(row, cohort="change"),
                          dict(row, read2="nothing", consistent="mixed", assessment="chance level")])
    out = tables.horizons({"comparisons": frame}, "period")
    assert "| Inclusive | 2 | 0/1 | 0/2 | 0/2 | 1 | 1 |" in out
    assert "| Unconditional | 0 |" in out


def test_repeated_tests_share_a_line_only_on_identical_arms():
    row = dict(sample="regime", cohort="extreme", cut=46, series=11801, test="i1", path_set="a",
               comparable=True, assessment="worth a look", consistent="reversal", role="own",
               direction=-1, unit="%", band="60-75", signal="EXTREME LOW", metric="H4.stretch200",
               median5=.98, date_median5=.989, first_median5=.28, second_median5=1.5,
               n5=25, dates5=25, shuffle_pct=99.8, shuffle5_pct=98.)
    x = pd.DataFrame([row, dict(row, test="i1+6"), dict(row, test="i2", path_set="b"),
                      dict(row, test="i3", comparable=False), dict(row, test="i4", cohort="change")])
    data = dict(diagnostics=x, cuts=pd.DataFrame([dict(kind="regime")], index=[46]))
    table = tables.leads(data, "regime", True)
    assert table.count("VIX >25") == 2
    assert "i1, i1+6" in table and "i2" in table and "i3" not in table and "i4" not in table
    assert "25/25 | +0.980 / +0.989 | +0.280 / +1.500 | 99.8 / 98" in table
    assert tables.leads(data, "regime", False).count("VIX >25") == 1


def test_chance_reasons_and_conditional_denominators():
    row = dict(sample="period", cohort="extreme", cut=6, series=100, test="i6", comparable=True,
               assessment="chance level", consistent="continuation", dates20=False,
               both_halves=False, shuffle_pct=95)
    data = dict(consistent=pd.DataFrame([row, dict(row, comparable=False, test="i1")]),
                cuts=pd.DataFrame([dict(kind="period", family="10y", label="2025-2026", stub=1)], index=[6]))
    assert "| 10y 2025–2026† | 100 i6 (DHS) | — |" in tables.rest(data, "period")
    data["consistent"] = pd.DataFrame([dict(row, dates20=True, both_halves=True, shuffle_pct=95.2)])
    with pytest.raises(ValueError):
        tables.rest(data, "period")
    one = dict(cohort="extreme", mode="inclusive", cut=44, condition="1", continuation=1, reversal=2, cells=200)
    frame = pd.DataFrame([one, dict(one, mode="exact"), dict(one, condition="1+2"), dict(one, cohort="change")])
    assert "| VIX <15 | 3/200 | — |" in tables.catalysts(dict(regime_catalysts=frame))


def test_methods_separate_pooled_and_stratified():
    row = dict(metric="count", sample="period", cohort="combined", consistent="nothing")
    x = pd.DataFrame([row, dict(row, sample="regime"), dict(row, sample="reference"),
                      dict(row, cohort="pooled_multi", consistent="reversal")])
    assert "| Count | 0 / 1 | 0 / 1 | 1 / 1 | 0 / 0 |" in tables.methods(dict(comparisons=x))
