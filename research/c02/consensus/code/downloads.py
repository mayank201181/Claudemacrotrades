"""Retrieve immutable public snapshots or check a pre-populated offline directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from urllib.request import build_opener, HTTPRedirectHandler, Request

from common import ROOT, read_csv, sha, expect


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect in a pinned download")


def snapshots(directory, offline):
    directory = directory.resolve()
    expect(ROOT not in directory.parents and directory != ROOT, "Use an external cache")
    directory.mkdir(parents=True, exist_ok=True)
    rows = read_csv(ROOT/"sources.csv")
    expect(len({r["file"] for r in rows}) == len(rows), "Duplicate source file")

    def check(r):
        name, url = r["file"], r["url"]
        expect(re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/.+", url)
               and Path(name).name == name, f"Invalid pin {name}")
        path = directory/name
        if path.is_file():
            raw = path.read_bytes()
        else:
            if offline:
                raise FileNotFoundError(name)
            req = Request(url, headers={"User-Agent": "C02b-source-verification/1"})
            with build_opener(NoRedirect).open(req, timeout=90) as response:
                raw = response.read()
        expect(sha(raw) == r["sha256"], f"Unexpected bytes {name}")
        if not path.exists():
            path.write_bytes(raw)

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(check, rows))
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    print(f"{len(snapshots(a.cache, a.offline))} inputs checked")
