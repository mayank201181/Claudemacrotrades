"""Check the native chart clocks, public release files and instrument IDs. No outcomes."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import pandas as pd


def chart_summary(archive):
    """Report timing only. Do not export vendor prices."""
    info = []
    for raw in sorted((archive / "cash/raw/yahoo_day").glob("*/*.json.gz")):
        with gzip.open(raw) as stream:
            rec = json.load(stream)["chart"]["result"][0]
        meta = rec["meta"]
        current = meta["currentTradingPeriod"]["regular"]
        tz = meta["exchangeTimezoneName"]
        start, stop = [pd.Timestamp(current[name], unit="s", tz="UTC")
                       for name in ("start", "end")]
        stamps = pd.DatetimeIndex(pd.to_datetime(rec["timestamp"], unit="s", utc=True))
        local = stamps.tz_convert(tz)
        slots = pd.Series(local.strftime("%H:%M")).value_counts()
        info.append(dict(asset=raw.parent.name, ticker=meta["symbol"],
                         zone=tz, native_start=start.tz_convert(tz).isoformat(),
                         native_end=stop.tz_convert(tz).isoformat(),
                         ny_end=stop.tz_convert("America/New_York").strftime("%H:%M"),
                         weekday_weekend=int((local.weekday >= 5).sum()),
                         native_modes=slots.head(5).to_dict()))
    return pd.DataFrame(info)


def first_editions(archive):
    """Verify three-month comparison legs against each first published vintage."""
    frame = pd.read_csv(archive / "macro/raw/cli_vintage.csv", dtype={"EDITION": str})
    reports = []
    for area, name in [("USA", "growth_us"), ("OECD", "growth_oecd")]:
        dated = pd.read_csv(archive / "macro" / (name + ".csv"))
        data = frame.loc[frame.REF_AREA == area].set_index(["TIME_PERIOD", "EDITION"]).OBS_VALUE
        editions = frame[frame.REF_AREA == area].groupby("TIME_PERIOD").EDITION.min()
        for row in dated.itertuples():
            edition = row.edition.replace("-", "")
            month = pd.Period(row.reference, "M")
            change = data[str(month), edition] - data[str(month - 3), edition]
            reports.append(dict(area=area, edition=edition, reference=str(month),
                                values_agree=abs(change-row.value)<1e-9,
                                first_edition=editions[str(month)]==edition,
                                lag_safe=pd.Timestamp(row.available_utc) >=
                                (month+2).start_time.tz_localize("UTC")))
    return pd.DataFrame(reports)


def trace_policies(archive):
    """Compare dated rates to decision-level and effective-level evidence."""
    frame = pd.read_csv(archive / "policy/rates.csv")
    grouped = []
    for currency, rows in frame.groupby("currency"):
        decision = pd.to_datetime(rows.decision_date)
        effective = pd.to_datetime(rows.effective_date)
        available = pd.to_datetime(rows.available_utc, format="mixed", utc=True)
        # Check changes used before either documented event day, allowing for local UTC offsets.
        midnight = decision.fillna(effective).dt.tz_localize("UTC")
        delay_hours = (available - midnight).dt.total_seconds().div(3600)
        grouped.append(dict(currency=currency, records=len(rows), explicit_null=int(rows.rate.isna().sum()),
                            effective_only=int(rows.quality.eq("effective_only").sum()),
                            min_clock_margin_h=delay_hours.min(), max_clock_margin_h=delay_hours.max(),
                            available_in_order=available.is_monotonic_increasing,
                            decision_after_effective=int(decision.gt(effective).sum())))
    return pd.DataFrame(grouped)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    args = p.parse_args()
    print(chart_summary(args.archive).to_string(index=False))
    editions = first_editions(args.archive)
    print(editions.groupby("area")[["values_agree", "first_edition", "lag_safe"]].sum())
    print(editions.loc[~editions.iloc[:, 3:].all(axis=1)].head().to_string(index=False))
    print(trace_policies(args.archive).to_string(index=False))
