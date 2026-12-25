"""C12 Asia-Pacific policy announcements only. No market returns are read.

Run without flags for a network-free replay from pinned git objects and the
derived historical calendar. --check-public also verifies the frozen extract
against the original calendars and the dated Japanese minutes.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from html import unescape
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
from zoneinfo import ZoneInfo

CODE = Path(__file__).resolve().parent
WORK = CODE.parent / "work"
C03 = "9d8052a742960f610468e3fbab950ae261984177:research/c03/events.csv"
D03 = "fec9c1401242a424afb595fbbfead5579ceaf48c:research/d03/code/t1_events.csv"
EVENTS = {"JP_BOJ": "BoJ", "AU_RBA": "RBA", "NZ_RBNZ": "RBNZ"}
ZONES = {"BoJ": "Asia/Tokyo", "RBA": "Australia/Sydney", "RBNZ": "Pacific/Auckland"}
NY = ZoneInfo("America/New_York")
FIELDS = ("bank", "date", "release_utc", "delivered_bp", "source", "clock_note", "decision_note")
# Local dates. Emergency advances decided at the meeting itself are excluded.
EARLY_SKIP = {"BoJ": {"2001-09-18", "2003-03-25", "2008-09-18", "2008-09-29",
                      "2008-10-14", "2008-12-02"},
              "RBA": set(), "RBNZ": {"2001-09-19"}}
LATE_SKIP = {"BoJ": {"2009-12-01", "2010-05-10", "2010-08-30", "2011-03-14",
                     "2020-03-16", "2020-05-22"},
             "RBA": {"2020-03-19"}, "RBNZ": {"2020-03-16"}}


def read_table(path):
    return csv.DictReader(StringIO(path.read_text(encoding="utf-8-sig")))


def from_git(obj):
    raw = subprocess.check_output(["git", "show", obj], cwd=CODE)
    return csv.DictReader(StringIO(raw.decode("utf-8-sig")))


def local_stamp(bank, day, clock):
    local = datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=ZoneInfo(ZONES[bank]))
    return local.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def rate_note(bank, day, change):
    if bank == "RBNZ":
        return "OCR"
    if bank == "RBA":
        if day < "2007-12" and change == 0:
            return "Cash target unchanged, no statement then"
        return "Cash target"
    if "2001-03-19" <= day <= "2006-03-09":
        return "Current-account target or transition, no comparable bp"
    if "2013-04-04" <= day < "2016":
        return "Monetary-base target, no comparable bp"
    if day == "2016-01-29":
        return "New marginal reserve tier vs prior remuneration, proxy"
    if day == "2024-03-19":
        return "D03 call-rate upper bound vs negative reserve rate, proxy"
    if day <= "2000-08-11" or "2006-03-09" < day <= "2006-07-14":
        return "Overnight call, effectively zero treated as zero"
    if "2016" <= day < "2024-03-19":
        return "Policy-rate balance only, excludes YCC and purchases"
    return "Overnight call, upper bound for ranges"


def early_rows():
    for r in read_table(CODE / "asia_early.csv"):
        bank, day = r["bank"], r["date"]
        if bank == "RBA":
            clock = "09:30" if day < "2008" else "14:30"
            note, src = clock + " Sydney convention", "RBA cash target table"
        elif bank == "RBNZ":
            clock = "09:00"
            note = "09:00 Auckland, " + ("D03 assumption" if day < "2008" else "IRD calendar")
            src = "NZ OCR@735132b + BIS"
        else:
            assert bank == "BoJ"
            clock, src = r["time_jst"], "BoJ minutes@70a90d3 + BIS"
            note = "Meeting end proxy JST"
            if day == "2008-10-31":
                note, src = "IRD calendar", "BoJ schedule + IRD@de549a3 + BIS"
        yield bank, day, local_stamp(bank, day, clock), r["delivered_bp"], src, note


def late_rows():
    # Dec 2008 closing settings, checked with BIS and IRD before differencing.
    prior = {"RBA": 425, "RBNZ": 500, "BoJ": 10}
    last = {}
    for line, r in enumerate(from_git(C03), 2):
        bank = EVENTS.get(r["event"])
        if not bank:
            continue
        day = r["release_local_date"]
        assert day > last.get(bank, "2008-12-31")
        last[bank] = day
        assert bool(int(r["unscheduled"])) == (day in LATE_SKIP[bank])
        level = int(Decimal(r["actual"]) * 100) if r["actual"] else None
        if level is None:
            assert bank == "BoJ" and "2013-04-04" <= day < "2016"
            change = ""
        elif prior[bank] is None:
            assert (bank, day, level) == ("BoJ", "2016-01-29", -10)
            change = level - 10  # prior complementary deposit rate, not the monetary base
        else:
            change = level - prior[bank]
        # Intermeeting actions reset the level even when not in the sample.
        prior[bank] = level
        yield (bank, day, r["release_utc"], change, f"C03@9d8052a/events.csv#L{line}",
               "C03 " + r["clock_basis"])


def build():
    omissions = {(r["bank"], r["date"]): r for r in read_table(CODE / "asia_exclusions.csv")}
    seen, rows = set(), []
    for bank, day, utc, bp, source, note in [*early_rows(), *late_rows()]:
        assert (bank, day) not in seen and "2000" <= day <= "2026-12-16"
        seen.add((bank, day))
        if day in EARLY_SKIP[bank] | LATE_SKIP[bank]:
            excluded = omissions.pop((bank, day))
            assert excluded["delivered_bp"] == str(bp)
            assert excluded["release_utc"] in ("", utc)
            continue
        stamp = datetime.fromisoformat(utc.replace("Z", "+00:00"))
        local = stamp.astimezone(ZoneInfo(ZONES[bank]))
        assert local.date().isoformat() == day and local.weekday() < 5
        if bank == "RBA":
            assert local.strftime("%H:%M") == ("09:30" if day < "2008" else "14:30")
        if bank == "RBNZ":
            assert local.strftime("%H:%M") == ("09:00" if day < "2019" else "14:00")
            if stamp.astimezone(NY).strftime("%H:%M") == "17:00":
                note += " | exclude NY roll tie"
        delta = int(bp) if bp != "" else None
        rows.append(dict(zip(FIELDS, (bank, day, utc, delta, source, note,
                                     rate_note(bank, day, delta)))))
    # These entries occur only in the external source inventories.
    assert set(omissions) == {("RBNZ", "2020-03-23"), ("RBNZ", "2020-04-07"),
                              ("BoJ", "2011-11-30")}
    assert seen.isdisjoint(omissions)
    ties = Counter(r["bank"] for r in rows if "exclude NY roll tie" in r["clock_note"])
    assert ties == {"RBNZ": 77}
    unknown = Counter(r["bank"] for r in rows if r["delivered_bp"] is None)
    assert unknown == {"BoJ": 117}
    assert Counter(r["bank"] for r in rows) == {"BoJ": 321, "RBA": 288, "RBNZ": 204}
    hikes = {(r["bank"], r["decision"]): int(r["hike_bp"]) for r in from_git(D03)
             if r["bank"] in ZONES}
    positive = {(r["bank"], r["date"]): r["delivered_bp"] for r in rows
                if (r["delivered_bp"] or 0) > 0}
    assert len(hikes) == 92 and hikes == positive
    return sorted(rows, key=lambda r: r["release_utc"])


def public_file(name, url, digest, offline):
    import requests
    p = WORK / "asia" / name
    if not p.exists():
        if offline:
            raise FileNotFoundError(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        response = requests.get(url, timeout=90, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"{name} HTTP {response.status_code}")
        if sha256(response.content).hexdigest() != digest:
            raise ValueError(f"{name} changed after the original retrieval")
        p.write_bytes(response.content)
    if sha256(p.read_bytes()).hexdigest() != digest:
        raise ValueError(f"{name} checksum")
    return p


def verify_early_boj(base, wcb, bis, offline):
    prior = 0  # 1999 zero-rate stance, confirmed in the 11 Aug 2000 minutes.
    scans = {"2007-04-27": "14:03", "2008-03-07": "12:48"}  # image-only p. 1, transcribed
    for r in read_table(CODE / "asia_early.csv"):
        if r["bank"] != "BoJ":
            continue
        d = r["date"]
        if d < "2000-08-11":
            assert r["delivered_bp"] == "0"
        elif "2001-03-19" <= d <= "2006-03-09":
            assert r["delivered_bp"] == ""
            prior = 0
        else:
            assert bis["JP", d] - prior == Decimal(r["delivered_bp"]), d
            prior = bis["JP", d]
        if d == "2008-10-31":  # archived bytes duplicate 14 Oct. IRD clock checked separately.
            continue
        url = f"{base}/{d[:4]}/{wcb[d]['original_document_name']}"
        p = public_file("jp" + d + ".txt", url, r["minutes_sha256"], offline)
        if d in scans:
            assert r["time_jst"] == scans[d]
            continue
        raw = p.read_bytes()
        if raw.startswith(b"%PDF"):
            raw = subprocess.check_output(["pdftotext", "-layout", str(p), "-"])
        text = " ".join(raw.decode().split())
        if d < "2000-08-11":
            assert "as low as possible" in text.lower()
        intro = re.search(r"A Monetary Policy Meeting .{0,160}?was held(.{0,550}?)"
                          r"Policy Board Members Present", text)
        assert intro, d
        times = re.findall(r"(\d+:\d\d) ([ap])\.m\.?", intro[1])
        hhmm = datetime.strptime("".join(times[-1]) + "m", "%I:%M%p").strftime("%H:%M")
        assert hhmm == r["time_jst"], d


def check_public(rows, offline):
    """Verify all calendar keys, signed moves, published clocks and source hashes."""
    pins = {r["file"]: r for r in read_table(CODE / "asia_sources.csv")}
    docs = {n: public_file(n, pin["url"], pin["sha256"], offline) for n, pin in pins.items()}
    moves = {(r["bank"], r["date"]): r["delivered_bp"] for r in rows}
    rba = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", docs["rba.html"].read_text(), re.S):
        cells = [" ".join(unescape(re.sub("<[^>]*>", " ", s)).split())
                 for s in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
        if len(cells) < 3 or not re.fullmatch(r"\d+ \w+ 20\d\d", cells[0]):
            continue
        effective = datetime.strptime(cells[0], "%d %b %Y").date()
        day = (effective - timedelta(days=int(effective.year >= 2008))).isoformat()
        if day not in LATE_SKIP["RBA"]:
            rba[day] = int(Decimal(cells[1].replace("−", "-")) * 100)
    assert rba == {d: b for (k, d), b in moves.items() if k == "RBA"}
    ocr = {r["date"]: int(Decimal(r["rate"]) * 100) for r in read_table(docs["policy_rate_history.csv"])
           if r["country"] == "NZ" and r["series"] == "ocr_decision"}
    days = sorted(ocr)
    extra = EARLY_SKIP["RBNZ"] | LATE_SKIP["RBNZ"] | {"2020-03-23", "2020-04-07"}
    nz = {d: ocr[d] - ocr[p] for p, d in zip(days, days[1:]) if d >= "2000" and d not in extra}
    assert nz == {d: b for (k, d), b in moves.items() if k == "RBNZ" and d <= max(ocr)}
    bis = {(r["REF_AREA"], r["TIME_PERIOD"]): Decimal(r["OBS_VALUE"]) * 100
           for r in read_table(docs["bis.csv"]) if r["OBS_VALUE"]}
    assert all(bis["NZ", d] == n for d, n in ocr.items() if d < "2009")
    anchors = [("JP", "2008-12-19"), ("AU", "2008-12-03"), ("NZ", "2008-12-04")]
    assert [bis[key] for key in anchors] == [10, 425, 500]
    stamps = {(r["bank"], r["date"]): r["release_utc"] for r in rows}
    for r in read_table(docs["ird.csv"]):
        if r["bank"] not in {"rba", "rbnz", "boj"}:
            continue
        bank = {"rba": "RBA", "rbnz": "RBNZ", "boj": "BoJ"}[r["bank"]]
        utc = datetime.fromisoformat(r["time_utc"].replace("Z", "+00:00"))
        day = utc.astimezone(ZoneInfo(ZONES[bank])).date().isoformat()
        if (bank, day) in moves and moves[bank, day] is not None:
            assert Decimal(r["change_bp"]) == moves[bank, day], (bank, day)
        if (bank, day) in stamps and (
            (bank in {"RBA", "RBNZ"} and day < "2009") or (bank, day) == ("BoJ", "2008-10-31")
        ):
            assert utc == datetime.fromisoformat(stamps[bank, day].replace("Z", "+00:00"))
    wcb = {datetime.strptime(v["end_date"], "%d-%m-%Y").date().isoformat(): v
           for y, year in json.loads(docs["boj.json"].read_text()).items() if y >= "2000"
           for v in year}
    excluded = EARLY_SKIP["BoJ"] | LATE_SKIP["BoJ"] | {"2011-11-30"}
    assert set(wcb) - excluded == {d for k, d in moves if k == "BoJ" and d <= max(wcb)}
    base = pins["boj.json"]["url"].rsplit("/", 1)[0]
    verify_early_boj(base, wcb, bis, offline)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-public", action="store_true")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run without -O to retain the calendar checks")
    rows = build()
    if args.check_public:
        check_public(rows, args.offline)
    WORK.mkdir(exist_ok=True)
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = output.getvalue().encode()
    assert sha256(raw).hexdigest() == "576d62f7e3ecde8700fb7eebd15cdd43680e11f6ccc3920773293a5b7c06f767"
    (WORK / "asia.csv").write_bytes(raw)
    print("Asia-Pacific decisions", dict(Counter(r["bank"] for r in rows)))
