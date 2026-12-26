"""C24 public options and positioning inputs. Keep every observation outside Git."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlparse

import pandas as pd
import requests

if __package__:
    from .design import WORK
else:
    from design import WORK

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
RAW = WORK / "options" / "raw"
CUTOFF = "2026-12-24"
C23 = "b4c4555ac7683de6496729f564091696234231bc"
HOSTS = {
    "cdn.cboe.com", "indexes.nikkei.co.jp", "query1.finance.yahoo.com",
    "raw.githubusercontent.com", "www.bis.org", "www.cftc.gov", "www.bankofengland.co.uk",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Inputs:
    """Record source URLs, observation limits and immutable cache receipts."""
    def __init__(self, root=RAW, offline=False):
        self.root = root
        self.root.mkdir(exist_ok=True, parents=True)
        self.offline = offline
        self.receipts = {}
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Mozilla/5.0"

    def _receive(self, label, url, raw, stamp, purpose):
        self.receipts[label] = {
            "input": label, "fetched_utc": stamp, "sha256": sha(raw),
            "bytes": len(raw), "url": url, "use": purpose,
        }
        return raw

    def draft(self, name):
        """Read only the C23 calendar and methodology pinned for this study."""
        if name not in {"cftc_clock.csv", "code/positioning.py"}:
            raise ValueError("Unexpected C23 input")
        key = "research/c23/" + name
        b = subprocess.check_output(["git", "show", f"{C23}:{key}"], cwd=REPO)
        url = f"https://github.com/mayank201181/Claudemacrotrades/blob/{C23}/{key}"
        # Preserve the original read timestamp on subsequent offline runs.
        path = self.root / (sha(url.encode()) + ".git.json")
        if not path.exists():
            path.write_text(json.dumps({"url": url, "sha256": sha(b),
                                        "utc": datetime.now(timezone.utc).isoformat()}))
        meta = json.loads(path.read_text())
        if meta["url"] != url or meta["sha256"] != sha(b):
            raise ValueError("Pinned C23 input differs from the original receipt")
        return self._receive("C23 " + name, url, b, meta["utc"], "contract map and release evidence")

    def get(self, label, url, purpose):
        if urlparse(url).scheme != "https" or urlparse(url).hostname not in HOSTS:
            raise ValueError(f"Unapproved source for {label}")
        dest = self.root / sha(url.encode())
        receipt = dest.with_suffix(".json")
        if not (dest.exists() and receipt.exists()):
            if self.offline:
                raise FileNotFoundError(label)
            time.sleep(0.5)
            response = self.session.get(url, timeout=90, allow_redirects=False)
            if response.status_code != 200:
                raise OSError(f"{label}: {response.status_code}")
            data = response.content
            info = {"url": url, "status": 200, "sha256": sha(data),
                    "utc": datetime.now(timezone.utc).isoformat()}
            dest.write_bytes(data)
            receipt.write_text(json.dumps(info))
        info, data = json.loads(receipt.read_text()), dest.read_bytes()
        if info["status"] != 200 or info["url"] != url or info["sha256"] != sha(data):
            raise ValueError(f"Invalid cached response for {label}")
        return self._receive(label, url, data, info["utc"], purpose)

    def save(self):
        rows = pd.DataFrame(list(self.receipts.values())).sort_values("input")
        rows.to_csv(OUT / "options_receipts.csv", index=False)
