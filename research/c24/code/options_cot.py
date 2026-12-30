"""Position releases, never the as-of date. No market returns are consulted."""
from __future__ import annotations

import ast
import csv
from datetime import date, datetime, time
from io import BytesIO, StringIO
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import pandas as pd

if __package__:
    from .options_fetch import CUTOFF, OUT, WORK
else:
    from options_fetch import CUTOFF, OUT, WORK
from scripts.scanner.scanner import cftc_release

NY = ZoneInfo("America/New_York")
UTC = ZoneInfo("UTC")
CFTC = "https://www.cftc.gov/"
COT = CFTC + "MarketReports/CommitmentsofTraders/"
RENAME = {"RTY": "RUT", "GOLD_FUT": "GOLD", "SILVER_FUT": "SILVER"}
NAMES = set("""
EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCAD USDCHF USDMXN USDBRL USDZAR USDCNH
US2Y US5Y US10Y US30Y SPX NDX RTY N225 VIX WTI BRENT NATGAS GOLD_FUT SILVER_FUT COPPER
""".split())
# Release-date and reclassification notices refer to specific contracts or periods.
CORRECTED_FX = {"090741", "092741", "095741", "096742", "097741", "099741", "112741", "232741"}
# Further dates explicitly covered by CFTC Historical Special Announcements.
# The complete 2014-07-01 report was posted early. The 2015-06-30 first
# release was incomplete, so use Monday's complete report.
NOTICES = {
    "2008-12-22": "2008-12-29", "2008-12-30": "2009-01-05",
    "2011-11-08": "2011-11-14", "2014-07-01": "2014-07-04",
    "2015-06-30": "2015-07-06", "2021-06-15": "2021-06-21",
}


def c23_spec(code):
    """Reuse C23's reviewed literals without executing the external branch."""
    wanted = {"SYMBOLS", "SPECIAL"}
    spec = {s.targets[0].id: ast.literal_eval(s.value) for s in ast.parse(code).body
            if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name)
            and s.targets[0].id in wanted}
    mapping = {RENAME.get(m, m): spec["SYMBOLS"][m] for m in sorted(NAMES)}
    mapping["TTF"] = "023B98"
    return mapping, spec["SPECIAL"] | NOTICES


def archive_time(day: str, modified: str):
    """C23's admissible staging window, floored at the scheduled public hour."""
    if not modified:
        return None
    stamp = datetime.fromisoformat(modified).astimezone(NY)
    lag = (stamp.date() - date.fromisoformat(day)).days
    late = any(a <= day <= b for a, b in (
        ("2018-12-24", "2019-03-05"), ("2023-01-31", "2023-03-14"),
        ("2025-09-30", "2025-12-23")))
    if (stamp.weekday() > 4 or not 2 <= lag <= (90 if late else 7)
            or not time(14, 30) <= stamp.time() <= time(16, 30)):
        return None
    return max(stamp, stamp.replace(hour=15, minute=30, second=0, microsecond=0))


def release(day, clocks, special):
    # Exclude sporadic Friday snapshots, September 2001, and the reports
    # whose publication or collection was disrupted by the 11 Jun 2004 and
    # 2 Jan 2007 national days of mourning. The scanner also excludes the
    # 2013 shutdown window without verified release evidence.
    d = date.fromisoformat(day)
    if (d.weekday() > 2 or "2001-09-10" <= day <= "2001-09-18"
            or day in {"2004-06-08", "2006-12-26", "2007-01-03"}):
        return None, "omitted exceptional report"
    # The 8 and 15 Jan 2019 archive headers are one second apart. The two
    # reports cannot be timed independently on that evidence. Keep the new one.
    if day == "2019-01-08":
        return None, "omitted colliding archive timestamps"
    observed = clocks.get(day)
    if day in special:
        scheduled = datetime.combine(date.fromisoformat(special[day]), time(15, 30), NY)
        stamp = max(scheduled, observed) if observed else scheduled
        method = "exception and archive" if observed else "exception"
    elif observed:
        stamp, method = observed, "weekly archive"
    else:
        due = cftc_release(day)
        if not due:
            return None, "omitted unknown release"
        stamp, method = datetime.combine(due, time(15, 30), NY), "estimated calendar"
    if stamp.date() <= d:
        raise ValueError("Publication cannot predate the position")
    if stamp.date().isoformat() > CUTOFF:
        return None, "after cutoff"
    return stamp.astimezone(UTC).isoformat(), method


def annual(raw, year):
    """Read CFTC Legacy Futures Only, no options or industry classifications."""
    with ZipFile(BytesIO(raw)) as z:
        names = [f for f in z.namelist() if f.lower().endswith(".txt")]
        if len(names) != 1 or z.getinfo(names[0]).file_size > 50_000_000:
            raise ValueError("Unexpected CFTC archive layout")
        with z.open(names[0]) as f:
            data = pd.read_csv(f, encoding="latin1", dtype=str, usecols=[0, 2, 3, 8, 9])
    fields = ["Market and Exchange Names", "As of Date in Form YYYY-MM-DD",
              "CFTC Contract Market Code", "Noncommercial Positions-Long (All)",
              "Noncommercial Positions-Short (All)"]
    if [v.strip().lower() for v in data.columns] != [v.lower() for v in fields]:
        raise ValueError(f"Changed CFTC columns in {year}: {list(data.columns)}")
    data.columns = ["name", "asof", "code", "long", "short"]
    data = data.apply(lambda col: col.str.strip())
    if not data["asof"].str.startswith(str(year)).all() or data.duplicated(["code", "asof"]).any():
        raise ValueError(f"Bad CFTC keys for {year}")
    return data


def omit_revisions(x):
    # Omit affected reports rather than assigning corrected data to first release.
    codes, d = x.code, x["asof"]
    return ((codes.isin(["067651", "023651"]) & d.between("2007-07-03", "2008-07-15"))
            | ((codes == "1170E1") & d.between("2009-11-17", "2009-12-01"))
            | ((codes == "1170E1") & d.eq("2012-10-30"))
            | (codes.isin(CORRECTED_FX) & d.eq("2010-05-18"))
            | ((codes == "240743") & d.eq("2011-08-30")))


def positioning(inputs):
    for name, url in {
        "schedule": COT + "ReleaseSchedule/index.htm",
        "notices": COT + "HistoricalSpecialAnnouncements/index.htm",
        "2019": CFTC + "PressRoom/PressReleases/7864-19",
        "history": COT + "HistoricalCompressed/index.htm",
    }.items():
        inputs.get("CFTC " + name, url, "publication and correction notices")
    mapping, special = c23_spec(inputs.draft("code/positioning.py"))
    clock_rows = csv.DictReader(StringIO(inputs.draft("cftc_clock.csv").decode()))
    clocks = {c["position_date"]: stamp for c in clock_rows
              if (stamp := archive_time(c["position_date"], c["last_modified_ny"]))}
    codes = {v.lstrip("-"): k for k, v in mapping.items()}
    if len(codes) != len(mapping):
        raise ValueError("Duplicate contract assignment")
    terms = []
    for year in range(2000, 2027):
        url = CFTC + f"files/dea/history/deacot{year}.zip"
        x = annual(inputs.get(f"CFTC {year}", url, "Legacy Futures Only"), year)
        terms.append(x.loc[x.code.isin(codes) & (x["asof"] <= CUTOFF)])
    x = pd.concat(terms, ignore_index=True).sort_values(["asof", "code"])
    if set(x.code) != set(codes):
        raise ValueError("Unreported CFTC contract")
    times = []
    for day in sorted(x["asof"].unique()):
        stamp, method = release(day, clocks, special)
        times.append((day, stamp, method))
    table = pd.DataFrame(times, columns=["asof", "release", "timing"])
    if not table.release.dropna().is_monotonic_increasing:
        raise ValueError("Non-chronological CFTC releases")
    correction = omit_revisions(x)
    x = x.assign(omitted=correction).merge(table, on="asof", validate="many_to_one")
    x["market"] = x.code.map(codes)
    x["quote_sign"] = x.market.map({k: -1 if v.startswith("-") else 1 for k, v in mapping.items()})
    x["include"] = x.release.notna() & ~x.omitted
    for k in ("long", "short"):
        x[k] = pd.to_numeric(x[k], errors="raise").astype("int64")
        if (x[k] < 0).any():
            raise ValueError("Negative gross CFTC contracts")
    x["net"] = (x.long - x.short) * x.quote_sign
    releases = x.groupby(["asof"], as_index=False).agg(
        reports=("code", "size"), usable=("include", "sum"), omitted_revisions=("omitted", "sum"))
    releases.merge(table, on="asof", validate="one_to_one").to_csv(OUT / "cot_releases.csv", index=False)
    usable = x.loc[x.include].sort_values(["market", "release"])
    if usable.duplicated(["market", "release"]).any():
        raise ValueError("Multiple CFTC reports at the same time")
    usable[["market", "asof", "release", "net"]].to_csv(WORK / "cot.csv", index=False)
    rows = []
    for market, group in usable.groupby("market"):
        rows.append(dict(kind="CFTC", market=market, index=group.code.iloc[-1],
                         basis=group.name.iloc[-1], quote_sign=int(group.quote_sign.iloc[-1]),
                         first=group.release.min()[:10], last=group.release.max()[:10],
                         n=len(group), estimated_clock=(group.timing == "estimated calendar").sum()))
    return rows
