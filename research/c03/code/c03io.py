"""Common, deterministic flat files. No database driver, no implicit naive UTC."""
from __future__ import annotations

from csv import DictReader, DictWriter
from datetime import UTC, datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

import requests

from design import ROOT, digest

CODE = ROOT / "code"
GITHUB = "https://raw.githubusercontent.com/"


def when(x):
    t = x if isinstance(x, datetime) else datetime.fromisoformat(x)
    if t.tzinfo is None:
        raise ValueError(f"Missing time zone for {x}")
    return t.astimezone(UTC)


def iso(t):
    return when(t).isoformat().replace("+00:00", "Z")


def now():
    return iso(datetime.now(UTC).replace(microsecond=0))


def require(test, message):
    if not test:
        raise ValueError(message)


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(DictReader(f))


def canonical(v):
    if isinstance(v, float):
        if not math.isfinite(v):
            return ""
        return format(v, ".12g") if v else "0"
    return v if v is not None else ""


def write(path, rows, fields=None):
    if fields is None:
        fields = list(rows[0])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        out = DictWriter(f, fieldnames=fields, lineterminator="\n")
        out.writeheader()
        for row in rows:
            out.writerow({k: canonical(v) for k, v in row.items()})


def save_json(path, payload):
    """A failed update leaves the previous digest file intact."""
    body = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(body.encode())
    os.replace(tmp, path)


def pull_pin(pin, root, offline=False):
    url, key, expected = (pin[k] for k in ("url", "file", "sha256"))
    require(re.fullmatch(re.escape(GITHUB) + r"[^/]+/[^/]+/[a-f0-9]{40}/.+", url),
            "Expected immutable GitHub revision")
    path = (root / key).resolve()
    require(root.resolve() in path.parents and ROOT not in path.parents, f"Bad cache path {key}")
    if not path.is_file():
        if offline:
            raise FileNotFoundError(path)
        response = requests.get(url, allow_redirects=False, timeout=70)
        require(response.status_code == 200, f"{response.status_code} getting {url}")
        require(hashlib.sha256(response.content).hexdigest() == expected, f"Changed {key}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    require(digest(path) == expected, f"Changed input {key}")
    return path
