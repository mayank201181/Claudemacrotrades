"""Check representative FX date grids from the public, derived analogs edition.

Run python -m research.c17.check_analog_fx. No raw FX quotes or local files.
"""
from hashlib import sha256
import json
from urllib.request import urlopen

import pandas as pd

from analogs import fx, publish


BASE = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/analogs-data"


def read(path):
    with urlopen(f"{BASE}/{path}.json", timeout=30) as response:
        return response.read()


def main():
    index = json.loads(read("index"))
    rows = [r for r in index["universe"] if r["symbol"] in fx.PAIRS and "rev" in r]
    print(index["cutoff"], len(rows), "published FX books")
    for source in ("Dukascopy BID hourly", "Dukascopy BID through", "Yahoo hourly"):
        group = [r for r in rows if r["source"].startswith(source)]
        if not group:
            continue
        row = max(group, key=lambda r: r["n"])
        pair = row["symbol"]
        body = read(f"assets/{pair}")
        assert sha256(body).hexdigest() == row["rev"], "mixed editions"
        book = json.loads(body)["data"]
        publish.check_book(row, book)
        dates = pd.DatetimeIndex(publish.dates(book["dates"]))
        if source.startswith("Dukascopy BID"):
            last = row.get("native_last") or (row["source"].split("through ")[1].split(",")[0]
                                              if "through" in source else row["last"])
            native = dates[dates <= pd.Timestamp(last)]
            fx._check_depth(pair, native, row)
            try:
                fx._check_depth(pair, native[1:], row)
            except ValueError:
                pass
            else:
                raise AssertionError(f"{pair} truncated native history accepted")
        else:
            fx._check_depth(pair, dates[:0], row)
        print(pair, row["first"], row["last"], row["n"], source)


if __name__ == "__main__":
    main()
