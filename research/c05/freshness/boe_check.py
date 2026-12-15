"""Can the missing BoE nominal node be observed in the same workbook?

Compare the implied par yield with published IUDMNPY on all overlapping dates.
Output tenor counts and discrepancies only. No curve values.
"""

import datetime as dt
import io
import json
import math
import sys
import zipfile
from pathlib import Path

from hybrid import market_sources, official_yields, transport
from openpyxl import load_workbook


def curve(workbook, tab, target):
    rows = workbook[tab].values
    years = next(r for r in rows if str(r[0]).strip() == "years:")
    columns = {i: x for i, x in enumerate(years) if type(x) in (int, float)}
    return {
        r[0].date(): {t: r[i] for i, t in columns.items() if type(r[i]) in (int, float)}
        for r in rows
        if r and isinstance(r[0], dt.datetime) and r[0].date() <= target
    }


def main(path):
    target = dt.date.fromisoformat(json.loads(path.read_bytes())["as_of"])
    body = transport.get_bytes(official_yields.BOE_BOOK, timeout=20)
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        (name,) = [s for s in z.namelist() if s.startswith("GLC Nominal") and s.endswith(".xlsx")]
        book = load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)
    try:
        short = curve(book, "3. spot, short end", target)
        long = curve(book, "4. spot curve", target)
    finally:
        book.close()
    official = market_sources._boe(min(long), target)[0]
    grid = {i / 2 for i in range(1, 21)}
    records = []
    for day, yr in long.items():
        monthly = short[day]
        tape = {**monthly, **yr}
        shared = yr.keys() & monthly.keys()
        row = {
            "day": day.isoformat(),
            "missing_full": sorted(grid - yr.keys()),
            "missing_joined": sorted(grid - tape.keys()),
            "shared_nodes": len(shared),
            "max_node_diff_bp": max([abs(yr[k] - monthly[k]) * 100 for k in shared], default=None),
        }
        if grid <= tape.keys():
            disc = [math.exp(-t * tape[t] / 100) for t in sorted(grid)]
            implied = 200 * (1 - disc[-1]) / sum(disc)
            published = official.get(day.isoformat())
            row.update(delta_bp=round((implied - published) * 100, 5) if published is not None else None)
        records.append(row)
    print(
        json.dumps(
            {
                "checked_utc": dt.datetime.now(dt.UTC).isoformat(),
                "candidate": max(long).isoformat(),
                "last_iadb": max(official, default=None),
                "comparison": records,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
