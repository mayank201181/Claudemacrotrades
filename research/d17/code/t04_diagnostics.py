"""Descriptive stability, timing, December controls and outlier checks at S5."""
import numpy as np
import pandas as pd

from t04_inputs import C, save
from t04_study import GATES, choose, compare, counts

WINDOW = "last prior month close to S5 close, 5 sessions"
LEGS = {"prior_month": "month before anchor, final close to final close",
        "prior5": "last 5 sessions ending at anchor"}


def read_cases():
    def read(name):
        return pd.read_csv(C / f"t04_{name}.csv", dtype={"d16_gate": "boolean", "above": "boolean"})
    return pd.concat([read("cases"), read("alternate_cases")], ignore_index=True)


def stress(base, x, records):
    ordered = x.sort_values(["delta", "month"])

    def record(sample, change, removed):
        records.append({**base, "round_trip_bp": .5, "stress": change, "removed": removed, **compare(sample, .5)})

    record(x, "full", "")
    jan, non = ordered[ordered.jan], ordered[~ordered.jan]
    record(ordered.drop(jan.index[0]), "remove strongest January", jan.month.iat[0])
    record(ordered.drop(jan.index[-1]), "remove weakest January", jan.month.iat[-1])
    for year in jan.year.sort_values():
        record(x[x.year != year], "remove event year from both pools", str(year))
    # Symmetric by rank, stable date order for ties.
    lo, oth = max(1, len(jan)//10), max(1, len(non)//10)
    both = pd.concat([jan.iloc[lo:-lo], non.iloc[oth:-oth]])
    record(both, "trim floor(10%) per tail, min 1 per pool", ",".join(
        ordered.loc[~ordered.index.isin(both.index), "month"].sort_values()))


def matched(base, x, records, summary):
    """Match on known preceding changes without conditioning on the outcome."""
    for variable, leg in LEGS.items():
        mark = variable + "_bp"
        case, pool = x[x.jan & x[mark].notna()], x[~x.jan & x[mark].notna()]
        cases, peers = [], []
        for k, j in case.iterrows():
            similar = pool[pool.source.eq(j.source) & pool[variable].eq(j[variable])].copy()
            similar["distance"] = (similar[mark]-j[mark]).abs()
            top = similar.sort_values(["distance", "month"]).head(3)
            supported = len(top) == 3
            if supported:
                cases.append(k)
                peers += list(top.index)
            for rank, (_, r) in enumerate(top.iterrows(), 1):
                records.append({**base, "prior_window": leg, "january": j.month, "prior_bp": j[mark],
                                "january_delta_bp": j.delta, "peer": r.month, "source": j.source,
                                "peer_prior_bp": r[mark], "peer_delta_bp": r.delta,
                                "distance_bp": r.distance, "rank": rank, "full_triplet": supported})
            if top.empty:
                records.append({**base, "prior_window": leg, "january": j.month, "prior_bp": j[mark],
                                "january_delta_bp": j.delta, "source": j.source, "full_triplet": False})
        used = x.loc[cases]
        group = x.loc[peers]
        summary.append({**base, "prior_window": leg, "jan_eligible": len(case),
                        "peer_unique": group.month.nunique(),
                        **counts(used.delta, "supported_"), **counts(group.delta, "peer_draw_"),
                        **counts(case.delta, "all_jan_"), **counts(pool.delta, "all_other_"),
                        "jan_spearman": case[mark].corr(case.delta, method="spearman"),
                        "other_spearman": pool[mark].corr(pool.delta, method="spearman")})


def run():
    f = read_cases()
    split, outliers, pairs, match, years, basis = [], [], [], [], [], []
    for (profile, tenor), g in f.groupby(["profile", "tenor"], sort=False):
        if profile not in ("D16_clock", "all_SOFR", "all_LIBOR"):
            continue
        for gate in GATES:
            group = choose(g, gate)
            base = dict(profile=profile, tenor=tenor, gate=gate, window=WINDOW, round_trip_bp=0)
            for var in ["era", "source", "trend", "ma50", "ma200", "prior5", "prior21",
                        "prior_month", "vix", "fed"]:
                for state, sample in group.groupby(var):
                    split.append({**base, "split": var, "state": state, **compare(sample)})
            if tenor != 10:
                continue
            for y, sample in group.groupby("year"):
                if sample.jan.any():
                    years.append({**base, "year": y, **compare(sample)})
            if len(group[group.jan]) >= 5:
                stress(base, group, outliers)
                matched(base, group, pairs, match)
            if profile == "D16_clock" and gate == "D16":
                job = choose(g, gate, "jobs_S5_bp")
                for h, sample in job.groupby("jobs_to_S5_sessions"):
                    split.append({**base, "window": f"payroll close to S5 close, {int(h)} sessions",
                                  "split": "sessions_remaining", "state": int(h), **compare(sample)})
    # Same-date, identical Treasury leg. Partial benchmark histories overlap.
    for asset in ["all_LIBOR", "all_SOFR", "direct_SOFR", "workbook_LIBOR", "full_day_tape"]:
        a = f[(f.profile == asset) & (f.tenor == 10)].set_index("month")
        basis.append(a[["start", "S5", "d16_gate", "jan", "year", "bp5"]].rename(columns={"bp5": asset}))
    overlaps = pd.concat([basis[0]] + [v.iloc[:, [-1]] for v in basis[1:]], axis=1)
    save(overlaps[overlaps.jan].reset_index(), "benchmarks")
    for rows, name in [(split, "splits"), (outliers, "outliers"), (pairs, "matched_cases"),
                       (match, "matched"), (years, "years")]:
        save(pd.DataFrame(rows), name)


if __name__ == "__main__":
    run()
