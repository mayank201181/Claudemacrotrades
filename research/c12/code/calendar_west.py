"""Rebuild scheduled US, euro area, UK and Canadian decisions. No FX data."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess

from lxml import html
import pandas as pd
import requests

CODE = Path(__file__).resolve().parent
WORK = CODE.parent / "work"
RAW = WORK / "west"
C03 = "9d8052a742960f610468e3fbab950ae261984177"
D03 = "fec9c1401242a424afb595fbbfead5579ceaf48c"
CODES = {"US_FED": "Fed", "EA_ECB": "ECB", "GB_BOE": "BoE", "CA_BOC": "BoC"}
ZONE = {"Fed": "America/New_York", "BoE": "Europe/London",
        "ECB": "Europe/Berlin", "BoC": "America/Toronto"}
START, END = "2000-01-01", "2026-12-16"
PANEL_SHA256 = "ce8bbc06287d9b70dd7833bc82b2fb9c4eaa4726619cfc065697c35eba15f313"
COLUMNS = ["bank", "date", "release_utc", "delivered_bp", "source", "clock_note", "decision_note"]


def require(value, detail):
    if not value:
        raise ValueError(detail)


def acquire(offline, audit):
    """Fixed public URLs only. Live issuer files may change. Verify the calendar below."""
    RAW.mkdir(parents=True, exist_ok=True)
    with (CODE / "west_sources.csv").open() as src:
        for row in csv.DictReader(src):
            key, url = row["file"], row["url"]
            if row["use"] == "audit" and not (audit and key.startswith("fed")):
                continue
            path = RAW / key
            if not path.exists():
                if offline:
                    raise FileNotFoundError(path)
                response = requests.get(url, timeout=100, allow_redirects=False,
                                        headers={"User-Agent": "C12-macro-calendar/1.0"})
                require(response.status_code == 200, f"{key} returned HTTP {response.status_code}")
                path.write_bytes(response.content)
            digest = sha256(path.read_bytes()).hexdigest()
            if digest != row["sha256"]:
                require(not url.startswith("https://raw.githubusercontent.com/"), f"Changed pin {key}")
                print(f"Updated issuer bytes for {key}. Checking extracted observations.")


def git_table(ref, path, fields):
    raw = subprocess.check_output(["git", "show", ref + ":" + path], cwd=CODE)
    return pd.read_csv(BytesIO(raw), usecols=fields)


def as_utc(day, clock, bank):
    local = pd.Timestamp(f"{day} {clock}", tz=ZONE[bank])
    return local.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def inventory():
    """Calendar dates from statements and scheduled announcements, including known exceptions."""
    panel, excluded = {}, {}
    c03 = git_table(C03, "research/c03/events.csv",
                    ["event", "release_local_date", "release_utc", "unscheduled", "clock_basis"])
    for i, row in c03[c03.event.isin(CODES)].iterrows():
        bank, day = CODES[row.event], row.release_local_date
        key = bank, day
        require("2009-01-01" <= day <= END and key not in panel, key)
        panel[key] = row.release_utc, f"C03@{C03[:7]}/events.csv#L{i+2}", row.clock_basis
        if row.unscheduled:
            excluded[key] = "Unscheduled March 2020 action (C03)"
    # The Board calendar independently verifies this scheduled USMPD subset.
    us = pd.read_parquet(RAW / "fedmonetary.parquet", columns=["Date", "date_time", "Unscheduled"])
    us = us[us.Date.between(START, "2026-07-29")]
    for row in us[us.Date.dt.year < 2009].itertuples():
        day = row.Date.date().isoformat()
        if row.Unscheduled:
            if day not in {"2001-01-03", "2001-04-18", "2001-09-17", "2008-01-22", "2008-10-08"}:
                continue  # Liquidity/discount announcements outside regular target decisions
            excluded["Fed", day] = "Intermeeting action (USMPD)"
        time = as_utc(day, row.date_time.time(), "Fed")
        panel["Fed", day] = time, "USMPD", "USMPD statement minute ET"
    check = {d for (b, d) in panel if b == "Fed" and (b, d) not in excluded and d <= "2026-07-29"}
    require(check == set(us[us.Unscheduled == 0].Date.dt.strftime("%Y-%m-%d")), "USMPD mismatch")

    archive = pd.read_parquet(RAW / "cbtone.parquet", columns=["bank", "date", "doc_type", "language"])
    archive = archive[(archive.doc_type == "statement") & (archive.language == "en")]
    uk = pd.read_excel(RAW / "ukmpd.xlsx", sheet_name="surprises", usecols=["Datetime", "isMPC"])
    clocks = {t.date().isoformat(): t.strftime("%Y-%m-%dT%H:%M:%SZ")
              for t in uk[uk.isMPC].Datetime if START <= t.date().isoformat() <= "2026-04-30"}
    for bank in ("BoE", "ECB"):
        for date in archive[archive.bank == bank.lower()].date:
            day = date.isoformat()
            if bank == "BoE" and day == "2006-04-04":
                day = "2006-04-06"  # MPC minutes + UKMPD override the web page dateline
            key = bank, day
            if day >= "2009":
                require(key in panel, key)
                continue
            if bank == "BoE":
                if day in clocks:
                    panel[key] = clocks[day], "UKMPD", "UKMPD isMPC GMT"
                else:
                    require(day in {"2001-03-08", "2003-04-10"}, day)
                    panel[key] = as_utc(day, "12:00", bank), "cbtone", "Noon London rule"
            else:
                panel[key] = as_utc(day, "13:45", bank), "cbtone", "13:45 Frankfurt rule"
    for day, time in clocks.items():
        require(("BoE", day) in panel, day)
        if ("BoE", day) not in excluded:
            require(panel["BoE", day][0] == time, day)
    excluded["BoE", "2001-09-18"] = "Special MPC after 11 September"
    excluded["BoE", "2008-10-08"] = "Special MPC replacing the scheduled vote"
    excluded["ECB", "2001-09-17"] = "Unscheduled Governing Council teleconference"
    panel["ECB", "2001-09-17"] = "", "cbtone", "Date only"
    excluded["ECB", "2008-10-08"] = "Coordinated emergency cut"
    panel["ECB", "2008-10-08"] = "2008-10-08T11:00:00Z", "IRD + cbtone", "IRD"

    # Canada did not have fixed announcement dates before December 2000.
    ca = pd.read_csv(RAW / "cawords.csv", usecols=["date", "text"]).set_index("date")
    require("Tuesdays at 9 a.m." in ca.at["2000-10-30", "text"], "BoC inaugural schedule")
    require("unchanged" in ca.at["2000-12-05", "text"], "BoC inaugural announcement")
    require("outside of its normal schedule" in ca.at["2001-09-17", "text"], "BoC emergency")
    for day in ("2000-02-03", "2000-03-22", "2000-05-17", "2001-09-17"):
        require(day in ca.index, day)
        panel["BoC", day] = "", "PolyFinances", "Local date only"
        excluded["BoC", day] = "Before fixed announcement dates" if day < "2001" else "Intermeeting cut"
    excluded["BoC", "2008-10-08"] = "Coordinated emergency cut"
    panel["BoC", "2008-10-08"] = "2008-10-08T11:00:00Z", "IRD", "IRD"
    panel["BoC", "2000-12-05"] = as_utc("2000-12-05", "09:00", "BoC"), "PolyFinances", "09:00 ET rule"
    canada = pd.read_csv(RAW / "carecords.csv", usecols=["date", "headline_decision"])
    for day in canada.date:
        if day < "2009":
            panel["BoC", day] = as_utc(day, "09:00", "BoC"), "BoC statements", "09:00 ET rule"
        else:
            require(("BoC", day) in panel and ("BoC", day) not in excluded, day)
    return panel, excluded, canada


def increments(levels):
    require(levels.index.is_unique and levels.index.is_monotonic_increasing, "Bad level dates")
    delta = levels.dropna().diff().mul(100).round(6).dropna()
    return delta[(delta != 0) & delta.index.to_series().between(START, END)]


def delivered():
    """Compute changes within instruments, including moves at excluded meetings."""
    bank_rate = pd.read_csv(RAW / "boe_rates.csv", parse_dates=["DATE"], date_format="%d %b %Y")
    bis = pd.read_csv(RAW / "bis98.csv", parse_dates=["TIME_PERIOD"])

    def official(series):
        return pd.read_csv(RAW / f"ecb_{series}.csv", parse_dates=["TIME_PERIOD"],
                           index_col="TIME_PERIOD").OBS_VALUE.dropna().sort_index()

    mro = increments(official("MRR_FR").combine_first(official("MRR_MBR")))
    deposit = increments(official("DFR"))
    changes = {"ECB": pd.concat([mro.loc[:"2014-05"], deposit.loc["2014-06":]]),
               "BoE": increments(bank_rate.set_index("DATE").IUDBEDR),
               "BoC": increments(bis[bis.REF_AREA == "CA"].set_index("TIME_PERIOD").OBS_VALUE)}
    us = {}
    for key in ("fedearly.html", "fedrates.html"):
        for table in html.parse(str(RAW / key)).xpath("//table"):
            year = table.xpath("preceding::h4[1]")[0].text_content().strip()
            if not year.isdigit() or not 1999 <= int(year) <= 2026:
                continue
            for tr in table.xpath(".//tbody/tr"):
                date, _, _, level = [cell.text_content().strip() for cell in tr.xpath("td|th")]
                when = pd.Timestamp(f"{date.rstrip('*')} {year}")
                us[when] = float(level.split("-")[-1])
    changes["Fed"] = increments(pd.Series(us).sort_index())
    return changes


def align(panel, excluded):
    actions = {}
    for bank, deltas in delivered().items():
        dates = sorted(d for b, d in panel if b == bank)
        for stamp, delta in deltas.items():
            day = max(d for d in dates if d <= stamp.date().isoformat())
            lag = (stamp - pd.Timestamp(day)).days
            key = bank, day
            require(lag <= 9 and key not in actions and delta == int(delta), (key, stamp, delta))
            actions[key] = int(delta), stamp.date().isoformat()
    records = []
    for (bank, day), (time, source, clock) in sorted(panel.items()):
        move, effective = actions.get((bank, day), (0, ""))
        target = {"BoE": "Bank Rate", "Fed": "Fed target" if day < "2008-12-16" else "Fed upper",
                  "ECB": "ECB MRO" if day < "2014-06" else "ECB DFR", "BoC": "BIS CA overnight"}[bank]
        note = target + (f" effective {effective}" if move else " unchanged")
        if (bank, day) not in excluded:
            t = pd.Timestamp(time).tz_convert(ZONE[bank])
            ny = t.tz_convert("America/New_York")
            require(t.date().isoformat() == day == ny.date().isoformat()
                    and t.weekday() < 5 and ny.hour < 17, (bank, day, time))
        records.append([bank, day, time, move, source, clock, note])
    return pd.DataFrame(records, columns=COLUMNS), actions


def check_coverage(data, actions, canada):
    cuts = pd.read_csv(RAW / "irdrates.csv")
    cuts = cuts[cuts.bank.isin({b.lower() for b in ZONE})].set_index(["bank", "date"])
    observed = {(b.lower(), d): v for (b, d), (v, _) in actions.items() if d >= "2008"}
    require(cuts.index.is_unique, "Duplicate IRD dates")
    require(observed == cuts.change_bp.dropna().loc[lambda s: s != 0].to_dict(), "IRD bp mismatch")
    all_days = {(r.bank.lower(), r.date) for r in data.itertuples() if r.date >= "2008"}
    require(set(cuts.index) == all_days, "IRD date mismatch")
    for row in canada.itertuples():
        move = actions.get(("BoC", row.date), (0, ""))[0]
        require(row.headline_decision == ("cut" if move < 0 else "hike" if move else "hold"), row.date)
    hikes = git_table(D03, "research/d03/code/t1_events.csv",
                      ["decision", "bank", "effective", "hike_bp"])
    expected = {(h.bank, h.decision): (h.hike_bp, h.effective) for h in hikes.itertuples()
                if h.bank in ZONE}
    require({k: v for k, v in actions.items() if v[0] > 0} == expected, "D03 hike mismatch")


def audit_fed(data):
    """Compare Board meeting ends to every retained US announcement, not vote or call dates."""
    dates = set()
    for year in range(2000, 2021):
        for el in html.parse(str(RAW / f"fed{year}.html")).xpath('//h5[contains(.," Meeting - ")]'):
            name = el.text_content().split(" Meeting")[0]
            if "(" in name or not el.xpath('../../div//a[normalize-space(.)="Statement"]'):
                continue
            month = re.findall("[A-Za-z]+", name)[-1][:3]
            day = re.findall(r"\d+", name)[-1]
            dates.add(pd.Timestamp(f"{day} {month} {year}").date().isoformat())
    doc = html.parse(str(RAW / "fed2026.html"))
    for el in doc.xpath('//div[contains(@class, "fomc-meeting__date")]'):
        year = el.xpath("preceding::h4[1]")[0].text_content()[:4]
        label = el.getprevious().text_content() + " " + el.text_content()
        if "2021" <= year <= "2026" and "(" not in label:
            month = re.findall("[A-Za-z]+", label)[-1][:3]
            day = re.findall(r"\d+", label)[-1]
            dates.add(pd.Timestamp(f"{day} {month} {year}").date().isoformat())
    expected = set(data[data.bank == "Fed"].date)
    require(dates == expected, f"FOMC statement mismatch {dates ^ expected}")


def build(audit=False):
    panel, excluded, canada = inventory()
    data, actions = align(panel, excluded)
    check_coverage(data, actions, canada)
    data["exclude"] = [excluded.get((r.bank, r.date), "") for r in data.itertuples()]
    extras = data.loc[data.exclude != ""].sort_values(["date", "bank"])
    require(len(extras) == len(excluded) == 20, "Exception inventory")
    exceptions = extras.to_csv(index=False, lineterminator="\n").encode()
    (RAW / "exclusions.csv").write_bytes(exceptions)
    require(exceptions == (CODE / "west_exclusions.csv").read_bytes(), "Exception ledger changed")
    scheduled = data.loc[data.exclude == "", COLUMNS].sort_values(["date", "bank"])
    require(scheduled.groupby("bank").size().to_dict() ==
            {"BoC": 209, "BoE": 281, "ECB": 298, "Fed": 215}, "Scheduled date count")
    if audit:
        audit_fed(scheduled)
    payload = scheduled.to_csv(index=False, lineterminator="\n").encode()
    require(sha256(payload).hexdigest() == PANEL_SHA256, "Calendar changed. Inspect issuer revisions.")
    (WORK / "west.csv").write_bytes(payload)
    print(f"Local announcements {START} to {END} inclusive, changes in bp")
    print(scheduled.groupby("bank").delivered_bp.agg(["size", "min", "max"]))
    print("west.csv", sha256(payload).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--audit-fed", action="store_true")
    args = parser.parse_args()
    acquire(args.offline, args.audit_fed)
    build(args.audit_fed)
