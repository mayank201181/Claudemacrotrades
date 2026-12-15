"""Read dates only. Use the pinned public data checkouts as input."""

import json
import sys
from collections import Counter
from datetime import datetime
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo


def load(d, name):
    return json.loads((d / name).read_bytes())


def main(root):
    tech = root / "technicals-data"
    tl = load(root / "trend-data", "labels.json")
    idx = load(tech, "index.json")
    ledger = load(tech, "freshness.json")
    indicators = load(tech, "indicators.json")
    print("Index bytes", (tech / "indicators.json").stat().st_size)
    print(idx["snapshot_utc"], tl["generated_utc"], idx["as_of"])
    print("SGT", datetime.fromisoformat(idx["snapshot_utc"]).astimezone(ZoneInfo("Asia/Singapore")))
    print("NY", datetime.fromisoformat(idx["snapshot_utc"]).astimezone(ZoneInfo("America/New_York")))
    print("Freshness", ledger.keys(), str(ledger)[:600])
    for doc in [idx, indicators]:
        assets = doc["assets"]
        print(doc["build_id"], Counter(x["daily"] for x in assets), Counter(x["status"] for x in assets))
        for key, grp in groupby(sorted(assets, key=lambda x: x["group"]), key=lambda x: x["group"]):
            group = list(grp)
            print(" ", key, Counter((x["daily"], x["status"]) for x in group))
    print("TL", Counter((x["cls"], x["last_date"], x["sessions_behind"]) for x in tl["rows"]))
    trend = {r["asset"]: r for r in tl["rows"]}
    print(
        "id",
        "group",
        "expected",
        "daily",
        "status",
        "weekly",
        "weeklyStatus",
        "statusDetail",
        "retained",
        "indicator daily",
        "tl last",
        "tl expected",
    )
    for x, i in zip(idx["assets"], indicators["assets"]):
        y = trend.get(x["id"], {})
        print(
            *(
                x.get(k)
                for k in ("id", "group", "expected", "daily", "status", "weekly", "weeklyStatus", "statusDetail")
            ),
            i.get("retained", False),
            i.get("daily"),
            y.get("last_date", "-"),
            y.get("expected", "-"),
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
