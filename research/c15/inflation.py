"""C15 dated CPI and Fed labels. See inflation.md for clocks, proxies and coverage."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

from research.c13.model import external
from research.c14.prices import AS_OF

START = "2005-01-01"
DAY = pd.Timedelta(days=1)
COUNTRIES = "AR AT AU BE BR CA CH CL CN CO DE DK EA ES FI FR GB HK HU ID IL IN IT JP KR MX MY NL NO NZ PH PL SA SE SG TH TR TW US ZA".split()
PRINTS = dict(AU="AU_CPI_M", CN="CN_CPI", EA="EA_HICP", GB="GB_CPI", ID="ID_CPI",
              IN="IN_CPI", KR="KR_CPI", PH="PH_CPI", TH="TH_CPI")
PANELS = {
    "oecd0.csv": "AUS+NZL+AUT+BEL", "oecd1.csv": "BRA+CAN+CHE+COL",
    "oecd2.csv": "DEU+DNK+ESP+FIN", "oecd3.csv": "FRA+HUN+ISR+ITA",
    "oecd4.csv": "JPN+MEX+NLD+NOR", "oecd5.csv": "POL+SWE+TUR+ZAF",
    "oecd_asia.csv": "KOR+IDN",
}
AREAS = dict(zip("+".join(PANELS.values()).split("+"),
                 "AU NZ AT BE BR CA CH CO DE DK ES FI FR HU IL IT JP MX NL NO PL SE TR ZA KR ID".split(),
                 strict=True))
REPO = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
HIST = REPO + "31eec526e0b4af0b930dad6e19c6b8de36cb4e89/hist/"
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/"
SOURCES = {
    "macro_cpi_events.csv": REPO + "c6cfd84df28b3c2a50497035727c343dff599985/research/c01/macro_cpi_events.csv",
    "c03.csv": REPO + "9d8052a742960f610468e3fbab950ae261984177/research/c03/events.csv",
    "countries_us.json": HIST + "united_states.json",
    "countries_tw.json": HIST + "taiwan.json",
    "ons.csv.gz": REPO + "129a27a53f0e26708a1ac8dec02e5ee4936073f6/uk/mm23.csv.gz",
    # Same pre-existing archive and digest as C03's code/vintage_pins.csv. SA check only.
    "alfred_cpi.csv": ("https://raw.githubusercontent.com/junpyolee2003/CME-Financial-Market-Analysis/"
                       "669ad77f2d136cd1efe9f98fe9e353af3c642961/data/raw/alfred/CPIAUCSL_all_releases.csv"),
    "fed.html": "https://www.federalreserve.gov/monetarypolicy/openmarket.htm",
    "bis_all.csv": "https://stats.bis.org/api/v1/data/WS_LONG_CPI/..771?format=csv&startPeriod=2004-01",
    **{file: OECD + ids + "..CP.IX._Z.?format=csvfile&startPeriod=2003-01" for file, ids in PANELS.items()},
}
PINS = {
    "macro_cpi_events.csv": "012688c10ca2a86fb565cefd64de848a34146f46fdbe61ea84de078bd02c2e7b",
    "c03.csv": "ab7f365eaf3c551650914ae726ff15ad7c2db65b84331ce91845bbb19c18ee1b",
    "countries_us.json": "2643d881fe53f768d77f732e2038088d062be6ae6e7e1bcffae8d926272554d3",
    "countries_tw.json": "b0147aed564950cba847f004ee864deda1bde20ed67b627db93708465560c239",
    "ons.csv.gz": "1646fd2d89149d22e8918282576a71e867b86456b464810ea882d3b01c1f6b4f",
    "alfred_cpi.csv": "5854d7717b1c6c257936ff6f7c119a222a70b20b3ba0bf5eacd2621fe0787aaa",
    "meetings.csv": "570b42bda295be2ba968583576e216574e917a7e6107737d99a369f5ca688e68",
}


def inputs(c14, work, fetch):
    out = {}
    for file, url in {**SOURCES, "meetings.csv": "C14/results/meetings.csv"}.items():
        path = (c14 if file == "meetings.csv" else work) / file
        if fetch and file in SOURCES and not path.exists():
            response = requests.get(url, timeout=120, allow_redirects=False)
            if response.status_code != 200:
                raise OSError(f"{file} unavailable, HTTP {response.status_code}")
            path.write_bytes(response.content)
        digest = sha256(path.read_bytes()).hexdigest()
        if file in PINS and digest != PINS[file]:
            raise ValueError(f"Changed input {file}")
        out[file] = dict(url=url, sha256=digest)
    return out


def band(value):
    if pd.isna(value):
        return None
    if not math.isfinite(value):
        raise ValueError("Invalid inflation rate")
    return "below2" if value < 2 else "above4" if value > 4 else "2to4"


def fed_changes(html, meetings):
    """Check all target changes, including off-calendar cuts, against the Fed."""
    board = {}
    for year, body in re.findall(r"<h4>\s*(\d{4})\s*</h4>.*?<tbody>(.*?)</tbody>", html, re.S):
        for row in re.findall("<tr.*?>(.*?)</tr>", body, re.S):
            day, inc, dec, _ = [re.sub("<.*?>", "", c).strip()
                                for c in re.findall("<td.*?>(.*?)</td>", row, re.S)]
            stamp = datetime.strptime(year + " " + re.match(r"\w+ \d+", day)[0], "%Y %B %d")
            if not pd.Timestamp("2004-12-01") <= stamp <= pd.Timestamp(AS_OF):
                continue
            moved = [bool(re.match("[1-9]", term)) for term in (inc, dec)]
            if sum(moved) != 1 or stamp in board:
                raise ValueError("Invalid Fed target change")
            board[pd.Timestamp(stamp)] = "hiking" if moved[0] else "cutting"
    # C14 follows scheduled meetings. Explicit statement days for omitted moves
    # and a December 2004 seed. The March 2020 effective dates are a day later.
    extra = {"2004-12-14": "hike", "2008-01-22": "cut", "2008-10-08": "cut",
             "2020-03-03": "cut", "2020-03-15": "cut"}
    announced = meetings[meetings.bank.eq("Fed") & meetings.action.ne("hold")]
    changes = announced.set_index("date", verify_integrity=True).action.to_dict()
    if changes.keys() & extra.keys():
        raise ValueError("Duplicate intermeeting change")
    rows = []
    for day, action in sorted({**extra, **changes}.items()):
        issue = pd.Timestamp(day)
        state = {"hike": "hiking", "cut": "cutting"}[action]
        matches = [d for d in (issue, issue + DAY) if board.get(d) == state]
        if len(matches) != 1:
            raise ValueError(f"No matching Fed move on {day}")
        effective = matches[0]
        board.pop(effective)
        rows.append(dict(key="fed", release=issue, expires=issue + pd.DateOffset(months=9) + DAY,
                         label=state, source="Fed" if day in extra else "C14+Fed", effective=effective))
    if board:
        raise ValueError(f"Unmatched effective dates {list(board)}")
    return rows


def bis_rates(path):
    raw = pd.read_csv(path, dtype={"UNIT_MEASURE": str})
    x = raw[raw.FREQ == "M"]
    if not (x.UNIT_MEASURE.eq("771") & x.UNIT_MULT.eq(0) & x.OBS_CONF.eq("F")
            & x.OBS_STATUS.isin(["A", "M"]) & x.OBS_VALUE.isna().eq(x.OBS_STATUS.eq("M"))).all():
        raise ValueError("Unexpected BIS CPI unit or status")
    frame = x.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE").rename(columns={"XM": "EA"})
    frame.index = pd.PeriodIndex(frame.index, freq="M")
    return frame.sort_index()


def countries(path):
    series = json.loads(path.read_bytes())["cpi_yoy"]
    if series["f"] != "monthly" or series["u"] not in ("yoy, %", "%"):
        raise ValueError("Wrong Countries CPI series")
    dates, values = zip(*series["p"])
    result = pd.Series(values, index=pd.PeriodIndex(dates, freq="M"))
    if not result.index.is_unique or not result.index.is_monotonic_increasing:
        raise ValueError("Duplicate or unordered CPI")
    return result


def ons(path):
    with gzip.open(path, "rt", encoding="latin1") as stream:
        records = csv.reader(stream)
        titles = next(records)
        col = next(records).index("D7G7")
        if "CPI ANNUAL RATE 00: ALL ITEMS" not in titles[col]:
            raise ValueError("Not the UK headline CPI")
        return pd.Series({pd.Period(datetime.strptime(r[0], "%Y %b"), "M"): float(r[col]) for r in records
                          if re.fullmatch(r"200[4-8] [A-Z]{3}", r[0])})


def alfred_first(panel):
    """Take both SA levels as known in the first valid issue. A blank clears a level."""
    by_month, seen, first = {}, set(), {}
    for row in panel.sort_values(["realtime_start", "date"]).itertuples():
        ref = row.date.to_period("M")
        by_month[ref] = row.value
        if ref not in seen and pd.notna(row.value):
            seen.add(ref)
            prior = by_month.get(ref - 12)
            if pd.notna(prior) and prior > 0:
                first[ref] = (row.realtime_start, round(100 * (row.value / prior - 1), 1))
    return first


def us_tape(work, bis, checks):
    # BLS headline, published to one decimal. C01 stores the *six-month
    # difference* in YoY, so use that field only as an independent cross-check.
    releases = pd.read_csv(work / "macro_cpi_events.csv", parse_dates=["reference", "release"])
    releases.index = releases.reference.dt.to_period("M")
    releases = releases.loc[(releases.index >= "2004-11") & (releases.release < AS_OF)]
    if not releases.index.is_unique or not (releases.release > releases.reference + pd.offsets.MonthEnd()).all():
        raise ValueError("Bad US CPI dates")
    headline = countries(work / "countries_us.json")
    overlap = bis.dropna().index.intersection(headline.index)
    if len(overlap) < 230 or not bis[overlap].round(1).eq(headline[overlap]).all():
        raise ValueError("BIS and CPIAUCNS disagree")
    delta = (bis - bis.reindex(bis.index - 6).set_axis(bis.index)) - releases.value
    if delta.count() < 250 or delta.abs().max() > 1.1e-6:
        raise ValueError("US CPI YoY changes disagree with C01")
    sa = alfred_first(pd.read_csv(work / "alfred_cpi.csv", parse_dates=["date", "realtime_start"]))
    rows, cross, different = [], 0, []
    for ref, event in releases.iterrows():
        src = "CPIAUCNS" if ref in headline else "BIS_US"
        level = headline.get(ref, round(bis.get(ref, np.nan), 1))
        if pd.isna(level) != (ref == pd.Period("2026-10")):
            raise ValueError(f"Unexpected US headline coverage at {ref}")
        check = None
        if ref in sa:
            issue, value = sa[ref]
            if issue != event.release:
                raise ValueError(f"ALFRED clock disagreement at {ref}")
            check = band(value)
            cross += 1
            if check != band(level):
                different.append(str(ref))
        rows.append(dict(key="US", reference=str(ref), release=event.release, expires=event.release + 63 * DAY,
                         label=band(level), sa_check=check, source=src if pd.notna(level) else "undefined"))
    checks["US"] = dict(bis_c13=len(overlap), bis_c01=int(delta.count()), sa_n=cross, sa_disagree=different)
    return rows


def vintages(block, freq):
    """One reference period and its year-ago base from the same OECD edition."""
    data = block.pivot(index="TIME_PERIOD", columns="EDITION", values="OBS_VALUE")
    data.index = pd.PeriodIndex(data.index, freq=freq)
    data.columns = pd.PeriodIndex(data.columns.astype(str), freq="M")
    data = data.sort_index(axis=1)
    step = {"M": 12, "Q": 4}[freq]
    # Calendar alignment prevents a missing observation shifting the base.
    history = data.reindex(pd.period_range(data.index.min(), data.index.max(), freq=freq))
    change = (100 * (history / history.shift(step) - 1)).round(8)
    # Reject broken/rebased paths (e.g. Italy 2011-01) in the vintage itself.
    valid = history.pct_change(fill_method=None).abs().le(.20).rolling(step).sum().eq(step)
    out = {}
    for ref, row in change.where(valid).iterrows():
        month = ref.asfreq("M")
        issues = row.loc[month + 1:month + 2].dropna()
        if len(issues):
            out[month] = (issues.index[0].end_time.normalize(), issues.iloc[0])
    return out


def oecd(work):
    results = {}
    for file, keys in PANELS.items():
        raw = pd.read_csv(work / file)
        if (set(raw.REF_AREA) != set(keys.split("+")) or not
                (raw.MEASURE.eq("CP") & raw.UNIT_MEASURE.eq("IX") & raw.UNIT_MULT.eq(0)
                 & raw.ACTIVITY.eq("_Z") & raw.OBS_VALUE.gt(0)).all()):
            raise ValueError("Unexpected OECD consumer price panel")
        raw["OBS_VALUE"] = raw.OBS_VALUE.where(raw.OBS_STATUS.eq("A"))
        for code, x in raw.groupby("REF_AREA"):
            key = AREAS[code]
            freq = "Q" if key in {"AU", "NZ"} else "M"
            if not x.FREQ.eq(freq).all():
                raise ValueError("Unexpected OECD publication frequency")
            results[key] = vintages(x, freq)
    return results


def local_tape(key, events, fallback, editions):
    """Switch once to dated releases. Never use later aggregates to fill a gap thereafter."""
    rows = []
    if key in PRINTS:
        for event in events.loc[events.event.eq(PRINTS[key])].itertuples():
            issue = pd.Timestamp(event.release_local_date)
            if issue >= pd.Timestamp(AS_OF) or (key == "AU" and issue < pd.Timestamp("2025-11-26")):
                continue
            if event.level_unit != "percent" or pd.isna(event.actual):
                raise ValueError("Missing annual print or unexpected units")
            rows.append(dict(key=key, release=issue, expires=issue + 63 * DAY, label=band(event.actual),
                             source="C03", basis=event.actual_basis))
    if key == "IN":  # No all-India combined CPI before the national series.
        return rows
    stop = min((r["release"] for r in rows), default=pd.Timestamp(AS_OF))
    quarterly = key in {"AU", "NZ"}
    early = {}
    for ref in pd.period_range("2004-01", stop, freq="M"):
        if quarterly and ref.month % 3:
            continue
        period_end = ref.end_time.normalize()
        if ref in editions:
            issue, value = editions[ref]
            source = "OECD"
        else:
            # Both possible OECD edition months have already closed by day 75.
            issue = period_end + 75 * DAY
            value = fallback.get(ref, np.nan)
            source = {"TW": "Countries_TW", "GB": "ONS"}.get(key, "BIS")
        if issue < stop and pd.notna(value):
            # Batch updates can include several reference periods. Keep the newest.
            early[issue] = dict(key=key, reference=str(ref), release=issue, label=band(value), source=source,
                                expires=period_end + (181 if quarterly else 121) * DAY)
    latest = ""
    for issue, row in sorted(early.items()):
        # A late older print must never displace an already known later reference.
        if row["reference"] > latest:
            rows.append(row)
            latest = row["reference"]
    return rows


def daily(ledger, dates):
    """A decision or print enters only on the following day, never its own day."""
    labels = pd.DataFrame(index=dates)
    for key, frame in ledger.groupby("key", sort=False):
        items = frame.set_index("release", verify_integrity=True).sort_index()
        latest = items.reindex(dates - DAY, method="ffill").set_axis(dates)
        live = latest.expires > dates
        labels[key] = latest.label.where(live)
        if key == "fed":
            labels.loc[latest.expires.notna() & ~live, key] = "holding"
    return labels


def verify(directory):
    """Reconstruct every assignment by intervals, independently of daily's backward lookup."""
    def read(stem, **kwargs):
        path = Path(directory) / (stem + ".csv")
        if not path.exists():
            path = path.with_suffix(".csv.gz")
        return pd.read_csv(path, keep_default_na=False, **kwargs)

    labels = read("inflation", parse_dates=["date"], index_col="date")
    events = read("inflation_events", parse_dates=["release", "expires"])
    dates = pd.date_range(START, AS_OF)
    if (not labels.index.equals(dates) or not labels.columns.is_unique
            or set(labels.columns) != {"fed", *COUNTRIES} or set(events.key) != set(labels.columns)
            or events.duplicated(["key", "release"]).any() or (events.release >= AS_OF).any()
            or (events.release >= events.expires).any()):
        raise ValueError("Invalid inflation archive calendar or key")
    for key, block in events.groupby("key"):
        block = block.sort_values("release")
        if key == "fed":
            effective = pd.to_datetime(block.effective)
            if (block.release.iloc[0] >= dates[0] or not block.label.isin(["hiking", "cutting"]).all()
                    or not (effective - block.release).dt.days.isin([0, 1]).all()
                    or not block.expires.eq(block.release + pd.DateOffset(months=9) + DAY).all()):
                raise ValueError("Invalid Fed announcement, effective date or expiry")
        else:
            if (not block.label.isin(["", "below2", "2to4", "above4"]).all()
                    or not block.label.eq("").equals(block.source.eq("undefined"))):
                raise ValueError("Invalid CPI classification")
            dated = block.loc[block.reference.ne("")]
            month = pd.PeriodIndex(dated.reference, freq="M")
            if (not month.is_monotonic_increasing or not month.is_unique
                    or not (month.to_timestamp("M") < dated.release.to_numpy()).all()):
                raise ValueError("Duplicate or unavailable CPI reference")
            projected = block.source.isin(["BIS", "Countries_TW", "ONS", "OECD"])
            stale = 181 if key in {"AU", "NZ"} else 121
            if not (block.expires[~projected] - block.release[~projected]).dt.days.eq(63).all():
                raise ValueError("Bad dated release expiry")
            forecast = block.loc[projected]
            end = pd.to_datetime(forecast.reference, format="%Y-%m") + pd.offsets.MonthEnd(0)
            oecd_date = (forecast.release.eq(end + pd.offsets.MonthEnd(1))
                         | forecast.release.eq(end + pd.offsets.MonthEnd(2)))
            if (not forecast.expires.eq(end + stale * DAY).all()
                    or not np.where(forecast.source.eq("OECD"), oecd_date,
                                    forecast.release.eq(end + 75 * DAY)).all()):
                raise ValueError("Bad conservative publication clock")
        expected = np.full(len(dates), "holding" if key == "fed" else "", dtype=object)
        starts = dates.searchsorted(block.release, side="right")
        stops = np.minimum(dates.searchsorted(block.expires), np.r_[starts[1:], len(dates)])
        for begin, end, label in zip(starts, stops, block.label, strict=True):
            expected[begin:end] = label
        if not np.array_equal(expected, labels[key]):
            raise ValueError(f"Daily regime disagreement for {key}")
    return labels.ne("").sum().to_dict()


def build(c14, work, out, fetch=False):
    c14, work, out = map(external, (c14, work, out))
    work.mkdir(exist_ok=True, parents=True)
    checks = dict(sources=inputs(c14, work, fetch))
    meetings = pd.read_csv(c14 / "meetings.csv", usecols=["bank", "action", "date"])
    rows = fed_changes((work / "fed.html").read_text(encoding="utf-8-sig"), meetings)
    bis = bis_rates(work / "bis_all.csv")
    rows += us_tape(work, bis.US, checks)
    editions = oecd(work)
    events = pd.read_csv(work / "c03.csv", usecols=["event", "actual", "release_local_date",
                                                    "actual_basis", "level_unit"])
    bis["TW"] = countries(work / "countries_tw.json")
    bis["GB"] = ons(work / "ons.csv.gz")
    for key in sorted(set(COUNTRIES) - {"US"}):
        rows += local_tape(key, events, bis[key], editions.get(key, {}))
    ledger = pd.DataFrame(rows).sort_values(["key", "release"])
    dates = pd.date_range(START, AS_OF, name="date")
    labels = daily(ledger, dates)[["fed", "US", *sorted(set(COUNTRIES) - {"US"})]]
    if labels.fed.isna().any() or labels.count().min() < len(dates) / 2:
        raise ValueError("Unexpected missing regime coverage")
    checks.update(start=START, through=AS_OF, calendar_days=len(dates), available=labels.count().to_dict())
    out.mkdir(exist_ok=True, parents=True)
    labels.to_csv(out / "inflation.csv")
    ledger.to_csv(out / "inflation_events.csv", index=False)
    (out / "inflation_audit.json").write_text(json.dumps(checks, indent=2, sort_keys=True) + "\n")
    verify(out)
    return labels


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("c14", "work", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--fetch", action="store_true", help="Download missing public inputs once")
    print(build(**vars(parser.parse_args())).count())
