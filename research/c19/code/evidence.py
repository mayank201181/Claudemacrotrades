"""C19 independent date, first-print and release-header checks. Python >=3.10.

Read only pinned public GitHub objects. Pickle streams are NEVER deserialized.
Extract text tokens with pickletools, never execute objects or import archive code.
"""
import argparse
import csv
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
import pickletools
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "evidence"
TABLES = ROOT / "tables"
REUTERS = ("mike0sv/Reuters-full-data-set", "f364f74ff3ac1652f16ac9127405684d000230b7")
FACTORY = ("amedrycki/ForexFactoryScraper", "708acbcf48840e70d9c904a1a1d547463a79133a")
QFX = "QuarkFX/forex-economic-calendar"
QDEC = "b465688a0e3763f8d195edf8a917c8875a2c4cc8"
RAW = "https://raw.githubusercontent.com/"
ET = ZoneInfo("America/New_York")


def source(repo, rev, path):
    return RAW + "/".join([repo, rev, path])


def read(repo, rev, path, cache_name=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    local = CACHE / (cache_name or "_".join((repo.replace("/", "_"), rev[:10], path.replace("/", "_"))))
    if not local.exists():
        api = f"https://api.github.com/repos/{repo}/contents/{path}?ref={rev}"
        for url in [source(repo, rev, path), api]:
            request = Request(url, headers={"Accept": "application/vnd.github.raw+json"})
            try:
                with urlopen(request, timeout=25) as reply:
                    data = reply.read(10_000_001)
                    if not 100 < len(data) <= 10_000_000:
                        raise ValueError(f"unexpected file size {url}")
                    local.write_bytes(data)
                    break
            except (HTTPError, URLError, TimeoutError):
                if url == api:
                    raise
    return local.read_bytes()


def save(name, rows):
    TABLES.mkdir(parents=True, exist_ok=True)
    with (TABLES / f"evidence_{name}.csv").open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def headers(day):
    """Byte offset of title, wire ID, raw clock and title, from plain string tokens."""
    data = read(*REUTERS, f"data/{day}.pkl", day + ".pkl")
    digest = sha256(data).hexdigest()
    prior = last = ""
    for _, s, pos in pickletools.genops(data):
        if not isinstance(s, str):
            continue
        if prior.startswith("http") and last.startswith(day):
            yield pos, prior.rsplit("/", 1)[-1], last.split("\xa0")[-1], s, digest
        prior, last = last, s


def regionals():
    # Reviewed release-day evidence. Earlier Dallas "manufacturing index" can be
    # production, so register date only. Do the same for corrected/refiled rows.
    dates = """
        20070730 20070924 20071029 20071127 20071231 20080128 20080225 20080226
        20080331 20080428 20080527 20080624 20080630 20080728 20080825 20080929
        20081027 20081028 20081124 20081125 20081223 20081229 20090126 20090127
        20090223 20090224 20090324 20090330 20090427 20090428 20090526 20090728
        20090825 20090831 20090928 20091026 20091130 20100222 20100223 20100323
        20100329 20100426 20100427 20100601 20100628 20100726 20100727 20100824
        20100830 20100928 20101228 20110222 20110531 20110627 20110725 20110927
        20111025
    """
    result = {}
    for day in dates.split():
        date = dt.datetime.strptime(day, "%Y%m%d")
        bound = date.replace(hour=23, minute=59, second=59, tzinfo=ET).astimezone(dt.timezone.utc)
        for pos, ident, _, title, digest in headers(day):
            if not ident.endswith(day):
                continue
            ric = "TABLE-Richmond Fed services index" in title
            dal = "TABLE-Dallas Fed Texas" in title or "Dallas Fed Survey" in title
            if not (ric or dal):
                continue
            key = ("S" if ric else "M", "2010-05" if day == "20100601" else date.strftime("%Y-%m"))
            if key in result and "TABLE-" not in title:
                continue
            val = re.search(r"(?:index|activity) ([+\-]?[\d.]+|zero)\b", title)
            headline = ""
            if val and not title.startswith(("CORRECTED", "REFILE")) and (ric or day >= "20081124"):
                headline = float(val.group(1).replace("zero", "0"))
            if key in result and result[key]["headline"] and headline == "":
                continue
            result[key] = dict(target=key[0], region="RIC" if ric else "DAL", month=key[1],
                               release_utc=bound.isoformat(), headline=headline, consensus="",
                               clock="bound", day=day, archive_sha256=digest, byte_offset=pos,
                               provider="Reuters", wire_id=ident,
                               series=("services index" if ric else "Texas activity")
                               if headline != "" else "date only")
    assert len(result) == 59, len(result)
    save("regional", [result[k] for k in sorted(result)])


def check_ism():
    data = read(*FACTORY, "forex_factory_history.csv", "../ff.csv")
    assert sha256(data).hexdigest() == "bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5"
    rows = []
    events = {"ISM Manufacturing PMI": "M", "ISM Services PMI": "S"}
    for fields in csv.reader(data.decode("utf-8-sig").splitlines()):
        if len(fields) != 7 or fields[1] != "USD" or fields[3] not in events:
            continue
        utc = dt.datetime.fromisoformat(fields[0])
        if utc.date() > dt.date(2016, 8, 16):
            continue
        target, day = events[fields[3]], utc.date()
        # From September 2014 these US wire releases appear under the next
        # partition. Require the embedded wire ID to end in the release date.
        part = day + dt.timedelta(days=int(day >= dt.date(2014, 9, 1)))
        key = part.strftime("%Y%m%d")
        actual = float(fields[4])
        row = dict(target=target, ff_utc=utc.isoformat(), ff_actual=actual,
                   source_file=key + ".pkl", archive_sha256="", byte_offset="",
                   wire_id="", header_series="", header_value="", wire_clock_raw="",
                   ff_ny_clock=utc.astimezone(ET).strftime("%H:%M"), status="no numeric header")
        best = 0
        for pos, ident, label, title, digest in headers(key):
            row["archive_sha256"] = digest
            if not ident.endswith(day.strftime("%Y%m%d")):
                continue
            if "ISM" not in title:
                continue
            matches = [
                ("PMI", r"\bPMI.{0,6} at ([\d.]+)%", "M"),
                ("NMI", r"\bNMI(?: \(Non-Manufacturing Index\)|.{0,6}) at ([\d.]+)%", "S"),
                ("Business activity", r"Business Activity at ([\d.]+)%", "S"),
                ("Manufacturing table", r"(?:ISM manufacturing|TABLE-US ISM) index (?:rises to )?([\d.]+) in ", "M"),
                ("Nonmanufacturing table", r"ISM non-manufacturing index ([\d.]+) in ", "S"),
            ]
            for series, pattern, sector in matches:
                match = re.search(pattern, title, flags=re.I)
                if match and target == sector:
                    rank = 1 if "table" in series else 2
                    value = float(match.group(1))
                    if best >= rank:
                        assert row["header_value"] == value, (day, value, row)
                        continue
                    best = rank
                    row.update(byte_offset=pos, wire_id=ident, header_series=series,
                               header_value=value, wire_clock_raw=label,
                               status="match" if actual == value else "mismatch")
        rows.append(row)
    save("prints", rows)
    print("FF target dates compared against numeric US release headings",
          sum(r["status"] == "match" for r in rows), "matches,",
          sum(r["status"] == "mismatch" for r in rows), "exceptions")


def dates():
    """Independent clocks and pre/post-release snapshots, never a consensus blend."""
    rows = []

    def append(source_id, stamp, event, release, actual="", consensus="", previous="", key=""):
        url = source(*source_id)
        rows.append(dict(source=url, sha256=sha256(read(*source_id)).hexdigest(),
                         snapshot_utc=stamp, event=event, release_utc=release,
                         actual=actual, forecast=consensus, previous=previous, id=key))

    for vendor, rev, ids in [
        ("forexfactory", "25e954bd4a14d8684e6ca4f52a447336ff53fd2f", [149772, 149784]),
        ("forexfactory", "9c25ec4257f06e4faa527120ceba71f12b96be22", [149773, 149785]),
        ("forexfactory", QDEC, [149773, 149785, 148629, 146966, 146978]),
        ("myfxbook", "a40082142d5f31ed92e43aa0ef1ba7fc30d9a8fd", [318929, 318939, 318938]),
        ("myfxbook", "3ff1eae8f9e068e52aab09434498cfca2499c5df", [319182, 319183, 319184]),
        ("myfxbook", QDEC, [318664, 318929, 318939, 318938, 319182, 319183, 319184,
                            319648, 319687, 319688, 319921]),
    ]:
        src = QFX, rev, f"output/{vendor}_21days.json"
        obj = json.loads(read(*src))
        events = [e for e in obj["events"] if e["country"] == "USD"
                  and int(e["id"].split("_")[-1]) in ids]
        assert len(events) == len(ids)
        for event in events:
            assert event["forecast"] == event["consensus"]
            append(src, obj["updated_at"], event["title"], event["datetime"],
                   event["actual"], event["forecast"], event["previous"], event["id"])

    src = ("catchymangos/-trmnl-fxstreet-calendar",
           "5237c4af318320c5e09c36b146b7481c7e001de9", "docs/calendar.json")
    for event in json.loads(read(*src)):
        if event["country"] == "US" and event["name"] in [
            "S&P Global Manufacturing PMI", "S&P Global Services PMI", "ISM Manufacturing PMI"
        ] and event["date_utc"][:10] in ("2026-12-16", "2027-01-05"):
            append(src, "2026-12-26T02:01:52Z", event["name"], event["date_utc"],
                   event["actual"], event["consensus"], event["previous"], event["id"])

    src = "wwm9213/finance-calendar", "19915dd06784590e475c470ddb82bba0fcb57945", "data/macro.json"
    for event in json.loads(read(*src))["events"]:
        if event["kind"] in ("ism_manufacturing", "ism_services") and event["start"].startswith("2027-01"):
            assert event["description"]["Schedule Method"] == "Official ISM press release via PR Newswire"
            utc = dt.datetime.fromisoformat(event["start"]).astimezone(dt.timezone.utc)
            append(src, "2026-12-25T05:38:26Z", event["description"]["Release"],
                   utc.strftime("%Y-%m-%dT%H:%M:%SZ"), key=event["uid"])

    for sector, expected, forecast, day in [
        ("Manufacturing", "52.2", "54.0", 5), ("Services", "51.7", "54.5", 7)
    ]:
        flash = [r for r in rows if r["event"] in (f"Flash {sector} PMI", f"S&P Global {sector} PMI")
                 and r["release_utc"] == "2026-12-16T14:45:00Z"]
        assert len(flash) == 3 and all(r["forecast"] == forecast for r in flash)
        assert [r["actual"] for r in flash] == ["", expected, expected]
        assert flash[0]["snapshot_utc"] < flash[0]["release_utc"]
        assert any(r["event"] == f"ISM {sector} PMI Report"
                   and r["release_utc"] == f"2027-01-0{day}T15:00:00Z" for r in rows)
    for key in ["mfb_318939", "mfb_318938", "mfb_319182", "mfb_319183", "mfb_319184"]:
        before, after = [r for r in rows if r["id"] == key]
        assert before["snapshot_utc"] < after["release_utc"] < after["snapshot_utc"]
        assert before["actual"] == "" and after["actual"] != ""
        assert before["forecast"] == after["forecast"]
    save("calendar", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", choices=["dates", "headers", "regionals", "all"], default="all")
    args = parser.parse_args()
    if args.part in ("dates", "all"):
        dates()
    if args.part in ("regionals", "all"):
        regionals()
    if args.part in ("headers", "all"):
        check_ism()
