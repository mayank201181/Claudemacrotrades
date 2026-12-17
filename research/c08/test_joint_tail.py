"""Only synthetic inputs for the C08 joint release and event-window checks."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joint_tail as jt
from snapshots import END


def issues(n=11):
    dates = pd.bdate_range(end=END, periods=n)
    return pd.DataFrame(dict(available=dates, month=dates, date=dates,
                             eligible=True, usable=True, value=np.arange(n, dtype=float),
                             direction=(np.arange(n) % 3) - 1))


def test_turn_release_both_bounds_and_support():
    f = issues()
    f.loc[4, "usable"] = False
    f.loc[7, "eligible"] = False
    panel = jt.release_panel(f, True)
    d = f.available.to_numpy(dtype="datetime64[D]")
    ok, strict, flags = jt.released_in(panel, d[[0, 1, 3, 4, 6]], d[[2, 3, 5, 7, 8]], 2)
    assert ok.tolist() == [True, True, False, True, True]
    assert strict.tolist() == [True, True, False, False, False]
    # Release zero is the lower boundary and omitted. Release 2 is included.
    assert flags[-1].tolist() == [False, True, False, True, False]
    assert flags[1].tolist() == [True, True, True, True, True]
    duplicate = f.copy()
    duplicate.loc[2, "available"] = duplicate.available.iloc[3]
    with pytest.raises(ValueError, match="one assessment"):
        jt.release_panel(duplicate, True)


def test_official_coalescing_orientation_and_quantile_ties():
    f = issues()
    inv = jt.release_panel(f, False, inverse=True)
    assert np.flatnonzero(inv.events["hi90"]).tolist() == [0]
    assert np.flatnonzero(inv.events["lo20"]).tolist() == [9, 10]
    # One release date can carry two reference periods. Keep the later period.
    f.loc[0, "available"] = f.available.iloc[1]
    f.loc[0, "value"] = -100
    s = jt.release_panel(f.iloc[::-1], False)
    assert len(s.day) == len(f) - 1
    assert s.day[0] == np.datetime64(f.available.iloc[1], "D")
    assert np.flatnonzero(s.events["lo10"]).tolist() == [0]
    tied = jt.release_panel(f.assign(value=1.), False)
    assert all(not np.any(a) for a in tied.events.values())


@pytest.mark.parametrize("tenor", jt.TENORS)
def test_terminal_market_anchor_thresholds(tenor):
    days = pd.bdate_range(end=END, periods=tenor+1)
    for rate, initial, bump in [(False, 100., 5.), (True, -.15, .25)]:
        for direction in jt.SIGNS:
            px = np.full(tenor+1, initial)
            px[-1] += direction * bump
            s = jt.windows_for(days, tenor, px, rate)
            assert s.hits[direction].tolist() == [True] and not s.hits[-direction].any()
            px[-1] -= direction * .001
            assert not jt.windows_for(days, tenor, px, rate).hits[direction].any()
            px[-1] = 0.
            assert not len(jt.windows_for(days, tenor, px, rate).end)
    assert jt.windows_for(days, tenor).hits == {}
    assert len(jt.windows_for(days[:-1], tenor).start) == 0
    assert len(jt.windows_for([], tenor, []).start) == 0


def test_calendar_gap_density_and_observed_weekends():
    days = pd.bdate_range(end=END, periods=90)
    # A long internal gap interrupts an otherwise dense window.
    split = days.delete(range(24, 30))
    s = jt.windows_for(split, 63)
    assert not len(s.start)
    # Sparse but evenly spaced sessions fail the density test only.
    assert not len(jt.windows_for(days[::2], 21).start)
    # Daily observations including weekends are retained.
    full = pd.date_range(end=END, periods=32)
    s = jt.windows_for(full, 21)
    assert len(s.start) == len(full) - 21
    with pytest.raises(ValueError, match="calendar"):
        jt.windows_for(full[::-1], 21)


@pytest.mark.parametrize("frequency", [None, "M", "Q"])
@pytest.mark.parametrize("tenor", jt.TENORS)
def test_contracts_against_date_loop(tenor, frequency):
    d = pd.bdate_range(end=END, periods=300)
    f = issues(300).iloc[::18].copy()
    f.loc[f.index[::4], "eligible"] = False
    f["direction"] = np.where(np.arange(len(f)) % 2, 1, -1)
    lead = jt.release_panel(f, True)
    is_official = frequency is not None
    # A long publication gap can leave one print in a 63-session window.
    announcements = issues(300).iloc[::39].copy()
    announcements.loc[announcements.index[1::3], "eligible"] = False
    official = jt.release_panel(announcements, False) if is_official else None
    span = jt.windows_for(d, tenor, None if is_official else np.exp(np.arange(len(d))/300))
    month = span.start.astype("datetime64[M]").astype(int)
    bands = {band: np.unique(month)[i % 3::3] for i, band in enumerate(jt.BANDS)}
    rows = list(jt.contracts(lead, span, tenor, bands, official, frequency or "M"))
    assert len(rows) == len({r[:4] for r in rows}) == 80
    direct = []
    for i, (s, e) in enumerate(zip(span.start, span.end)):
        observations = (lead.day > s) & (lead.day <= e)
        if observations.sum() < (1 if tenor == 21 else 2):
            continue
        publications = None
        if is_official:
            publications = (official.day > s) & (official.day <= e)
            if publications.sum() < (2 if tenor == 63 and frequency == "M" else 1):
                continue
        direct.append((i, observations, publications))
    assert direct
    for label, band, da, db, strict, a, b, take in rows:
        assert len(a) == len(b) == len(take) == len(direct)
        if label in jt.TAILS:
            assert da == db == jt.TAILS[label][1]
            ka = kb = label
        else:
            assert label == band
            ka, kb = da, jt.OUTER[db]
        count = [0, 0]
        for k, (i, obs, pub) in enumerate(direct):
            assert a[k] == lead.events[ka][obs].any()
            expected = official.events[kb][pub].any() if is_official else span.hits[db][i]
            assert b[k] == expected
            assert take[k] == (month[i] in bands[band])
            if lead.strict[obs].all() and (not is_official or official.strict[pub].all()):
                count[int(not take[k])] += 1
        assert tuple(count) == strict


def test_complete_rho_crosswalk_and_missing_samples(monkeypatch):
    index = pd.DataFrame(dict(series="mock", economy="XXX", kind="fx", target="unavailable",
                              freq="M", window=[*jt.TAILS, *jt.BANDS]))
    monkeypatch.setattr(jt, "observed", lambda market, tenor: jt.windows_for([], tenor, []))
    monkeypatch.setattr(jt, "windows", lambda country, series: {b: np.array([]) for b in jt.BANDS})
    lead = {"mock": jt.release_panel(issues(), True)}

    def empty(a, b, mask, tenor, mode):
        assert len(a) == len(b) == len(mask) == 0 and mode == "outside"
        return dict(n_windows=0, n_ref=0)

    z = pd.DataFrame(jt.compute(index, lead, {}, empty))
    assert len(z) == 160 and not z.duplicated(jt.KEY).any()
    assert z.groupby("rho_id").size().tolist() == [20] * 4 + [8] * 10
    with pytest.raises(ValueError, match="Missing v1"):
        list(jt.compute(index.iloc[1:], lead, {}, empty))
