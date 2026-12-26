"""C19 regional data readers. No ISM outcomes, scoring or fitted parameters.

Load the pinned histories and only those supplemental calendar records not owned
by the main FF/TradingView reader. A survey period is never its release date.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
TABLES = BASE / "tables"
CACHE = BASE / ".cache" / "regional"
KEY = ["target", "region", "month"]
COMPONENTS = ["orders", "production", "employment", "deliveries", "inventories"]
COLUMNS = KEY + ["vintage", "release_utc", "clock", "headline", "consensus"] + COMPONENTS + ["source"]
ET = "America/New_York"
with (TABLES / "regional_sources.csv").open(encoding="utf-8") as stream:
    SOURCES = {row["file"]: row for row in csv.DictReader(stream)}


@lru_cache(None)
def _source(filename: str) -> bytes:
    item = SOURCES[filename]
    source = item["source"]
    digest = item["sha256"]
    if source.startswith("https://raw.githubusercontent.com/"):
        dest = CACHE / filename
        if dest.is_file():
            body = dest.read_bytes()
        else:
            prefix = "https://raw.githubusercontent.com/"
            owner, repo, sha, path = source[len(prefix):].split("/", 3)
            api = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={sha}"
            for url in (source, api, source, api):
                try:
                    req = urllib.request.Request(
                        url, headers={"Accept": "application/vnd.github.raw+json"}
                    )
                    with urllib.request.urlopen(req, timeout=35) as response:
                        body = response.read(4_000_000)
                    if hashlib.sha256(body).hexdigest() == digest:
                        break
                except OSError:
                    continue
            else:
                raise RuntimeError(f"No verified response for {filename} at {sha}")
            CACHE.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
    else:
        body = subprocess.check_output(["git", "show", source], cwd=BASE)
    if hashlib.sha256(body).hexdigest() != digest:
        raise ValueError(f"Digest mismatch for {filename}")
    return body


# Inputs in the order headline, new orders, production/shipments/activity,
# employment, delivery times, inventories. Omit unavailable components.
MAP = {
    ("M", "NY"): (
        "empire_sa_diffusion.csv",
        ("GACDISA", "NOCDISA", "SHCDISA", "NECDISA", "DTCDISA", "IVCDISA"),
    ),
    ("M", "PHL"): (
        "philly_mbos_diffusion.csv", ("GAC", "NOC", "SHC", "NEC", "DTC", "IVC"),
    ),
    ("M", "RIC"): (
        "richmond_mfg_history.xlsx",
        ("sa_mfg_composite", "sa_mfg_new_orders_c", "sa_mfg_ship_c",
         "sa_mfg_emp_c", "sa_mfg_vend_lead_c", "sa_mfg_fd_gds_inv_c"),
    ),
    ("M", "DAL"): (
        "dallas_tmos_index_sa.xlsx", ("bact", "vnwo", "prod", "nemp", "dtm", "fgi"),
    ),
    ("S", "NY"): (
        "nyfed_services_nsa_diffusion.csv",
        ("BACDINA", None, "BACDINA", "EMCDINA", None, None),
    ),
    ("S", "PHL"): (
        "philly_nbos_history.xlsx",
        ("garbndif_sa", "nobndif_sa", "srbndif_sa", "nfbndif_sa", None, "ivbndif_sa"),
    ),
}


def _revised() -> pd.DataFrame:
    blocks = []
    for (target, region), (filename, fields) in MAP.items():
        stream = io.BytesIO(_source(filename))
        if filename.endswith(".csv"):
            raw = pd.read_csv(stream, na_values=["ND"])
        else:
            raw = pd.read_excel(stream, sheet_name=0, engine="openpyxl")
        period = raw.iloc[:, 0]
        if filename in ("philly_mbos_diffusion.csv", "dallas_tmos_index_sa.xlsx"):
            # Disambiguate May-68 so 1968 cannot leak into 2068.
            stamp = pd.to_datetime(period, format="%b-%y")
            stamp = stamp.where(stamp.dt.year <= 2026, stamp - pd.DateOffset(years=100))
        else:
            stamp = pd.to_datetime(period)
        months = stamp.dt.to_period("M")
        if not np.all(np.diff(months.array.asi8) == 1):
            raise ValueError(f"Non-contiguous monthly index in {filename}")
        frame = pd.DataFrame({"month": months.astype(str)})
        frame["target"], frame["region"] = target, region
        for out, src in zip(["headline", *COMPONENTS], fields):
            frame[out] = pd.to_numeric(raw[src], errors="raise") if src else np.nan
        frame["source"] = filename
        blocks.append(frame.loc[frame.month.between("2007-01", "2026-12")])
    return pd.concat(blocks, ignore_index=True).assign(vintage="revised", consensus=np.nan)


EVENTS = {
    "Dallas Fed Mfg Business Index": ("M", "DAL", "10:30"),
    "KC Fed Composite Index": ("M", "KC", "11:00"),
    "Richmond Services Index": ("S", "RIC", "10:00"),
    "Dallas Fed Services Revenues": ("S", "DAL", "10:30"),
}


def _archive():
    """Read tagged survey months. Non-tagged releases must be in the second half."""
    issues, rows = [], []
    for year in range(2012, 2027):
        filename = f"yiyousiow000814_{year}_calendar.csv"
        data = io.StringIO(_source(filename).decode("utf-8-sig"))
        for row in csv.DictReader(data):
            name, _, label = row["Event"].partition("(")
            if row["Cur."] != "USD" or name.strip() not in EVENTS:
                continue
            target, region, expected = EVENTS[name.strip()]
            raw = row["Date"] + " " + row["Time"]
            source_key = dict(target=target, region=region, archived_sgt=raw, source=filename)
            if row["Time"] == "17:00" and row["Date"].endswith("-01"):
                issues.append(dict(**source_key, action="exclude", reason="month-start placeholder"))
                continue
            if not row["Actual"]:
                issues.append(dict(**source_key, action="exclude", reason="no print in archive"))
                continue
            et = pd.Timestamp(raw, tz="Asia/Singapore").tz_convert(ET)
            if et.dayofweek >= 5:
                raise ValueError(f"Unexpected weekend at {raw}")
            if label and label.strip(" )") != et.strftime("%b"):
                prior = et - pd.DateOffset(months=1)
                if label.strip(" )") != prior.strftime("%b") or et.day > 3 or region != "DAL":
                    raise ValueError(f"Ambiguous release period at {raw}")
                month = prior.strftime("%Y-%m")
            else:
                if et.day < 14:
                    raise ValueError(f"Missing or inconsistent month at {raw}")
                month = et.strftime("%Y-%m")
            clock = "exact"
            if et.strftime("%H:%M") != expected:
                # Avoid intraday inference on anomalous clocks while retaining a
                # conservative as-of comparison against the later ISM.
                issues.append(dict(**source_key, action="bound at 23:59:59 ET",
                                   reason=f"clock differs from usual {expected} ET"))
                et = et.replace(hour=23, minute=59, second=59)
                clock = "bound"
            rows.append(dict(target=target, region=region, month=month,
                             headline=float(row["Actual"]), consensus=float(row["Forecast"] or "nan"),
                             release_utc=et.tz_convert("UTC"), clock=clock, source=filename))
    prints = pd.DataFrame(rows)
    assert prints.groupby(["target", "region"]).size().to_dict() == {
        ("M", "DAL"): 172, ("M", "KC"): 172, ("S", "RIC"): 142, ("S", "DAL"): 142
    }
    return prints, pd.DataFrame(issues)


def _east_coast():
    """Explicit source evidence only. Never extrapolate a calendar rule backward."""
    rows, timing = [], []
    for name in ("quarkOct.json", "quarkNov.json"):
        items = json.loads(_source(name))["events"]
        [item] = [o for o in items if o["title"].startswith("NY Fed Services Activity Index")]
        stamp = pd.Timestamp(item["datetime"])
        assert stamp.tz_convert(ET).strftime("%H:%M") == "08:30"
        rows.append(dict(target="S", region="NY", month=stamp.strftime("%Y-%m"),
                         headline=float(item["actual"]), consensus=float(item["consensus"]),
                         release_utc=stamp, clock="exact", source=name))
    name = "nber_releases_list.csv"
    releases = list(csv.DictReader(io.StringIO(_source(name).decode("utf-8-sig"))))
    [entry] = [item for item in releases if item["title"] == "Business Leaders Survey"]
    assert (entry["latest_update"], entry["usual_time"]) == ("Apr. 16, 2026", "8:30 a.m.")
    # Last update date is observed, usual time alone is not an exact clock.
    timing.append(dict(target="S", region="NY", month="2026-04",
                       release_utc=pd.Timestamp("2026-04-16 23:59:59", tz=ET).tz_convert("UTC"),
                       clock="bound", timing=name))
    schedule = "philly-fed-nbos-2026-11-24.json"
    source = json.loads(_source(schedule))["source"]
    dates = re.findall(r"([A-Z][a-z]{2}) ([0-9]{2})", source.split("all twelve 2026 NBOS rows (")[1].split(")")[0])
    assert len(dates) == 12 and "each at 8:30 a.m." in source
    for mon, day in dates:
        stamp = pd.Timestamp(f"{day} {mon} 2026 08:30", tz=ET).tz_convert("UTC")
        timing.append(dict(target="S", region="PHL", month=stamp.strftime("%Y-%m"),
                           release_utc=stamp, clock="exact", timing=schedule))
        if stamp.month not in (11, 12):
            continue
        name = stamp.strftime("%Y-%m-%d-posts.md")
        source = _source(name).decode("utf-8")
        match = re.search(
            r"PHILADELPHIA FED NON-MANUFACTURING (?:ACTIVITY INDEX|DEC): (-?[\d.]+) "
            r"\(EST (-?[\d.]+)[;,] PREV (-?[\d.]+)\)", source, flags=re.I
        )
        if not match:
            raise ValueError(f"Unconfirmed Philadelphia first print in {name}")
        rows.append(dict(target="S", region="PHL", month=stamp.strftime("%Y-%m"),
                         headline=float(match[1]), consensus=float(match[2]),
                         release_utc=stamp, clock="exact", source=name + " + " + schedule))
    name = "Tweets_SigmaSquawk.txt"
    [line] = [row for row in _source(name).decode("utf-8").splitlines()
              if "Philadelphia Fed Non-Manufacturing Index (Feb)" in row]
    assert "2016-02-23" in line and "3.6, previous 5.1" in line
    rows.append(dict(target="S", region="PHL", month="2016-02", headline=3.6, consensus=np.nan,
                     release_utc=pd.Timestamp("2016-02-23 23:59:59", tz=ET).tz_convert("UTC"),
                     clock="bound", source=name))
    return pd.DataFrame(rows), pd.DataFrame(timing)


def load() -> pd.DataFrame:
    """Return the long regional panel. Missing release times are *ineligible*.

    The main reader adds FF clocks and July–December TradingView updates.
    Only 'revised' rows use the district workbooks, including NSA NY services.
    """
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_source, SOURCES))
    midwest, _ = _archive()
    east, supplementary = _east_coast()
    pieces = [midwest, east]
    router = TABLES / "evidence_regional.csv"
    if router.is_file():
        reuters = pd.read_csv(router)
        reuters["release_utc"] = pd.to_datetime(reuters.release_utc, utc=True)
        reuters["source"] = "evidence_regional.csv"
        pieces.append(reuters[KEY + ["release_utc", "headline", "consensus", "clock", "source"]])
    first = pd.concat(pieces, ignore_index=True).assign(vintage="first")
    if first.duplicated(KEY).any():
        raise ValueError("Duplicate regional first print")
    clocks = first[KEY + ["release_utc", "clock", "source"]].rename(columns={"source": "timing"})
    clocks = pd.concat([supplementary, clocks], ignore_index=True).drop_duplicates(KEY)
    rev = _revised().merge(clocks, on=KEY, how="left", validate="1:1")
    rev["source"] = rev["source"] + " + " + rev.timing.fillna("clock required")
    result = pd.concat([first, rev], ignore_index=True)[COLUMNS].sort_values(KEY + ["vintage"])
    assert result.release_utc.notna().equals(result.clock.isin(["exact", "bound"]))
    return result.reset_index(drop=True)


def audit():
    panel = load()
    prints, issues = _archive()
    issues.to_csv(TABLES / "regional_clock_flags.csv", index=False)
    tv = pd.read_csv(io.BytesIO(_source("us_calendar_tradingview_20261226.csv")))
    mapping = {
        ("M", "KC"): "Kansas Fed Composite Index",
        ("M", "DAL"): "Dallas Fed Manufacturing Index",
        ("S", "DAL"): "Dallas Fed Services Revenues Index",
        ("S", "RIC"): "Richmond Fed Services Revenues Index",
    }
    checks = []
    for r in prints.loc[prints.month == "2026-06"].itertuples():
        event = mapping[r.target, r.region]
        [other] = tv[(tv.title == event) & (tv.period == "Jun. 2026")].itertuples()
        assert pd.Timestamp(other.date) == r.release_utc
        checks.append(dict(month=r.month, target=r.target, region=r.region, event=event,
                           release_utc=r.release_utc, july_archive=r.headline, december_TV=other.actual,
                           agree=float(other.actual) == r.headline))
    pd.DataFrame(checks).to_csv(TABLES / "regional_overlap.csv", index=False)
    print(panel.groupby(["vintage", "target", "region"])[["headline", "consensus", "release_utc"]].count())


if __name__ == "__main__":
    audit()
