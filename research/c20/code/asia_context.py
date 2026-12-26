"""Descriptive Chinese calendar and Japanese vintage checks. No scoring inputs."""
from __future__ import annotations

from datetime import date
import hashlib
import io
import json
import re
import struct
import tarfile

import holidays
import pandas as pd
import requests

import asia

CN_REV = "3d43b51ec8a86bd19e620cffc1ff891446660472"
JP_REV = "9fc20c7bc000595035e34d9efe8f37e90c54bb6e"
TABLES = asia.ROOT / "tables"


def workdays():
    """Apply official overrides from both years. December switches can appear in January's list."""
    archive = asia.CACHE / "asia" / "holiday-cn.tar.gz"
    if not archive.exists():
        url = "https://codeload.github.com/NateScarlet/holiday-cn/tar.gz/" + CN_REV
        response = requests.get(url, timeout=45)
        response.raise_for_status()
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(response.content)
    with tarfile.open(fileobj=io.BytesIO(archive.read_bytes()), mode="r:gz") as src:
        files = {int(f.name[-9:-5]): src.extractfile(f).read() for f in src
                 if re.search(r"/20\d\d\.json$", f.name)}
    payload = b"".join(files[y] for y in sorted(files))
    if hashlib.sha256(payload).hexdigest() != "be83092ba2eb4a674c2aa96686fc03a0a21a5660a90a9ef6eade2904db1c55b4":
        raise ValueError("Unexpected holiday files")
    notices = {year: json.loads(blob) for year, blob in files.items()}
    overrides = {date.fromisoformat(row["date"]): not row["isOffDay"]
                 for year in sorted(notices) for row in notices[year]["days"]}
    lunar = holidays.CN(years=range(2007, 2028), language="en_US")

    def working(day):
        return overrides.get(day, day.weekday() < 5)

    def days(y, m, stop):
        return sum(working(date(y, m, d)) for d in range(1, stop + 1))

    rows = []
    for y in range(2007, 2027):
        end = date(y, 12, 31)
        holiday = sorted(date.fromisoformat(d["date"]) for d in notices[y + 1]["days"]
                         if d["name"] == "春节" and d["isOffDay"])
        new_year = min(k for k, name in lunar.items()
                       if k.year == y + 1 and name == "Chinese New Year (Spring Festival)")
        if new_year not in holiday:
            raise ValueError("Lunar holiday mismatch")
        rows.append({
            "year": y, "november_workdays": days(y, 11, 30), "december_workdays": days(y, 12, 31),
            "dec_workdays_through_20": days(y, 12, 20), "dec_workdays_through_25": days(y, 12, 25),
            "dec_25_workday": working(date(y, 12, 25)),
            "dec_makeup_weekends": sum(k.year == y and k.month == 12 and k.weekday() > 4 and active
                                       for k, active in overrides.items()),
            "spring_break_starts": holiday[0], "calendar_days_from_dec31_to_break": (holiday[0] - end).days,
            "lunar_new_year": new_year, "calendar_days_from_dec31_to_lny": (new_year - end).days,
            "schedule_url": notices[y]["papers"][0], "next_schedule_url": notices[y + 1]["papers"][0],
        })
    return pd.DataFrame(rows)


def plan_comparison():
    """Compare the monthly plan with a later e-Stat vintage, never with realised IP."""
    url = f"https://raw.githubusercontent.com/p72/jp-gdpnow/{JP_REV}/data/vintages.sqlite"
    payload = asia._pinned("jpgdp_vintages.bin", url,
                           "8d7c009016e98427c82d7f2926aab087d68690f37420b76a2d88a5c3054de1aa")
    # Fixed public binary layout. Match only the four-field observation records,
    # excluding index keys. The final tag identifies a byte, double or 0/1.
    pattern = (rb"\x05'!([!3])([\x01\x07\x08\x09])plan_this_iip"
               rb"(\d{4}-\d\d)-01(\d{4}-\d\d-\d\d(?:T\d\d:\d\d:\d\d)?)")
    rows = []
    for m in re.finditer(pattern, payload):
        width = (m[1][0] - 13) // 2
        if width != len(m[4]):
            raise ValueError("Unknown date encoding")
        tag = m[2][0]
        value = tag - 8 if tag in (8, 9) else struct.unpack_from(">b" if tag == 1 else ">d",
                                                                  payload, m.end())[0]
        rows.append([m[3].decode(), m[4].decode(), value])
    revised = pd.DataFrame(rows, columns=["period", "archive_vintage", "later"])
    expected = pd.period_range("2018-01", "2026-11", freq="M").astype(str)
    if sorted(revised.period) != sorted(expected):
        raise ValueError("Gap or duplicate in Japanese plan extract")
    early = asia._jp()
    pairs = early.loc[early.series.eq("jp_meti1")].merge(revised, on="period", validate="one_to_one")
    pairs["year"] = pairs.period.str[:4]
    pairs["equal"] = pairs.actual.eq(pairs.later)
    pairs["absolute_difference_pp"] = (pairs.actual - pairs.later).abs()
    return pairs.groupby(["year", "source", "archive_vintage"], as_index=False).agg(
        observations=("period", "size"), unchanged=("equal", "sum"),
        median_abs_difference_pp=("absolute_difference_pp", "median"))


if __name__ == "__main__":
    TABLES.mkdir(exist_ok=True)
    workdays().to_csv(TABLES / "asia_holidays.csv", index=False)
    plan_comparison().to_csv(TABLES / "asia_plan_vintages.csv", index=False, float_format="%.3f")
