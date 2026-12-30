"""Recover the byte-pinned public calendar and oil inputs. No credentials."""
import csv
import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
MANIFEST = ROOT / "inputs/sources.csv"


def fetch(row):
    dest = CACHE / row["file"]
    url = row["url"]
    digest = row["sha256"]
    if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
        return
    if url.startswith("git:"):
        data = subprocess.check_output(["git", "show", url[4:]], cwd=ROOT)
    else:
        urls = [url]
        if url.startswith("https://raw.githubusercontent.com/"):
            owner, repo, pin, path = url.split("/", 6)[3:]
            urls.append(f"https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={pin}")
        for u in urls:
            try:
                r = requests.get(u, headers={"Accept":"application/vnd.github.raw+json"}
                                 if "api.github.com" in u else {}, timeout=95)
                r.raise_for_status()
                data = r.content
                if hashlib.sha256(data).hexdigest() == digest:
                    break
            except requests.RequestException:
                continue
        else:
            raise ValueError(f"{url} unavailable or changed. Keep published derived inputs.")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


if __name__ == "__main__":
    with MANIFEST.open() as f, ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, csv.DictReader(f)))
