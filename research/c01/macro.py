"""C01 public macro events. No market outcomes or strategy parameters here.

Usage:
    python research/c01/macro.py --root /workspace/work/c01/macro --mode fetch
    python research/c01/macro.py --root /workspace/work/c01/macro --mode replay
"""

from __future__ import annotations

import argparse
import hashlib
import html
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from time import sleep
from urllib.parse import urljoin

import pandas as pd
import requests

CUTOFF = pd.Timestamp("2026-12-14T14:50:24Z")
HERE = Path(__file__).resolve().parent
FED = "https://www.federalreserve.gov/monetarypolicy/"
OECD = "https://sdmx.oecd.org/public/rest/"
STES = OECD + "data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/"
CLI = STES + "USA+OECD.M.LI_AA...?format=csvfile&startPeriod=1998-01"
NEW_CLI = OECD + "dataflow/OECD.SDD.STES/DSD_STES@DF_CLI/4.1?references=all"
RELEASES = "https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=10"
BLS = "https://www.bls.gov/schedule/news_release/cpi.htm"
BLS_ARCHIVE = "https://www.bls.gov/bls/news-release/cpi.htm"
FED_HIST = "fomchistorical{year}.htm"
FOMC = FED + "fomccalendars.htm"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Raw:
    """Read-only replay with a per-response checksum, URL and real download time."""

    def __init__(self, root: Path, mode: str):
        self.root, self.mode = root, mode
        (root / "raw").mkdir(parents=True, exist_ok=True)
        self.manifest = root / "sources.csv"
        self.records = {}
        if self.manifest.exists():
            self.records = pd.read_csv(self.manifest, index_col="path").to_dict("index")
        if not self.records and mode == "replay":
            raise FileNotFoundError(self.manifest)

    def get(self, name, url):
        key = "raw/" + name
        path = self.root / key
        if key in self.records:
            rec = self.records[key]
            if (rec["url"], rec["sha256"]) != (url, sha(path)):
                raise ValueError(f"URL or checksum mismatch for {key}")
            return path
        if self.mode != "fetch":
            raise ValueError(f"Replay would need network for {key}")
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        if not response.content:
            raise ValueError(f"No bytes for {url}")
        path.write_bytes(response.content)
        self.records[key] = {
            "url": url,
            "sha256": sha(path),
            "retrieved_utc": datetime.now(UTC).isoformat(),
        }
        return path

    def save(self):
        if self.mode == "fetch" and self.records:
            pd.DataFrame.from_dict(self.records, orient="index").sort_index().to_csv(
                self.manifest, index_label="path", columns=["sha256", "url", "retrieved_utc"]
            )


def clean(s):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", s)).split())


def target_changes(raw):
    """Fed Open Market Operations table. These dates may be effective dates."""
    rows = []
    for name in ("openmarket_archive.htm", "openmarket.htm"):
        t = raw.get(name, FED + name).read_text("utf-8-sig")
        for year, table in re.findall(
            r"<h4>\s*(\d{4})\s*</h4>.*?<tbody>(.*?)</tbody>", t, re.DOTALL
        ):
            for row in re.findall("<tr.*?>(.*?)</tr>", table, re.DOTALL):
                date, inc, dec, level = [
                    clean(x) for x in re.findall(r"<td.*?>(.*?)</td>", row, re.DOTALL)
                ]
                date = datetime.strptime(year + " " + re.match(r"\w+ \d+", date)[0], "%Y %B %d")
                top = float(re.findall(r"\d+(?:\.\d+)?", level)[-1])
                rows.append((pd.Timestamp(date), top, inc, dec, name))
    return pd.DataFrame(rows, columns=["effective", "rate", "inc", "dec", "table"]).sort_values(
        "effective"
    )


def announcements(raw):
    """Extract dated public statement anchors, excluding non-policy releases."""
    calendar = raw.get("fomccalendars.htm", FOMC).read_text("utf-8-sig")
    first_recent = min(int(x) for x in re.findall(r">(\d{4}) FOMC Meetings</a>", calendar))

    def get_year(y):
        name = FED_HIST.format(year=y)
        body = raw.get(name, FED + name).read_text("utf-8-sig")
        parts = re.split(r"<h5[^>]*>(.*?)</h5>", body, flags=re.DOTALL | re.IGNORECASE)
        results = []
        for heading, part in zip(parts[1::2], parts[2::2]):
            for link in re.findall(
                r'<a[^>]+href="([^"]+)"[^>]*>\s*Statement\s*</a>', part, re.IGNORECASE
            ):
                results.append((link, "Meeting" in heading))
        return results

    with ThreadPoolExecutor(3) as pool:
        archives = list(pool.map(get_year, range(1999, first_recent)))
    recent = re.findall(
        r'<strong>Statement:</strong>.*?href="([^"]+\.htm)"[^>]*>HTML</a>',
        calendar,
        re.IGNORECASE | re.DOTALL,
    )
    rows = []
    links = [entry for archive in archives for entry in archive]
    links.extend((href, True) for href in recent)
    for href, meeting in links:
        stamp = re.search(r"(?:19|20)\d{6}", href)
        if not stamp:
            raise ValueError(href)
        day = pd.to_datetime(stamp[0], format="%Y%m%d")
        if day.date() <= CUTOFF.date():
            rows.append((day, urljoin(FED, href), meeting))
    events = pd.DataFrame(rows, columns=["release", "url", "meeting"]).sort_values("release")
    assert events.release.is_unique
    return events.reset_index(drop=True)


def statement_times(raw):
    """Article datelines prevail over URL dates. 'Immediate' has no exact clock."""
    events = announcements(raw)
    rows = []
    for row in events.itertuples():
        name = "statement_" + row.release.strftime("%Y%m%d") + ".htm"
        if raw.mode == "fetch" and ("raw/" + name) not in raw.records:
            sleep(0.9)  # pace fresh Federal Reserve requests
        t = raw.get(name, row.url).read_text("utf-8-sig", errors="replace")
        stamp = re.search(r'article__time">\s*([^<]+?)\s*<', t, re.IGNORECASE) or re.search(
            r"Release Date:\s*([^<]+?)\s*<", t, re.IGNORECASE
        )
        day = pd.Timestamp(clean(stamp[1]))
        clock = re.search(r"For release at (\d+):(\d+) ([ap])\.m\.", clean(t), re.IGNORECASE)
        if clock:
            hour, minute = (
                int(clock[1]) % 12 + (12 if clock[3].lower() == "p" else 0),
                int(clock[2]),
            )
            status = "official_release_time"
        else:
            assert "for immediate release" in clean(t).lower(), row.url
            hour, minute = 16, 0
            status = "official_day_16ET_proxy"
        available = (
            (day + pd.Timedelta(hours=hour, minutes=minute))
            .tz_localize("America/New_York")
            .tz_convert("UTC")
        )
        rows.append(
            {
                "release": day,
                "available_utc": available,
                "meeting": row.meeting,
                "statement_url": row.url,
                "status": status,
                "link_day": row.release,
            }
        )
    return pd.DataFrame(rows).sort_values("release")


def write_events(frame, path):
    assert frame.release.is_monotonic_increasing and frame.available_utc.is_unique
    assert frame.available_utc.max() <= CUTOFF
    frame = frame.copy()
    frame["available_utc"] = frame.available_utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    frame.to_csv(path, index=False, float_format="%.15g")


def fed(raw):
    changes = target_changes(raw)
    events = statement_times(raw)
    # Pair dated targets with their physically published announcements. The
    # official implementation date shifted to the next day for later actions.
    prev = changes.loc[changes.effective < events.release.min()].iloc[-1]
    changes = changes[changes.effective >= events.release.min()].copy()
    changes = changes[changes.effective <= events.release.max() + pd.Timedelta(days=1)]
    matched = pd.merge_asof(
        changes,
        events[["release"]],
        left_on="effective",
        right_on="release",
        direction="backward",
        tolerance=pd.Timedelta(days=1),
    )
    assert matched.release.notna().all() and matched.release.is_unique
    combined = events.merge(matched, how="left", on="release", validate="one_to_one")
    # Include extraordinary target decisions, exclude unrelated announcements
    # about other facilities and notation votes without a target decision.
    excluded = combined[~combined.meeting & combined.rate.isna()]
    excluded.to_csv(raw.root / "fed_other_statements.csv", index=False)
    active = combined[combined.meeting | combined.rate.notna()].copy()
    active["rate"] = active.rate.ffill().fillna(prev.rate)
    active["value"] = active.rate.diff().fillna(active.rate.iloc[0] - prev.rate)
    assert active.effective.notna().equals(active.value != 0)
    # Independently reconcile the upper bound differences to published moves.
    # On the transition to a target range, use the smaller of the two cuts.
    scheduled_moves = active.inc.str.extract(r"(\d+)", expand=False).astype(float).fillna(
        0
    ) - active.dec.str.extract(r"(\d+)", expand=False).astype(float).fillna(0)
    assert (scheduled_moves == active.value * 100).all()
    assert active.release.diff().dt.days.max() < 120
    active["reference"] = active.release
    active["effective_date"] = active.effective
    active["source"] = "Federal Reserve FOMC statements + OMO targets"
    active["target_url"] = FED + active.table.ffill().fillna(prev.table)
    fields = [
        "reference",
        "release",
        "available_utc",
        "value",
        "source",
        "status",
        "rate",
        "effective_date",
        "statement_url",
        "target_url",
    ]
    write_events(active[fields], raw.root / "fed.csv")
    print(
        "Fed",
        len(active),
        "statements,",
        len(matched),
        "changes,",
        len(excluded),
        "unrelated statements removed,",
        int((events.link_day != events.release).sum()),
        "URL dates superseded by dateline,",
        active.status.value_counts().to_dict(),
    )


def growth(raw, dated):
    frame = pd.read_csv(raw.get("cli_vintage.csv", CLI), dtype={"EDITION": str})
    assert frame.MEASURE.eq("LI_AA").all() and frame.UNIT_MEASURE.eq("IX").all()
    assert frame.OBS_STATUS.eq("A").all()
    assert set(frame.REF_AREA) == {"USA", "OECD"}
    tree = ET.parse(raw.get("cli_metadata.xml", NEW_CLI))
    constraint = tree.find('.//{*}ContentConstraint[@id="CR_A_DSD_STES@DF_CLI"]')
    last_update = pd.Timestamp(constraint.get("validFrom"))
    frame["edition"] = pd.to_datetime(frame.EDITION, format="%Y%m").dt.to_period("M")
    frame["ref"] = pd.PeriodIndex(frame.TIME_PERIOD, freq="M")
    frame = frame.loc[frame.edition <= pd.Period(CUTOFF.date(), freq="M")]
    assert (frame.edition > frame.ref).all()
    pending = []
    for area, name in [("USA", "growth_us"), ("OECD", "growth_oecd")]:
        panel = frame[frame.REF_AREA == area].copy()
        rows = []
        seen = set()
        for edition, g in panel.groupby("edition", sort=True):
            # Use the latest print in each snapshot. Only the first edition
            # carrying it is eligible. Both terms on the same vintage basis.
            series = g.set_index("ref").OBS_VALUE
            assert series.index.is_unique
            ref = series.index.max()
            if ref in seen:
                continue
            seen.add(ref)
            if not all(ref - offset in series.index for offset in range(4)):
                raise ValueError(f"Missing exact CLI leg {area} {edition} {ref}")
            value = round(float(series[ref] - series[ref - 3]), 10)
            available = max((edition + 1).start_time, (ref + 2).start_time).tz_localize("UTC")
            release = edition.end_time.normalize()
            precision = "month_end_upper_bound"
            if (
                pd.Period(last_update.date(), freq="M") == edition
                and edition == panel.edition.max()
                and last_update <= CUTOFF
            ):
                release = last_update.tz_convert("Europe/Paris").tz_localize(None).normalize()
                precision = "day_SDMX_update"
            check = dated.loc[area]
            if str(ref.start_time.date()) == check.reference:
                updated = pd.Timestamp(check.publisher_update)
                assert abs(value - check.delta_3m) < 0.01000001
                assert updated <= available and updated <= CUTOFF
                release = pd.Timestamp(updated.date())
                precision = "day_FRED_update"
            item = {
                "reference": ref.start_time,
                "release": release,
                "available_utc": available,
                "value": value,
                "source": f"OECD STES revisions LI_AA {area}",
                "status": "first_edition_" + precision,
                "edition": str(edition),
                "release_precision": precision,
                "series": name,
            }
            if available <= CUTOFF:
                rows.append(item)
            elif release.date() <= CUTOFF.date():
                pending.append(item)
        events = pd.DataFrame(rows)
        assert events.reference.is_monotonic_increasing and events.reference.is_unique
        write_events(events, raw.root / (name + ".csv"))
        print(
            name,
            len(events),
            events.reference.iloc[0].date(),
            events.reference.iloc[-1].date(),
            "first eligible",
            events.available_utc.min(),
            "max interval",
            events.available_utc.diff().dt.days.max(),
        )
    pd.DataFrame(pending, columns=events.columns).to_csv(
        raw.root / "released_not_usable.csv", index=False
    )


def inflation(raw):
    # The calendar and raw CPI documents are indexed public BLS and ALFRED
    # pages. A clone has the derived event ledger if no raw text is retained.
    if __package__:
        from .macro_calendar import INDEX_URL, latest_cli_dates, rebuild
    else:
        from macro_calendar import INDEX_URL, latest_cli_dates, rebuild

    inputs = {
        "exa_main": INDEX_URL,
        "exa_cpi_releases": BLS_ARCHIVE,
        "exa_cpi_calendar": RELEASES,
        "exa_bls": BLS,
        "exa_january": BLS_ARCHIVE,
        "cpi_history": "https://raw.githubusercontent.com/shilewenuw/FileHost/master/cpi.csv",
    }
    ledger = HERE / "macro_cpi_events.csv"
    dated = pd.read_csv(HERE / "macro_current_dates.csv")
    for row in dated.itertuples():
        suffix = "us" if row.area == "USA" else "oecd"
        inputs["exa_cli_" + suffix] = row.source_url
    if raw.mode == "fetch" and (raw.root / "probes" / "exa_main").exists():
        for file, url in inputs.items():
            src = raw.root / "probes" / file
            key = "raw/" + file
            if key not in raw.records:
                (raw.root / key).write_bytes(src.read_bytes())
                raw.records[key] = {
                    "sha256": sha(src),
                    "url": url,
                    "retrieved_utc": datetime.fromtimestamp(src.stat().st_mtime, UTC).isoformat(),
                }
    out = raw.root / "inflation.csv"
    if "raw/exa_main" in raw.records:
        for name, url in inputs.items():
            raw.get(name, url)
        observed = latest_cli_dates(raw.root / "raw")
        observed["reference"] = observed.reference.astype(str)
        pd.testing.assert_frame_equal(observed, dated)
        events = rebuild(raw.root / "raw")
        events.to_csv(out, index=False, float_format="%.15g")
        assert sha(out) == sha(ledger), "Regenerated CPI events differ from frozen release ledger"
        print("CPI regenerated from public archived text", len(events))
    else:
        out.write_bytes(ledger.read_bytes())
        print("CPI used derived event ledger (indexed raw documents unavailable)")

    return dated.set_index("area")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--mode", choices=["fetch", "replay"], required=True)
    args = parser.parse_args()
    raw = Raw(args.root, args.mode)
    try:
        fed(raw)
        dated = inflation(raw)
        growth(raw, dated)
    finally:
        raw.save()


if __name__ == "__main__":
    main()
