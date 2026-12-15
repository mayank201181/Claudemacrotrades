"""Record public source release dates and conventions without exposing levels."""

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError

from history.europe_benchmarks import route
from hybrid import market_sources, official_yields, transport
from scripts.freshness import lag, symbol_calendar


def query(key, first, end):
    output = dict(asset=key, checked_utc=datetime.now(UTC).isoformat())
    try:
        if key in {"DE10Y", "DE2Y"}:
            # The primary was refused. Do not retry it or substitute a noon fixing.
            ref = route(key)
            output["status"] = "source_blocked"
            output["alternate"] = ref.get("source_url")
            output["alternate_excluded"] = "midday reference"
            return output
        if key == "UK10Y_book":
            body = transport.get_bytes(official_yields.BOE_BOOK, timeout=20)
            values = official_yields._workbook_par(body, first, end)
            meta = {"url": official_yields.BOE_BOOK, "provider": official_yields.BOE_FITTED}
        elif key == "UK10Y":
            values, meta = market_sources._boe(first, end)
        else:
            values, meta = official_yields.observed(key, first, end)
        iso = max(values, default=None)
        output.update(last=iso, expected=end.isoformat(), url=meta["url"], provider=meta["provider"])
        if key == "JP10Y":
            output["url"] += "jgbcme.csv"
        if iso:
            cal = symbol_calendar(key.replace("_book", ""), "technicals")
            output.update(calendar=cal, sessions_behind=lag(cal, datetime.fromisoformat(iso).date(), end))
    except HTTPError as exc:
        output.update(error=type(exc).__name__, code=exc.code)
    except Exception as exc:
        output.update(error=type(exc).__name__)
    return output


if __name__ == "__main__":
    ref = datetime.fromisoformat(json.loads(Path(sys.argv[1]).read_bytes())["snapshot_utc"])
    assets = ["DE2Y", "DE10Y", "JP10Y", "EU2Y", "EU10Y", "AU10Y", "UK10Y", "UK10Y_book"]
    print(json.dumps([query(s, ref.date() - timedelta(days=8), ref.date()) for s in assets], indent=2))
