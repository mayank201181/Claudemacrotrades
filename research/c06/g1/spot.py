"""Replay public releases, never private candles. Run python -m research.c06.g1.spot."""
import json
from urllib.request import Request, urlopen

import pandas as pd

from technicals import h4, h4_digest
from technicals.data import EXCHANGES

URL = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
DAILY = "2cf7cf6a072415da8658eed9570524f5ffb288a6"
H4 = "a92bfbe3c356b9d755146672cad2e367227afda5"
TREND = "4719e24fce24269270e52dc571b210349134cf4f"


def fetch(sha, path):
    with urlopen(Request(URL + sha + "/" + path, headers={"User-Agent": "MacroDesk/G1"}), timeout=30) as res:
        return json.load(res)


def main():
    document = fetch(H4, "h4.json")
    labels = fetch(TREND, "labels.json")
    daily = {row["id"]: row for row in fetch(DAILY, "indicators.json")["assets"]}
    cutoff = pd.Timestamp(document["generated_utc"])
    missing = []
    for key, row in document["assets"].items():
        end = pd.Timestamp(row["last_bar_end_utc"])
        assert end <= cutoff and end.tz_convert("America/New_York").hour % 4 == 1
        if key in EXCHANGES and row["current"]:
            local_trade = pd.Timestamp(row["last_trade_utc"])
            if not h4.is_current("equities", cutoff, local_trade, end, key):
                assert daily[key]["status"] == "stale"
                missing.append(key)
                row["current"] = False
    assert missing, "The pinned release includes a cash market past its local session."
    text = h4_digest.render(document, labels)
    assert len(text.encode()) < h4_digest.LIMIT
    shown = 0
    for key, row in document["assets"].items():
        if row["current"]:
            assert row["last_bar_end_utc"][:16].replace("T", " ") in next(
                line for line in text.splitlines() if line.startswith(key + " "))
            shown += 1
    for key in missing:
        assert any(key in line.split(": ", 1)[-1] for line in text.splitlines() if line.startswith("4H not current:"))
    assert all(key in text for key in document["errors"])
    print(json.dumps(dict(generated=document["generated_utc"], late_corrections=missing, dated_h4=shown,
                          stats=sum(bool(r.get("stats")) for r in labels["rows"]), digest_bytes=len(text.encode()))))


if __name__ == "__main__":
    main()
