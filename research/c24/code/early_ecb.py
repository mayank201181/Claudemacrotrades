"""Earlier ECB dates recoverable as forecasts from *then public* maintenance tables.

The reserve period itself is not the policy day. We mark an inferred regular
Thursday, moved to the preceding Frankfurt workday on a Hesse public holiday.
Retrospective release dates never correct a forecast. This is a rule series.
"""
from datetime import date, timedelta
import csv
import hashlib
import os
from pathlib import Path
import re

import holidays
import requests

OUT = Path(__file__).resolve().parents[1]
PINS = (
    ("1668a7d2c09575ff7ce5e49d7735475c5647102d", "2009-10-02", "2011-12-31",
     "cedaf126ea1ff8afd2a0df1817ae4ef9313d9a1e7366f852951b3d5a776e5d9a"),
    ("64f434a74f2cfc6760891691cd747d434f73c327", "2011-07-11", "2013-12-31",
     "399a4903f29c6d2dfbf53e4d9087d93b82bd4a4b6e9b69f48fccc2ffbbecef0b"),
    ("351644acd360870f87746b132d27e139f7b6d9fe", "2014-08-11", "2015-12-31",
     "8381874fe4b00d3ee0ea449954e53927306b078df539a162d2aa9f81eaa9512f"),
    ("59ae21e4d640bc1194f9d28b737806c9e4368792", "2015-06-22", "2016-12-31",
     "4ad3e75451aeffa2df610aa7c4ea9639548f6a4e549334b81a91d28b95429910"),
    ("fbd720419403a6f219e63387dc242d20d507c6bc", "2017-03-24", "2017-12-31",
     "0f858b0686be4b30566631d5914d41c734b4df8c48faff3d9547a25f3ba9ff35"),
)


def dates(text):
    table = text.split("knownDatesArray[] = {", 1)[1].split("};", 1)[0]
    table = re.sub(r"//[^\n]*|/\*.*?\*/", "", table, flags=re.S)
    for value in re.findall(r"\b\d{5}\b", table):
        yield date(1899, 12, 30) + timedelta(days=int(value))


def early_ecb(book):
    path = Path(os.environ.get("C24_WORK", "/workspace/scratch/c24")).resolve() / "ecb"
    if path.is_relative_to(OUT.parents[1]):
        raise ValueError("External data cache required")
    path.mkdir(exist_ok=True, parents=True)
    holidays_he = holidays.country_holidays("DE", subdiv="HE", years=range(2009, 2018))
    rows = []
    through = date(2009, 1, 1)
    for pin, announced, last, sha in PINS:
        key = "early_ecb:" + pin[:9]
        url = f"https://raw.githubusercontent.com/lballabio/QuantLib/{pin}/ql/time/ecb.cpp"
        file = path / pin[:9]
        if not file.exists():
            r = requests.get(url, timeout=50)
            r.raise_for_status()
            file.write_bytes(r.content)
        assert hashlib.sha256(file.read_bytes()).hexdigest() == sha
        start = max(date.fromisoformat(announced), through) + timedelta(days=1)
        through = date.fromisoformat(last)
        for d in dates(file.read_text()):
            candidate = d - timedelta(days=(d.weekday() - 3) % 7 or 7)
            while candidate in holidays_he or candidate.weekday() > 4:
                candidate -= timedelta(days=1)
            if not start <= candidate <= through:
                continue
            # A contemporaneous explicit appointment supersedes a rule.
            book.add("ecb", "EU", candidate, key, announced, quality="rule")
            rows.append(dict(source=key, posted=announced, period_start=d, rule_day=candidate,
                             on_archived_day=int(("ecb", "EU", candidate) in book.history),
                             sha256=sha, url=url))
        book.cover("ecb", "EU", start, through, key)
    with (OUT / "ecb_rule.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
