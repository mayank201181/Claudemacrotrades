"""Transfer only the prospective ledger through the workflow-bound A52 service."""
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from datetime import date, datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

ENDPOINT = "https://macro-desk-lake.vercel.app/api/technicals/flows-archive"
AUDIENCE = "macro-desk:a68-flows:private"
LIMIT = 3_500_000
MAX_STATE = 20_000_000


def require(ok):
    if not ok:
        raise ValueError("Invalid private snapshot")


def distinct(items):
    result = dict(items)
    require(len(result) == len(items))
    return result


def validate(raw):
    require(0 < len(raw) <= MAX_STATE)
    state = json.loads(raw, object_pairs_hook=distinct)
    require(type(state) is dict and set(state) == {"version", "funds"} and
            type(state["version"]) is int and state["version"] == 1 and type(state["funds"]) is dict)
    today = datetime.now(timezone.utc).date()
    for isin, rows in state["funds"].items():
        require(re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", isin) and type(rows) is list and rows)
        prior = date.min
        for r in rows:
            require(type(r) is dict and set(r) == {"date", "currency", "shares", "nav"})
            d = date.fromisoformat(r["date"])
            require(d.isoformat() == r["date"] and prior < d <= today and d.weekday() < 5)
            require(re.fullmatch("[A-Z]{3}", r["currency"]) and r["currency"] == rows[0]["currency"])
            require(all(type(x) in (float, int) and math.isfinite(x) and 0 < x < 2**53
                        for x in (r["shares"], r["nav"])))
            prior = d
    return state


def token():
    u = urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
    require(u.scheme == "https")
    q = dict(parse_qsl(u.query), audience=AUDIENCE)
    r = requests.get(urlunsplit(u._replace(query=urlencode(q))),
                     headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
                     allow_redirects=False, timeout=25)
    require(r.status_code == 200)
    return r.json()["value"]


def transfer(method, payload=None, claim=None):
    headers = {"Authorization": "Bearer " + token(), "Accept-Encoding": "identity"}
    if method == "PUT":
        headers.update({"Content-Type": "application/gzip", "X-A68-Claim": claim,
                        "X-A68-SHA256": hashlib.sha256(payload).hexdigest()})
    with requests.request(method, ENDPOINT, headers=headers, data=payload, timeout=40,
                          allow_redirects=False, stream=True) as r:
        if method == "PUT":
            require(r.status_code == 204)
            return
        require(r.status_code == 200 and r.headers.get("Content-Type") == "application/gzip")
        body = r.raw.read(LIMIT + 1)
        require(len(body) <= LIMIT and hashlib.sha256(body).hexdigest() == r.headers.get("X-A68-SHA256"))
        ticket = r.headers.get("X-A68-Claim", "")
        require(not ticket or re.fullmatch("[a-f0-9]{64}", ticket))
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as archive:
            raw = archive.read(MAX_STATE + 1)
        return validate(raw), ticket


def directory():
    temp = Path(os.environ["RUNNER_TEMP"]).resolve()
    require(temp.is_absolute() and not temp.is_relative_to(Path.cwd().resolve()))
    return temp / "a68-private"


def canonical(state):
    return json.dumps(state, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def restore():
    root = directory()
    root.mkdir(mode=0o700)
    try:
        state, claim = transfer("POST")
    except Exception:
        # An unavailable route is different from a verified empty ledger. The
        # collector can bootstrap historical sources, but must preserve all
        # previously active prospective classes or refuse public publication.
        print("::warning::Prospective restore unavailable. No snapshot requests permitted.")
        return "A68_CAPTURE=0\n"
    path = root / "state.json"
    write_private(path, canonical(state))
    write_private(root / "receipt", canonical({"claim": claim, "prior": state}))
    return f"A68_PRIVATE_STATE={path}\nA68_CAPTURE={int(bool(claim))}\n"


def write_private(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(raw)


def local(path):
    mode = path.lstat().st_mode
    require(stat.S_ISREG(mode) and mode & 0o077 == 0 and path.stat().st_size <= MAX_STATE + 500)
    return path.read_bytes()


def persist():
    root = directory()
    path = root / "state.json"
    require(os.environ["A68_PRIVATE_STATE"] == str(path) and not root.is_symlink())
    receipt = json.loads(local(root / "receipt"), object_pairs_hook=distinct)
    state = validate(local(path))
    prior = receipt["prior"]
    if state == prior:
        return
    require(os.environ["A68_CAPTURE"] == "1" and re.fullmatch("[a-f0-9]{64}", receipt["claim"]))
    old, new = prior["funds"], state["funds"]
    require(old.keys() <= new.keys())
    for key, rows in new.items():
        before = old.get(key, [])
        require(rows[:len(before)] == before and len(rows) <= len(before)+1)
    raw = gzip.compress(canonical(state), compresslevel=6, mtime=0)
    require(len(raw) <= LIMIT)
    transfer("PUT", raw, receipt["claim"])


def main(command):
    try:
        if command == "restore":
            settings = restore()
            with open(os.environ["GITHUB_ENV"], "a", encoding="utf8") as stream:
                stream.write(settings)
        elif command == "persist":
            persist()
        else:
            raise ValueError()
        return 0
    except Exception:
        print("::error::Private flow archive validation or transport failed. Public release withheld.")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
