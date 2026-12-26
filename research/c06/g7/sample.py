"""Reduce one or more local JSON runs to dated *availability* receipts, never positions.

Pass the stdout files from transition.py --actual and/or release_files.py.
The original publication sequence can be observed only in real time.
"""
import csv
import json
from pathlib import Path
import sys


def observations(paths):
    for path in paths:
        data = json.loads(Path(path).read_bytes())
        if "live_api_dated" in data:
            record = data["live_api_dated"]
            source = "release_files.py"
            position_day=data["direct"]["tff"]["date"]
        else:
            assert data["mode"] == "published"
            record = data["results"][0]["dated_contracts"]
            position_day=data["results"][0]["report"]
            source = "transition.py --actual"
        yield (data["checked_utc"],position_day,source,record["tff"],record["disagg"],record["legacy"])


if __name__ == "__main__":
    out=csv.writer(sys.stdout,lineterminator="\n")
    out.writerow(["probe_start_utc","position_day","script","tff","disagg","legacy"])
    out.writerows(sorted(set(observations(sys.argv[1:]))))
