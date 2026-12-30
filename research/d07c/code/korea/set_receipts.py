"""Extract Thai SET cash-only daily investor flows from pinned public news records.

Run offline with python set_receipts.py SET_ZIP ASIA_CSV OUTPUT_CSV.
The two inputs are set_bundle.zip and tha2_7_asia_eq_daily.csv in the source ledger.
No publisher links are followed and no titles are exported.
"""
import argparse
import csv
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path
from zipfile import ZipFile

PIN = "e404edfa76d5ac6d54a2130168dae17792bcd8f9"
URL = f"https://codeload.github.com/lekkung-ai/lekkung-stockdesk/zip/{PIN}"
SHA = "3ebc22830150ba06978776a017776810175bb5759ec99ebede5fd6213a5c6543"
ASIA_SHA = "53c6180682750a756dee38f81a1e511b2c0733528d318f1267afea9fb0ee526c"
PREFIX = f"lekkung-stockdesk-{PIN}/"
BKK = timezone(timedelta(hours=7))
# Exact "trading by investor group, foreign [buy|sell] net X million baht (SET)".
# Excludes (SET+MAI), TFEX, NVDR and headlines omitting the market.
TITLE = (
    r"สรุปปริมาณการซื้อขายรายกลุ่ม ต่างชาติ(ซื้อ|ขาย)สุทธิ "
    r"([0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2}) ลบ\."
)


def net_mthb(title, *, market_label=True):
    pattern = TITLE + r"\(SET\)" if market_label else TITLE
    match = re.fullmatch(pattern, title)
    if not match:
        return None
    side, value = match.groups()
    return Decimal(value.replace(",", "")) * (1 if side == "ซื้อ" else -1)


def read_day(archive, path, day):
    payload = archive.read(path)
    records = []
    # EFIN omits the market suffix. Use to detect contradictions, never to
    # replace the SET-only wire. All EFIN timestamps here are Bangkok local.
    efin = set()
    for item in json.loads(payload):
        if item["source"] == "EFIN":
            check = net_mthb(item["title"], market_label=False)
            if check is not None:
                local = datetime.fromisoformat(item["pubDate"]).replace(tzinfo=BKK)
                assert local.date().isoformat() == day and local.hour == 17
                assert int(local.timestamp() * 1000) == item["ts"]
                efin.add(check)
        amount = net_mthb(item["title"])
        if amount is None:
            continue
        stamp = parsedate_to_datetime(item["pubDate"]).astimezone(timezone.utc)
        local = stamp.astimezone(BKK)
        assert item["source"] in {"InfoQuest", "RYT9 (SET)"}
        assert local.date().isoformat() == day and local.hour == 17
        assert int(stamp.timestamp() * 1000) == item["ts"]
        records.append((amount, stamp, item["source"]))
    if not records:
        return None
    # The wire and its republication count as one report, even if repeated.
    assert len({(amount, stamp) for amount, stamp, _ in records}) == 1
    amount, stamp, _ = records[0]
    assert len(efin) <= 1
    check = next(iter(efin), None)
    conflict = check is not None and (
        amount * check < 0 or abs(amount - check) > Decimal("0.02")
    )
    return dict(
        date=day,
        net_mthb="" if conflict else str(amount),
        wire_mthb=str(amount),
        efin_check_mthb="" if check is None else str(check),
        conflict=conflict,
        publication_utc=stamp.isoformat(),
        outlets="|".join(sorted({source for _, _, source in records})),
        copies=len(records),
        member=path.removeprefix(PREFIX),
        member_sha256=hashlib.sha256(payload).hexdigest(),
        archive_url=URL,
    )


def extract(bundle, asia):
    """Return a list of daily receipts, sorted by SET session."""
    assert hashlib.sha256(Path(bundle).read_bytes()).hexdigest() == SHA
    assert hashlib.sha256(Path(asia).read_bytes()).hexdigest() == ASIA_SHA
    with Path(asia).open(encoding="utf-8") as handle:
        cnbc = {
            r["date"]: Decimal(r["close"])
            for r in csv.DictReader(handle)
            if r["economy"] == "TH" and r["ticker"] == "cnbc:.SETI"
        }
    with ZipFile(bundle) as archive:
        dated = re.compile(PREFIX + r"public/data/history/(\d{4}-\d{2}-\d{2})/news\.json")
        rows = {}
        for path in sorted(archive.namelist()):
            m = dated.fullmatch(path)
            if not m:
                continue
            day = m[1]
            row = read_day(archive, path, day)
            if row:
                assert day not in rows
                rows[day] = row
        # SET index from the same public archive. Last session extends AsiaDecoded.
        report = json.loads(archive.read(PREFIX + "data/history/2026-12-18/breadth.json"))
        calendar = {v["date"]: Decimal(str(v["close"])) for v in report["set_index"]}
        assert len(calendar) == len(report["set_index"]) == 120
        assert {d: p for d, p in cnbc.items() if d >= min(calendar)} == {
            d: p for d, p in calendar.items() if d <= max(cnbc)
        }
        assert max(cnbc) == "2026-12-17"
        assert sorted(rows) == sorted(d for d in calendar if d >= min(rows))
        assert len(rows) == 111 and sum(row["copies"] for row in rows.values()) == 220
        # 17 Sep repeats the prior day's wire despite an opposing EFIN sign.
        # Leave a missing value on the trading calendar to interrupt any streak.
        assert sum(bool(row["efin_check_mthb"]) for row in rows.values()) == 103
        assert [d for d, row in rows.items() if row["conflict"]] == ["2026-09-17"]
        assert rows["2026-09-17"]["wire_mthb"] == rows["2026-09-16"]["wire_mthb"]
        for d, row in rows.items():
            row["close"] = str(calendar[d])
            row["close_matches_asia"] = d in cnbc
            row["settrade_check_bkk"] = ""
        # Verify the two separately archived investor group reports.
        for d in ("2026-12-17", "2026-12-18"):
            path = PREFIX + f"data/history/{d}/index_impact.json"
            report = json.loads(archive.read(path))
            assert report["source"]["investor_type"] == "settrade investor-type-summary"
            groups = report["investor_type"]
            assert groups["date"] == d and groups["unit"] == "million_thb"
            foreign, = [v for v in groups["groups"] if v["type"] == "foreign"]
            assert Decimal(rows[d]["net_mthb"]) == Decimal(str(foreign["net"]))
            rows[d]["settrade_check_bkk"] = groups["snapshot_at"]
    return list(rows.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("bundle", "asia", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    rows = extract(args.bundle, args.asia)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
