"""Capture *inputs only* to the baseline TL1 job, for an independent audit.
Downloaded replies, bars and request manifest stay outside the Git checkout.
"""
import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo


def load_publisher(repo):
    path = repo / "scripts/trendlabels/trendlabels.py"
    spec = importlib.util.spec_from_file_location("baseline", path)
    tl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tl)
    return tl


class Capture:
    def __init__(self, cache, headers):
        self.cache, self.headers = cache, headers
        self.cache.mkdir(parents=True, exist_ok=True)
        self.blocked, self.raw = set(), []

    def __call__(self, url, timeout=40, tries=3):
        host = urllib.parse.urlsplit(url).hostname
        key = self.cache / hashlib.sha256(url.encode()).hexdigest()
        if key.is_file():
            data = key.read_bytes()
            self.raw.append((url, data))
            return data
        if host in self.blocked:
            raise RuntimeError(f"source_blocked {host}")
        for attempt in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=self.headers), timeout=timeout) as r:
                    data = r.read()
                self.raw.append((url, data))
                key.write_bytes(data)
                event = {"url": url, "retrieved_utc": dt.datetime.now(dt.UTC).isoformat(),
                         "sha256": hashlib.sha256(data).hexdigest()}
                key.with_suffix(".json").write_text(json.dumps(event))
                time.sleep(0.5)
                return data
            except urllib.error.HTTPError as e:
                if e.code in {401, 403, 451}:
                    self.blocked.add(host)
                    raise RuntimeError(f"source_blocked {host} {e.code}") from e
                if e.code not in {429, 500, 502, 503, 504} or attempt + 1 >= tries:
                    raise
                time.sleep(int(e.headers.get("Retry-After", 3 * 2**attempt)))
            except (TimeoutError, urllib.error.URLError):
                if attempt + 1 >= tries:
                    raise
                time.sleep(3 * 2**attempt)


def opens(a, bars, raw):
    if a["src"] not in ("yahoo", "yahoo_fx", "csi300"):
        return {}
    _, reply = raw[0]
    r = json.loads(reply)["chart"]["result"][0]
    hourly = a["src"] == "yahoo_fx"
    tz = ZoneInfo(a["tz"] if hourly else r["meta"].get("exchangeTimezoneName") or a["tz"])
    q = r["indicators"]["quote"][0]
    out, closes = {}, {}
    for t, o, c in zip(r["timestamp"], q["open"], q["close"], strict=True):
        when = dt.datetime.fromtimestamp(t, tz)
        if not c or not math.isfinite(c) or c <= 0:
            continue
        d = when.date()
        if hourly:
            if when.hour >= 17:
                d += dt.timedelta(days=1)
            while d.weekday() >= 5:
                d += dt.timedelta(days=1)
        if d not in out or not hourly:
            out[d] = o if o and math.isfinite(o) and o > 0 else None
        closes[d] = c
    if a["src"] == "csi300":
        k = next(c / closes[d] for d, c, _, _ in bars if d in closes)
        out = {d: o*k if o else None for d, o in out.items()}
    return out


def collect(repo, labels, cache):
    if cache.resolve().is_relative_to(Path(__file__).resolve().parents[3]) or cache.resolve().is_relative_to(repo.resolve()):
        raise ValueError("Cache must stay outside source checkout")
    tl = load_publisher(repo)
    doc = json.loads(labels.read_text())
    now = dt.datetime.fromisoformat(doc["generated_utc"])
    tl.http = Capture(cache / "raw", tl.UA)
    shared, notes = {}, {}
    for a in tl.ASSETS:
        name = a["id"]
        tl.http.raw.clear()
        try:
            bars, source, note = tl.fetch(a, now, shared)
            bars = [b for b in bars if b[0] <= now.astimezone(ZoneInfo(a["tz"])).date()]
            op = opens(a, bars, tl.http.raw)
            target = cache / (name + ".csv")
            with target.with_suffix(".tmp").open("w") as f:
                w = csv.writer(f)
                w.writerow(["date", "open", "high", "low", "close"])
                w.writerows([d, op.get(d), h, l, c] for d, c, h, l in bars)
            target.with_suffix(".tmp").replace(target)
            notes[name] = {"bars": len(bars), "last": bars[-1][0].isoformat(), "source": source, "note": note,
                           "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
            print(name, len(bars), bars[-1][0], flush=True)
        except Exception as e:
            notes[name] = {"error": f"{type(e).__name__} {e}"}
            print(name, notes[name]["error"], flush=True)
    (cache / "manifest.json").write_text(json.dumps(notes, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "labels", "cache"]:
        p.add_argument("--" + key, required=True, type=Path)
    collect(**vars(p.parse_args()))
