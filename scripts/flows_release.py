"""Validate the exact local commit before publication. No network calls."""
import argparse
import json
import subprocess
from datetime import date, datetime
from pathlib import Path


def verify(repo: Path, audited: Path, previous: Path | None = None):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    tree = git("ls-tree", "-rz", "HEAD").split(b"\0")[:-1]
    if len(tree) != 2 or any(not entry.startswith(b"100644 blob ") for entry in tree):
        raise ValueError("Unexpected release tree")
    if {entry.split(b"\t", 1)[1] for entry in tree} != {b"flows.json", b"site/vercel.json"}:
        raise ValueError("Unexpected release path")
    if git("show", "HEAD:site/vercel.json") != b'{"git":{"deploymentEnabled":false}}\n':
        raise ValueError("Deployment suppression missing")
    payload = git("show", "HEAD:flows.json")
    if audited.is_symlink() or payload != audited.read_bytes():
        raise ValueError("Published bytes differ from audited output")
    if previous is None:
        return
    old, new = json.loads(previous.read_bytes()), json.loads(payload)
    if (datetime.fromisoformat(new["generated_utc"]) < datetime.fromisoformat(old["generated_utc"])
            or any(date.fromisoformat(new[k]) < date.fromisoformat(old[k]) for k in ("as_of", "week_end"))):
        raise ValueError("Retain last successful release")
    for key, row in old["origins"].items():
        if row["as_of"]:
            latest = new["origins"][key]["as_of"]
            if not latest or date.fromisoformat(latest) < date.fromisoformat(row["as_of"]):
                raise ValueError("Origin lost its last observation")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path)
    cli.add_argument("audited", type=Path)
    cli.add_argument("--previous", type=Path)
    args = cli.parse_args()
    verify(args.repo, args.audited, args.previous)
