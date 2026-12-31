"""Independent reconciliations for topic 7. Run after t07_study and t07_chart."""

import json

import numpy as np
import pandas as pd
from common import AUDIT, END, D
from scipy.stats import hypergeom
from t07_sources import CASES, LOOKBACKS, inputs


def load(key, **kwargs):
    return pd.read_csv(CASES / f"t07_{key}.csv", **kwargs)


def check_low_links(events, groups, pmi):
    pub = pd.to_datetime(events.pmi_at, utc=True)
    t = pd.to_datetime(events.utc, utc=True)
    assert ((pub <= t) | pub.isna()).all()
    assert events.event.is_unique and (events.signal <= END).all()
    assert (events.price < events.prior_min).all()
    assert set(events.k) == set(LOOKBACKS)
    assert (events.late == (events.signal.dt.day >= 15)).all()
    assert (events.dec == (events.signal.dt.month == 12)).all()
    late = events.loc[events.late]
    first = ~late.assign(month=late.signal.dt.to_period("M")).duplicated(
        ["panel", "metal", "k", "month"]
    )
    assert (first == late["first"]).all() and not events.loc[~events.late, "first"].any()
    for e in events.itertuples():
        s = groups[e.panel][e.metal]
        i = s.t.get_loc(e.signal)
        j = s.t.get_loc(e.lookback_start)
        if e.k <= 12:
            cut = e.signal - pd.DateOffset(months=e.k)
            assert s.t[j] > cut and s.t[j - 1] <= cut
        else:
            assert i - j + 1 == e.k
        marks = s.close.iloc[j : i + 1].to_numpy()
        assert len(marks) == e.lookback_n and np.isfinite(marks).all()
        assert marks[-1] < np.min(marks[:-1])
        if e.pmi == "unknown":
            assert pd.isna(e.pmi_at)
        else:
            v = pmi.index.searchsorted(pd.Timestamp(e.utc), side="right") - 1
            assert pmi.index[v] == pd.Timestamp(e.pmi_at) and pmi.iloc[v] == e.pmi_level


def check_returns(groups, links, paths, events):
    instruments = {s.label: s for block in groups.values() for s in block.values()}
    instruments.update({s.label: s for s in links.values()})
    unique = events.drop_duplicates("path_id").set_index("path_id")
    assert (paths.groupby("path_id").size() == 16).all()
    assert not paths.duplicated(["path_id", "asset", "h"]).any()
    assert set(paths.path_id) == set(unique.index)
    for row in paths.itertuples():
        s = instruments[row.series]
        signal = unique.at[row.path_id, "signal"]
        if pd.notna(row.start):
            assert row.start >= signal
        if row.status not in ("complete", "gap"):
            assert pd.isna(row.ret_pct)
            continue
        i, j = s.t.get_loc(row.start), s.t.get_loc(row.end)
        opening = row.asset == "SSE"
        assert j - i + int(opening) == row.sessions
        if row.h != "LNY":
            assert row.sessions == int(row.h)
        else:
            assert j + 1 == s.t.searchsorted(unique.at[row.path_id, "lny"])
        if row.end.year > signal.year:
            assert (
                row.year_cut
                == s.t[s.t.searchsorted(pd.Timestamp(signal.year, 12, 31), side="right") - 1]
            )
        if row.series.startswith("serial_"):
            value = np.prod(1 + s.ret.to_numpy()[i + 1 : j + 1]) - 1
        else:
            value = s.close.iat[j] / (s.opening.iat[i] if opening else s.close.iat[i]) - 1
        if not np.isfinite(s.close.to_numpy()[i : j + 1]).all():
            value = np.nan
        if row.status == "gap":
            assert np.isnan(value) and pd.isna(row.ret_pct)
            continue
        assert np.isclose(100 * value, row.ret_pct, rtol=1e-6, atol=1e-7)
        for period in ["month", "year"]:
            if pd.notna(getattr(row, period + "_cut")):
                a = getattr(row, period + "_first_pct")
                b = getattr(row, period + "_last_pct")
                assert np.isclose((1 + a / 100) * (1 + b / 100), 1 + value, rtol=2e-7)


def check_totals(events, paths):
    splits = load("splits")
    subset = splits[(splits.rule == "first_15_end") & (splits.split == "all")]
    expanded = events.loc[events["first"]].merge(paths, on="path_id", how="inner")
    complete = expanded.loc[expanded.status == "complete"]
    for r in subset.itertuples():
        block = complete[
            (complete.panel == r.panel)
            & (complete.k == r.k)
            & (complete.asset == r.asset)
            & (complete.h == r.h)
        ]
        for flag, tag in [(True, ""), (False, "base_")]:
            selected = block.loc[block.dec == flag, "ret_pct"]
            assert len(selected) == getattr(r, tag + "n")
            assert (selected > 0).sum() == getattr(r, tag + "up")
            assert np.isclose(
                selected.median(),
                getattr(r, tag + "median_pct"),
                atol=2e-6,
                rtol=1e-6,
                equal_nan=True,
            )
        if r.n and r.base_n:
            right = hypergeom.sf(r.up - 1, r.n + r.base_n, r.up + r.base_up, r.n)
            assert np.isclose(r.p_ge, right)
    paired = load("duration_controls")
    ev = events.set_index("event")
    for col in ["panel", "k", "metal"]:
        assert (paired.event.map(ev[col]) == paired.control.map(ev[col])).all()
    assert paired.event.map(ev.dec).all() and not paired.control.map(ev.dec).any()
    for cut in ["month", "year"]:
        both = paired[paired[cut + "_cut"].notna()]
        a = both[cut + "_first_pct"]
        b = both[cut + "_last_pct"]
        assert np.allclose((1 + a / 100) * (1 + b / 100), 1 + both.control_pct / 100, rtol=2e-7)
    r = subset.query("panel=='serial' and k==12 and asset=='own' and h=='21'").iloc[0]
    assert (r.up, r.n, r.base_up, r.base_n) == (5, 6, 31, 77)
    assert round(r.median_pct, 2) == 1.93 and round(r.base_median_pct, 2) == -0.43
    b = load("breadth")
    full = b[b.clear & (b.k == 12) & (b["first"] == 15) & (b["last"] == 30)]
    for flag, expected in [(True, (1, 9)), (False, (2, 99))]:
        m = full[full.month.str.endswith("-12") == flag]
        assert ((m.breadth >= 3).sum(), len(m)) == expected
    print("Three-name month null tail", hypergeom.sf(0, len(full), 3, 9))
    print("Verified event labels", len(events), "paths", len(paths), "comparisons", len(subset))


def main():
    groups, links, lunar, pmi = inputs()
    events = load("events", parse_dates=["signal", "lookback_start", "lny"])
    paths = load("paths", parse_dates=["start", "end", "month_cut", "year_cut"])
    check_low_links(events, groups, pmi)
    check_returns(groups, links, paths, events)
    check_totals(events, paths)
    audit = load("audit", parse_dates=["date"])
    assert audit.date.nunique() == len(AUDIT)
    assert (audit.groupby("symbol").date.nunique() == len(AUDIT)).all()
    assert audit[audit.status == "unknown"].used.isna().all()
    assert (D / "charts/t07_turn.png").read_bytes().startswith(b"\x89PNG")
    result = json.loads((D / "notes/t07_result.json").read_text())
    assert result["n"] == 6 and result["topic"] == 7 and result["grade"] == "scan"


if __name__ == "__main__":
    main()
