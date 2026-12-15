"""Frozen A68-F1 aggregate study. No downloads and no live trading decisions.

Run with "python -m flows.followup --weekly weekly.csv --monthly monthly.csv
--monthly-japan monthly_japan.csv --out results.csv". The Japan-specific
monthly input has the same format as the broad panel. In the Friday panel
jp_hedged is Japanese US-only hedged flow in USD bn, and spread_jp is the
US minus Japan 2-year differential in bp. Blank fields remain missing.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from . import study as s

DESIGN = "73e6f68e5867783c9c2244df041e9eda252d701003f7f0e89761f7c5ed50c7f8"
ORIGINAL = "1179b1f22d5a484e8a90f843ea16c72016c0768241e2133025a883c5a8bbf04a"
START = {"widest": pd.Timestamp("2016-07-15"), "japan_2019": pd.Timestamp("2019-01-04")}
COLUMNS = ["flow", "hedged", "jp_hedged", "DXY", "SPX", "VIX", "spread", "spread_jp",
           *s.CURRENCIES, *s.CURRENCIES.values(), "MOF", "KSD"]


def verify_design():
    for name, digest in [("definitions.md", ORIGINAL), ("definitions_followup.md", DESIGN)]:
        if hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() != digest:
            raise ValueError("Frozen design does not match " + name)


def _months(frame, start):
    m = s._calendar(frame if frame is not None else pd.DataFrame(), weekly=False)
    # A month-end MTD observation is a forecast input. Only a true full-month
    # series is eligible for the contemporaneous correlation with TIC.
    m = m.reindex(columns=["flow", "flow15", "flow_actual", "TIC", "released"])
    m = m.loc[start.replace(day=1):"2026-11-30"].copy()
    m["released"] = pd.to_datetime(m.released, errors="raise").dt.normalize()
    m = m.astype({k: float for k in m if k != "released"})
    if np.isinf(m.drop(columns="released").to_numpy()).any():
        raise ValueError("Non-finite monthly value")
    if (m.released <= m.index).any():
        raise ValueError("Target announced before month-end")
    m.loc[m.released.isna() | (m.released > pd.Timestamp("2026-12-15")), "TIC"] = np.nan
    return m


def _predict(add, signal, returns, controls, horizons):
    # Values, matching and draws are frozen per basket. Months and weeks are
    # never compressed around gaps, including at the 2019 sample boundary.
    d = signal.index
    null = s._nulls(signal, np.random.default_rng(s.SEED)) if len(d) >= 79 else None
    for h in horizons:
        target = returns.shift(-h)
        oos = d + pd.Timedelta(weeks=h) >= s.FIRST_HOLDOUT
        for sample, candidates in (("all_eligible", signal.to_numpy()[:, None]),
                                   ("matched", null)):
            out = (s._evaluation(controls, target, candidates, h, oos)
                   if len(d) and candidates is not None else {"n": 0})
            add("lead", sample, f"t+{h}", **out)


def _scope(rows, w, month, scope):
    start = START[scope]
    japan = scope == "japan_2019"
    a = w.loc[start:]
    f, hedge = (a.Japan, a.jp_hedged) if japan else (a.flow, a.hedged)

    def pct(key):
        return (100 * w[key].pct_change(fill_method=None)).loc[start:]

    def add(section, sample, cell, **values):
        outcome, regressors = target, spec
        if section == "currency":
            outcome, regressors = cell.split("_")[0], ""
        elif section in ("official", "nowcast"):
            outcome, regressors = "TIC" if section == "nowcast" else cell, ""
        elif section == "reverse":
            outcome, regressors = "flow", "SPX_DXY_lags"
        elif section != "lead":
            regressors = ""
        rows.append(dict(scope=scope, target=outcome, controls=regressors, section=section,
                         basket=basket, sample=sample, cell=cell, **values))

    eq = pct("SPX")
    vol = w.VIX.diff().loc[start:]
    spread = w.spread.diff().loc[start:]
    dy = pct("DXY")
    for basket, x in (("unhedged", f), ("combined", f + hedge)):
        target, spec = "DXY", "desk"
        s._replicate(add, x, dy, a.DXY)
        _predict(add, x, dy, [eq, vol, spread], (1, 2, 4))
        s._reverse(add, x, eq, dy)
        s._regimes(add, x, eq, dy, spread)
        if japan:
            target = "USDJPY"
            for spec, dr in (("us_jp", w.spread_jp.diff().loc[start:]), ("desk", spread)):
                _predict(add, x, pct(target), [eq, vol, dr], (1, 2, 3, 4))
    for basket, pair in s.CURRENCIES.items():
        if japan and basket != "Japan":
            continue
        y = pct(pair)
        for h in (0, 1):
            add("currency", "longest", pair + f"_t+{h}", **s._concurrent(a[basket], y.shift(-h)))
    for basket, key in (("Japan", "MOF"), ("Korea", "KSD")):
        if not japan or basket == "Japan":
            s._official(add, key, a[basket], a[key])

    basket = "unhedged"
    m = _months(month, start)
    s._official(add, "TIC", m.flow_actual, m.TIC)
    for day, key in ((0, "flow"), (15, "flow15")):
        add("nowcast", "monthly", key, **s._nowcast(m.assign(x=m[key]), day))


def run(weekly, monthly=None, monthly_japan=None):
    """Compute both DXY grids and both USDJPY spread controls in a single family."""
    verify_design()
    w = s._calendar(weekly).reindex(columns=COLUMNS).loc[:s.LAST].astype(float)
    if np.isinf(w.to_numpy()).any():
        raise ValueError("Infinite observation")
    for key in ("DXY", "SPX", "VIX", *s.CURRENCIES.values()):
        if (w[key] <= 0).any():
            raise ValueError("Use positive levels for " + key)
    rows = []
    _scope(rows, w, monthly, "widest")
    _scope(rows, w, monthly_japan, "japan_2019")
    result = pd.DataFrame(rows)
    keys = ["p", "shuffle_p", "lag_p"]
    for key in keys:
        if key not in result:
            result[key] = np.nan
    is_lead = result.section == "lead"
    p = result.loc[is_lead, keys].to_numpy(dtype=float)
    result.loc[is_lead, ["q", "shuffle_q", "lag_q"]] = s._bh(p.ravel()).reshape(p.shape)
    result["predictive_tests"] = int(np.isfinite(p).sum())
    result["cells"] = len(result)
    # A fresh, real-time holdout and the desk's remaining promotion checks
    # cannot be supplied by this retrospective panel.
    result["verdict"] = "DESCRIPTIVE ONLY"
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("weekly", "monthly", "monthly-japan", "out"):
        ap.add_argument("--" + name, required=True, type=Path)
    args = ap.parse_args()
    frames = [pd.read_csv(path, index_col=0)
              for path in [args.weekly, args.monthly, args.monthly_japan]]
    run(*frames).to_csv(args.out, index=False, float_format="%.12g")


if __name__ == "__main__":
    main()
