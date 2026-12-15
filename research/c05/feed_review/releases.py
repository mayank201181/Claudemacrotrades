"""Compare two A51 snapshots. Keep dates and statuses, including on a force-updated branch."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from itertools import groupby
from pathlib import Path


def extract(source):
    doc = json.loads(source.read_text())
    digest = hashlib.sha256(json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    rows = {r["id"]: r for r in doc["assets"]}
    assert len(rows) == len(doc["assets"])
    meta = {k: doc[k] for k in ("as_of", "snapshot_utc", "build_id")}
    return rows, dict(meta, canonical_sha256=digest)


def compare(a, b):
    one, early = extract(a)
    two, late = extract(b)
    assert one.keys() == two.keys() and early["snapshot_utc"] < late["snapshot_utc"]
    assert early["as_of"] == late["as_of"]
    rows = []
    for asset in sorted(one):
        left, right = one[asset], two[asset]
        assert left["group"] == right["group"]
        d0, d1 = left["daily"] or "", right["daily"] or ""
        rows.append(dict(asset=asset, group=left["group"], earlier=d0, earlier_status=left["status"],
                         later=d1, later_status=right["status"], change="unchanged" if d0 == d1
                         else "advanced" if d0 < d1 else "regressed"))
    return rows, dict(early=early, late=late)


def summarize(rows, front):
    result = {}
    group = lambda r: r["group"]
    for name, members in groupby(sorted(rows, key=group), group):
        members = list(members)
        result[name] = counts(members)
    result["All"] = counts(rows)
    result["Subset · front futures"] = counts([r for r in rows if r["asset"] in front])
    return dict(groups=result, date_regressions=[r["asset"] for r in rows if r["change"] == "regressed"],
                status_change_without_date_change=[r["asset"] for r in rows if r["change"] == "unchanged"
                                                   and r["earlier_status"] != r["later_status"]])


def counts(rows):
    return dict(n=len(rows), fresh_early=sum(r["earlier_status"] == "fresh" for r in rows),
                fresh_late=sum(r["later_status"] == "fresh" for r in rows),
                date_changes=dict(Counter(r["change"] for r in rows)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("earlier", type=Path, help="earlier indicators.json")
    p.add_argument("later", type=Path, help="later indicators.json")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    from technicals.feeds import FUTURES
    rows, meta = compare(args.earlier, args.later)
    args.output.mkdir(exist_ok=True, parents=True)
    with (args.output / "dates.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = {**meta, **summarize(rows, FUTURES)}
    (args.output / "releases.json").write_text(json.dumps(report, indent=2) + "\n")
