"""Pass only the relevant files through the existing readers. No fetches or sends."""
import argparse
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from scripts.bundle import bundle
from scripts.deskpack import deskpack


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("snapshots", type=Path)
    args = parser.parse_args()
    out = {}
    for title, root in (("original", args.snapshots), ("replay", args.replay)):
        requested = []
        def read(path, **kwargs):
            assert path in ("technicals-data/index.json", "technicals-data/brief.json", "trend-data/labels.json")
            requested.append(path)
            return json.loads((root / path).read_bytes())
        labels = read("trend-data/labels.json")
        day = dt.date.fromisoformat(labels["run_date"])
        requested.clear()
        with patch.object(bundle, "get", read), patch.object(deskpack, "get", read):
            rows = bundle.trend(day)
            names = {s.split(" | ")[0] for s in rows if " | " in s}
            assert all(r["asset"] in names for r in labels["rows"])
            section = bundle.technicals(day)
            index, text = [], []
            deskpack.freshness("technicals-data/brief.json", "Technicals", day, index, text, "fixture")
            assert index and text and section
            assert "unavailable" not in str(index).lower()
            out[title] = dict(as_of=labels["generated_utc"], labels_in_existing_reader=len(labels["rows"]),
                              technical_lines=len(section), deskpack_index_lines=len(index), requested=requested)
    sources = [Path(mod.__file__) for mod in (deskpack, bundle)]
    out["reader_sha256"] = {f.name: sha256(f.read_bytes()).hexdigest() for f in sources}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
