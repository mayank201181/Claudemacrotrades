"""Publish only derived outputs to a new, separate results directory."""
import argparse
import gzip
import hashlib
from pathlib import Path
import shutil

# A positive list keeps price caches, original provider payloads and logs out.
COMPRESS = ("tags", "price_features", "peers", "schedule", "changes_overlay", "baseline",
            "meetings_splits")
PLAIN = ("changes", "price_coverage", "meetings", "meetings_coverage")
VIEWS = ("inclusive", "exact")


def pack(work, destination):
    destination.mkdir(parents=True, exist_ok=False)
    for name in COMPRESS:
        with (work / f"{name}.csv").open("rb") as src, (destination / f"{name}.csv.gz").open("wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0) as out:
                shutil.copyfileobj(src, out)
    for name in PLAIN:
        shutil.copyfile(work / f"{name}.csv", destination / f"{name}.csv")
    for view in VIEWS:
        target = destination / view
        target.mkdir()
        if (work / view / "episodes.csv").exists():
            shutil.copyfile(work / view / "episodes.csv", target / "episodes.csv")
        for filename in ("directional.csv", "coverage.csv", "summary.csv",
                         *(f"{tab}.csv.gz" for tab in ("analogs", "cftc", "countries", "hybrid", "moves",
                                                        "scanner", "technicals", "trend"))):
            shutil.copyfile(work / view / filename, target / filename)
    shutil.copyfile(work / "explorer.html", destination / "explorer.html")
    files = sorted(path for path in destination.rglob("*") if path.is_file())
    with (destination / "SHA256SUMS").open("w") as out:
        for path in files:
            if not 0 < path.stat().st_size < 95_000_000:
                raise ValueError(f"Review file size {path}")
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            out.write(f"{digest}  {path.relative_to(destination)}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "destination"):
        parser.add_argument(name, type=Path)
    pack(**vars(parser.parse_args()))
