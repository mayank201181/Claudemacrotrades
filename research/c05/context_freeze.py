"""Record the E6 protocol once before running outcomes, or verify its receipt."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="exclusive first write")
    args = parser.parse_args()
    protocol = Path(__file__).with_name("definitions.md")
    receipt = protocol.with_name("definitions.sha256.json")
    digest = hashlib.sha256(protocol.read_bytes()).hexdigest()
    if args.record:
        frozen = dict(file=protocol.name, sha256=digest, seed=20261215,
                      frozen_utc=dt.datetime.now(dt.UTC).isoformat())
        with receipt.open("x") as output:
            print(json.dumps(frozen, indent=2), file=output)
    frozen = json.loads(receipt.read_text())
    if digest != frozen["sha256"] or frozen["file"] != protocol.name:
        raise SystemExit("E6 definition hash mismatch")
    print(digest, protocol.name)


if __name__ == "__main__":
    main()
