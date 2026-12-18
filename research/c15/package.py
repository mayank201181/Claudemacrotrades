"""Package derived tables only, with a repeated header in every compressed CSV shard."""
from __future__ import annotations

import argparse
from hashlib import file_digest
from pathlib import Path
import gzip
import lzma
import shutil

from research.c13.model import external
from .build import ORDER

MIB = 1024 * 1024
# The normalized tables contain only numbers, identifiers and short labels.
# Each line contains one row and no quoted newline.
LIMIT = 42 * MIB
AUX = ("crosswalk.csv", "markets.csv", "markets_dates.csv", "markets_audit.json",
       "inflation.csv", "inflation_events.csv", "inflation_audit.json",
       "tapes/coverage.csv", "tapes/joints.json", "tapes/control_check.csv.gz",
       "combo/events.csv.gz", "combo/votes.csv.gz", "combo/locks.csv.gz", "combo/weights.csv")
META = ("population.csv", "cells.csv", "cuts.csv")
MAIN = ("by_cut.csv", "by_test.csv", "chance.csv", "consistent.csv", "nominal.csv", "diagnostics.csv",
        "regime_catalysts.csv", "persistence.csv.gz", "phase.csv", "bridge.csv.gz", "legacy.csv",
        "census.csv", "nominal_chance.csv", "null_flags.csv.gz")
MATCHED = ("breadth", "channels", "agreement", "matched", "same_dates", "matched_shuffle", "overlap")
GRID = ("keys", "base", "null", "review")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def validate(path):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= LIMIT:
        raise ValueError(f"Wrong file type, empty or oversized {path}")


def copy(src, dst):
    validate(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".partial")
    shutil.copyfile(src, tmp)
    if digest(tmp) != digest(src):
        raise ValueError("Copy failed")
    tmp.replace(dst)


def split(src, dest, name, size, *, xz):
    """Read a gzip CSV in bounded chunks and verify the reassembled data as we go."""
    dest.mkdir(exist_ok=True, parents=True)
    suffix = "xz" if xz else "gz"
    expected = []
    with gzip.open(src, "rb") as stream:
        header = stream.readline()
        if not header.endswith(b"\n"):
            raise ValueError("Bad header")
        while chunk := stream.read(size):
            if not chunk.endswith(b"\n"):
                chunk += stream.readline()
            if not chunk.endswith(b"\n"):
                raise ValueError("Truncated input")
            path = dest / f"{name}-{len(expected):03d}.csv.{suffix}"
            tmp = path.with_name(path.name + ".partial")
            with tmp.open("wb") as f:
                codec = (lzma.LZMAFile(f, "wb", preset=2) if xz else
                         gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=5, mtime=0))
                with codec as out:
                    out.write(header)
                    out.write(chunk)
            validate(tmp)
            with (lzma.open if xz else gzip.open)(tmp, "rb") as inp:
                if inp.readline() != header or inp.read() != chunk:
                    raise ValueError("Shard readback failed")
            tmp.replace(path)
            expected.append(path)
    if not expected or set(expected) != set(dest.glob(name + "-*.csv." + suffix)):
        raise ValueError("Missing or stale shards. Package into a fresh directory.")
    return expected


def grid(src, dest, part):
    source, target = src / "grid" / part, dest / "grid" / part
    for file in GRID:
        name = file + ".csv.gz"
        copy(source / name, target / name)
    paths = split(source / "arms.csv.gz", target, "arms", 96*MIB, xz=True)
    print(f"{part} {len(paths)} arm shards, {sum(p.stat().st_size for p in paths)/MIB:.1f} MiB", flush=True)


def manifest(dest):
    lines = []
    for file in sorted(dest.rglob("*")):
        if file.is_dir() or file == dest / "SHA256SUMS":
            continue
        validate(file)
        if file.suffix not in (".csv", ".gz", ".xz", ".json") and file != dest / "explorer.html":
            raise ValueError(f"Unexpected file {file.name}")
        lines.append(digest(file) + "  " + file.relative_to(dest).as_posix())
    if not lines:
        raise ValueError("No output")
    (dest / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


def tables(root, dest):
    for name in AUX:
        copy(root / name, dest / name)
    for name in META:
        copy(root / "results" / name, dest / name)


def analysis(root, dest):
    source = root / "results"
    for name in MAIN:
        copy(source / name, dest / name)
    for name in MATCHED:
        rel = "combined_checks/" + name + ".csv"
        copy(source / rel, dest / rel)
    copy(source / "explorer.html", dest / "explorer.html")
    for folder in ("h4", "hybrid_checks", "scanner_checks"):
        for name in ("cases", "neighbors", "timing"):
            rel = folder + "/" + name + ".csv"
            copy(source / rel, dest / rel)
    split(source / "comparisons.csv.gz", dest, "comparisons", 88*MIB, xz=False)


def build(root, dest, phase="all", parts=None):
    root = external(root)
    dest = dest.resolve()
    if dest == root or dest.is_relative_to(root / "results") or dest.is_relative_to(root / "scratch"):
        raise ValueError("Select a separate package target")
    if phase in ("all", "tables"):
        tables(root, dest)
    if phase in ("all", "grid"):
        for part in parts or ORDER:
            grid(root / "results", dest, part)
    if phase in ("all", "analysis"):
        analysis(root, dest)
    if phase in ("all", "manifest"):
        manifest(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--phase", choices=["all", "tables", "grid", "analysis", "manifest"], default="all")
    parser.add_argument("--parts", choices=ORDER, nargs="+")
    build(**vars(parser.parse_args()))
