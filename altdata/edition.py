"""The job replaces its branch. Preserve the previous derived ledger or stop before publishing."""
import datetime as dt
import hashlib
import json
import re
import subprocess
import tempfile

from .releases import PAIRS
from .sources.http import get

REPO = "mayank201181/Claudemacrotrades"
REF = "refs/heads/alt-data"


def checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verify(doc, now):
    built = dt.datetime.fromisoformat(doc["built_at"])
    if built > now or not {"tsa", "indeed_us", "pw_exp_wld"} <= {p["id"] for p in doc["series"]}:
        raise ValueError("Unexpected Alt edition")
    if "comparisons" not in doc and "comparison_sha256" not in doc:
        if any("calendar" in p for p in doc["series"]):
            raise ValueError("Missing Alt carry")
        return {}  # bootstrap from the pre-upgrade publisher
    data = doc.get("comparisons") or {}
    expected = {k for _, source, target, _ in PAIRS for k in (source, target)}
    if not expected <= data.get("releases", {}).get("archive", {}).keys() or not data.get("route"):
        raise ValueError("Incomplete Alt carry")
    if (data["version"] != 1 or not built <= dt.datetime.fromisoformat(data["checked_at"]) <= now
            or checksum(data) != doc.get("comparison_sha256")):
        raise ValueError("Invalid Alt carry")
    return data


def previous():
    """Use the Git branch head directly, with a second transport if Git is unavailable."""
    try:
        with tempfile.TemporaryDirectory() as path:
            def git(*args):
                return subprocess.check_output(["git", "-C", path, *args], timeout=35)
            git("init", "--bare", "-q")
            git("fetch", "-q", "--no-tags", "--depth=1", f"https://github.com/{REPO}.git", REF)
            doc = json.loads(git("show", "FETCH_HEAD:alt.json"))
    except (OSError, subprocess.SubprocessError):
        commit = get(f"https://api.github.com/repos/{REPO}/git/ref/heads/alt-data", timeout=15).json()["object"]["sha"]
        if not re.fullmatch("[0-9a-f]{40}", commit):
            raise ValueError("Invalid public branch head")
        doc = get(f"https://raw.githubusercontent.com/{REPO}/{commit}/alt.json", timeout=20).json()
    return verify(doc, dt.datetime.now(dt.timezone.utc))
