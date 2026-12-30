"""Audit the period for which an independent archived US Entity List is available."""
import json
import pandas as pd

from market import get
from common import D

# All five updates to lists/el.jsonl returned by the public GitHub path history at the cutoff.
SNAPSHOTS = [
    ("2026-10-19", "7a46bb9131c68792e86c48eb17ea447b924f4e4f"),
    ("2026-11-24", "988d05d16c4ce84d6d57781171ebb3aaa03488d6"),
    ("2026-12-01", "01e9a17c65f284325c29f0309ba94d679609ad2b"),
    ("2026-12-15", "b4dda5003f12077098dce2c675c5c1b7bd8c8ad4"),
    ("2026-12-19", "3a45f4f2909d1160906066d09bd523a4a4f3c3e7")
]


def panel():
    for day, rev in SNAPSHOTS:
        link = f"https://raw.githubusercontent.com/dszp/csl-history/{rev}/lists/el.jsonl"
        f = get("EL-"+day+".jsonl", link)
        yield day, rev, [json.loads(s) for s in f.read_text().splitlines()]


def exclusions():
    rows, checks = [], []
    previous = None
    for date, rev, entries in panel():
        by_id = {r["id"]: r for r in entries}
        assert len(by_id) == len(entries)
        names = {r["name"].strip().casefold() for r in entries}
        disappeared = [] if previous is None else sorted(set(previous)-set(by_id))
        for k in disappeared:
            r = previous[k]
            name = r["name"].strip()
            country = " ".join(sorted({a["country"] for a in r["addresses"]}))
            reason = ("no name" if not name else
                      "name retained" if name.casefold() in names else
                      "different jurisdiction" if country not in ("CN","HK","MO") else "review")
            rows.append(dict(snapshot=date, old_id=k, name=name, country=country, outcome=reason))
        checks.append(dict(snapshot=date,sha=rev,records=len(by_id),deleted_ids=len(disappeared)
                           if previous is not None else None,
                           added_ids=len(set(by_id)-set(previous)) if previous is not None else None))
        previous = by_id
    audit = pd.DataFrame(rows)
    assert "review" not in audit.outcome.values
    audit.to_csv(D/"list_id_changes.csv",index=False)
    pd.DataFrame(checks).to_csv(D/"list_snapshots.csv",index=False)


if __name__=="__main__":
    exclusions()
    from market import receipt_table
    receipt_table()
