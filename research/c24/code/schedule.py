"""Rebuild C24's price-free announcement tables from the pinned public evidence."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from early_ecb import early_ecb
from schedule_core import ROOT, Book, Sources
from schedule_extra import asia, boe_early, brazil, dated_updates, opec, philippines
from schedule_primary import bls, c14, countries, ecb, gas, lpr, msci, treasury
from schedule_snapshots import NAMES, archive, forward


def build(src):
    book = Book()
    c14(src, book)
    bls(src, book)
    msci(src, book)
    treasury(src, book)
    ecb(src, book)
    lpr(src, book)
    gas(src, book)
    countries(src, book, NAMES)
    boe_early(src, book)
    brazil(src, book)
    asia(src, book)
    philippines(src, book)
    opec(src, book)
    dated_updates(src, book)
    forward(src, book)
    archive(src, book)
    # Earlier ECB rule compares its predictions to the archive without
    # using those matches to choose dates.
    early_ecb(book)
    return book


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="Compare rebuilt tables with the committed dates")
    ap.add_argument("--fetch", action="store_true", help="Download missing source files to the external cache")
    args = ap.parse_args()
    src = Sources(Path(os.environ.get("C24_WORK", "/workspace/scratch/c24")) / "schedule")
    if args.fetch:
        src.fetch()
    tables = build(src).output()
    for name, body in tables.items():
        if args.check:
            if (ROOT / name).read_bytes() != body:
                raise ValueError(f"{name} differs from the rebuilt calendar")
        else:
            (ROOT / name).write_bytes(body)


if __name__ == "__main__":
    main()
