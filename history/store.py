"""A52 transport with a separate audience, immutable objects and CAS publication."""
import gzip
import json
import os
import threading
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

from technicals.chart_archive import json_bytes, digest

ENDPOINT = "https://macro-desk-lake.vercel.app/api/history/ingest"
LIMIT = 1_500_000


def pack(obj):
    data = gzip.compress(json_bytes(obj), compresslevel=6, mtime=0)
    if len(data) >= LIMIT:
        raise ValueError("Compressed history exceeds budget")
    return data


def unpack(data):
    return json.loads(gzip.decompress(data))


class Store:
    def __init__(self):
        if os.environ["HISTORY_URL"] != ENDPOINT:
            raise ValueError("Unexpected history host")
        self.lock = threading.Lock()
        self.token = None
        self.local = threading.local()

    def bearer(self):
        with self.lock:
            if not self.token or time.monotonic() - self.issued > 150:
                parts = urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
                query = dict(parse_qsl(parts.query), audience="macro-desk:history:write")
                response = requests.get(urlunsplit(parts._replace(query=urlencode(query))),
                                        headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
                                        allow_redirects=False, timeout=25)
                response.raise_for_status()
                self.token = response.json()["value"]
                self.issued = time.monotonic()
            return "Bearer " + self.token

    def transfer(self, body=None, **params):
        if not hasattr(self.local, "session"):
            self.local.session = requests.Session()
        for attempt in range(4):
            try:
                res = self.local.session.request("GET" if body is None else "PUT", ENDPOINT, params=params,
                    headers={"Authorization": self.bearer(), "Content-Type": "application/gzip",
                             "Accept-Encoding": "identity"}, data=body, allow_redirects=False, timeout=50)
                if res.status_code == 404 and not params and body is None:
                    return None
                if res.status_code == (200 if body is None else 204):
                    return res.content
                if res.status_code not in (408, 429, 500, 502, 503, 504):
                    raise RuntimeError("History API status %d" % res.status_code)
            except (requests.ConnectionError, requests.Timeout):
                pass
            time.sleep(2 ** attempt)
        raise RuntimeError("History transfer failed")

    def load(self, item):
        payload = self.transfer(id=item["id"], sha=item["sha256"])
        if digest(payload) != item["sha256"] or len(payload) != item["bytes"]:
            raise ValueError("Prior shard integrity failure")
        return unpack(payload)
