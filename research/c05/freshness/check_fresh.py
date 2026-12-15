"""End-to-end live private refresh. Prints source dates, counts, method, no prices."""

import csv
import json
import sys
from pathlib import Path

from scripts.trendlabels import trendlabels as tl

if __name__ == "__main__":
    raw = {}
    doc = tl.build(bars_by_id=raw, live=True)
    safe = tl.public_view(doc)
    rows = safe["rows"]
    if len(sys.argv) > 1:
        cache = Path(sys.argv[1]).resolve()
        if cache.is_relative_to(Path.cwd().resolve()):
            raise ValueError("Keep private inputs outside the repository")
        cache.mkdir(parents=True, exist_ok=True)
        for key, observations in raw.items():
            with (cache / f"{key}.csv").open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["date", "high", "low", "close"])
                writer.writerows((d, h, l, c) for d, c, h, l in observations)
        (cache / "labels.json").write_text(json.dumps(safe, separators=(",", ":"), allow_nan=False) + "\n")
    assert set(raw) == {row["asset"] for row in rows}
    assert all(not set(tl.PRICE_FIELDS) & row.keys() for row in rows)
    for row in rows:
        assert row["as_of"] == safe["generated_utc"]
        assert row["last_bar_date"] == row["last_date"] == raw[row["asset"]][-1][0].isoformat()
        assert row["last_date"] <= row["expected"]
        assert row["stale"] == (row["sessions_behind"] > 0)
    fields = ("asset", "last_bar_date", "expected", "sessions_behind", "note")
    print(
        json.dumps(
            dict(
                as_of=safe["generated_utc"],
                n=safe["n_rows"],
                errors=safe["errors"],
                rows=[{k: r.get(k) for k in fields} for r in rows],
            ),
            indent=2,
        )
    )
