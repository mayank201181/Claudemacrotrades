"""Compare the existing desk-pack feed with unmodified A49 on the identical private snapshot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "private", "out", "report"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    original, private, current, report = [p.resolve() for p in (args.original, args.private, args.out, args.report)]
    index = json.loads((current / "index.json").read_bytes())
    rate = original / "technicals/base_rates.csv"
    head = subprocess.check_output(["git", "-C", original, "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "-C", original, "diff", "--quiet", "HEAD", "--", "technicals", "hybrid"], check=True)
    with tempfile.TemporaryDirectory(prefix="a51-legacy-") as td:
        baseline = Path(td) / "legacy"
        command = [
            sys.executable, "-m", "technicals.publish", "--root", private, "--rates", rate,
            "--out", baseline, "--as-of", index["as_of"],
        ]
        if index["snapshot_utc"]:
            command.extend(["--snapshot-utc", index["snapshot_utc"]])
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join((str(original), env.get("PYTHONPATH", "")))
        subprocess.run(command, cwd=original, env=env, check=True)
        files = sorted(p.relative_to(baseline) for p in baseline.rglob("*") if p.is_file())
        legacy_paths = sorted([
            Path("index.json"), Path("brief.json"), Path("site/vercel.json"),
            *(Path("assets") / p.name for p in (current / "assets").glob("*.json")),
        ])
        errors = [] if legacy_paths == files else ["Legacy file list differs"]
        for name in files:
            candidate = current / name
            if not candidate.is_file() or candidate.read_bytes() != (baseline / name).read_bytes():
                errors.append(str(name))
        result = {
            "check": "i", "status": "FAIL" if errors else "PASS",
            "original_commit": head, "as_of": index["as_of"], "snapshot_utc": index["snapshot_utc"],
            "files_compared": len(files), "mismatches": errors,
            "baseline_brief_sha256": sha((baseline / "brief.json").read_bytes()),
            "current_brief_sha256": sha((current / "brief.json").read_bytes()),
        }
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    sys.exit(bool(errors))


if __name__ == "__main__":
    main()
