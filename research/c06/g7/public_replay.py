"""Prove compatibility by rebuilding at the pinned cut. The output directory is temporary."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pandas as pd

sys.path.insert(0,str(Path.cwd()))
from cftc_live import build as b
from recompute import DATA, TABLE, HIST, pull


def main():
    with ThreadPoolExecutor(max_workers=3) as pool:
        sources = dict(zip(DATA,pool.map(pull,DATA)))
    if not all(sources.values()):
        print("source_blocked — see pinned derived CFTC and hist instead")
        return

    def fetch(report, codes):
        frame = pd.concat([sources[report][code] for code in sorted(codes)]).reset_index()
        frame[b.DATE] = frame[b.DATE].dt.strftime("%Y-%m-%d")
        return frame

    with TemporaryDirectory() as out, patch.object(b,"fetch",fetch):
        b.build(out)
        rebuilt = json.loads((Path(out)/"cftc.json").read_text())
        hist = json.loads((Path(out)/"hist.json").read_text())
    print("entire public history unchanged", hist == HIST)
    print("sparse observation spans", {r["key"]:r["spans"] for r in rebuilt["rows"] if r.get("spans")})
    for row in rebuilt["rows"]:
        row.pop("spans",None)
        for group in row["g"].values():
            group.pop("spans",None)
    print("all original row fields unchanged", rebuilt["rows"]==TABLE["rows"])
    print("missing markets",rebuilt["meta"].get("missing"))
    print("other missing latest legs",sum(g["net"] is None for r in rebuilt["rows"] for g in r["g"].values()))


if __name__=="__main__":
    main()
