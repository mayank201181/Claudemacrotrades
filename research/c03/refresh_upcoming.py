#!/usr/bin/env python3
"""Refresh the digest JSON only. Defaults to current UTC and the adjacent locked research files."""
import argparse
from datetime import datetime, UTC
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "code"))

from c03io import require, save_json, when
from design import ROOT, registered, digest
from forward import publish


def main():
    start = time.monotonic()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--as-of", type=when, help="Timezone-aware ISO UTC timestamp, never a future time")
    p.add_argument("--output", type=Path, default=ROOT / "upcoming.json")
    p.add_argument("--offline", action="store_true", help="Use only the published snapshots")
    p.add_argument("--inputs", type=Path, default=ROOT, help="Directory with the locked data files")
    args = p.parse_args()
    now = datetime.now(UTC)
    as_of = args.as_of or now.replace(microsecond=0)
    require(as_of <= now, "Future calendar as-of")
    out = args.output.resolve()
    require(out.suffix == ".json" and out.name not in {"manifest.json","seal.json","receipt.json",
            "regime_snapshot.json"}, "Specify a separate JSON output")
    registered()
    proof = args.inputs / "receipt.json"
    if proof.exists():
        import json
        hashes = json.loads(proof.read_bytes())["sha256"]
        for k in ("reaction_table.csv","series.csv","events.csv","regime_snapshot.json"):
            require(digest(args.inputs / k) == hashes[k], "Changed research input " + k)
    data = publish(args.inputs, as_of, args.offline)
    require(time.monotonic() - start < 280, "Refresh time limit")
    save_json(out, data)
    print(data["as_of"], data["event_count"], "events in", round(time.monotonic()-start, 2), "seconds")


if __name__ == "__main__":
    main()
