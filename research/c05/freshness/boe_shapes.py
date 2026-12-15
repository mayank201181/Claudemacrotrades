"""Inspect nominal gilt workbook coverage independently. Counts and dates only."""

import datetime as dt
import io
import json
import sys
import zipfile
from pathlib import Path

from hybrid import official_yields, transport
from openpyxl import load_workbook

if __name__ == "__main__":
    target = dt.date.fromisoformat(json.loads(Path(sys.argv[1]).read_bytes())["as_of"])
    body = transport.get_bytes(official_yields.BOE_BOOK, timeout=20)
    result = dict(retrieved_utc=dt.datetime.now(dt.UTC).isoformat(), url=official_yields.BOE_BOOK)
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        (name,) = [s for s in z.namelist() if s.startswith("GLC Nominal") and s.endswith(".xlsx")]
        book = load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)
    try:
        for sheet in book.worksheets:
            data = [r for r in sheet.values if r and isinstance(r[0], dt.datetime) and r[0].date() <= target]
            if data:
                result[sheet.title] = dict(
                    last=data[-1][0].date().isoformat(),
                    n=len(data),
                    last_numeric_nodes=sum(type(x) in (int, float) for x in data[-1][1:21]),
                )
    finally:
        book.close()
    print(json.dumps(result, indent=2))
