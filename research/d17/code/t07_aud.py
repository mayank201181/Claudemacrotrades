"""Secondary seasonal comparison for the AUD leg. Run after t07_study."""

import math

import numpy as np
import pandas as pd
from scan_inputs import fx
from scipy.stats import hypergeom
from t07_sources import CASES, early_aud, save


def all_positive(matrix):
    # Sample a distinct historical year for each observed distance to year-end.
    # Count all positive assignments exactly, retaining repeated durations.
    h, k = matrix.shape
    dp = [0] * (1 << k)
    dp[0] = 1
    for row in matrix:
        nxt = dp.copy()
        for mask in range(1 << k):
            for slot, valid in enumerate(row):
                bit = 1 << slot
                if valid and not mask & bit:
                    nxt[mask | bit] += dp[mask]
        dp = nxt
    return dp[-1] / math.perm(h, k)


def main():
    events = pd.read_csv(CASES / "t07_events.csv")
    paths = pd.read_csv(CASES / "t07_paths.csv", parse_dates=["start", "year_cut", "month_cut"])
    cohort = events[(events.panel == "serial") & (events.k == 12) & events["first"]]
    cohort = cohort.merge(
        paths[(paths.asset == "AUDUSD") & (paths.h == "21") & (paths.status == "complete")],
        on="path_id",
    )
    candidates = cohort[cohort.dec].sort_values("start")
    control = cohort[~cohort.dec]
    positive = control[control.start < control.month_cut]
    assert len(candidates) == 6 and (candidates.year_first_pct > 0).all()
    old = early_aud()
    aud = fx("AUDUSD")
    rows = []
    for e in candidates.itertuples():
        source = old if e.start.year < 1999 else aud
        n = len(source.loc[e.start : e.year_cut]) - 1
        for year in range(1995, 2026):
            s = (old if year < 1999 else aud).loc[f"{year}-12"]
            w = s.iloc[-n - 1 :]
            val = 100 * (w.iloc[-1] / w.iloc[0] - 1) if w.notna().all() else np.nan
            if year == e.start.year:
                assert np.isclose(val, e.year_first_pct)
            rows.append(
                dict(
                    event=e.event,
                    event_year=e.start.year,
                    event_sessions=n,
                    event_pct=e.year_first_pct,
                    year=year,
                    start=w.index[0],
                    end=w.index[-1],
                    ret_pct=val,
                    signal_year=year in candidates.start.dt.year.values,
                    clock="H10 noon" if year < 1999 else "NY17",
                )
            )
    df = pd.DataFrame(rows)
    save(df, "aud_turn")
    matrix = df[~df.signal_year].pivot(index="year", columns="event", values="ret_pct").dropna()
    all_years = df.pivot(index="year", columns="event", values="ret_pct").dropna()
    observed = len(candidates)
    assert matrix.shape[0] >= observed and matrix.shape[1] == observed
    results = []
    for test, c in [("other-month 12m lows", control), ("nonzero time only", positive)]:
        k = (c.month_first_pct > 0).sum()
        results.append(
            dict(
                test=test,
                up=observed,
                n=observed,
                median_pct=candidates.year_first_pct.median(),
                base_n=len(c),
                base_up=k,
                base_median_pct=c.month_first_pct.median(),
                p_all_up=hypergeom.sf(observed - 1, observed + len(c), observed + k, observed),
            )
        )
    for test, mat in [("other Decembers", matrix), ("all Decembers", all_years)]:
        results.append(
            dict(
                test=test,
                up=observed,
                n=observed,
                median_pct=candidates.year_first_pct.median(),
                base_n=mat.size,
                base_up=int((mat > 0).to_numpy().sum()),
                base_years=len(mat),
                base_unique_dates=len(mat) * df.event_sessions.nunique(),
                base_median_pct=np.median(mat.to_numpy()),
                p_all_up=all_positive((mat > 0).to_numpy()),
            )
        )
    out = pd.DataFrame(results)
    save(out, "aud_chance")
    print(out.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
