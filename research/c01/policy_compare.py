"""Align public policy sources to inspect implementation lags. No asset data."""

import argparse
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CENTRAL_BANKS = {
    "AU": "rba",
    "NZ": "rbnz",
    "CA": "boc",
    "XM": "ecb",
    "US": "fed",
    "GB": "boe",
    "JP": "boj",
    "NO": "norges",
    "CH": "snb",
    "SE": "riksbank",
    "KR": "bok",
}


def bis_panel(path):
    def filt(k):
        return k.partition(":")[0] in {
            "FREQ",
            "REF_AREA",
            "TIME_PERIOD",
            "OBS_VALUE",
            "OBS_STATUS",
            "SOURCE_REF",
        }

    d = pd.read_csv(path, compression="zip", usecols=filt, dtype=str, keep_default_na=False)
    d.columns = [k.partition(":")[0] for k in d.columns]
    d = d[(d.FREQ.str.partition(":")[0] == "D") & (d.TIME_PERIOD >= "1999-01-01")].copy()
    d.REF_AREA = d.REF_AREA.str.partition(":")[0]
    d = d[d.REF_AREA.isin(CENTRAL_BANKS)].copy()
    d.TIME_PERIOD = pd.to_datetime(d.TIME_PERIOD)
    d.OBS_VALUE = pd.to_numeric(d.OBS_VALUE, errors="coerce")
    return d.sort_values(["REF_AREA", "TIME_PERIOD"])


def meetings(path, bank):
    with zipfile.ZipFile(path) as z:
        member = next((n for n in z.namelist() if n.endswith("/" + bank + "_meeting_dates.csv")), None)
        if not member:
            return pd.DatetimeIndex([])
        with z.open(member) as m:
            raw = pd.read_csv(m)
            return (
                pd.DatetimeIndex(raw.loc[raw[bank + "_meeting_date_indicator"] == 1, "date"])
                .dropna()
                .unique()
                .sort_values()
            )


def differences(p, target, verbose=False, official=False):
    from policy import calendar, jp_metadata, levels

    if official:
        print("BIS JP gaps/statement dates", jp_metadata(p))

    allbis = bis_panel(p / "bis_bulk")
    cal = pd.read_csv(p / "ird", parse_dates=["date", "time_utc"])
    for country, bank in CENTRAL_BANKS.items():
        if target and country not in target:
            continue
        print(" ------ ", country)
        print("BIS coverage")
        full = allbis[allbis.REF_AREA == country]
        print(
            full.groupby(["SOURCE_REF", "OBS_STATUS"])
            .TIME_PERIOD.agg(["min", "max", "size"])
            .to_string()
        )
        data = full.set_index("TIME_PERIOD").OBS_VALUE.dropna().round(6)
        if official:
            data, _ = levels(p, allbis, country)
        changes = data.loc[(data.fillna(np.inf).diff() != 0)].to_frame("rate")
        print(
            "missing",
            data.isna().sum(),
            "gaps",
            data.index.to_series().diff().max(),
            "changes",
            len(changes),
        )
        changes["bp"] = changes.rate.diff() * 100
        m = meetings(p / "meet", bank)
        if len(m):
            changes["lag_cal"] = changes.index.to_series().map(lambda dt, m=m: (dt - m.asof(dt)).days)
        rc = cal[cal.bank == bank].copy()
        print("decisions", len(rc), rc.time_utc.min(), rc.time_utc.max())
        if len(rc):
            rc.index = rc.date
            if official:
                rc = calendar(p, bank)
            paired = rc.assign(decision=rc.index).reindex(changes.index, method="ffill")
            changes["lag_ird"] = (changes.index.to_series() - paired.decision).dt.days
            changes["bp_ird"] = paired.change_bp
            changes["rate_ird"] = paired.rate
            print("change time lag (days) and bp discrepancy")
            print(changes.lag_ird.value_counts().sort_index().to_dict())
        if verbose:
            print(changes.to_string())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--keys", nargs="*")
    cli.add_argument("--detail", action="store_true")
    cli.add_argument("--official", action="store_true")
    args = cli.parse_args()
    differences(
        args.root / ("raw" if args.official else "probe"), args.keys, args.detail, args.official
    )
