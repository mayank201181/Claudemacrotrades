"""Post-freeze check of the 2025 CFTC backlog. Does not alter any main estimate.

The 18 November bulletin scheduled 16 December 2025 positions for 6 January
2026. The 9 December update moved that report to 23 December 2025. Rerun
only the two position sensitivities with 2025 present, holding k, ranking,
price data and every other report fixed. A published schedule cannot prove
the precise posting timestamp.
"""
import pandas as pd

from state import INPUTS, TABLES, TFF, neighbours, save

CFTC = "https://www.cftc.gov/PressRoom/PressReleases/"
POSITION = pd.Timestamp("2025-12-16")
REVISED = pd.Timestamp("2025-12-23")
ANCHOR = pd.Timestamp("2025-12-24")


def main():
    cases = pd.read_csv(TABLES / "state_cases.csv", index_col="year", parse_dates=["entry", "position_date"])
    original = pd.read_csv(TABLES / "state_comparison.csv")
    reports = pd.read_csv(INPUTS / "state_tff.csv.gz", parse_dates=["position_date"])
    assert cases.loc[2025, TFF].isna().all()
    assert POSITION + pd.Timedelta(days=7) == REVISED <= ANCHOR
    revised = reports[reports.position_date.eq(POSITION)].set_index("currency")
    assert sorted(revised.index) == ["AUD", "EUR"]
    assert reports.loc[reports.position_date <= ANCHOR - pd.Timedelta(days=7), "position_date"].max() == POSITION
    info = dict(label="Supplement only, scheduled release", position_date=POSITION,
                schedule_18nov="2026-01-06", schedule_09dec=REVISED,
                source_18nov=CFTC + "9138-25", source_09dec=CFTC + "9147-25")
    cases.loc[2025, "position_date"] = POSITION
    for currency, r in revised.iterrows():
        net = int(r.lev_long) - int(r.lev_short)
        pct = 100 * net / int(r.open_interest)
        cases.loc[2025, currency + "_lev_pct_oi"] = pct
        info[currency + "_lev_net_2025"] = net
        info[currency + "_lev_pct_oi_2025"] = pct

    _, summary = neighbours(cases)
    primary = summary[summary.design == "primary"]
    assert primary.near_entry_dates.tolist() == original[original.design == "primary"].near_entry_dates.tolist()
    screen = summary[summary.design != "primary"].drop(columns="pooled_primary_all_k").copy()
    assert len(screen) == 6 and screen.eligible.eq(16).all()
    for row in screen.itertuples():
        days = (row.near_entry_dates + "|" + row.rest_entry_dates).split("|")
        assert sorted(int(d[:4]) for d in days) == list(range(2010, 2026))
    save(screen.assign(**info), "2025")
    print("2025 CFTC supplemental check complete. Main samples unchanged.")


if __name__ == "__main__":
    main()
