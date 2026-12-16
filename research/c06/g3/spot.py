"""Run python -m research.c06.g3.spot. Read only pinned, public derived books."""
from hashlib import sha256
import json
from urllib.request import Request, urlopen

import pandas as pd

from analogs import macro, packed, publish, summary

REV = "4866f55022cd7a2a725ebf8080a0cc8ec16080cc"
BASE = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/" + REV + "/"


def fetch(key, digest=None):
    req = Request(BASE + key + ".json", headers={"User-Agent": "MacroDesk/C06"})
    with urlopen(req, timeout=45) as response:
        raw = response.read()
    assert digest is None or sha256(raw).hexdigest() == digest
    return json.loads(raw)


def main():
    index = fetch("index")
    assets = {row["symbol"]: row for row in index["universe"]}
    at = pd.Timestamp(index["cutoff"])
    series = {}
    for name in ("SPX", "DXY", "US2Y10Y", "WTI"):
        meta = assets[name]
        book = fetch("assets/" + name, meta["rev"])["data"]
        dates = pd.DatetimeIndex(publish.dates(book["dates"]))
        path = packed.decode(book["history"], name, book["units"][0], len(dates))
        series[name] = pd.Series(path, index=dates)

    _, pages = summary.build(series, at)
    original = fetch("cases", index["sections"]["cases"]["rev"])["data"]
    def episodes(group):
        return sorted((p["id"], row["end"], row["through"]) for p in group
                      if p["id"].startswith("case-") for row in p["lines"][1:])

    assert episodes(pages) == episodes(original) and episodes(pages)
    states, _ = macro._features(series, {}, macro._day(at))
    anchor = str(states.index[-1])
    mapping = {"2s10s": "US2Y10Y", "Oil": "WTI", "DXY": "DXY"}
    clocks = {k: states.attrs["daily_observations"][k][anchor] for k in mapping}
    assert all(clocks[k] == assets[symbol]["last"] < index["as_of"] for k, symbol in mapping.items())
    print(json.dumps(dict(cutoff=index["cutoff"], weekly_cases=len(episodes(pages)), input_dates=clocks)))


if __name__ == "__main__":
    main()
