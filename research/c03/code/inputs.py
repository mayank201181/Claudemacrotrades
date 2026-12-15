"""Replay frozen prior calendar captures and agency documents before extraction."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
from c03io import CODE, pull_pin, read, require
from design import C01, C02, ROOT, registered


def inputs(cache: Path, offline=False):
    registered()
    cache = cache.resolve()
    require(ROOT not in cache.parents and ROOT != cache, "Use a cache outside the checkout")
    with ThreadPoolExecutor(max_workers=4) as pool:
        base = read(CODE / "prior_pins.csv")
        require(all(f"/{C01}/" in r["url"] or f"/{C02}/" in r["url"] for r in base), "Wrong prior revision")
        list(pool.map(lambda r: pull_pin(r, cache, offline), base))
        pins = read(cache / "research/c02/consensus/sources.csv")
        require(len(pins) == len({r["file"] for r in pins}) == 250, "C02 source manifest")
        list(pool.map(lambda r: pull_pin(r, cache / "raw", offline), pins))
        agency = read(CODE / "agency_pins.csv")
        list(pool.map(lambda r: pull_pin(r, cache / "official/usgb", offline), agency))
        vintages = read(CODE / "vintage_pins.csv")
        list(pool.map(lambda r: pull_pin(r, cache / "official/vintages", offline), vintages))
    print(f"{len(vintages)} first-print archives, {len(base)} prior files, {len(pins)} C02 pins, {len(agency)} agency archive pins verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    inputs(args.cache, args.offline)
