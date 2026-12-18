"""End-to-end checks against the Python C13/C14 definitions, including all draws."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research.c13.outcomes import Tape, day_num, read
from research.c14 import conditions, stats
from . import analysis, build, controls, prepare, shuffle


def fixture_tape():
    days = np.arange(day_num("2016-08-01"), day_num("2017-07-01"))
    values = np.cumsum(np.random.default_rng(51).standard_normal(len(days))) + 1000
    return Tape(days, values, "bp")


def test_all_start_paths_equal_the_original_and_leave_ragged_horizons():
    tape = fixture_tape()
    cache = controls.daily(1, tape, 2017)
    for j, h in enumerate((2, 5, 10)):
        actual = cache["paths"][:, j]
        values = actual[np.isfinite(actual[:, 0])]
        np.testing.assert_allclose(values[:, 0], tape.baseline(2017, h)[:, 1])
        assert (values[:, 1] >= np.maximum(values[:, 0], 0)).all()
        assert (values[:, 2] <= np.minimum(values[:, 0], 0)).all()
        assert len(cache) - len(values) == h - 2


def test_january_alignment_rolling_overlap_and_missing_labels():
    table = prepare.cuts()
    assert table[table.kind == "regime"].family.nunique() == 10
    for year in range(2005, 2027):
        periods = table[(table.start <= year) & (table.end >= year) & (table.kind == "period")]
        for family in ("10y", "5y", "2y"):
            assert sum(periods.family == family) == 1
        assert sum(periods.family == "rolling") == (1 if year in (2005, 2026) else 2)
    assert set(table.loc[table.kind.eq("archive"), "end"]) >= {2003, 2004}
    assert not ((table.start < 2005) & (table.end >= 2005)).any()
    day = "2014-12-31"
    labels = pd.DataFrame({k: [v[0], v[1]] for k, v in prepare.STATES.items()},
                          index=[day, "2015-01-02"]).rename(columns={"us_cpi": "US", "local_cpi": "JP"})
    data = pd.DataFrame({"entry_date": ["2015-01-02"]*3, "known_date": [day]*3,
                         "country": ["", "JP", "TW"]})
    membership = prepare.membership(data, labels, table)
    get = lambda name: table.index[table.family.eq(name)][0]
    assert (membership[:, 7] == get("vix")).all()  # 2014 information, 2015 block
    assert (membership[:, 2] == get("10y") + 1).all()
    assert list(membership[:, 12]) == [0, get("local_cpi"), 0]
    assert (membership[:, 16] == get("fed")).all()
    with pytest.raises(ValueError, match="cutoff"):
        prepare.membership(data.assign(known_date="2015-01-03"), labels, table)


def test_condition_masks_match_all_valid_three_state_rows():
    flags = np.indices([3]*7).reshape(7, -1).T - 1
    flags = flags[(flags[:, 3] != 1) | (flags[:, 4] != 1)]
    yes, no = prepare.masks(flags)
    both = np.column_stack([conditions.tests(flags), conditions.tests(flags, exact=True)])
    for i in range(len(prepare.TESTS)):
        np.testing.assert_array_equal((yes >> i) & 1, both[:, i] == 1)
        np.testing.assert_array_equal((no >> i) & 1, both[:, i] == 0)
    with pytest.raises(ValueError):
        prepare.masks(np.ones((1, 7)))


def test_blocked_permutations_keep_maturities_and_preserve_distinct_dates():
    rng = np.random.default_rng(15)
    depths = np.array([3, 3, 2, 1])
    cal = np.array([1, 2, 3, 3, 1, 3])
    result = shuffle.permutation(depths, cal, rng)
    assert result.shape == (4, 500)
    assert (cal[result] >= depths[:, None]).all()
    assert np.all(np.diff(np.sort(result, axis=0), axis=0) > 0)
    assert len(np.unique(result[0])) == 3 and len(np.unique(result[-1])) == 6
    np.testing.assert_equal(result, shuffle.permutation(depths, cal, np.random.default_rng(15)))
    assert shuffle.permutation(depths, cal[:3], rng) is None
    with pytest.raises(ValueError):
        shuffle.permutation([1, 3], cal, rng)


def test_pooled_multi_never_adds_singletons():
    rows = pd.DataFrame(dict(series=[1, 2, 3, 4], cell=[1, 2, 3, 4], tab="combined", metric="equal",
                             signal=["agree", "disagree", "single", "unsigned"], role="own", unit="%",
                             direction=[1, 1, 1, 0], band="60-75"))
    mix = prepare.pooled(rows)
    assert len(mix) == 3 and mix.cell.nunique() == 2 and (mix.series == mix.cell).all()
    assert set(prepare._cohort(mix)) == {"pooled_multi"}


@pytest.fixture(scope="module")
def executables(tmp_path_factory):
    path = tmp_path_factory.mktemp("c15engine")
    build.compile_programs(path)
    return path


def run_small(tmp_path, executables):
    """One series. Tied dates, a thin arm, a missing 10d path, nonconsecutive cut slots."""
    import subprocess
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    daily = controls.daily(1, fixture_tape(), 2017)
    daily.tofile(scratch / "daily.bin")
    days = np.repeat(np.arange(29), 2)
    n = len(days)
    ticks = np.zeros(29, dtype=prepare.TICKET)
    ticks["contract"], ticks["depth"], ticks["day"] = 1, 3, daily["day"][:29]
    ticks.tofile(scratch / "tickets.bin")
    rows = np.zeros(n, dtype=prepare.EVENT)
    rows["day"], rows["ticket"] = ticks["day"][days], days
    rows["contract"], rows["series"], rows["side"], rows["tagged"] = 1, 40, -1, 1
    rows["cut"][:, 0] = 1
    rows["cut"][:58, 15] = 41
    flags = np.zeros((n, 7), dtype=np.int8)
    flags[:32, 0] = 1
    flags[45:, 0] = -1
    flags[:20, 1] = 1  # exactly 20 on ten dates
    flags[:19, 2] = 1
    flags[0:32, 5] = 1
    rows["yes"], rows["no"] = prepare.masks(flags)
    y = np.random.default_rng(15).normal(size=(n, 3)) + 1.1
    y[32:] -= 2
    y[-1, 2] = np.nan
    rows["paths"][:, :, 0] = y
    rows["paths"][:, :, 1] = np.maximum(-y, 0)
    rows["paths"][:, :, 2] = np.minimum(-y, 0)
    rows.tofile(scratch / "demo.events")
    shuffle.build(tmp_path)
    for name in ("scan", "simulate"):
        subprocess.run([executables / name, tmp_path, "demo"], check=True)
    return daily, rows, flags


def test_pipeline(tmp_path, executables):
    daily, rows, flags = run_small(tmp_path, executables)
    path = tmp_path / "results" / "grid" / "demo"
    keys = pd.read_csv(path / "keys.csv.gz").set_index("cut")
    assert list(keys.index) == [1, 41]
    assert keys.loc[1, "i1"] == keys.loc[1, "i1+6"] and keys.loc[1, "e1"] == 0
    assert keys.loc[1, "i4+5"] == 0
    arms = pd.read_csv(path / "arms.csv.gz").query("cut==1").set_index(["arm", "h"])
    for j, h in enumerate((2, 5, 10)):
        valid = np.isfinite(rows["paths"][:, j, 0])
        ref = np.nanpercentile(daily["paths"][:, j, 0], [25, 50, 75])
        for k, flag in (("all", valid), ("i1", flags[:, 0] == 1), ("i1_no", flags[:, 0] == 0),
                        ("i2", flags[:, 1] == 1), ("i3", flags[:, 2] == 1)):
            use = valid & flag
            obs = arms.loc[(keys.loc[1, k], h)]
            measured = rows["paths"][use, j]
            expected = stats.summarize(rows["day"][use], measured)
            expected["date_median"] = pd.Series(measured[:, 0]).groupby(rows["day"][use]).median().median()
            for field in ("n", "up", "down", "mean", "median", "mfe", "mae", "dates", "first_n",
                          "first_median", "second_n", "second_median", "date_median"):
                assert obs[field] == pytest.approx(expected[field])
            assert obs.start == expected["start"] and obs.second_start == expected["second_start"]
            assert obs.hit_pct == pytest.approx(100 * expected["down"] / expected["n"])
            assert obs.read == read(expected["n"], expected["median"], -1, ref[0], ref[2])
    null = pd.read_csv(path / "null.csv.gz")
    for rec in null[null.cut == 1].itertuples():
        sel = next(k for k in keys.columns if keys.loc[1, k] == rec.arm and not k.endswith("_no"))
        use = np.ones(len(rows), bool) if sel == "all" else (rows["yes"] >> prepare.TESTS.index(sel)) & 1 == 1
        ix = np.fromfile(tmp_path / "scratch" / "draws.bin", dtype="<u4").reshape(-1, shuffle.DRAWS)
        simulated = daily["paths"][ix[rows["ticket"][use]], :, 0]
        observed = rows["paths"][use, :, 0]
        simulated = np.where(np.isfinite(observed[:, None, :]), simulated, np.nan)
        avg = np.nanmedian(simulated, axis=0)
        base = np.nanmedian(daily["paths"][:, :, 0], axis=0)
        gaps = avg - base
        raw = np.nanmedian(observed, axis=0) - base
        score = np.maximum(0, np.maximum(gaps.min(axis=1), -gaps.max(axis=1)))
        actual = max(0, raw.min(), -raw.max())
        assert rec.beats == (score < actual).sum()
        assert rec.gap == pytest.approx(actual)
        assert rec.beats5 == (np.abs(gaps[:, 1]) < abs(raw[1])).sum()
        lo, hi = np.nanpercentile(daily["paths"][:, :, 0], [25, 75], axis=0)
        direction = np.where((avg < lo) | (avg > hi), np.sign(avg), 0.)
        consistent = abs(direction.sum(axis=1)) == 3
        assert rec.null_consistent == consistent.sum()
        assert rec.null_as_strong == (consistent & (score >= actual)).sum()
    catalog = pd.DataFrame(dict(direction=[-1], cohort=["extreme"]), index=[40])
    audit = analysis.classify(pd.read_csv(path / "review.csv.gz"), null, catalog, prepare.cuts())
    assert audit[audit.test == "i1"].assessment.eq("chance level").all()  # only 16 dates
    assert not audit[audit.test == "i1"].comparable.any()
    assert audit[audit.test == "i2"].directional.all()
    assert not audit.test.eq("i3").any()
    assert audit.loc[audit.test == "i1", "unknown_n5"].eq(13).all()
