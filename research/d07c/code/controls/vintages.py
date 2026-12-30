"""Check archived calendar revisions against ONS histories, never using prices.

The retail growth triangle contains monthly editions only. No event clocks or
signals are inferred from these data. Releases with a missing edition are skipped.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from events import UK


def verify_vintages(monthly):
    v = pd.read_parquet(UK / "vintage.parquet")
    out = []
    for item, series, lag in [("retail", "RSI_MOM", 1), ("cpi", "D7G7", 1),
                              ("claims", "BCJD", 1), ("unemp", "MGSX", 2)]:
        precision = "month" if item == "retail" else "day"
        z = v[v.series_id.eq(series) & v.frequency.eq("M") &
              v.vintage_date_precision.eq(precision)].copy()
        assert z.route.isin(["triangle"] if item == "retail" else ["series_json", "web_archive"]).all()
        z["ref"] = pd.PeriodIndex(z.reference_period.astype(str), freq="M")
        if item == "retail":
            z["vintage_date"] = z.vintage_date.dt.to_period("M")
        table = z.pivot(index="vintage_date", columns="ref", values="value").sort_index()
        values = table.ffill()
        if item == "claims":
            # Compare flows, not counts. Use each edition's own previous month.
            assert values.columns.is_monotonic_increasing
            values = values - values.reindex(columns=values.columns-1).to_numpy()
        for row in monthly[monthly.item.eq(item) & monthly.revision.notna()].itertuples():
            dt, prev = row.date, row.prior_date
            if item == "retail":
                dt, prev = map(retail_edition, [dt, prev])
            if dt not in table.index or prev not in table.index:
                continue
            first_period = (prev if item == "retail" else prev.to_period("M")) - lag
            new_period = first_period + 1
            if first_period not in values or new_period not in values:
                continue
            # Require each edition to show the new headline period. Never date
            # an updated rate by a later edition, or presume an absent release.
            if pd.isna(table.at[prev, first_period]) or pd.isna(table.at[dt, new_period]):
                continue
            first = values.at[prev, first_period]
            revised = values.at[dt, first_period]
            if pd.isna(first) or pd.isna(revised):
                continue
            first, revised = round(float(first), 4), round(float(revised), 4)
            # FF displays one decimal. Some source vintages preserve more.
            change = round(round(revised, 1) - round(first, 1), 1)
            out.append(dict(item=item, series=series, prior_date=row.prior_date, date=row.date,
                            ref=str(first_period), precision=precision, unit=row.unit, ff_first=row.first,
                            ff_previous=row.previous, ff_change=row.revision, archive_first=first,
                            archive_previous=revised, archive_change=change,
                            levels_agree=round(first, 1) == row.first and round(revised, 1) == row.previous,
                            revision_agrees=row.revision == change,
                            sign_agrees=np.sign(row.revision) == np.sign(change)))
    return pd.DataFrame(out)


def retail_edition(dt):
    # The FF day is independently observed. The delayed July 2025 report
    # maps to the August edition, though published on 5 September.
    return pd.Period("2025-08") if dt == pd.Timestamp("2025-09-05") else dt.to_period("M")
