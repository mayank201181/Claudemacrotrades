"""First estimates from public ALFRED release panels and the BLS first CES column.

Apply each release's own vintage to BOTH reference levels. A later revision of an
earlier month can therefore enter only when it was in that very announcement.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re

from agency import table
from c03io import read, require, write

TARGETS = dict(US_CPI="CPIAUCSL", US_CORE_CPI="CPILFESL", US_NFP="PAYEMS",
               US_CORE_PCE="PCEPILFE", US_RETAIL="RSAFS")


def payrolls(folder):
    text = (folder / "cesnaicsrev.htm").read_text(encoding="utf-8-sig")
    values = {}
    for year in range(2008, 2027):
        block = text.split(f'<table id="{year}"')[1].split("</table>")[0]
        rows = list(table(block))
        require(rows[0][2] == "Seasonally adjusted" and rows[2][0] == "1st", "CES heading")
        for r in rows[3:]:
            if len(r) != 14 or r[1] != str(year) or not re.fullmatch(r"-?\d+", r[2]):
                continue
            month = datetime.strptime(r[0][:3], "%b").month
            values[date(year, month, 1).isoformat()] = Decimal(r[2])
    return values


def first_prints(cache):
    folder = cache / "official/vintages"
    ces = payrolls(folder)
    output = {}
    for event, series in TARGETS.items():
        file = series + ".csv"
        vintages, new = defaultdict(list), defaultdict(list)
        for n, r in enumerate(read(folder / file), 2):
            vintages[r["date"][:10]].append((r["realtime_start"][:10], r["value"], n))
        for period in sorted(vintages):
            day, value, line = min(vintages[period])
            if period < "2008-06" or day < "2009-01" or not value:
                continue
            prev = (date.fromisoformat(period) - timedelta(days=1)).replace(day=1).isoformat()
            available = [p for p in vintages.get(prev, []) if p[0] <= day]
            if not available or not max(available)[1]:
                continue
            _, reference, base_line = max(available)
            value, reference = Decimal(value), Decimal(reference)
            if event == "US_NFP":
                change = value - reference
            else:
                change = ((value/reference - 1)*100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            new[day].append((period, change, line, base_line))
        for day, batch in new.items():
            # Catch-up announcements can contain multiple months. The survey
            # target is the most recent, never an average of the bundle.
            period, change, n, n0 = max(batch)
            primary, locator, basis = file, f"rows {n} and {n0}", "archived_ALFRED_first"
            initial = change
            if event == "US_NFP" and period in ces:
                initial = ces[period]
                primary = "cesnaicsrev.htm"
                locator, basis = period[:7] + " SA 1st", "archived_BLS_CES_first"
            output[event, day] = dict(event=event, release_date=day, reference=period[:7],
                months_in_release=len(batch), actual=initial, actual_source=primary,
                actual_locator=locator, actual_basis=basis, vintage_file=file, current_line=n,
                prior_line=n0, implied_from_levels=change, difference=initial-change)
    require(len(output) == 1057, "Unexpected first-vintage coverage")
    gaps = {(r["event"], r["release_date"], r["difference"]) for r in output.values() if r["difference"]}
    require(gaps == {("US_NFP", "2020-05-08", Decimal(-37))}, "Review vintage disagreement")
    return output
