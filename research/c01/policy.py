"""Replay C01 FX policy inputs. No prices, entry rules or returns.

Build macro/fed.csv before running the full adapter. The fetch step archives
the public bytes outside Git. Replay checks each SHA-256 before reading.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

import numpy as np
import pandas as pd
from pypdf import PdfReader

if __package__:
    from .policy_compare import CENTRAL_BANKS, bis_panel, meetings
    from .policy_probe import URLS
else:
    from policy_compare import CENTRAL_BANKS, bis_panel, meetings
    from policy_probe import URLS

CUTOFF = pd.Timestamp("2026-12-14T14:50:24Z")
START = pd.Timestamp("2000-01-01")
CURRENCY = {
    "AU": ("AUD", "Australia/Sydney"),
    "CA": ("CAD", "America/Toronto"),
    "CH": ("CHF", "Europe/Zurich"),
    "GB": ("GBP", "Europe/London"),
    "JP": ("JPY", "Asia/Tokyo"),
    "KR": ("KRW", "Asia/Seoul"),
    "NO": ("NOK", "Europe/Oslo"),
    "NZ": ("NZD", "Pacific/Auckland"),
    "SE": ("SEK", "Europe/Stockholm"),
    "US": ("USD", "America/New_York"),
    "XM": ("EUR", "Europe/Berlin"),
}
REQUIRED = ["bis_bulk", "bis_doc", "bis_date", "ird", "ird_meta", "meet", "rba", "ecb"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def iso_date(day):
    return day.date().isoformat() if pd.notna(day) else ""


def ingest(path, name, url):
    """A probe result may be reused only for an identical source URL."""
    target = path / "raw" / name
    previous = path / "probe" / name
    if target.is_file():
        data = target.read_bytes()
    elif URLS.get(name) == url and previous.is_file():
        data = previous.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=90) as resp:
            data = resp.read()
    if len(data) < 128:
        raise ValueError(f"Empty or error response from {url}")
    if not target.exists():
        target.write_bytes(data)
    return {"path": target.relative_to(path).as_posix(), "sha256": sha(data), "url": url}


def rba_rows(raw):
    """Return cash rate targets with effective dates and links from the RBA."""
    html = (raw / "rba").read_text(encoding="utf-8")
    table = html.split('id="datatable"', 1)[1].split("</table>")[0]
    result = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.DOTALL | re.IGNORECASE):
        cols = [
            unescape(re.sub("<[^>]*>", "", c)).strip()
            for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.DOTALL | re.IGNORECASE)
        ]
        if len(cols) < 3 or not re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}", cols[0]):
            continue
        day = pd.Timestamp(cols[0])
        if day.year < START.year - 1:
            continue
        links = re.findall(r'href="(/media-releases/[^"]+)"', row)
        rate = float(cols[2].replace("−", "-"))
        result.append((day, rate, urljoin(URLS["rba"], links[0]) if links else ""))
    data = (
        pd.DataFrame(result, columns=["effective", "rate", "link"]).set_index("effective").sort_index()
    )
    return data.loc[data.rate.diff().ne(0) & (data.index <= CUTOFF.tz_localize(None))]


def calendar(raw, bank):
    f = pd.read_csv(raw / "ird", parse_dates=["time_utc"])
    f = f.loc[(f.bank == bank) & (f.time_utc <= CUTOFF)].sort_values("time_utc").copy()
    code = next(k for k, v in CENTRAL_BANKS.items() if v == bank)
    f["local"] = f.time_utc.dt.tz_convert(CURRENCY[code][1]).dt.tz_localize(None).dt.normalize()
    return f.set_index("local")


def fetch(root):
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda n: ingest(root, n, URLS[n]), REQUIRED))
    # RBA's historical release dates can differ from the present convention.
    first = calendar(raw, "rba").index.min()
    releases = [
        (f"rba_{day.date()}", r.link)
        for day, r in rba_rows(raw).iterrows()
        if day < first and day >= START and r.link
    ]
    with ThreadPoolExecutor(2) as pool:
        rows.extend(pool.map(lambda args: ingest(root, *args), releases))
    pd.DataFrame(rows).sort_values("path").to_csv(root / "sources.csv", index=False)


def verify(root):
    digests = pd.read_csv(root / "sources.csv")
    if (
        not {f"raw/{k}" for k in REQUIRED}.issubset(set(digests.path))
        or digests.path.duplicated().any()
    ):
        raise ValueError("Missing or duplicate source rows")
    for row in digests.itertuples():
        if sha((root / row.path).read_bytes()) != row.sha256:
            raise ValueError(f"Source checksum mismatch for {row.path}")


def jp_metadata(raw):
    text = " ".join(" ".join(p.extract_text() for p in PdfReader(raw / "bis_doc").pages).split())
    section = text.split("Japan JP Compilation")[1].split("Korea KR Compilation")[0]
    missing = re.findall(
        r"From (\d+ \w+ \d{4}) to (\d+ \w+ \d{4}): no (?:policy rate|quantitative target)",
        section,
        re.IGNORECASE,
    )
    if not missing:
        raise ValueError("Check BIS no-target documentation")
    docs = pd.read_csv(raw / "bis_date", dtype=str)
    links = docs.loc[docs.REF_AREA == "JP", "SUPP_INFO_BREAKS"].item()
    announcements = re.findall(r"/mpr_(\d{4})/(?:k|mpr)\d\d(\d{4})", links)
    return sorted((pd.Timestamp(a), pd.Timestamp(b)) for a, b in missing), pd.DatetimeIndex(
        [pd.Timestamp(datetime.strptime(y + md, "%Y%m%d")) for y, md in announcements]
    ).sort_values()


def levels(raw, daily, code):
    if code == "XM":
        src = pd.read_csv(raw / "ecb", parse_dates=["TIME_PERIOD"])
        if set(src.KEY) != {"FM.D.U2.EUR.4F.KR.DFR.LEV"}:
            raise ValueError("Unexpected official ECB series")
        data = src.set_index("TIME_PERIOD").OBS_VALUE.sort_index()
        name = "ECB DFR (FM.D.U2.EUR.4F.KR.DFR.LEV)"
    elif code == "AU":
        data = rba_rows(raw).rate
        name = "RBA cash rate target"
    else:
        src = daily.loc[daily.REF_AREA == code]
        name = f"BIS D.{code} ({src.SOURCE_REF.iloc[0]})"
        data = src.set_index("TIME_PERIOD").OBS_VALUE.dropna().sort_index()
    data = data.loc[: CUTOFF.tz_localize(None)]
    if data.empty or data.index.duplicated().any():
        raise ValueError(f"{code}: missing or repeated effective dates")
    return data, name


def ny_day_end(day):
    """Date-only public decisions are admitted at the NY roll on the date."""
    return (day + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")


def event(code, decision, effective, when, rate, source, quality):
    if pd.notna(effective) and pd.notna(decision) and decision > effective:
        raise ValueError(f"{code}: decision after effective date")
    if when.tz is None or when > CUTOFF:
        raise ValueError(f"{code}: inadmissible event clock {when}")
    return {
        "currency": CURRENCY[code][0],
        "decision_date": iso_date(decision),
        "effective_date": iso_date(effective),
        "available_utc": when.ceil("s").isoformat(),
        "rate": rate,
        "source": source,
        "quality": quality,
    }


@lru_cache(maxsize=1)
def archived_dates():
    calendar_ledger = pd.read_csv(
        Path(__file__).with_name("policy_calendar.csv"), parse_dates=["decision_date", "effective_date"]
    )
    if calendar_ledger.duplicated(["code", "effective_date"]).any():
        raise ValueError("Ambiguous policy metadata")
    return calendar_ledger.set_index(["code", "effective_date"]).sort_index()


def add_extensions(data, code):
    # The release log contributes only an officially published change if
    # the effective series is still a reporting cycle behind that decision.
    for (ccy, day), row in archived_dates().dropna(subset=["extension_bp"]).iterrows():
        if ccy != code or day > CUTOFF.tz_localize(None):
            continue
        expected = data.loc[: day - pd.Timedelta(days=1)].iloc[-1] + row.extension_bp / 100
        if day <= data.index.max():
            if not np.isclose(data.asof(day), expected):
                raise ValueError(f"{ccy}: later effective panel disagrees with official statement")
        else:
            data = pd.concat([data, pd.Series([expected], index=[day])])
    return data


def announcement(code, raw, day, rate, previous, times, dates, statements):
    """Use one matched public decision per official change, never a fixed backshift."""
    docs = archived_dates()
    if (code, day) in docs.index:
        evidence = docs.loc[(code, day)]
        announced = evidence.decision_date
        when = ny_day_end(announced)
        matched = False
        if announced in times.index:
            quote = times.loc[announced]
            if (
                np.isclose(quote.rate, rate) and quote.change_bp != 0
            ) or evidence.document == "ecb_gfc":
                when = quote.time_utc
                matched = True
        return (
            announced,
            when,
            evidence.quality,
            evidence.document + (" + IRD clock" if matched else ""),
        )
    old_release = raw / f"rba_{day.date()}"
    if code == "AU" and old_release.is_file():
        published = re.search(
            r'<meta name="dc.date" content="(\d{4}-\d{2}-\d{2})"', old_release.read_text()
        )
        if not published:
            raise ValueError("Missing RBA media release metadata")
        meeting = pd.Timestamp(published[1])
        return meeting, ny_day_end(meeting), "official_date", "RBA statement"
    if code == "JP":
        # BIS links to dated official announcements, even where the effective
        # value is the midpoint of a range and the calendar reports the top.
        days = statements[
            (statements <= day) & (statements > previous) & (statements >= day - pd.Timedelta(days=7))
        ]
        if len(days) == 1:
            return days[0], ny_day_end(days[0]), "official_date", "BoJ statement via BIS"
    if not times.empty:
        # Riksbank implementation can cross the year-end. An exact match of
        # the new level is required for such a delay. The pre-DFR calendar
        # has changes to the MRO, so only use its dates with a second source.
        days = times[
            (times.index <= day)
            & (times.index > previous)
            & (times.index >= day - pd.Timedelta(days=21 if code == "SE" else 8))
        ]
        if len(days) == 1:
            hit = days.iloc[0]
            if np.isclose(hit.rate, rate, atol=1e-10, rtol=0) and hit.change_bp != 0:
                return hit.name, hit.time_utc, "calendar_level_match", "IRD"
            if code == "XM" and pd.isna(hit.rate) and hit.name in dates and hit.change_bp != 0:
                return hit.name, hit.time_utc, "two_calendars", "IRD + Weiland/Yeo"
    # The academic calendar carries dates only. An ECB announcement may
    # precede implementation by a week. Other cases require same-day support.
    earliest = day - pd.Timedelta(days=7 if code == "XM" else 0)
    possible = dates[(dates <= day) & (dates > previous) & (dates >= earliest)]
    if len(possible) == 1:
        return possible[0], ny_day_end(possible[0]), "calendar_date", "Weiland/Yeo"
    return pd.NaT, ny_day_end(day), "effective_only", "unresolved announcement"


def policy_events(raw, daily, code):
    data, source = levels(raw, daily, code)
    data = add_extensions(data, code)
    bank = CENTRAL_BANKS[code]
    times = calendar(raw, bank)
    dates = meetings(raw / "meet", bank)
    statements = pd.DatetimeIndex([])
    if code == "JP":
        # An explicit missing event cancels the old policy rate. Never forward
        # fill across a documented no-target period, including the IS seed.
        gaps, statements = jp_metadata(raw)
        for begin, end in gaps:
            if data[(data.index >= begin) & (data.index <= end)].notna().any():
                raise ValueError("BIS panel and no-policy documentation disagree")
            data.loc[begin] = np.nan
        data = data.sort_index()
    prior = data[data.index < START].tail(1)
    history = data.loc[START:]
    before_initial = prior.index.max() if len(prior) else START - pd.Timedelta(days=1)
    updates = pd.concat([prior, history])
    changes = updates[updates.ne(updates.shift()) & ~(updates.isna() & updates.shift().isna())]
    events = []
    previous = before_initial
    for day, rate in changes.items():
        if day < START:
            events.append(event(code, pd.NaT, day, ny_day_end(day), rate, source, "observed_seed"))
        elif pd.isna(rate):
            events.append(event(code, pd.NaT, day, ny_day_end(day), np.nan, source, "no_policy_target"))
        else:
            decision, when, quality, calendar_source = announcement(
                code, raw, day, rate, previous, times, dates, statements
            )
            if when <= CUTOFF:
                level_source = (
                    "Bank of Canada press release" if quality == "official_extension" else source
                )
                events.append(
                    event(
                        code, decision, day, when, rate, level_source + " | " + calendar_source, quality
                    )
                )
        previous = day
    # A first policy regime may have been announced before its first
    # official effective observation. Do not let a December seed supersede it.
    if (
        len(events) > 1
        and events[0]["quality"] == "observed_seed"
        and events[1]["available_utc"] <= events[0]["available_utc"]
    ):
        events = events[1:]
    # A calendar can identify a fresh change ahead of the official archive.
    # Never use the calendar as a substitute for an official level.
    tail = times[(times.index > data.index.max()) & times.change_bp.ne(0) & times.change_bp.notna()]
    for hit in tail.itertuples():
        if not np.isclose(hit.rate, data.iloc[-1], atol=1e-10, rtol=0):
            events.append(
                event(
                    code,
                    hit.Index,
                    pd.NaT,
                    hit.time_utc,
                    np.nan,
                    source + " | IRD pending",
                    "pending_official",
                )
            )
    return events


def fed_events(path):
    fed = pd.read_csv(path, parse_dates=["release", "effective_date"])
    fed["available_utc"] = pd.to_datetime(fed.available_utc, utc=True, format="mixed")
    fed = fed.sort_values("available_utc")
    changes = fed[fed.rate.ne(fed.rate.shift()) & (fed.available_utc <= CUTOFF)]
    if changes.empty or changes.rate.isna().any() or changes.iloc[0].release >= START:
        raise ValueError("Missing pre-IS Fed target or target value")
    return [
        event(
            "US",
            r.release,
            r.effective_date,
            r.available_utc,
            r.rate,
            "Fed upper/point | " + str(r.source),
            "fed_decision",
        )
        for r in changes.itertuples()
    ]


def build(root):
    raw = root / "raw"
    daily = bis_panel(raw / "bis_bulk")
    rates = []
    coverage = []
    for code, (ccy, _) in CURRENCY.items():
        if code == "US":
            events = fed_events(root.parent / "macro" / "fed.csv")
        else:
            events = policy_events(raw, daily, code)
        if not events:
            raise ValueError(f"{ccy} has no observations")
        rates.extend(events)
        dates = daily.loc[(daily.REF_AREA == code) & daily.OBS_VALUE.notna(), "TIME_PERIOD"]
        summary = pd.DataFrame(events)
        numeric = summary.rate.notna() & (summary.available_utc >= START.date().isoformat())
        matched = numeric & summary.decision_date.ne("")
        coverage.append(
            {
                "currency": ccy,
                "bis_code": "D." + code,
                "bis_first": iso_date(dates.min()),
                "bis_last": iso_date(dates.max()),
                "source": events[0]["source"].split(" | ")[0],
                "changes_or_restarts": int(numeric.sum()),
                "decision_matches": int(matched.sum()),
                "effective_only": int((summary.quality == "effective_only").sum()),
                "last_event_utc": events[-1]["available_utc"],
                "last_status": events[-1]["quality"],
            }
        )
    table = pd.DataFrame(rates).sort_values(["currency", "available_utc"])
    if table.duplicated(["currency", "available_utc"]).any():
        raise ValueError("Repeated policy clock")
    if set(table.loc[table.rate.isna(), "quality"]) - {"no_policy_target", "pending_official"}:
        raise ValueError("Unclassified missing value")
    if not (pd.to_datetime(table.available_utc, utc=True, format="mixed") <= CUTOFF).all():
        raise ValueError("Post-cutoff policy event")
    table.to_csv(root / "rates.csv", index=False, float_format="%.10g")
    summary = pd.DataFrame(coverage)
    summary.to_csv(root / "coverage.csv", index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--root", type=Path, required=True)
    a.add_argument("--mode", choices=["fetch", "replay"], required=True)
    a.add_argument("--downloads-only", action="store_true")
    args = a.parse_args()
    if args.mode == "fetch":
        fetch(args.root)
    verify(args.root)
    if not args.downloads_only:
        build(args.root)
