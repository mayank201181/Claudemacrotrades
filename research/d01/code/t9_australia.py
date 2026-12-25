"""Australian labour releases, Jan 2015–Nov 2026. Run with Python 3.12.

Cache public sources in $D01_WORK/t9. The historic calendar is retrospective.
Use each previous headline as carried, never the later event's "previous" field.
"""
import json
import os
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "t9"
CUT = pd.Timestamp("2026-12-14")
RAW = "https://raw.githubusercontent.com/"
RBA = "https://www.rba.gov.au/statistics/tables/"
FX_FILES = ["2014-2017.xls", "2018-2022.xls", "2023-current.xls"]
HISTORY = RAW + "amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/"
INV = RAW + "yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/"
WIRE = RAW + "bruce851117/mh-archive-pipeline/ff6b098987f02cd7b1dff563f94c26a9bf4c5e20/"
NEXT = {
    "calendar.csv": (RAW + "mayank201181/Claudemacrotrades/012fce46b13d0639bb20d27cdb701380eac380e1/"
                     "countries/calendar.csv"),
    "KFtoday.json": (RAW + "Keyvaniath/bpleone-options-desk/20530d3f5b4bd464d16343aece90b8e0a3ab89cc/"
                     "data/econ-calendar-thisweek.json"),
    "QFtoday.json": (RAW + "QuarkFX/forex-economic-calendar/f78160bc8e8d25888dbe542bd02d068f16a1eb7c/"
                     "output/myfxbook_thisweek.json"),
}


def get(name, url):
    path = WORK / name
    if not path.exists():
        WORK.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, timeout=60, allow_redirects=False)
        r.raise_for_status()
        if r.status_code != 200:
            raise ValueError(f"Unavailable {name}")
        path.write_bytes(r.content)
    return path


def crosscheck(au):
    """Cross-check the date and actual of every event, including the carry seed."""
    for year, group in au.loc[:"2026-06"].groupby(lambda d: d.year):
        src = get(f"inv{year}.csv", INV + f"data/Economic_Calendar/{year}/{year}_calendar.csv")
        other = pd.read_csv(src, index_col="Date", parse_dates=["Date"])
        other = other[(other["Cur."] == "AUD") & other.Event.str.startswith("Unemployment Rate")]
        actual = other.Actual.str.rstrip("%").astype(float).reindex(group.index)
        if not (actual == group.actual).all():
            raise ValueError(f"Conflicting archive for {year}")
    for d, row in au.loc["2026-07":].iterrows():
        src = get(f"{d:%m-%d}-wm.json", WIRE + f"data/archive/{d:%Y/%m/%Y-%m-%d}.json")
        matches = [re.match(r"Australian Unemployment Rate Actual ([0-9.]+)%", x["headline"])
                   for x in json.loads(src.read_bytes()) if x["taipei_date"] == str(d.date())]
        if {float(m[1]) for m in matches if m} != {row.actual}:
            raise ValueError(f"Unconfirmed print for {d}")


def releases():
    data = pd.read_csv(get("ff.csv", HISTORY + "forex_factory_history.csv"),
                       names=["time", "ccy", "impact", "event", "actual", "forecast", "previous"])
    rows = data[(data.ccy == "AUD") & (data.event == "Unemployment Rate")]
    local = pd.to_datetime(rows.time, utc=True).dt.tz_convert("Australia/Sydney")
    au = rows.set_index(local.dt.tz_localize(None)).sort_index().loc["2014-12":CUT]
    if not ((au.index.dayofweek == 3) & (au.index.hour == 11) & (au.index.minute == 30)).all():
        raise ValueError("Unexpected ABS time")
    au.index = au.index.normalize().rename("release_date")
    if not au.index.to_period("M").equals(pd.period_range("2014-12", "2026-11", freq="M")):
        raise ValueError("Missing, duplicated or extra release")
    au = au[["actual", "forecast", "previous"]].apply(lambda x: x.str.rstrip("%").astype(float))
    crosscheck(au)
    au["carry"] = au.actual.shift()
    au = au.iloc[1:].copy()
    au["surprise_pp"] = (au.actual - au.carry).round(1)
    au["forecast_equals_carry"] = au.forecast.eq(au.carry)
    jobs = data[(data.ccy == "AUD") & (data.event == "Employment Change")].copy()
    stamp = pd.to_datetime(jobs.time, utc=True).dt.tz_convert("Australia/Sydney")
    jobs = jobs.set_index(stamp.dt.tz_localize(None)).sort_index().loc["2015":CUT]
    if not jobs.index.equals(au.index + pd.Timedelta(hours=11, minutes=30)):
        raise ValueError("Employment and unemployment timestamps differ")
    numbers = jobs[["actual", "forecast"]]
    if not numbers.apply(lambda col: col.str.endswith("K")).all().all():
        raise ValueError("Unexpected employment units")
    numbers = numbers.apply(lambda col: col.str.rstrip("K").astype(float))
    au["jobs_actual_minus_forecast_k"] = (numbers.actual - numbers.forecast).to_numpy().round(1)
    if au.isna().any().any():
        raise ValueError("Incomplete release history")
    print("Revised or different previous field", (au.previous != au.carry).sum())
    return au


def next_release(carry):
    files = {k: get(k, v) for k, v in NEXT.items()}
    cal = pd.read_csv(files["calendar.csv"])
    row = cal.query("country == 'Australia' and indicator == 'unemployment'").sort_values("release_date")
    row = row[row.release_date > str(CUT.date())].iloc[0]
    ts = pd.Timestamp(f"{row.release_date} {row.release_time_local}", tz=row.tz)
    print(row.period_covered, ts.tz_convert("Asia/Singapore"), "carry", carry)
    for name, field in [("KFtoday.json", "date"), ("QFtoday.json", "datetime")]:
        snapshot = json.loads(files[name].read_bytes())
        items = snapshot if isinstance(snapshot, list) else snapshot["events"]
        for title in ("Unemployment Rate", "Employment Change"):
            event, = [x for x in items if x["country"] == "AUD" and x["title"].startswith(title)]
            if pd.Timestamp(event[field]) != ts:
                raise ValueError("Calendar time mismatch")
            if title == "Unemployment Rate" and float(event["previous"].rstrip("%")) != carry:
                raise ValueError("Previous headline mismatch")
            print(name, event["title"], event["forecast"], "prior", event["previous"])
    # RBA H5 is subject to revision. It checks the latest headline only.
    h5 = pd.read_excel(get("h05hist.xlsx", RBA + "xls/h05hist.xlsx"), skiprows=10, index_col=0)
    print("ABS via RBA H5, October 2026", round(h5.at[pd.Timestamp("2026-10-31"), "GLFSURSA"], 1))


def reactions(au):
    fx = pd.concat([pd.read_excel(get(f, RBA + "xls-hist/" + f), skiprows=10,
                                  index_col=0)["FXRUSD"] for f in FX_FILES])
    f2 = pd.read_excel(get("f02d.xlsx", RBA + "xls/f02d.xlsx"), skiprows=10,
                       index_col=0, usecols=[0, 2], nrows=4500)
    y = f2["FCMYGBAG3D"]
    # Every day in this sample is a Thursday with a Wednesday observation.
    # Use these exact dates on both legs. No fill across a gap.
    for s in (fx, y):
        if not s.index.is_unique:
            raise ValueError(f"Duplicate {s.name}")
        print(s.name, s.loc[:CUT].dropna().tail(1))
    dates = au.index
    prior = dates - pd.Timedelta(days=1)
    au["audusd_pct"] = 100 * (fx.loc[dates].to_numpy() / fx.loc[prior].to_numpy() - 1)
    au["acgb3y_bp"] = (100 * (y.loc[dates].to_numpy() - y.loc[prior].to_numpy())).round(1)
    if au.isna().any().any():
        raise ValueError("Incomplete Australian release-day marks")
    print("Sydney AUDUSD at the last three CFTC reference dates and cutoff",
          fx.loc[["2026-12-01", "2026-12-08", "2026-12-11", "2026-12-14"]].to_dict())
    return au[["actual", "carry", "forecast", "surprise_pp", "forecast_equals_carry",
               "jobs_actual_minus_forecast_k", "audusd_pct", "acgb3y_bp"]]


def describe(events, by):
    g = events.groupby(by)
    med = g[["audusd_pct", "acgb3y_bp"]].median()
    down = (events.audusd_pct < 0) & (events.acgb3y_bp < 0)
    print(med.assign(n=g.size(), both_down=down.groupby(by).sum()).round(4))


def chart(events):
    ink, grey, teal, red = "#142F49", "#526B80", "#007F79", "#C24B3C"
    groups = events.groupby(events.surprise_pp.clip(-0.2, 0.2))
    colours = [teal, teal, grey, red, red]
    labels = ["≤ −0.2", "−0.1", "0.0", "+0.1", "≥ +0.2"]
    fig = plt.figure(figsize=(10.6, 4.5), facecolor="white")
    fig.text(.025, .91, "Australia  |  Unemployment surprises and same-day moves", color=ink,
             fontsize=16, weight="bold")
    fig.text(.025, .84, f"{len(events)} releases · Jan 2015 – Nov 2026      Diamonds show medians. Bars span the middle 50%.",
             color=grey, fontsize=10.7)
    fig.text(.025, .733, "Actual − carry", fontsize=10.3, color=ink, weight="bold")
    fig.text(.158, .733, "n", fontsize=10.3, color=ink, weight="bold")
    for i, (label, n) in enumerate(zip(labels, groups.size())):
        y = .20 + (.50 / 5) * (4.5 - i)
        fig.text(.025, y, label + " pp", color=colours[i], fontsize=10.6, weight="bold", va="center")
        fig.text(.173, y, str(n), color=ink, va="center", ha="right", fontsize=10.6)
    specs = [
        ("audusd_pct", .208, "AUDUSD  (%)", (-.85, 1.12), [-.5, 0, .5, 1]),
        ("acgb3y_bp", .61, "3-year ACGB yield  (bp)", (-10.2, 8.3), [-10, -5, 0, 5]),
    ]
    for column, left, title, limits, ticks in specs:
        ax = fig.add_axes([left, .20, .283, .50])
        fig.text(left, .733, title, color=ink, weight="bold", fontsize=11.5)
        ax.set(xlim=limits, ylim=(4.5, -.5), xticks=ticks, yticks=[])
        ax.spines[:].set_visible(False)
        ax.tick_params(axis="x", length=0, colors=grey, labelsize=9)
        ax.grid(axis="x", color="#E4EBEF", linewidth=.8, zorder=0)
        ax.axvline(0, color=grey, lw=1, zorder=1)
        for i, (_, sample) in enumerate(groups):
            lo, median, hi = sample[column].quantile([.25, .5, .75])
            if not limits[0] < lo < hi < limits[1]:
                raise ValueError("IQR exceeds chart range")
            ax.plot([lo, hi], [i, i], color=colours[i], lw=8, alpha=.32, solid_capstyle="round")
            ax.scatter(median, i, marker="D", s=74, color=colours[i], edgecolors="white", zorder=3)
            value = f"{median:+.2f}".replace("-", "−") if median else "0.00"
            ax.text(1.26, i, value, transform=ax.get_yaxis_transform(), color=ink,
                    fontsize=10.7, weight="bold", ha="right", va="center")
    fig.text(.025, .038, "Prior day to release day · Sydney 16:00 AUD fix and RBA closing yield · Forex Factory archive, RBA F11 and F2",
             color=grey, fontsize=9.1)
    (ROOT / "charts").mkdir(exist_ok=True)
    fig.savefig(ROOT / "charts/t9_australia.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    au = releases()
    next_release(au.actual.iloc[-1])
    events = reactions(au)
    print("All releases, forecast = carry subset, and 0.1 pp buckets")
    describe(events, np.sign(events.surprise_pp))
    matches = events[events.forecast_equals_carry]
    describe(matches, np.sign(matches.surprise_pp))
    describe(events, events.surprise_pp.clip(-0.2, 0.2))
    high = matches[matches.surprise_pp > 0]
    by_jobs = high.groupby(high.jobs_actual_minus_forecast_k < 0)
    print("Higher unemployment with forecast = carry, split on whether jobs missed")
    print(by_jobs[["acgb3y_bp", "audusd_pct"]].agg(["count", "median", lambda s: (s < 0).sum()]))
    (ROOT / "tables").mkdir(exist_ok=True)
    events.round({"audusd_pct": 6}).to_csv(ROOT / "tables/t9_australia.csv")
    chart(events)
