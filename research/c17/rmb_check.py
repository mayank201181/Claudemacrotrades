"""python -m research.c17.rmb_check — read public feeds, report coverage only.

Both Technicals assets already exist, with different primary vendors. Their cards
use the same Yahoo pair comparison as Drivers, separate from the chart candles.
Run after Countries and then Drivers refresh. The existing Countries branch has
a single public fixing but its history is private. A pre-upgrade edition must
withhold the gaps until it also reports a dated 1w or 4w change.

Optional rollout check: --cfets /tmp/fixes.csv takes local date,USD/CNY rows
for the current and earlier fixings from the public CFETS board and archive.
https://www.chinamoney.com.cn/chinese/bkccpr/index.html
https://www.chinamoney.com.cn/ags/ms/cm-u-bk-ccpr/CcprHisNew
The latest date and fixing must already match Countries. This only exercises
the new change calculation in memory. Never check in the input file.
"""
import argparse
import csv
import json
from bisect import bisect_left, bisect_right
from datetime import date

from countries.comparisons import parity_changes
from drivers_live import build, rmb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cfets", type=argparse.FileType("r", encoding="utf-8-sig"))
    args = parser.parse_args()
    levels = {k: build.yahoo(build.YAHOO[k][1]) for k in rmb.PAIR}
    body = build.get(rmb.COUNTRIES, timeout=15, tries=1)
    doc = json.loads(body)
    row, = (r for r in doc["rows"] if (r["c"], r["i"]) == ("China", "fx_fix"))
    assert row["src"] == rmb.CFETS and row["u"] == "CNY per USD"
    print("CFETS via Countries", row["d"], row["st"], row["session_status"])
    if args.cfets:
        with args.cfets as stream:
            points = sorted((date.fromisoformat(r["date"]).isoformat(), float(r["USD/CNY"]))
                            for r in csv.DictReader(stream))
        local = dict(source_url=row["src"], unit=row["u"], observation_date=row["d"], value=row["v"])
        parity_changes(local, points)
        assert "latest" in local.get("fix_changes", {}), "CFETS comparison or relay mismatch"
        row["fix_changes"] = local["fix_changes"]
        body = json.dumps(doc)
        print("Replay only · computed weekly comparison from local public observations")
    data = rmb.compare(levels, build.FX_NATIVE_FROM, build.NOW, lambda *a, **k: body)
    h, y = (levels[k] for k in rmb.PAIR)
    days = sorted(d for d in set(h.index) & set(y.index)
                  if d >= build.FX_NATIVE_FROM and rmb.joint_day(d))
    end = days[-1]
    assert data and data["as_of"] == str(end) and data["n"] == min(len(days)-1, 252)
    print("NY17 pair", end, "prior matches", data["n"], "from", data.get("first"))
    if data["n"] < 60:
        assert "basis" not in data
        return
    differences = [round(float(h[d]-y[d])*10000, 1) for d in days[-253:]]
    current = differences.pop()
    differences.sort()
    rank = (bisect_left(differences, current) + bisect_right(differences, current)) * 50 / len(differences)
    assert abs(data["basis"]-current) < .051 and abs(data["pct"]-rank) < .051
    gap = data.get("fix")
    if gap is None:
        assert not args.cfets, "Replay has no eligible gap"
        print("Gap withheld · check for a revised Countries edition and matched weekly dates")
        return
    selected = row["fix_changes"]["latest" if row["d"] == data["as_of"] else "previous"]
    assert selected["d"] == gap["d"] == str(end) and selected["base"] == gap["base"]
    for k, leg in zip(("cnh", "cny"), (h, y)):
        expected = (leg[end]-row["v"])*10000 + selected.get("to_latest", 0)
        change = (leg[end]-leg[date.fromisoformat(gap["base"])])*10000 - selected["pips"]
        assert abs(gap[k]-expected) < .051 and abs(gap[k+"_change"]-change) < .101
    print("Both spot minus fixing gaps verified", end, "vs", gap["base"])


if __name__ == "__main__":
    main()
