"""Time the integrated Linux job from a restored encrypted archive through re-sealing.

Run from the patched repo with --seed-cache containing only the data updater's
raw/, bars/ and any states/ directories. The local run uses a temporary test key if no CI
key is present. It creates no GitHub commit or remote branch.
"""

import argparse
import base64
import filecmp
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

import pandas as pd
from hybrid.cache_vault import seal, unseal
from technicals.daily import run
from technicals.publish import publish


def save_delta(seed, current, delta):
    """Overlay on the seed raw/ and reconstructed bars/ for an exact local snapshot."""
    delta.mkdir(parents=True, exist_ok=False)
    for source in sorted(current.rglob("*")):
        if not source.is_file():
            continue
        rel = source.relative_to(current)
        baseline = seed / rel
        if baseline.exists() and filecmp.cmp(source, baseline, shallow=False):
            continue
        target = delta / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def measure(seed, out, rates, report, workers, delta=None):
    os.environ.setdefault("HYBRID_CACHE_KEY", base64.b64encode(os.urandom(32)).decode())
    with tempfile.TemporaryDirectory(prefix="a49-live-", dir=seed.parent) as temp:
        base = Path(temp)
        vault = base / "vault" / "history.aes"
        # Seeding the pre-existing backup is outside the measured restore-to-save run.
        seal(seed, vault)
        started = time.monotonic()
        private = base / "private"
        unseal(private, vault)
        restored = time.monotonic()
        now = pd.Timestamp.now(tz="UTC")
        result = run(private, out, rates, now, workers)
        derived = time.monotonic()
        seal(private, vault)
        finished = time.monotonic()
        result.update(
            restore_seconds=round(restored - started, 2),
            seal_seconds=round(finished - derived, 2),
            total_with_vault_seconds=round(finished - started, 2),
            under_15_minutes=finished - started < 900,
            encrypted_archive_bytes=vault.stat().st_size,
            runner="Linux, local workflow equivalent; GitHub dispatch and remote push excluded",
        )
        if delta is not None:
            save_delta(seed, private, delta)
            replay = base / "replay-private"
            replay.mkdir()
            for source in (seed, delta):
                for folder in ("bars", "states"):
                    if (source / folder).is_dir():
                        shutil.copytree(
                            source / folder, replay / folder, dirs_exist_ok=True
                        )
                if (source / "coverage.csv").is_file():
                    shutil.copyfile(source / "coverage.csv", replay / "coverage.csv")
            rebuilt = base / "replay-out"
            publish(replay, rebuilt, rates, now.date().isoformat(), now.isoformat())
            original = sorted(p.relative_to(out) for p in out.rglob("*") if p.is_file())
            replayed = sorted(
                p.relative_to(rebuilt) for p in rebuilt.rglob("*") if p.is_file()
            )
            if original != replayed or not all(
                filecmp.cmp(out / p, rebuilt / p, shallow=False) for p in original
            ):
                raise ValueError("Live delta did not reproduce the audited release")
            result["replay_identical_files"] = len(original)
            result["base_rates_sha256"] = hashlib.sha256(rates.read_bytes()).hexdigest()
        report.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed-cache", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--rates", default=Path("technicals/base_rates.csv"), type=Path)
    p.add_argument("--report", required=True, type=Path)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument(
        "--delta",
        type=Path,
        help="Retain changed private inputs after timing for reproducibility",
    )
    a = p.parse_args()
    measure(a.seed_cache, a.out, a.rates, a.report, a.workers, a.delta)
