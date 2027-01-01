"""Authenticated private sidecar. No files, response text or retry logs."""
from __future__ import annotations

import gzip
import json
import math
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import moves, moves_dates, moves_feeds

ENDPOINT = "https://macro-desk-lake.vercel.app/api/moves/closes"
AUDIENCE = "macro-desk:moves:write"


def upload(frame, doc):
    import requests

    parts = urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
    query = dict(parse_qsl(parts.query), audience=AUDIENCE)
    identity = requests.get(urlunsplit(parts._replace(query=urlencode(query))),
                            headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
                            allow_redirects=False, timeout=5)
    if identity.status_code != 200:
        return False
    payload = gzip.compress(json.dumps(doc, separators=(",", ":"), allow_nan=False).encode(), mtime=0)
    response = requests.put(ENDPOINT, params={"frame": frame}, data=payload, allow_redirects=False,
                            headers={"Authorization": "Bearer " + identity.json()["value"],
                                     "Content-Type": "application/gzip"}, timeout=8)
    return response.status_code == 200


def quote(row, value, native="", *, h4=False):
    sid = row["id"]
    if not math.isfinite(value):
        return None
    if sid == "DXY":
        value *= 50.14348112  # ICE basket normalization
    if sid == "ZQZ":
        return [100 - value if h4 else 100 + value / 100, "%"]
    if row["unit"] == "bp":
        return [value, "%" if native == "%" else "bp"]
    return [value, ""]


def daily(folder, doc, captured, previous=None):
    cuts = {"latest": {}}
    index = folder / "moves_dates.json"
    if index.exists():
        info = json.loads(index.read_bytes())
        if info["built_at"] == doc["built_at"]:
            cuts.update({entry["date"]: {} for entry in info["dates"]})
    # These tapes accumulate differences from an arbitrary origin.
    changes = set(moves_feeds.EUREX) | {"XT","YT","IRZ","BBZ","CH10YS"}
    for row in doc["rows"]:
        sid = row["id"]
        if id(row) not in captured or sid.startswith("KTB") or sid.split("-")[0] in changes:
            continue
        series = captured[id(row)][0]
        options = moves_dates._books(row, series)
        for day, entries in cuts.items():
            if day == "latest" or day == row["last"]:
                s, j = series, -1
            elif day in options:
                _, s, j, _ = options[day]
            else:
                continue
            if str(s.d[j]) in moves.quarantined(s.meta):
                continue
            if entry := quote(row, float(s.c[j]), s.meta.get("unit")):
                entries[sid] = entry
    result = dict(built_at=doc["built_at"], cuts=cuts)
    if previous:
        # Merge only identical public rows from the exact prior edition on the server.
        old = {r["id"]:r for r in previous["rows"]}
        result.update(previous=previous["built_at"], keep=[r["id"] for r in doc["rows"] if r == old.get(r["id"])])
    return result


def four_hour(docs, books):
    from technicals.moves_h4 import winners

    cuts = {}
    for day, doc in docs.items():
        entries = cuts[day or "latest"] = {}
        for row in doc["rows"]:
            sid = row["id"]
            tape = winners(books[sid], day)[0]
            assert tape.contract == row.get("contract", "")
            value = float(tape.values.at[tape.cuts[day]])
            if entry := quote(row, value, h4=True):
                entries[sid] = entry
    return dict(built_at=docs[None]["built_at"], cuts=cuts)


def send(frame, *args):
    if os.environ.get("MOVES_PRIVATE") != frame:
        return
    try:
        if upload(frame, four_hour(*args) if frame == "h4" else daily(*args)):
            return
    except Exception:
        pass
    print("Private Movers closes unavailable")
