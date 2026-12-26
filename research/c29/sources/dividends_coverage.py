"""Recompute the calendar coverage and largest observable payer audit. No market returns."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from dividends import Archive, CUT, HERE, SET, number

CURRENCIES = ("KRW", "TWD", "IDR", "INR", "THB", "MYR", "JPY")
THAI_REPORT = "295e7cc6d6ba84bd9a10677a68fa0fc47f1e5a21"


def counts(rows):
    prior = [r for r in rows if r["knowledge"] in {"exact", "by"}
             and r["known_date"] < r["date"] <= CUT]
    fwd = [r for r in rows if r["date"] >= "2026-12-28"]
    cash = [r for r in prior if r["scale_basis"] != "none"
            and r["metric_known"] and r["metric_known"] < r["date"]]
    foreign = [r for r in cash if r["foreign_share"] or r["scale_basis"] == "foreign"]
    return (len(rows), len(prior), len({r["date"] for r in prior}),
            sum(r["date"] < "2019-01-01" for r in prior), len(cash), len(foreign),
            len(fwd), sum(bool(r["amount"]) for r in fwd),
            sum(bool(r["foreign_share"]) for r in fwd))


def peak_payments(rows):
    # This diagnostic uses the full dated sample. It never selects earlier
    # observations or backfills a missing amount from a later distribution.
    gross = {}
    for r in rows:
        if not (r["ccy"] == r["unit"] and r["knowledge"] in {"by", "exact"}
                and r["known_date"] < r["date"] and r["metric_known"]
                and r["metric_known"] < r["date"]):
            continue
        if r["scale_basis"] != "gross" and r["event_id"] != "div_krw_005930_20261127":
            continue
        code = r["event_id"].rsplit("_", 1)[0].split("_", 2)[2].upper()
        if code not in gross or number(gross[code]["amount"]) < number(r["amount"]):
            gross[code] = r
    return dict(sorted(gross.items(), key=lambda p: (-number(p[1]["amount"]), p[0])))


def thai_payers(archive):
    # Use the issuer list in the same May 2026 snapshot as the annual data.
    # Depositary receipts can carry home-market monetary amounts, so don't
    # accept a THB listing alone as proof of a Thai domestic company.
    companies = json.loads(archive.git("set", SET, "show", THAI_REPORT + ":data/companies.json"))
    reports = json.loads(archive.git("set", SET, "show", THAI_REPORT + ":data/fundamentals.json"))
    universe = {r["symbol"] for r in companies if r["currency"] == "Baht"
                and "PUBLIC COMPANY LIMITED" in r["name"].upper()}
    annual = {}
    for code in sorted(universe.intersection(reports)):
        facts = reports[code]
        assert facts["asOf"] == "2026-05-10"
        for r in facts["cashflowAnnual"]:
            if r["fiscalYearEnd"] == "2025-12-31" and r.get("dividendsPaid"):
                annual[code] = abs(number(r["dividendsPaid"]))
    return dict(sorted(annual.items(), key=lambda p: (-p[1], p[0])))


def report(archive, file):
    with file.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for currency in (*CURRENCIES, "All"):
        group = [r for r in rows if currency == "All" or r["ccy"] == currency]
        print(f"| {currency} |", " | ".join(f"{n:,}" for n in counts(group)), "|")
    for currency in CURRENCIES:
        group = [r for r in rows if r["ccy"] == currency]
        if currency == "THB":
            ranked = thai_payers(archive)
            top = list(ranked)[:10]
            print(currency, "FY25 screen", len(ranked), "names", ", ".join(top))
            for code in top:
                print(code, ranked[code], " ".join(r["date"] for r in group
                      if r["label"] == "SET " + code and r["date"] > "2026-05-10"
                      and r["known_date"] < r["date"] and r["knowledge"] == "by"))
            continue
        ranked = peak_payments(group)
        top = list(ranked)[:10]
        print(currency, "dated gross", len(ranked), "names", ", ".join(top))
        for code in top:
            r = ranked[code]
            print(r["event_id"], r["amount"], r["foreign_share"] or "not published")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--file", default=HERE / "dividends.csv", type=Path)
    options = parser.parse_args()
    report(Archive(options.cache), options.file)
