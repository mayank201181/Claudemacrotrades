"""Public vendor spot XAU/USD composite. One-year chunks avoid provider row limits."""
import argparse
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL = "https://api.investing.com/api/financialdata/historical/68"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Domain-Id": "www",
    "Origin": "https://www.investing.com",
    "Referer": "https://www.investing.com/",
    "X-Requested-With": "XMLHttpRequest",
}


def chunk_url(first, last):
    query = urlencode({"start-date": first.isoformat(), "end-date": last.isoformat(),
                       "time-frame": "Daily"})
    return URL + "?" + query


def fetch_chunk(first, last):
    req = Request(chunk_url(first, last), headers=HEADERS)
    for attempt in range(3):
        try:
            with urlopen(req, timeout=25) as response:
                payload = json.load(response)
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    rows = []
    for record in payload["data"]:
        day = date.fromisoformat(record["rowDateTimestamp"][:10])
        if first <= day <= last:
            rows.append((day.isoformat(), float(record["last_closeRaw"]),
                         float(record["last_maxRaw"]), float(record["last_minRaw"])))
    return rows


def get_rows(start, end):
    """Return (ISO date, close, high, low) on vendor session labels, inclusive."""
    first, last = date.fromisoformat(str(start)), date.fromisoformat(str(end))
    spans = [(max(date(y, 1, 1), first), min(date(y, 12, 31), last))
             for y in range(first.year, last.year + 1)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        blocks = list(pool.map(lambda span: fetch_chunk(*span), spans))
    return sorted(set(row for block in blocks for row in block)), [chunk_url(*span) for span in spans]


def fetch_gold(as_of):
    rows, urls = get_rows("2003-01-01", as_of)
    return {row[0]: row[1] for row in rows}, urls


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("start")
    cli.add_argument("end")
    cli.add_argument("output")
    args = cli.parse_args()
    rows, _ = get_rows(args.start, args.end)
    with open(args.output, "w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("date", "close", "high", "low"))
        writer.writerows(rows)
    print(len(rows), rows[0], rows[-1])
