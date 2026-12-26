"""Public coverage continuity and time spans, without levels."""
from collections import Counter
from datetime import date
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from snapshot import get

m = get("cftc","cftc.json")
hist = get("cftc","hist.json")
print("expected", m["meta"]["expected_report"], "observed", m["meta"]["report_date"], "lagging", m["meta"]["lagging"])
print("row dates", Counter((r["d"],r["wk_ago"],r["prev"]) for r in m["rows"]))
print("history lengths", Counter(len(h["d"]) for h in hist.values()))
for key,h in hist.items():
    dates = list(map(date.fromisoformat,h["d"]))
    gaps = [(j-i).days for i,j in zip(dates,dates[1:])]
    missing = sum(v is None for k,vs in h.items() if k!="d" for v in vs)
    if max(gaps)>10 or len(dates)<260 or missing:
        print(key, "rows", len(dates), "nulls", missing, "gaps >10d", sum(g>10 for g in gaps), "max gap", max(gaps),
              "last gap",gaps[-1], "years at nominal 3y/5y", [round((dates[-1]-dates[-n:][0]).days/365.25,2) for n in (156,260)],
              "last three", h["d"][-3:])
