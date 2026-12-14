"""UK PAYE RTI monthly changes in thousands. No credentials or network access.

t is the flash month. The release in t+1 contains both F[t] and the second
estimate of the t-1 change. The revision is to a *change*, not to a level.
Unlike those sparse vintage series, national and components below come from
one November 2026 snapshot. They are pseudo-real-time after applying lags.
"""
from __future__ import annotations

import calendar
import csv
import json
from dataclasses import dataclass
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Panel:
    flash: pd.Series
    second: pd.Series     # t-indexed change for t-1 in the vintage reporting F[t]
    revision: pd.Series   # t-indexed, second[t] - flash[t-1]
    source: pd.Series
    national: pd.Series   # revised monthly UK changes, excluding last flash
    components: pd.DataFrame


def _months(first, last):
    return pd.period_range(first, last, freq="M")


def _one(rows):
    row, = rows
    return row


def _events(path):
    """Compare feeds on common dates. Only an intact release supplies a pair."""
    reference = {}
    missing = []
    repeated = 0
    for issue in _months("2023-01", "2026-04"):
        doc = json.loads(path(f"calendar-{issue}.json").read_bytes())
        event = _one(row for row in doc["body"]["result"]
                     if row["title"] == "HMRC Payrolls Change *" and row["country"] == "GB")
        t = issue - 1
        day = event["date"][:10]
        if (day[:7] != str(issue) or event["period"] != f"{calendar.month_abbr[t.month]}. {t.year}"
                or event["currency"] != "GBP" or event["scale"] != "K"):
            raise ValueError(f"Check payroll event {issue}")
        a, p = event["actual"], event["previous"]
        if a is None:
            missing.append(str(issue))
        # The old feed duplicated prior flashes. This is a source integrity
        # check only. Do not remove individual zero revisions in later data.
        if pd.Period("2023-02") <= issue <= pd.Period("2024-09"):
            repeated += int(p == list(reference.values())[-1][0])
        reference[day] = (a, p)
    if missing != ["2024-09", "2025-10", "2025-11", "2026-04"] or repeated != 20:
        raise ValueError("Unexpected TradingView history or prior-field treatment")

    supplement = {}
    for row in json.loads(path("paye-supplement.json").read_bytes()):
        item = row["data"]
        if item.get("source") == "myfxbook" and item.get("event", "").startswith("HMRC Payrolls Change ("):
            supplement[item["date"]] = (
                float(item["actual"].removesuffix("K")), float(item["previous"])
            )
    if len(supplement) != 8:
        raise ValueError("Unexpected coverage in the supplementary release archive")

    pairs = {day: (a, p, "TradingView") for day, (a, p) in reference.items() if a is not None}
    tv_matches = myfx_matches = count = 0
    with path("paye-calendar.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["COUNTRY"] != "GB" or not row["EVENTS"].startswith("HMRC Payrolls Change"):
                continue
            day = row["DATETIME"][:10]
            if day not in reference:
                raise ValueError(f"Unmatched release date {day}")
            count += 1
            if row["ACTUAL"]:
                pair = tuple(float(row[key].removesuffix("K")) for key in ("ACTUAL", "PREVIOUS"))
                tv_matches += int(reference[day] == pair)
                myfx_matches += int(supplement.get(day) == pair)
                pairs[day] = (*pair, "MarketAnalysis")
            else:
                if day != "2025-05-13":
                    raise ValueError("Unexpected blank payroll event")
                pairs[day] = (*supplement[day], "Myfxbook")
    if (count, tv_matches, myfx_matches) != (13, 10, 7):
        raise ValueError("Calendar overlap checks failed")
    return {
        pd.Period(day[:7], freq="M") - 1: (a, p if day >= "2024-11-01" else np.nan, source)
        for day, (a, p, source) in pairs.items()
    }


def _snapshot(path, issue):
    """Read Table 1 within a single publication month, returning changes (k)."""
    doc = json.loads(path(f"paye-{issue}.json").read_bytes())
    if issue.month <= 8:
        employee = _one(item for item in doc if item["label"] == "Payrolled employees")
        points = dict(_one(item.items()) for item in employee["data"])
        series = pd.Series(points, dtype=float)
        series.index = pd.PeriodIndex(series.index, freq="M")
        if not series.index.equals(_months("2020-01", issue - 1)):
            raise ValueError(f"Discontinuous Times chart {issue}")
        change = series.diff().iloc[1:]
    else:
        source = _one(item for item in doc["series"] if item["id"] == "ukpypemc")
        suffix = f"/rtisa{calendar.month_abbr[issue.month].lower()}2026.xlsx"
        if source["special"] != "paye_change" or not all(
            row["source_url"].endswith(suffix) for row in source["data"]
        ):
            raise ValueError(f"Unexpected RTI workbook in {issue}")
        change = pd.Series({row["date"]: row["value"] for row in source["data"]}, dtype=float)
        change.index = pd.PeriodIndex(change.index, freq="M")
        if not change.index.equals(_months("2015-01", issue - 1)):
            raise ValueError(f"Missing UK monthly payroll changes in {issue}")
    if not np.isfinite(change.to_numpy()).all():
        raise ValueError(f"Non-numeric payroll data in {issue}")
    return change / 1000


def read_paye(cache):
    """Accept a cache directory or inputs.obtain's filename-to-path mapping."""
    def path(name):
        return Path(cache) / name if isinstance(cache, (str, Path)) else Path(cache[name])

    vintage = _events(path)
    for issue in _months("2026-05", "2026-11"):
        uk = _snapshot(path, issue)
        source = "Table 1 via Times" if issue.month <= 8 else "Table 1 via economic-data-dashboard"
        vintage[issue - 1] = (uk.iloc[-1], uk.iloc[-2], source)
    releases = pd.DataFrame.from_dict(
        vintage, orient="index", columns=["flash", "second", "source"]
    ).sort_index()
    releases.index = pd.PeriodIndex(releases.index, freq="M")
    flash = releases.flash
    second = releases.second.dropna()
    # Explicit calendar alignment prevents a gap from becoming a fake revision.
    revision = (second - flash.shift(1, freq="M")).dropna()
    if not flash.index.equals(_months("2022-12", "2026-10").difference(
        pd.PeriodIndex(["2024-08", "2026-03"], freq="M")
    )) or not revision.index.equals(_months("2024-10", "2026-10").difference(
        _months("2026-03", "2026-04")
    )):
        raise ValueError("Unexpected PAYE coverage")

    # Same November 2026 workbook for nine English regions and UK total.
    # October is still early. Omit it from all underlying-change series.
    national = uk.iloc[:-1]
    data = pd.read_csv(path("paye-regions.csv"))
    region = data.pivot(index="period", columns="region", values="payrolled_employees")
    region.index = pd.PeriodIndex(region.index, freq="M")
    if (region.shape[1] != 9 or not region.index.equals(_months("2014-07", "2026-10"))
            or region.isna().any().any() or not data["source_sheet"].eq("7. Employees (NUTS1)").all()
            or not (data.is_early == data.period.eq("2026-10").astype(int)).all()):
        raise ValueError("Unexpected PAYE regional coverage or early flag")
    parts = region.diff().loc[national.index] / 1000
    parts["Rest of UK and reconciliation"] = national - parts.sum(axis=1)
    if not np.allclose(parts.sum(axis=1), national, atol=1e-9, rtol=0):
        raise ValueError("Regional PAYE changes do not reconcile")
    return Panel(flash, second, revision, releases.source, national, parts)


def targets(panel):
    return {"paye_flash": panel.flash, "paye_revision": panel.revision,
            "paye_revised_proxy": panel.national}


def decomposition(panel, month):
    """Six-change regional medians for the underlying trend, ending at t-2."""
    t = pd.Period(month, freq="M")
    sample = panel.components.loc[t - 7:t - 2]
    if not sample.index.equals(_months(t - 7, t - 2)) or sample.isna().any().any():
        raise ValueError(f"Missing payroll components for {t}")
    return sample.median().to_dict()


def _bias(panel, t):
    y = panel.revision.loc[:t - 1].tail(6).to_numpy(dtype=float)
    return y, float(y.sum() / (len(y) + 2))


def uncertainty(panel, month, s):
    """Return bias, noise variance and flash half-width. Revision uses half."""
    y, bias = _bias(panel, pd.Period(month, freq="M"))
    denom = len(y) + 2
    variance = float((((y - bias) ** 2).sum() + 2 * s**2) / denom)
    return bias, variance, sqrt(s**2 + variance * (1 + 1 / denom))


def forecasts(panel, month):
    """t indexes each specific forecast target, not the publication month."""
    t = pd.Period(month, freq="M")
    dates = panel.components.index
    out = {}
    # N[t] is a separate one-step revised proxy, with data ending at t-1.
    if dates.min() <= t - 6 and t - 1 <= dates.max():
        out["paye_revised_proxy"] = {"RG6": sum(decomposition(panel, t + 1).values())}
    if dates.min() <= t - 7 and t - 2 <= dates.max():
        trend = sum(decomposition(panel, t).values())
        _, bias = _bias(panel, t)
        out["paye_flash"] = {"RG6F": trend - bias}
        if t - 1 in panel.flash:
            prior = float(panel.flash[t - 1])
            out["paye_revision"] = {"RSH": bias + 0.5 * (trend - prior - bias)}
    return out
