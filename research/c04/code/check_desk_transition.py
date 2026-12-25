"""Offline tests of the CFTC cadence change. Run with WORK containing the frozen raw archives.

Each test uses an isolated output tree. The original desk histories are fixtures,
including in the synthetic post-change reports. No original files are written.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
import requests

if __package__:
    from .desk_history import Archive, COT, DAY, ds, hc
else:
    from desk_history import Archive, COT, DAY, ds, hc


def _fixtures(work: Path, root: Path):
    """Link only the required, read-only, timestamped archives into the temporary work tree."""
    stamp = hc.FROZEN_CUT.strftime("%Y%m%dT%H%M%SZ")
    for source in ("desk", "desk_history", "history_cftc"):
        raw = work / "raw" / source / stamp
        if not raw.is_dir():
            raise FileNotFoundError(f"Missing original archive: {raw}")
        path = root / "raw" / source
        path.mkdir(parents=True)
        (path / stamp).symlink_to(raw, target_is_directory=True)


def _compare(path: Path, reference: Path, files):
    for name in files:
        if (path / name).read_bytes() != (reference / name).read_bytes():
            raise AssertionError(f"Changed historical observations in {name}")


def _positions(work: Path, cutoff: pd.Timestamp, path: Path):
    archive = Archive(work, cutoff, False)
    archive.dst = path
    path.mkdir()
    archive.positioning()
    if cutoff == hc.FROZEN_CUT:
        return pd.DataFrame(archive.meta).sort_values("code").reset_index(drop=True)
    return archive.finish()


def _branches(root: Path):
    """Advance one branch, age another and verify that the remaining feeds still render."""
    actual = ds.Snapshot.commit
    cut = hc.FROZEN_CUT

    def shifted(snapshot, branch):
        sha, when = actual(snapshot, branch)
        if branch == "trend-data":
            return sha, (cut + DAY).isoformat()
        if branch == "hybrid-data":
            return sha, (cut - 8 * DAY).isoformat()
        return sha, when

    with patch.object(ds.Snapshot, "commit", shifted):
        table = ds.build(root / "raw" / "desk", root / "restricted", cut, False)
    for branch, status in (("trend-data", "quarantined"), ("hybrid-data", "stale branch")):
        withheld = table[table.branch == branch]
        assert withheld.file.tolist() == ["commit record"]
        assert withheld.freshness.tolist() == [status]
    assert (table.category == "CFTC futures only").any()
    assert (table.category == "Realized volatility").any()
    assert not table.category.isin(["TL1 trend and momentum", "SPX correlations"]).any()


def _run(root: Path):
    raw = root / "raw" / "history_cftc"
    cut = hc.FROZEN_CUT
    cot = hc.weekly_source(raw, cut, False)
    future = (cot.launch + 7 * DAY).tz_localize("UTC")
    original = Archive(root, cut, False)
    rev, stamp = original.desk.commit("cftc-data")
    head = original.desk.document("cftc-data", "cftc.json", rev)
    tff = hc.build(raw, root / "weekly", cut, False)
    base = _positions(root, cut, root / "baseline")
    codes = [f"{name}.csv" for name in base.code]
    assert tff.report_date.max() < cot.new_data
    assert base.code.is_unique and len(base) == sum(len(spec[-1]) for spec in COT.values())
    official_commit = ds.Snapshot.commit
    official_document = ds.Snapshot.document

    def commit(snapshot, branch):
        if snapshot.cut == future and branch == "cftc-data":
            return rev, stamp
        return official_commit(snapshot, branch)

    def document(snapshot, branch, path, sha=None):
        if snapshot.cut == future and branch == "cftc-data" and path == "cftc.json":
            data = deepcopy(head)
            data[1]["meta"]["windows"]["3y"] *= 2
            return data
        return official_document(snapshot, branch, path, sha)

    # Retain a stale branch and simulate a new percentile convention.
    with patch.object(ds.Snapshot, "commit", commit), patch.object(ds.Snapshot, "document", document):
        ref = root / "preserved"
        hc.build(raw, ref, future, False)
        _compare(ref, root / "weekly", ("tff.csv", "calendar.csv"))
        assert pd.read_csv(ref / "summary.csv").stale.all()
        assert "STALE" in (ref / "cftc.md").read_text()
        current = json.loads((ref / "receipts.json").read_text())["post_transition"]
        assert current["stale"] and current["current_desk"]["stale"]
        assert current["current_desk"]["windows"]["3y"] == hc.WEEKLY_WINDOWS["3y"] * 2
        later = root / "other"
        meta = _positions(root, future, later)
        assert meta.stale.all() and meta.code.equals(base.code)
        _compare(later, root / "baseline", codes)
        assert json.loads((later / "receipts.json").read_text())["post_transition"] == current

    # A branch that advanced past the cutoff must not supply a current reading.
    def late(snapshot, branch):
        if snapshot.cut == future and branch == "cftc-data":
            return rev, (future + DAY).isoformat()
        return official_commit(snapshot, branch)

    with patch.object(ds.Snapshot, "commit", late):
        assert hc.weekly_source(raw, future, False).refresh["current_desk"] == "No eligible commit"
    not_yet = deepcopy(head[1])
    not_yet["meta"]["generated"] = (future + DAY).isoformat()
    status = hc.snapshot_status(future, cot.launch, stamp, head[0], not_yet)
    assert status["current_desk"] == "No eligible publication"

    # Model a download that already contains two reports in the same week.
    # Duplicate only the last observed vector and derive fixture dates from the notice.
    def append_future(table):
        last = table[table.date == table.date.max()]
        return pd.concat([table, last.assign(date=cot.new_data), last.assign(date=cot.launch)],
                         ignore_index=True)

    cot.cut = future
    cot.post_change = True
    cot.refresh = current
    cot.meta["windows"]["3y"] *= 2
    official = cot.reports()
    with patch.object(cot, "reports", return_value=append_future(official)), \
            patch.object(hc, "weekly_source", return_value=cot):
        alt = hc.build(raw, root / "new", future, False)
        _compare(root / "new", root / "weekly", ("tff.csv", "calendar.csv"))
        assert alt.report_date.max() < cot.new_data
        other = Archive(root, cut, False)
        other.cut = future
        other.day = future.normalize().tz_localize(None)
        other.dst = root / "second"
        other.dst.mkdir()
        data = {k: append_future(other.cot_archive(k)) for k in COT}
        with patch.object(other, "cot_archive", side_effect=lambda kind: data[kind]):
            other.positioning()
            meta = other.finish()
            assert meta.stale.all() and meta.code.equals(base.code)
            _compare(other.dst, root / "baseline", codes)
    _branches(root)
    return dict(status="PASS", weekly_tff_rows=len(tff), additional_cot_series=len(base),
                first_new_report=str(cot.new_data.date()), first_new_release=str(cot.launch.date()))


def check(work: Path):
    """Return a compact audit result. Fail on any change to a historical row."""
    if not __debug__:
        raise RuntimeError("Run this check with Python assertions enabled")
    with TemporaryDirectory(prefix="c04-cadence-") as scratch, \
            patch.object(requests.sessions.Session, "request", side_effect=AssertionError("Network access")):
        root = Path(scratch)
        _fixtures(Path(work).resolve(), root)
        return _run(root)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, metavar="WORK")
    args = parser.parse_args(argv)
    print(json.dumps(check(args.work), sort_keys=True))


if __name__ == "__main__":
    main()
