"""Portable reader checks. Run against a clean copy containing only three files."""

import csv
import json
import shutil
import subprocess
import sys
from collections import Counter

import pytest

from lookup_odds import HERE, PINS, detail, questions


@pytest.fixture()
def reader(tmp_path):
    for name in ("lookup_odds.py", *PINS):
        shutil.copyfile(HERE / name, tmp_path / name)

    def run(*args, code=0):
        cmd = [sys.executable, "-I", str(tmp_path / "lookup_odds.py"), *args]
        result = subprocess.run(cmd, cwd=tmp_path, check=False, capture_output=True, text=True)
        assert result.returncode == code, result.stderr
        return result.stdout if code == 0 else result.stderr

    return run


def test_portable_full_precision_and_unknowns(reader, tmp_path):
    output = json.loads(reader("--json"))
    data = output["questions"]
    assert output["as_of"] == "2026-12-16" and output["partial_month"] is True
    assert output["sha256"] == PINS
    assert len(data) == 20 and data[0]["id"] == "Q09" and data[0]["map"]["rank"] == 5
    assert Counter(q["snapshot"]["switched_on"] for q in data) == {True: 7, False: 6, None: 7}
    for name, key in [("odds_map.csv", "map"), ("odds_now.csv", "snapshot")]:
        with (tmp_path / name).open(newline="") as f:
            raw = {r["id"]: r for r in csv.DictReader(f)}
        for q in data:
            target = raw[q["id"]]
            assert q[key].keys() == target.keys()
            for column, value in q[key].items():
                old = target[column]
                if value is None:
                    assert old == ""
                elif type(value) in (float, int):
                    assert float(old) == value
                else:
                    assert str(value) == old
    assert {p.name for p in tmp_path.iterdir()} == {"lookup_odds.py", *PINS}


def test_active_snapshot_order_and_current_clock(reader):
    selected = json.loads(reader("--market", "spx", "--status", "active", "--json"))["questions"]
    assert [r["id"] for r in selected] == ["Q09", "Q18"]
    assert [r["snapshot"]["status"] for r in selected] == ["fresh", "continuing"]
    assert "No matching questions." in reader("--market", "dxy", "--status", "fresh")
    assert json.loads(reader("Q09", "--status", "unknown", "--json"))["questions"] == []
    q = reader("q10")
    assert "81/156" in q and "19/23" in q and q.index("81/156") < q.index("19/23")
    assert "Latest turn 2026-11-17 down" in q and "Later opposite 2026-10-16" in q
    assert "Market through 2026-12-15" in q


def test_every_detail_and_miss_account():
    total = 0
    for q in questions():
        s = q["snapshot"]
        report = detail(q, True)
        accounts = report[report.index("US misses") + 1 :]
        count = q["map"]["n_false"]
        assert len(accounts) == count if count else accounts == ["None observed"]
        total += count
        assert s["condition"] in report
        assert any(line.startswith("Like for like") for line in report) == (
            s["status"] in ("continuing", "cooldown")
        )
    assert total == 105


def test_selector_failure_and_hash_rejection(reader, tmp_path):
    assert "Expected a question ID" in reader("Q21", code=2)
    assert "requires a single text lookup" in reader("--misses", code=2)
    path = tmp_path / "odds_now.csv"
    path.write_bytes(path.read_bytes() + b"\n")
    assert "differs from the pinned C09 release" in reader("Q09", code=2)
