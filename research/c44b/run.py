"""Run the single frozen holdout first, then questions 1b to 7 in order."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import subprocess

import numpy as np
import pandas as pd

from book import Book, PEERS
from cases import (attrition, comparisons_fixed, date_clusters, december, groups,
                   risk, winter_response)
from sources import HERE, LOCAL, receipts
from tapes import delivery_checks, named_gas, original, winter
from windows import fixed, roll_audit, rolling


def clean(x):
    if isinstance(x, dict):
        return {key: clean(val) for key, val in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(val) for val in x]
    if pd.isna(x):
        return None
    if isinstance(x, pd.Timestamp):
        return x.strftime("%Y-%m-%d" if x == x.normalize() else "%Y-%m-%dT%H:%M:%S")
    if isinstance(x, (float, np.floating)):
        return round(float(x), 12)
    if isinstance(x, np.generic):
        return x.item()
    return x


def dump(obj):
    return json.dumps(clean(obj), allow_nan=False, indent=2, ensure_ascii=False)+"\n"


def lock():
    """A tracked, committed definition and implementation must precede scoring."""
    sha_file = HERE/"freeze.sha256"
    subprocess.run(["sha256sum", "-c", "--quiet", sha_file.name], check=True, cwd=HERE)
    paths = [line.split()[1] for line in sha_file.read_text().splitlines()]
    if "frozen.md" not in paths or not {p.name for p in HERE.glob("*.py")}.issubset(paths):
        raise ValueError("Incomplete freeze manifest")
    for name in [*paths, sha_file.name]:
        blob = subprocess.check_output(["git", "show", "HEAD:research/c44b/"+name], cwd=HERE)
        if blob != (HERE/name).read_bytes():
            raise ValueError("Uncommitted specification or code: "+name)
    return sha256(sha_file.read_bytes()).hexdigest()


def write_table(root, name, frame):
    compressed = name in {"receipts", "shifts", "donors"}
    path = root / (name+".csv"+(".gz" if compressed else ""))
    opts = dict(index=False, float_format="%.12g", lineterminator="\n")
    frame.to_csv(path, compression={"method": "gzip", "mtime": 0} if compressed else None, **opts)


def coverage(m, tag):
    f = m.f
    return dict(series=tag, asset=m.key, unit=m.unit, first=f.index.min(), last=f.index.max(),
                last_pair=f.index[f.close.notna()].max(), calendar=len(f), usable_marks=f.close.count(),
                usable_moves=f.move.count(), scaled=f.z.count(), switches=int(f.roll.sum()),
                missing_roll=int((f.roll & f.move.isna()).sum()), floor=m.floor,
                floor_days=int(f.normal.eq(m.floor).sum()), rt=m.cost, clock=m.clock,
                source=" | ".join(f.segment.unique()))


def first(book, seal, root):
    # No later-period loader is called before the first result is on disk.
    m = named_gas(4, True)
    w = rolling(m, old=True)
    c = book.primary("T1_90_F4", w, "1990–99 M1-M4")
    record = dict(freeze_manifest_sha256=seal, sample=c.rows["all"], dates=list(c.done.index))
    path = root/"first.json"
    encoded = dump(record)
    if path.exists() and path.read_text() != encoded:
        raise ValueError("First test no longer agrees with the initial result")
    if not path.exists():
        path.write_text(encoded)
    print("1a • 1990–99 M1-M4", encoded, flush=True)
    return m


def run(initial, root):
    seal = lock()
    root.mkdir(exist_ok=True, parents=True)
    book = Book()
    old = first(book, seal, root)
    if initial:
        return
    reports = {}
    series = {"NG_90_14": old}
    for tag, code, rank, prior in [("NG_14", "T1_C44_F4", 4, False), ("NG_90_16", "T1_90_F6", 6, True)]:
        series[tag] = named_gas(rank, prior)
        book.primary(code, rolling(series[tag], old=prior), f"{'1990–99' if prior else 'C44'} M1-M{rank}")
    print("1 • named comparisons complete", flush=True)
    ng = series["NG_16"] = original("NG")
    w = rolling(ng)
    for h, panel in [(20, w), (5, rolling(ng, 5))]:
        for sign in ("fall", "rise"):
            label = "T2_"+sign+("5" if h == 5 else "")
            c = book.primary(label, panel, "M1-M6", sign)
            book.matched_checks(c)
    c = book.cases["T2_fall"]
    print("2 • controls and opposite move", flush=True)
    own = book.primary("T3_entry", fixed(ng), "at-entry M1-M6, no roll")
    fixed_cells = [own]
    names = ["Jan", "Feb", "Mar"]
    responses, winter_dates = [], []
    for j, name in enumerate(names, 1):
        z = fixed(ng, j)
        cell = book.primary("T3_"+name, z, name+"-Apr, front at entry",
                            subset=z.f.front_at_entry.eq(j))
        fixed_cells.append(cell)
        summaries, dates = winter_response(book, c, z, name)
        responses.extend(summaries)
        winter_dates.append(dates)
    reports["winter_dates"] = pd.concat(winter_dates, ignore_index=True)
    reports["winter_response"] = pd.DataFrame(responses)
    for j, name in enumerate(names, 1):
        other = series["NG_"+name+"_Apr"] = winter(j, ng.f.index)
        book.primary("T3_"+name+"_own", fixed(other, j), name+"-Apr, own fall")
    reports["common_fixed"] = comparisons_fixed(book, c, fixed_cells)
    print("3 • named expiries", flush=True)
    reports["episodes"] = groups(book, c, w)
    print("4 • groups and exclusions", flush=True)
    reports.update(risk(book, c, w))
    print("5 • adverse paths and physical evidence", flush=True)
    dec, current = december(book, c, w, ng, reports["paths"])
    reports.update(dec)
    print("6 • December path and point-in-time positions", flush=True)
    for key in PEERS:
        peer = series[key+"_16"] = original(key)
        book.primary("T7_"+key, rolling(peer), "M1-M6")
    book.pool()
    reports["attrition"] = attrition(book)
    reports["date_clusters"] = date_clusters(book)
    print("7 • external markets and one vote per date", flush=True)
    reports.update(book.finish())
    reports["roll_days"] = pd.concat([roll_audit(m, k) for k, m in series.items()], ignore_index=True)
    reports["coverage"] = pd.DataFrame([coverage(m, k) for k, m in series.items()])
    reports["contract_checks"] = delivery_checks()
    reports["receipts"] = receipts()
    for name, table in reports.items():
        write_table(root, name, table)
    (root/"today.json").write_text(dump(current))
    print(reports["tests"][["id", "n", "gross", "cost", "difference", "after",
                            "p", "q", "match_q", "grade"]].to_string(index=False))
    from charts import render
    render(root, reports, current)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--first", action="store_true", help="stop after 1990s M1-M4")
    p.add_argument("--replay", action="store_true", help="write a second copy to the ignored cache")
    args = p.parse_args()
    run(args.first, LOCAL/"replay" if args.replay else HERE)
