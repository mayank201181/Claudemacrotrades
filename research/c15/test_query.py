"""Offline, synthetic C15 grid checks, including empty and malformed inputs."""
import csv
import gzip
import lzma

import pytest

from . import query as q


def write(path, fields, rows):
    opener = {".gz": gzip.open, ".xz": lzma.open}.get(path.suffix, open)
    with opener(path, "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=fields)
        out.writeheader()
        out.writerows(rows)


def grid(root, *, shards=False, native=False, pointer="2"):
    part = root / "grid" / "part"
    part.mkdir(parents=True)
    write(root / "cells.csv", q.CELL, [dict(series=7, cell=6, part="part", metric="one, two",
                                           cohort="low" if native else "combo_low")])
    write(root / "cuts.csv", q.CUT, [dict(cut=1, label="used"), dict(cut=2, label="empty")])
    ids = {k: "" if native else "0" for t in q.TESTS[1:] for k in (t, t + "_no")}
    if not native:
        ids.update({"i2": pointer, "i2_no": 3, "e3+": 2, "e3+_no": 3, "e2_no": 3})
    write(part / "keys.csv.gz", ["series", "cut", "all", *ids], [dict(series=7, cut=1, all=1, **ids)])
    fields = ["series", "cut", "arm", "h", *q.ARM]
    arms = [dict(series=7, cut=1, arm=a, h=h, n=n, dates=n, first_n=n//2, second_n=n-n//2,
                 first_dates=n//2, second_dates=n-n//2, median=".15", read="thin" if n < 20 else "nothing")
            for a, n in enumerate((36, 21, 5), start=1) for h in q.HORIZONS]
    if shards:
        for i, rows in enumerate((arms[:4], arms[4:])):
            write(part / f"arms-{i:03}.csv.xz", fields, rows)
    else:
        write(part / "arms.csv.gz", fields + ["first_mean"], arms)
    write(part / "base.csv.gz", ["series", "cut", "h", *q.BASE],
          [dict(series=7, cut=1, h=h, n=90) for h in q.HORIZONS])
    write(part / "null.csv.gz", ["series", "cut", "arm", *q.NULL],
          [dict(series=7, cut=1, arm=1, draws=0, gap=".3"),
           dict(series=7, cut=1, arm=2, draws=500, beats=476, beats2=490, beats5=498, beats10=477,
                null_consistent=5, null_as_strong=4)])
    return part


@pytest.mark.parametrize("shards", [False, True])
def test_expand(tmp_path, shards):
    grid(tmp_path, shards=shards)
    rows = list(q.extract(tmp_path, 7))
    assert len(rows) == 59 * 3
    assert all(list(r) == q.FIELDS and r["label"] == "used" for r in rows)
    for t in ("i2", "e3+"):
        row, = q.extract(tmp_path, 7, test=t, h=5, cut=1)
        assert row["metric"] == "one, two" and row["base_n"] == "90"
        assert (row["all_n"], row["with_n"], row["without_n"], row["unknown_n"]) == ("36", "21", "5", "10")
        assert (row["shuffle_pct"], row["horizon_pct"], row["null_as_strong"]) == ("95.2", "99.6", "4")
    zero, = q.extract(tmp_path, 7, test="e2", h=10)
    assert (zero["with_n"], zero["with_read"], zero["with_median"]) == ("0", "thin", "")
    assert zero["unknown_n"] == "31" and zero["draws"] == ""
    empty, = q.extract(tmp_path, 7, cut=2, test="all", h=2)
    assert empty["label"] == "empty" and empty["all_n"] == empty["unknown_n"] == empty["base_n"] == "0"


def test_unconditional_and_filters(tmp_path, capsys):
    grid(tmp_path, native=True)
    q.main([str(tmp_path), "--series", "7"])
    rows = list(csv.DictReader(capsys.readouterr().out.splitlines()))
    assert [r["h"] for r in rows] == ["2", "5", "10"]
    assert all(r["test"] == "all" and r["draws"] == "0" and r["shuffle_pct"] == "" for r in rows)
    for kwargs in [dict(test="i2"), dict(cut=3), dict(h=3)]:
        with pytest.raises(ValueError):
            list(q.extract(tmp_path, 7, **kwargs))
    with pytest.raises(ValueError, match="Unknown series"):
        list(q.extract(tmp_path, 6))


@pytest.mark.parametrize(("pointer", "reason"), [("9", "Missing grid"), ("", "Invalid arm"), ("1", "Overlapping")])
def test_bad_keys(tmp_path, pointer, reason):
    grid(tmp_path, pointer=pointer)
    with pytest.raises(ValueError, match=reason):
        list(q.extract(tmp_path, 7, test="i2"))


def test_bad_length(tmp_path):
    part = grid(tmp_path)
    with gzip.open(part / "arms.csv.gz", "at") as f:
        f.write("7,1,4,5,3\n")
    with pytest.raises(ValueError, match="wrong row length"):
        list(q.extract(tmp_path, 7))


def test_duplicate_in_later_shard(tmp_path):
    part = grid(tmp_path, shards=True)
    write(part / "arms-002.csv.xz", ["series", "cut", "arm", "h", *q.ARM],
          [dict(series=7, cut=1, arm=2, h=2)])
    with pytest.raises(ValueError, match="duplicate key"):
        list(q.extract(tmp_path, 7))
