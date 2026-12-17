"""Rebuild the four Hybrid scanners from a read-only public hybrid-data checkout.

Run from the repository root with python -m research.c11.check_hybrid PATH.
Do not create test artefacts or copy any histories into the code checkout.
"""
import json
from pathlib import Path
import sys
import tempfile

from attention.hybrid import top_rows
from hybrid.attention import build


def check(root):
    index = json.loads((root / "hybrid.json").read_text())
    raw = root / "evolving"
    metadata = {r["symbol"]: r for r in index["universe"]}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "evolving"
        out.mkdir()
        for path in [raw / "charts", *raw.glob("*_*.json")]:
            (out / path.name).symlink_to(path.resolve())
        counts = build(tmp, metadata, index["related"]["pairs"], index["as_of"])
        for cohort, count in counts.items():
            path = Path("attention") / f"{cohort}.json"
            new = json.loads((out / path).read_text())
            old = json.loads((raw / path).read_text())
            assert old.pop("build_id") == index["build_id"]
            assert new == old, cohort
            print(index["as_of"], cohort, count, "flags, published rows and fields identical")
        brief = json.loads((root / "brief.json").read_text())
        top = top_rows(json.loads((raw / "attention" / "1Y.json").read_text()))
        assert [(r["reason"], r["score"]) for r in top] == [
            (r["why"], r["score"]) for r in brief["attention"]]
        print("Matches the default Hybrid shortlist")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
