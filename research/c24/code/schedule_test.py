"""Calendar provenance, revisions and publication clocks. No price inputs."""
import csv
from datetime import datetime
import re
from zoneinfo import ZoneInfo

from schedule_core import ASOF, DAY, END, ROOT, START, Book, iso, local_date
from schedule_snapshots import classify


def read(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def rows(event, day, country=None, archive=False):
    return [r for r in read("schedule_archive.csv" if archive else "schedule.csv")
            if r["event"] == event and r["date"] == day and (country is None or r["country"] == country)]


def test_public_ledger_and_information_boundary():
    ledger = {r["source"]: r for r in read("schedule_sources.csv")}
    extra = {r["source"] for r in read("ecb_rule.csv")}
    for record in ledger.values():
        assert record["url"].startswith(("https://home.treasury.gov/", "https://www.eia.gov/",
                                         "https://raw.githubusercontent.com/"))
        assert re.fullmatch(r"[a-f0-9]{64}", record["sha256"])
        assert datetime.fromisoformat(record["fetched_utc"]).tzinfo is not None
    for name in ("schedule.csv", "schedule_archive.csv"):
        for r in read(name):
            key = r["source"].split(":")[0]
            assert key in ledger or r["source"] in extra, r
            assert START <= iso(r["date"]) <= END
            datetime.strptime(r["time"], "%H:%M")
            ZoneInfo(r["zone"])
            if name == "schedule.csv":
                assert r["quality"] in ("verified", "rule")
                assert iso(r["known"]) < iso(r["date"]) and iso(r["known"]) <= ASOF
                if r["retired"]:
                    assert iso(r["known"]) + DAY < iso(r["retired"]) <= iso(r["date"])
                if key in ledger and ledger[key]["commit_utc"]:
                    rev = datetime.fromisoformat(ledger[key]["commit_utc"])
                    first = datetime.fromisoformat(r["known"]).replace(tzinfo=ZoneInfo(r["zone"])) + DAY
                    assert rev < first, r
            else:
                assert r["quality"] == "archive" and not r["known"] and not r["retired"]
                assert iso(r["date"]) <= ASOF


def test_late_utc_commits_never_backdated_to_asian_midnight():
    stamp = datetime.fromisoformat("2026-12-21T23:01:38Z")
    assert local_date("KR", stamp) == iso("2026-12-22")
    assert local_date("US", stamp) == iso("2026-12-21")
    assert rows("local_cpi", "2026-12-31", "KR")[0]["known"] <= "2026-12-22"


def test_withdrawal_and_reactivation_are_separate_spells():
    book = Book()
    book.add("local_cpi", "NZ", "2020-04-10", "c14:old", "2020-03-14", "2020-03-19")
    book.add("local_cpi", "NZ", "2020-04-10", "c14:new", "2020-03-29")
    book.add("local_cpi", "NZ", "2020-04-10", "not_yet", "2020-04-11")
    book.add("local_cpi", "NZ", "2020-04-10", "realized")
    assert len(book.forward) == len(book.revivals) == len(book.history) == 1
    assert book.revivals[0].retired == iso("2020-03-19")
    assert rows("fed", "2020-03-18")[0]["retired"] == "2020-03-16"
    assert not rows("fed", "2020-03-15")
    assert rows("ecb", "2024-02-01")[0]["retired"] == "2023-06-03"
    assert rows("ecb", "2024-01-25")[0]["known"] == "2023-06-02"
    assert len(rows("us_cpi", "2026-12-10")) == 2


def test_no_retroactive_corrections_for_government_shutdown():
    assert rows("payrolls", "2006-02-03")[0]["known"] == "2006-01-06"
    assert rows("payrolls", "2013-10-04")[0]["known"] == "2013-09-06"
    assert not rows("payrolls", "2013-10-22")
    assert rows("payrolls", "2013-10-22", archive=True)
    assert rows("us_cpi", "2025-10-15")[0]["retired"] == "2025-10-14"
    assert rows("us_cpi", "2025-10-24")[0]["known"] == "2025-10-13"


def test_bank_and_fixing_rules():
    assert rows("boe", "2000-01-13")[0]["known"] == "1999-12-22"
    assert rows("local_cb", "2000-02-16", "BR")[0]["known"] == "2000-02-02"
    assert rows("local_cb", "2011-06-16", "PH")[0]["known"] == "2011-06-02"
    assert rows("rba", "2007-02-07")[0]["time"] == "09:30"
    assert rows("rba", "2008-02-05")[0]["time"] == "14:30"
    assert rows("lpr", "2021-02-20")[0]["time"] == "09:30"  # working Saturday
    assert rows("lpr", "2026-02-24") and not rows("lpr", "2026-02-20")
    assert rows("lpr", "2026-09-20")[0]["time"] == "09:00"  # working Sunday
    assert not rows("lpr", "2026-09-21")


def test_commodity_calendar_exceptions():
    assert rows("eia_gas", "2002-05-16")[0]["quality"] == "rule"
    assert rows("eia_gas", "2026-11-13")[0]["time"] == "10:30"
    assert rows("eia_gas", "2026-11-25")[0]["time"] == "12:00"
    assert not rows("eia_gas", "2026-12-23")
    assert rows("eia_gas", "2026-12-23", archive=True)[0]["time"] == "12:00"
    assert rows("eia_gas", "2026-12-24")[0]["retired"] == "2026-12-24"
    assert rows("eia_gas", "2026-12-31")[0]["time"] == "10:30"
    assert rows("opec", "2010-03-16")[0]["retired"] == "2010-02-11"
    assert rows("opec", "2023-11-26")[0]["retired"] == "2023-11-24"
    assert rows("opec", "2023-11-30")[0]["known"] == "2023-11-23"


def test_refunding_and_review_scope():
    raw = read("schedule.csv")
    assert sum(r["event"] == "auction10" for r in raw) == 108
    long = [r["date"] for r in raw if r["event"] == "auction30"]
    assert all(d < "2001-11" or d >= "2006-02" for d in long)
    assert len(long) == 89
    assert sum(r["event"] == "msci" for r in raw) == 76
    assert rows("msci", "2026-11-30")[0]["known"] == "2026-11-11"


def test_filter_inflation_and_rates_titles():
    assert classify("EUR", "German CPI (YoY) (Jan)") == ("DE", "local_cpi")
    assert classify("DE", "Inflation Rate YoY Prel") == ("DE", "local_cpi")
    assert classify("EA", "Inflation Rate YoY Flash") == ("EU", "local_cpi")
    assert classify("EUR", "German Core CPI (YoY)") is None
    assert classify("GBP", "BoE Monetary Policy Report") is None
    assert classify("JPY", "Tokyo CPI (YoY)") is None
    assert classify("IDR", "Interest Rate Decision (Mar)") == ("ID", "local_cb")
    assert classify("EUR", "Inflation Rate YoY Final") is None


def test_uncovered_gaps_stay_uncovered():
    book = Book()
    for d in ("2010-01-03", "2010-01-05"):
        book.cover("local_cb", "KR", d, d, "isolated")
    assert len(list(book.coverage())) == 2
    assert not any(r["event"] == "payrolls" and r["scope"] == "continuous"
                   and r["first"] <= "2013-10-17" <= r["last"] for r in read("schedule_coverage.csv"))


def test_additional_public_notices_and_issuer_local_availability():
    assert rows("boe", "2022-09-15")[0]["retired"] == "2022-09-10"
    assert rows("boe", "2022-09-22")[0]["known"] == "2022-09-09"
    assert rows("local_cb", "2010-09-16", "CH")[0]["time"] == "14:00"
    assert rows("opec", "2026-08-02")[0]["known"] == "2026-07-05"
    assert rows("opec", "2025-06-01")[0]["retired"] == "2025-05-30"
    assert rows("local_cpi", "2027-01-05", "TH")[0]["known"] <= "2026-12-22"
    ledger = {r["source"]: r for r in read("schedule_sources.csv")}
    for r in read("schedule.csv"):
        if r["source"].startswith("c14:pin:"):
            pin = "pin_" + r["source"].split(":")[-1]
            if pin in ledger:
                stamp = datetime.fromisoformat(ledger[pin]["commit_utc"])
                opening = datetime.fromisoformat(r["known"]).replace(tzinfo=ZoneInfo(r["zone"])) + DAY
                assert stamp < opening, r
